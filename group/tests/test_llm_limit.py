"""集團版：大模型的用量上限（HTTP 429，group/llm_limit.py 與 translate_meeting.py 的掛鉤）。

用一台假的 OpenAI 相容伺服器（在這台電腦上、不連外）：
  - 即時字幕的翻譯被擋：那一句和暫停期間的句子改用這台電腦的翻譯模型，暫停結束再回去用大模型
  - 會議紀錄、即時紀要（逾時設得長的請求）被擋：等一下再送
  - 伺服器模式但字幕翻譯留在這台電腦：即時紀要仍然找得到設定檔裡的大模型
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_llm_limit.py -v
"""
import json
import os
import sys
import threading
import types
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
for _name in ("ctranslate2", "sentencepiece"):
    sys.modules.setdefault(_name, types.ModuleType(_name))
sys.argv = [sys.argv[0]]

import translate_meeting as t  # noqa: E402
from group import llm_limit  # noqa: E402


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Logic(unittest.TestCase):
    def test_retry_after(self):
        self.assertEqual(llm_limit.retry_after({"Retry-After": "7.5"}), 7.5)
        self.assertEqual(llm_limit.retry_after({"retry-after": "0"}), llm_limit.MIN_WAIT)
        self.assertEqual(llm_limit.retry_after({"Retry-After": "99999"}), llm_limit.MAX_WAIT)
        self.assertEqual(llm_limit.retry_after({}), llm_limit.DEFAULT_WAIT)
        self.assertEqual(llm_limit.retry_after(None), llm_limit.DEFAULT_WAIT)
        self.assertEqual(llm_limit.retry_after({"Retry-After": "soon"}), llm_limit.DEFAULT_WAIT)

    def test_gate(self):
        c = Clock()
        g = llm_limit.Gate(clock=c)
        self.assertEqual(g.paused(), 0)
        self.assertEqual(g.note({"Retry-After": "10"}), 10)
        self.assertEqual(g.paused(), 10)
        c.now += 4
        g.note({"Retry-After": "3"})                # 比較短的不會把暫停縮短
        self.assertEqual(g.paused(), 6)
        c.now += 6
        self.assertEqual(g.paused(), 0)
        self.assertEqual(g.count, 2)

    def test_patient_send(self):
        g, slept, n = llm_limit.Gate(clock=Clock()), [], {"n": 0}

        def send():
            n["n"] += 1
            if n["n"] <= 2:
                raise urllib.error.HTTPError("u", 429, "limit", {"Retry-After": "5"}, None)
            return "ok"
        self.assertEqual(llm_limit.patient_send(send, True, sleep=slept.append, gate=g), "ok")
        self.assertEqual(slept, [5.5, 5.5])
        n["n"] = 0
        with self.assertRaises(urllib.error.HTTPError):          # 等不得的：不等，直接把錯誤丟回去，但暫停時間有記下來
            llm_limit.patient_send(send, False, sleep=slept.append, gate=g)
        self.assertEqual(n["n"], 1)
        self.assertGreater(g.paused(), 0)

        def other():
            raise urllib.error.HTTPError("u", 500, "boom", {}, None)
        with self.assertRaises(urllib.error.HTTPError):          # 別的錯誤不重送
            llm_limit.patient_send(other, True, sleep=slept.append, gate=g)

    def test_gives_up_after_enough_tries(self):
        g, slept = llm_limit.Gate(clock=Clock()), []

        def send():
            raise urllib.error.HTTPError("u", 429, "limit", {"Retry-After": "1000"}, None)
        with self.assertRaises(urllib.error.HTTPError):
            llm_limit.patient_send(send, True, sleep=slept.append, gate=g)
        self.assertEqual(slept, [llm_limit.PATIENT_CAP] * llm_limit.PATIENT_TRIES)


class Fake(BaseHTTPRequestHandler):
    seen = []
    block = 0           # 接下來幾個請求回 429

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append(body)
        if Fake.block > 0:
            Fake.block -= 1
            data, code, extra = b'{"error":{"message":"Rate limit reached"}}', 429, [("Retry-After", "7")]
        else:
            data = json.dumps({"choices": [{"message": {"content": "大模型的譯文"}, "delta": {}}]}).encode()
            code, extra = 200, []
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)


class LocalTr:
    """假的本機翻譯模型"""
    built = []

    def __init__(self, direction="en2zh"):
        LocalTr.built.append(direction)
        self.direction = direction

    def translate(self, text):
        return f"<本機 {self.direction}> {text}"


