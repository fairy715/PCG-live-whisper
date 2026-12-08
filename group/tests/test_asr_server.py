"""集團版 r38：辨識伺服器——一台有顯示卡的電腦幫其他同仁的電腦做語音辨識（group/asr_server.py）。

不需要 AI 模型：模型用假的代替，檢查金鑰、聲音、排隊、放掉模型、統計、容量實測與路由。
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_asr_server.py -v
"""
import io
import json
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from group import asr_api  # noqa: E402
from group import asr_server as srv  # noqa: E402
from group import simple_routes  # noqa: E402


def wav(seconds=1.0, sr=16000, ch=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.zeros(int(seconds * sr) * ch, dtype=np.int16)).tobytes())
    return buf.getvalue()


class FakeModel:
    """照聲音長度回一句話；可以設定每次要花多久"""

    def __init__(self, name, delay=0.0, log=None):
        self.name, self.delay, self.log = name, delay, log if log is not None else []

    def transcribe(self, audio, **kw):
        self.log.append((self.name, round(len(audio) / 16000.0, 2), dict(kw)))
        if self.delay:
            time.sleep(self.delay)
        seg = types.SimpleNamespace(start=0.0, end=len(audio) / 16000.0, text=f" {self.name}:{kw.get('language')}")
        return iter([seg]), types.SimpleNamespace(language=kw.get("language") or "zh")


class Keys(unittest.TestCase):
    def test_only_the_hash_is_kept_and_the_header_is_read_strictly(self):
        key = srv.new_key()
        self.assertTrue(key.startswith("pcg-") and len(key) > 30)
        self.assertNotEqual(key, srv.new_key())
        h = srv.hash_key(key)
        self.assertNotIn(key, h)
        self.assertTrue(srv.key_ok(key, h))
        for bad in ("", key + "x", key[:-1], h):
            self.assertFalse(srv.key_ok(bad, h), bad)
        self.assertFalse(srv.key_ok(key, ""))                     # 還沒產生過金鑰：誰都不行
        self.assertEqual(srv.bearer("Bearer abc"), "abc")
        self.assertEqual(srv.bearer("bearer  abc "), "abc")
        for bad in ("abc", "Basic abc", "", None, "Bearer"):
            self.assertEqual(srv.bearer(bad), "")


class Audio(unittest.TestCase):
    def test_wav_becomes_16k_mono_and_bad_audio_is_refused(self):
        self.assertEqual(len(srv.read_audio(wav(1.0))), 16000)
        self.assertEqual(len(srv.read_audio(wav(1.0, sr=48000, ch=2))), 16000)        # 立體聲、別的取樣率
        for raw, why in ((b"", "沒有"), (wav(0.01), "太短"), (wav(srv.MAX_SECONDS + 5), "太長"), (b"x" * 5000, "只收")):
            with self.assertRaises(srv.BadAudio) as c:
                srv.read_audio(raw)
            self.assertIn(why, str(c.exception))
        with self.assertRaises(srv.BadAudio):
            srv.read_audio(b"x" * (srv.MAX_BYTES + 1))
        got = srv.read_audio(b"ID3 not wav", decode=lambda f: np.zeros(8000, np.float32))    # 其他格式交給解碼器
        self.assertEqual(len(got), 8000)
        with self.assertRaises(srv.BadAudio):
            srv.read_audio(b"ID3 broken", decode=lambda f: (_ for _ in ()).throw(ValueError("x")))


class Serving(unittest.TestCase):
    def make(self, delay=0.0, pick=None):
        self.log, self.loads = [], []

        def load(name):
            self.loads.append(name)
            return FakeModel(name, delay, self.log)
        return srv.Server(pick or (lambda lang: {"zh": "pack:breeze-asr-25"}.get(lang, "turbo")), load)

    def test_each_language_uses_its_model_and_the_prompt_becomes_hotwords(self):
        s = self.make()
        out = s.transcribe(wav(2.0), "zh", "寶成  Sukabumi\nMES", "10.0.0.7", segments=True)
        self.assertEqual((out["text"], out["language"], out["duration"]), ("pack:breeze-asr-25:zh", "zh", 2.0))
        self.assertEqual(out["segments"], [{"start": 0.0, "end": 2.0, "text": " pack:breeze-asr-25:zh"}])
        kw = self.log[-1][2]
        self.assertEqual((kw["hotwords"], kw["language"], kw["vad_filter"], kw["condition_on_previous_text"]),
                         ("寶成 Sukabumi MES", "zh", False, False))
        out = s.transcribe(wav(1.0), "id", "", "10.0.0.8")
        self.assertEqual(out["text"], "turbo:id")
        self.assertNotIn("segments", out)
        self.assertNotIn("hotwords", self.log[-1][2])
        s.transcribe(wav(1.0), "xx", "", "10.0.0.8")                  # 不認得的語言：讓模型自己判斷
        self.assertIsNone(self.log[-1][2]["language"])
        self.assertEqual(self.loads, ["pack:breeze-asr-25", "turbo"])  # 模型只載入一次
        st = s.stats.snapshot()
        self.assertEqual((st["requests"], st["audio_seconds"], st["clients"], st["busy"], st["errors"]), (3, 4.0, 2, 0, 0))

    def test_only_a_few_models_stay_loaded(self):
        s = self.make(pick=lambda lang: "m-" + lang)
        for lang in ("zh", "id", "vi", "hi", "zh"):
            s.transcribe(wav(1.0), lang)
        self.assertEqual(len(s.loaded()), srv.MAX_MODELS)
        self.assertEqual(self.loads, ["m-zh", "m-id", "m-vi", "m-hi", "m-zh"])      # 最久沒用的（zh）被放掉，再用到時重新載入
        s.unload()
        self.assertEqual(s.loaded(), [])

    def test_one_sentence_at_a_time_and_busy_when_the_queue_is_long(self):
        s = self.make(delay=0.25)
        old = (srv.MAX_QUEUE, srv.QUEUE_WAIT)
        srv.MAX_QUEUE, srv.QUEUE_WAIT = 2, 0.3
        res, lock = [], threading.Lock()

        def one():
            try:
                s.transcribe(wav(1.0), "zh", "", "c")
                r = "ok"
            except srv.Busy:
                r = "busy"
            with lock:
                res.append(r)
        try:
            ts = [threading.Thread(target=one) for _ in range(6)]
            for t in ts:
                t.start()
                time.sleep(0.01)
            for t in ts:
                t.join(10)
        finally:
            srv.MAX_QUEUE, srv.QUEUE_WAIT = old
        self.assertIn("busy", res)
        self.assertGreaterEqual(res.count("ok"), 2)
        self.assertEqual(len(res), 6)
        self.assertEqual(s.stats.snapshot()["busy"], res.count("busy"))
        self.assertEqual(s.waiting, 0)

    def test_a_model_error_is_counted_and_the_next_request_still_runs(self):
        s = self.make()
        s.load = lambda name: types.SimpleNamespace(transcribe=lambda a, **k: (_ for _ in ()).throw(RuntimeError("CUDA out of memory")))
        with self.assertRaises(RuntimeError):
            s.transcribe(wav(1.0), "zh")
        st = s.stats.snapshot()
        self.assertEqual(st["errors"], 1)
        self.assertIn("out of memory", st["last_error"])
        s.models.clear()
        s.load = lambda name: FakeModel(name)
        self.assertEqual(s.transcribe(wav(1.0), "zh")["text"], "pack:breeze-asr-25:zh")

    def test_old_faster_whisper_without_hotwords_still_works(self):
        class Old:
            def transcribe(self, audio, language=None, beam_size=5, condition_on_previous_text=True, vad_filter=False):
                return iter([types.SimpleNamespace(start=0, end=1, text="好")]), types.SimpleNamespace(language="zh")
        s = srv.Server(lambda lang: "m", lambda name: Old())
        self.assertEqual(s.transcribe(wav(1.0), "zh", "寶成")["text"], "好")
        self.assertFalse(s.hotwords_ok)