class Product(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.host, cls.port, err = t._parse_llm_host(f"http://127.0.0.1:{cls.srv.server_address[1]}")
        assert not err, err
        cls.keep = (t.M2M100Translator, llm_limit.PATIENT_CAP, t._pcg_tr_note.get("tr"))
        t.M2M100Translator = LocalTr
        llm_limit.PATIENT_CAP = 0.0                 # 測試不要真的等

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        t.M2M100Translator, llm_limit.PATIENT_CAP, t._pcg_tr_note["tr"] = cls.keep
        t._PCG_LLM_LOCAL["trs"].clear()
        llm_limit.gate.clear()

    def setUp(self):
        Fake.seen.clear()
        Fake.block = 0
        LocalTr.built.clear()
        t._PCG_LLM_LOCAL["trs"].clear()
        t._PCG_LLM_LOCAL["told"] = 0.0
        llm_limit.gate.clear()
        t._NO_THINK_MODELS.add(("m", self.host, self.port))       # 這裡不測「關閉思考」的參數

    def tr(self, direction="id2zh"):
        note = t._pcg_tr_note.get("tr")
        try:
            return t.OllamaTranslator("m", self.host, self.port, direction=direction, skip_check=True,
                                      server_type="openai")
        finally:
            t._pcg_tr_note["tr"] = note

    def test_live_translation_falls_back_to_local_while_limited(self):
        tr = self.tr()
        self.assertEqual(tr.translate("Halo semua"), "大模型的譯文")
        Fake.block = 1
        out = tr.translate("Barang ini dikirim Rabu depan")          # 這一句被擋：改用這台電腦翻譯
        self.assertEqual(out, "<本機 id2zh> Barang ini dikirim Rabu depan")
        self.assertGreater(llm_limit.gate.paused(), 5)
        n = len(Fake.seen)
        self.assertEqual(tr.translate("Terima kasih"), "<本機 id2zh> Terima kasih")
        self.assertEqual(len(Fake.seen), n)                           # 暫停期間不再去撞大模型
        self.assertEqual(LocalTr.built, ["id2zh"])                    # 本機模型只載入一次
        self.assertEqual([s for s, _ in tr.context], ["Halo semua"])  # 本機翻的不放進大模型的上下文
        llm_limit.gate.clear()                                        # 暫停結束：回去用大模型
        self.assertEqual(tr.translate("Sampai jumpa"), "大模型的譯文")

    def test_without_a_local_model_the_sentence_still_fails_visibly(self):
        class Broken:
            def __init__(self, direction="en2zh"):
                raise FileNotFoundError("M2M100 模型不在")
        t.M2M100Translator = Broken
        try:
            tr = self.tr()
            Fake.block = 5
            out = tr.translate("Halo")
            self.assertIsInstance(out, t._TranslateFailed)
            self.assertIsInstance(tr.translate("Halo lagi"), t._TranslateFailed)
            self.assertEqual(len(t._PCG_LLM_LOCAL["trs"]), 1)         # 載入失敗記下來，不會每一句都重試
        finally:
            t.M2M100Translator = LocalTr

    def test_other_errors_do_not_use_the_local_model(self):
        tr = self.tr()
        tr.port = 1                                                   # 連不上
        t._LLM_EP[(tr.host, 1)] = ("http", "")
        out = tr.translate("Halo")
        self.assertIsInstance(out, t._TranslateFailed)
        self.assertEqual(LocalTr.built, [])

    def test_patient_requests_wait_and_retry(self):
        Fake.block = 2
        out = t._llm_generate("整理會議紀錄", "m", self.host, self.port, "openai", stream=False, timeout=110,
                              think=False)
        self.assertEqual(out, "大模型的譯文")
        self.assertEqual(len(Fake.seen), 3)
        Fake.seen.clear()
        Fake.block = 2
        ask = t._meeting_ask("m", self.host, self.port, "openai")     # 會後的會議分析
        ask("分析這段逐字稿")
        self.assertEqual(len(Fake.seen), 3)

    def test_short_timeout_requests_do_not_wait(self):
        Fake.block = 1
        with self.assertRaises(urllib.error.HTTPError):
            t._llm_generate("翻譯", "m", self.host, self.port, "openai", stream=False, timeout=30, think=False)
        self.assertEqual(len(Fake.seen), 1)

    def test_notes_find_the_llm_when_subtitles_are_translated_locally(self):
        keep = (dict(t._config), dict(t._PCG_LLM_FB), t._pcg_tr_note.get("tr"), t._detect_llm_server)
        try:
            t._pcg_tr_note["tr"] = LocalTr("id2zh")                   # 這一場的字幕是本機翻的
            t._detect_llm_server = lambda host, port: "openai"
            url = f"http://127.0.0.1:{self.srv.server_address[1]}"
            t._config.clear()
            t._config.update({"llm_url": url, "pcg_simple": {"backend": "local", "llm_model": "luna"}})
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=False)
            self.assertIsNone(t._pcg_llm_base())                      # 本機模式：沒有大模型
            t._config["pcg_simple"] = {"backend": "server", "translate_engine": "local", "summary_model": "oss-120b"}
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=False)
            base = t._pcg_llm_base()
            self.assertIsNotNone(base)
            self.assertEqual((base.model, base.server_type), ("oss-120b", "openai"))   # 只填了會議紀錄的模型也可以
            t._config["pcg_simple"] = {"backend": "server", "llm_model": "luna"}       # 一般的伺服器模式照舊
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=False)
            self.assertIsNone(t._pcg_llm_base())
        finally:
            t._config.clear()
            t._config.update(keep[0])
            t._PCG_LLM_FB.clear()
            t._PCG_LLM_FB.update(keep[1])
            t._pcg_tr_note["tr"], t._detect_llm_server = keep[2], keep[3]



class GoogleModelNames(unittest.TestCase):
    """Google Gemini 回的模型名稱前面帶 models/：主程式查清單時拿掉（2026-12-12）。
    不拿掉的話，設定裡的 gemini-3.5-flash-lite 會被當成「伺服器沒有」，會議紀錄就換成清單的第一個模型"""

    def test_listed_without_prefix_and_summary_model_is_kept(self):
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"data": [{"id": "models/antigravity-preview-05-2026"},
                                            {"id": "models/gemini-3.5-flash-lite"}, {"id": "openai/gpt-oss-120b"}]}).encode()
                self.send_response(200 if self.path.endswith("/models") else 404)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            names = t._llm_list_models("127.0.0.1", srv.server_address[1], "openai")
            self.assertEqual(names, ["antigravity-preview-05-2026", "gemini-3.5-flash-lite", "openai/gpt-oss-120b"])
            self.assertEqual(t._resolve_summary_model("gemini-3.5-flash-lite", "127.0.0.1", srv.server_address[1], "openai"),
                             "gemini-3.5-flash-lite")
        finally:
            srv.shutdown()
            srv.server_close()

if __name__ == "__main__":
    unittest.main()