class Stats(unittest.TestCase):
    def test_counts_reset_each_day_and_idle_clients_drop_out(self):
        clock = [time.mktime((2026, 12, 8, 10, 0, 0, 0, 0, -1))]
        st = srv.Stats(now=lambda: clock[0])
        st.ok("a", 5.0, 0.1, 0.5)
        st.ok("b", 5.0, 0.3, 0.5)
        st.note_busy("c")
        snap = st.snapshot()
        self.assertEqual((snap["requests"], snap["busy"], snap["clients"], snap["speed"], snap["p50"], snap["p95"]),
                         (2, 1, 3, 10.0, 0.8, 0.8))
        clock[0] += 700                                           # 十分鐘沒送的不算「正在用」
        self.assertEqual(st.snapshot()["clients"], 0)
        clock[0] += 86400
        snap = st.snapshot()
        self.assertEqual((snap["requests"], snap["busy"], snap["audio_seconds"]), (0, 0, 0.0))


class LoadTest(unittest.TestCase):
    """容量實測：把時間縮得很短（幾十毫秒一句），門檻也跟著縮"""

    def setUp(self):
        self._slow = srv.SLOW_AT
        srv.SLOW_AT = 0.12

    def tearDown(self):
        srv.SLOW_AT = self._slow

    def run_levels(self, cost):
        """cost(n) → 同時 n 台時每一句要等幾秒（或 "busy"）"""
        level = [1]

        def send():
            c = cost(level[0])
            if c == "busy":
                return "busy", 0.0
            time.sleep(c)
            return "ok", c
        seen = []
        rows = srv.load_test(send, 0.05, levels=(1, 2, 4, 8), level_seconds=0.5, pause=0.01,
                             on_level=lambda r: (seen.append(r["n"]), level.__setitem__(0, r["n"] * 2)))
        self.assertEqual(seen, [r["n"] for r in rows])
        return rows

    def test_capacity_is_the_last_level_that_stays_fast(self):
        rows = self.run_levels(lambda n: 0.02 * n)                # 1、2、4 場都夠快，8 場每句 0.16 秒＝太慢
        self.assertEqual([r["n"] for r in rows], [1, 2, 4, 8])
        self.assertEqual([r["fine"] for r in rows], [True, True, True, False])
        self.assertEqual(srv.capacity(rows), 4)
        self.assertTrue(all(r["sent"] == r["ok"] and r["sent"] >= r["n"] for r in rows))
        self.assertTrue(all(r["p50"] <= r["p95"] for r in rows))

    def test_a_refusal_ends_the_test(self):
        rows = self.run_levels(lambda n: "busy" if n >= 2 else 0.02)
        self.assertEqual([r["n"] for r in rows], [1, 2])
        self.assertEqual((rows[1]["busy"] > 0, rows[1]["fine"]), (True, False))
        self.assertEqual(srv.capacity(rows), 1)
        self.assertEqual(srv.capacity([{"n": 1, "fine": False}]), 0)
        self.assertEqual(srv.capacity([]), 0)


class Routes(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        (self.base / "translate_meeting.py").write_text('APP_VERSION = "2.99"\n', encoding="utf-8")
        (self.base / "group_data").mkdir()
        self.cfg = self.base / "config.json"
        self.cfg.write_text(json.dumps({"pcg_simple": {"it_password_hash": "h:itpass1"}}), encoding="utf-8")
        self.local, self.running, self.log = False, False, []
        app = FastAPI()
        simple_routes.register(
            app, self.base, lambda r: self.local, lambda raw: "h:" + raw, lambda raw, h: h == "h:" + (raw or ""),
            self.cfg, lambda c: self.cfg.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8"),
            gpu_alive=lambda h, p: True, live_running=lambda: self.running,
            update_hooks={"github_fetch": self._off, "models_fetch": self._off,
                          "asr_server_pick": lambda lang: "pack:breeze-asr-25" if lang == "zh" else "small",
                          "asr_server_load": lambda name: FakeModel(name, 0.0, self.log),
                          "asr_server_gpu": lambda: True,
                          "asr_server_speak": lambda: (wav(2.0), "zh"),
                          "asr_server_levels": (1, 2), "asr_server_level_seconds": 0.6})
        self.c = TestClient(app)
        self.it = {"X-IT-Token": "itpass1"}

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    @staticmethod
    def _off(url):
        raise OSError("offline")

    def state(self):
        return self.c.get("/api/simple/admin/state", headers=self.it).json()["state"]

    def send(self, key=None, lang="zh", fmt="json", audio=None, prompt=""):
        return self.c.post("/v1/audio/transcriptions", headers={"Authorization": f"Bearer {key}"} if key else {},
                           files={"file": ("a.wav", audio if audio is not None else wav(1.5), "audio/wav")},
                           data={"model": "pcg-whisper", "language": lang, "prompt": prompt, "response_format": fmt})

    def enable(self):
        key = self.c.post("/api/simple/admin/asr-server/key", headers=self.it, json={}).json()["key"]
        r = self.c.post("/api/simple/admin/save", headers=self.it, json={"backend": "local", "asr_server_enabled": True})
        self.assertTrue(r.json()["ok"], r.text)
        return key

    def test_off_by_default_and_needs_a_key_before_it_can_be_opened(self):
        st = self.state()
        self.assertEqual((st["asr_server"]["enabled"], st["asr_server"]["key_set"], st["want_bound"]), (False, False, False))
        self.assertEqual(self.send("anything").status_code, 503)                   # 沒開：不辨識
        r = self.c.post("/api/simple/admin/save", headers=self.it, json={"backend": "local", "asr_server_enabled": True})
        self.assertEqual(r.json()["code"], "srv_key_first")
        self.assertEqual(self.c.post("/api/simple/admin/asr-server/key", json={}).status_code, 401)      # 產生金鑰要 IT 密碼
        key = self.enable()
        st = self.state()
        self.assertEqual((st["asr_server"]["enabled"], st["asr_server"]["key_set"], st["want_bound"], st["asr_server"]["gpu"]),
                         (True, True, True, True))
        self.assertEqual(st["asr_server"]["models"]["zh"], "pack:breeze-asr-25")
        saved = self.cfg.read_text(encoding="utf-8")
        self.assertNotIn(key, saved)                                               # 設定檔只有雜湊
        self.assertNotIn(key, json.dumps(st))
        self.assertIn(srv.hash_key(key), saved)

    def test_another_computer_sends_a_sentence_and_gets_text_back(self):
        key = self.enable()
        for bad in (None, "wrong", key + "x"):
            r = self.send(bad)
            self.assertEqual((r.status_code, r.json()["error"]["type"]), (401, "invalid_api_key"), bad)
        self.assertEqual(self.log, [])                                             # 金鑰不對：沒有碰到模型
        r = self.send(key, "zh", prompt="寶成, MES")
        self.assertEqual((r.status_code, r.json()), (200, {"text": "pack:breeze-asr-25:zh"}))
        self.assertEqual(self.log[-1][2]["hotwords"], "寶成, MES")
        r = self.send(key, "id", "verbose_json").json()
        self.assertEqual((r["text"], r["language"], r["duration"], r["segments"][0]["id"], r["segments"][0]["end"]),
                         ("small:id", "id", 1.5, 0, 1.5))
        self.assertEqual(self.send(key, audio=b"not audio" * 10).status_code, 400)
        r = self.c.get("/v1/models", headers={"Authorization": f"Bearer {key}"})
        self.assertEqual([m["id"] for m in r.json()["data"]], ["pcg-whisper"])
        self.assertEqual(self.c.get("/v1/models").status_code, 401)
        st = self.state()["asr_server"]["stats"]
        self.assertEqual((st["requests"], st["clients"], st["audio_seconds"]), (2, 1, 3.0))
        # 換一把金鑰：舊的立刻不能用
        new = self.c.post("/api/simple/admin/asr-server/key", headers=self.it, json={}).json()["key"]
        self.assertEqual(self.send(key).status_code, 401)
        self.assertEqual(self.send(new).status_code, 200)
        self.assertTrue(self.state()["asr_server"]["enabled"])                     # 換金鑰不會把開關關掉
        # 關掉：模型放掉、不再辨識
        self.c.post("/api/simple/admin/save", headers=self.it, json={"backend": "local", "asr_server_enabled": False})
        self.assertEqual(self.send(new).status_code, 503)
        self.assertEqual(self.state()["asr_server"]["loaded"], [])
        self.assertFalse(self.state()["want_bound"])

    def test_the_staff_side_client_talks_to_it_with_the_same_code_as_any_speech_api(self):
        """同仁那一端就是語音辨識 API（group/asr_api.py）：同一段程式送過來，忙碌時收到 429 會自己辨識"""
        key = self.enable()
        test_client = self.c

        class Opener:                                   # 把 urllib 的請求轉給測試用的伺服器
            def __init__(self, req, timeout=None):
                r = test_client.request(req.get_method(), req.full_url.replace("http://10.0.0.5:19781", ""),
                                        headers=dict(req.header_items()), content=req.data)
                if r.status_code >= 400:
                    import email.message
                    import urllib.error
                    h = email.message.Message()
                    for k, v in r.headers.items():
                        h[k] = v
                    raise urllib.error.HTTPError(req.full_url, r.status_code, "x", h, io.BytesIO(r.content))
                self.body = r.content

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n=-1):
                return self.body
        url = "http://10.0.0.5:19781/v1"
        self.assertEqual(asr_api.default_model(url), "pcg-whisper")                # 模型沒填就是這個
        self.assertEqual(asr_api.default_model("http://10.0.0.5:8000/v1"), asr_api.DEFAULT_MODEL)
        self.assertEqual(asr_api.scope(url), "internal")                           # 內網 IP：聲音留在公司
        self.assertTrue(asr_api.wants_segments("pcg-whisper"))                     # 會要每一句的時間
        cfg = {"url": url, "model": "pcg-whisper", "key": key}
        data = asr_api.post(cfg, wav(2.0), "zh", "寶成", fmt="verbose_json", opener=Opener)
        self.assertEqual((data["text"], data["segments"][0]["end"]), ("pack:breeze-asr-25:zh", 2.0))
        self.assertEqual(asr_api.list_models(cfg, opener=Opener), ["pcg-whisper"])
        with self.assertRaises(asr_api.ApiError) as c:
            asr_api.post({**cfg, "key": "bad"}, wav(1.0), "zh", opener=Opener)
        self.assertEqual(c.exception.status, 401)
        old = srv.MAX_QUEUE
        srv.MAX_QUEUE = 0                                                           # 假裝排隊已滿
        try:
            with self.assertRaises(asr_api.ApiError) as c:
                asr_api.post(cfg, wav(1.0), "zh", opener=Opener)
        finally:
            srv.MAX_QUEUE = old
        self.assertTrue(c.exception.limited)                                       # 同仁端當成「先自己辨識、等一下再試」
        self.assertEqual(c.exception.retry_after, srv.BUSY_RETRY)

    def test_this_computer_itself_needs_no_key_but_the_server_must_be_on(self):
        self.local = True
        self.assertEqual(self.send(None).status_code, 503)
        self.enable()
        self.assertEqual(self.send(None).status_code, 200)

    def test_capacity_test_runs_in_the_background_and_reports_levels(self):
        self.enable()
        self.assertEqual(self.c.post("/api/simple/admin/asr-server/bench", json={}).status_code, 401)
        self.running = True                                                        # 這台正在跑字幕：不測
        r = self.c.post("/api/simple/admin/asr-server/bench", headers=self.it, json={})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "srv_bench_busy"))
        self.running = False
        r = self.c.post("/api/simple/admin/asr-server/bench", headers=self.it, json={}).json()
        self.assertTrue(r["ok"])
        b = {}
        for _ in range(200):
            b = self.state()["asr_server"]["bench"]
            if not b["running"]:
                break
            time.sleep(0.1)
        self.assertFalse(b["running"], b)
        self.assertEqual((b["error"], [x["n"] for x in b["rows"]], b["capacity"]), ("", [1, 2], 2))
        self.assertEqual((b["clip"]["seconds"], b["clip"]["spoken"], b["clip"]["model"]), (2.0, "zh", "pack:breeze-asr-25"))
        self.assertTrue(all(x["fine"] and x["ok"] > 0 for x in b["rows"]))
        self.assertEqual(self.state()["asr_server"]["stats"]["requests"], 0)       # 實測自己送的不算進今天的用量

    def test_the_page_and_the_launcher_know_about_the_server(self):
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        for part in ('id="srvOn"', 'id="srvKeyBtn"', 'id="srvBench"', 'id="asrPcgChip"',
                     "asr_server_enabled:$('srvOn').checked", "state.want_bound??state.allow_remote_view"):
            self.assertIn(part, admin)
        ps1 = (ROOT / "group" / "windows" / "launch.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("$cfg.pcg_simple.asr_server.enabled", ps1)                   # 開了辨識伺服器也要讓別台連得進來


if __name__ == "__main__":
    unittest.main()
