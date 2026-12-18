"""集團版簡易頁面（/simple）的端對端檢查：用假的主程式跑完整流程（上傳 → 排隊 → 處理 → 下載）。

不需要 AI 模型：假的 translate_meeting.py 照真的主程式的檔名格式產出逐字稿與摘要。
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_simple.py -v
"""
import json
import re
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from group import simple_routes  # noqa: E402

FAKE_MAIN = r'''
import os, sys, time
a = sys.argv
open(os.path.join(os.path.dirname(__file__), "args.txt"), "a").write(" ".join(a[1:]) + "\n")
if "--summarize" in a and "--input" not in a:      # r33：即時字幕的逐字稿 → 會議紀錄（主程式把結果寫在 logs/ 最上層）
    src = a[a.index("--summarize") + 1]
    if "壞掉" in open(src, encoding="utf-8").read():
        print("[錯誤] 無法連接 LLM 伺服器"); sys.exit(1)
    os.makedirs("logs", exist_ok=True)
    for n in ("摘要_20261122_150000.txt", "摘要_20261122_150000.html"):
        open(os.path.join("logs", n), "w").write("x")
    print("  摘要完成"); sys.exit(0)
inp = a[a.index("--input") + 1]; mode = a[a.index("--mode") + 1]
if "FAIL" in inp:
    print("[錯誤] 無法讀取音訊檔"); sys.exit(2)
base = os.path.splitext(os.path.basename(inp))[0]
d = os.path.join("logs", f"{base}_20261104_120000"); os.makedirs(d, exist_ok=True)
print("\x1b[37m  辨識語言    id\x1b[0m"); print(f"  記錄檔      {d}/", flush=True)
if "SLOW" in inp:
    time.sleep(30)
for n in (f"印尼翻中_時間逐字稿_{base}.txt", f"印尼翻中_時間逐字稿_{base}.html", f"印尼翻中_時間逐字稿_{base}.srt",
          f"印尼翻中_摘要_{base}.html", f"印尼翻中_摘要_{base}.txt", f"{base}.mp3"):
    open(os.path.join(d, n), "w").write("x")
print("  處理完成")
'''


def _pw_hash(raw):
    return "h:" + raw


def _pw_match(raw, h):
    return h == "h:" + (raw or "")


class SimpleFlow(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        (self.base / "translate_meeting.py").write_text(FAKE_MAIN, encoding="utf-8")
        self.cfg = self.base / "config.json"
        self.local = True
        self.started = []
        self.view_pw = []
        self.gpu_up = True
        self.launched = []
        self.running = False
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id_zh"]
        app = FastAPI()

        async def start_live(body):
            self.started.append(body)

        self.stopped = 0

        self.stop_why = []

        async def stop_live(reason=None, minutes=None):
            self.stopped += 1
            self.stop_why.append((reason, minutes))
            self.running = False

        from group import transcript as _tr
        self.tr = _tr.Recorder(self.base)

        self.said = []

        class _Desk:                      # 打字回覆（r32）：假的主程式，照方向回一句
            async def ask(_s, text, src, tgt, timeout=30, kind="say", extra=None):
                if kind == "fix_answer":               # r35：同仁對「是不是 ○○」的回答
                    self.said.append((kind, src, tgt, extra))
                    return {"ok": src != "FAIL"}
                if kind == "llm":                      # r35：即時紀要（背景通道）
                    self.said.append((kind, text) + ((extra,) if extra else ()))
                    return self.llm_says
                self.said.append((text, src, tgt) if kind == "say" else (kind, text, tgt))
                if kind == "explain":                  # r34：沒看懂？AI 重新翻譯並解釋
                    return {"ok": False, "code": "say_timeout"} if "TIMEOUT" in text else \
                        {"ok": True, "text": f"翻譯（{tgt}）：…"}
                return {"ok": False, "code": "say_timeout"} if text == "TIMEOUT" else \
                    {"ok": True, "text": f"[{src}2{tgt}] {text}"}

        self.q = simple_routes.register(
            app, self.base, lambda r: self.local, _pw_hash, _pw_match, self.cfg,
            lambda c: self.cfg.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8"),
            start_live=start_live, live_running=lambda: self.running,
            live_args=lambda: self.args,
            set_view_password=self.view_pw.append, gpu_alive=lambda h, p: self.gpu_up,
            update_hooks={"github_fetch": self._no_github, "launch": self.launched.append}, stop_live=stop_live,
            reply=_Desk(), transcript=self.tr, reply_bg=_Desk(), broadcast=self._broadcast)
        self.c = TestClient(app)
        self.h = {"X-Client-Id": "browserA1234"}

    @staticmethod
    def _no_github(url):
        raise OSError("offline")

    llm_says = {"ok": False, "code": "say_timeout"}

    async def _broadcast(self, msg):
        self.__dict__.setdefault("sent", []).append(json.loads(msg))

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def submit(self, name="會議.m4a", scenario="id2zh", h=None, **form):
        return self.c.post("/api/simple/jobs", headers=h or self.h,
                           files={"file": (name, b"RIFF....", "audio/mp4")},
                           data={"scenario": scenario, **form})

    def wait(self, jid, states=("done", "failed", "cancelled"), timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            j = next(x for x in self.c.get("/api/simple/jobs", headers=self.h).json()["jobs"] if x["id"] == jid)
            if j["state"] in states:
                return j
            time.sleep(0.2)
        self.fail(f"工作沒有結束：{j}")

    def test_full_flow(self):
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server"},
                                        "remote_whisper": {"host": "10.0.0.5", "whisper_port": 8978}}), encoding="utf-8")
        self.assertIn("PCG", self.c.get("/simple").text)
        cfg = self.c.get("/api/simple/config", headers=self.h).json()
        self.assertIn("id2zh", [s["id"] for s in cfg["scenarios"]])
        r = self.submit(topic="中爪新廠", speakers="3").json()
        self.assertTrue(r["ok"], r)
        job = self.wait(r["id"])
        self.assertEqual(job["state"], "done", job)
        labels = [o["label"] for o in job["outputs"]]
        self.assertEqual(labels[0], "會議紀錄（網頁）")
        self.assertIn("字幕檔 SRT", labels)
        self.assertNotIn("x.mp3", [o["name"] for o in job["outputs"]])
        # 主程式拿到的參數
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        for want in ("--mode id2zh", "--summarize", "--diarize", "--num-speakers 3", "--topic 中爪新廠", "-e llm"):
            self.assertIn(want, args)
        # 下載：要有工作的代號；逐字稿 HTML 載入的錄音（同資料夾）也拿得到
        key = self.c.get(f"/api/simple/jobs/{r['id']}/link", headers=self.h).json()["key"]
        name = job["outputs"][0]["name"]
        self.assertEqual(self.c.get(f"/simple/files/{r['id']}/{name}?k={key}").status_code, 200)
        self.assertEqual(self.c.get(f"/simple/files/{r['id']}/{name}?k=wrong").status_code, 404)
        self.assertEqual(self.c.get(f"/simple/files/{r['id']}/..%2F..%2Fconfig.json?k={key}").status_code, 404)
        # 別的瀏覽器看不到、拿不到下載代號
        other = {"X-Client-Id": "browserB5678"}
        self.assertEqual(self.c.get("/api/simple/jobs", headers=other).json()["jobs"], [])
        self.assertEqual(self.c.get(f"/api/simple/jobs/{r['id']}/link", headers=other).status_code, 404)

    def test_chinese_meeting_has_no_translation_engine(self):
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server"}}), encoding="utf-8")
        jid = self.submit(scenario="zh").json()["id"]
        self.wait(jid)
        self.assertNotIn("-e llm", (self.base / "args.txt").read_text(encoding="utf-8"))

    def test_failure_message(self):
        jid = self.submit(name="FAIL.mp3").json()["id"]
        job = self.wait(jid)
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["error"], "無法讀取音訊檔")

    def test_queue_and_cancel(self):
        a = self.submit(name="SLOW.mp3").json()["id"]
        self.wait(a, states=("running",))
        b = self.submit(name="second.mp3").json()["id"]
        jb = next(x for x in self.c.get("/api/simple/jobs", headers=self.h).json()["jobs"] if x["id"] == b)
        self.assertEqual((jb["state"], jb["ahead"]), ("queued", 1))
        self.assertTrue(self.c.post(f"/api/simple/jobs/{b}/cancel", headers=self.h).json()["ok"])
        self.assertTrue(self.c.post(f"/api/simple/jobs/{a}/cancel", headers=self.h).json()["ok"])
        self.assertEqual(self.wait(a)["state"], "cancelled")
        self.assertEqual(self.wait(b)["state"], "cancelled")

    def test_rejects(self):
        self.assertEqual(self.submit(name="x.exe").status_code, 400)
        self.assertEqual(self.submit(scenario="nope").status_code, 400)
        self.assertEqual(self.c.get("/api/simple/jobs", headers={"X-Client-Id": "bad id"}).status_code, 400)

    def test_password(self):
        self.cfg.write_text(json.dumps({"pcg_simple": {"password": "pcg123"}}), encoding="utf-8")
        self.local = False
        r = self.c.get("/api/simple/jobs", headers=self.h)        # 第一次使用時把明文密碼換成雜湊
        self.assertEqual(r.status_code, 401)
        self.assertTrue(r.json()["need_password"])
        saved = json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"]
        self.assertNotIn("password", saved)
        self.assertEqual(saved["password_hash"], "h:pcg123")
        ok = self.c.get("/api/simple/jobs", headers={**self.h, "X-Simple-Token": "pcg123"})
        self.assertEqual(ok.status_code, 200)

    def test_local_backend_default(self):
        """沒有設定 backend＝本機模式：小模型、M2M100、不做摘要、強制本機辨識"""
        jid = self.submit().json()["id"]
        self.wait(jid)
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        for want in ("-e m2m", "-m small", "--local-asr"):
            self.assertIn(want, args)
        self.assertNotIn("--summarize", args)
        self.assertFalse(self.c.get("/api/simple/config", headers=self.h).json()["minutes"])

    def test_data_scope(self):
        """簡易頁面「資料送到哪裡」照設定顯示，不能寫死「不會送到外部」"""
        scope = lambda: self.c.get("/api/simple/config", headers=self.h).json()["data_scope"]
        self.assertEqual(scope(), "local")
        for style, want in ((None, "internal"), ("openwebui", "group"), ("openai", "external")):
            cfg = {"pcg_simple": {"backend": "server"}, "llm_host": "10.0.0.6"}
            if style:
                cfg["llm_api_style"] = style
            self.cfg.write_text(json.dumps(cfg), encoding="utf-8")
            self.assertEqual(scope(), want, style)
        page = self.c.get("/simple").text
        self.assertNotIn("不會送到外部", page)

    def test_data_scope_follows_the_address_not_only_the_type(self):
        """r29：類型選「內部伺服器」但位址是公司外部的網域或公網 IP → 同仁頁面顯示「公司外部」
        （原本只看 IT 選的類型，填了外部網址還是顯示「公司內部」）。IT 勾「這是公司內部的伺服器」才算內部"""
        scope = lambda: self.c.get("/api/simple/config", headers=self.h).json()["data_scope"]

        def put(host, style=None, **ps):
            cfg = {"pcg_simple": dict(backend="server", **ps), "llm_host": host}
            if style:
                cfg["llm_api_style"] = style
            self.cfg.write_text(json.dumps(cfg), encoding="utf-8")
        for host, want in (("10.0.0.6", "internal"), ("192.168.1.9", "internal"), ("spark01", "internal"),
                           ("spark.local", "internal"), ("llm.vendor.com", "external"), ("8.8.8.8", "external")):
            put(host)
            self.assertEqual(scope(), want, host)
            put(host, "auto")
            self.assertEqual(scope(), want, host)
        put("llm.pouchen.example", llm_internal=True)             # 內部服務用網域名稱：IT 確認是內部的
        self.assertEqual(scope(), "internal")
        put("ai.group.example", "openwebui")                       # 集團平台照 IT 選的類型
        self.assertEqual(scope(), "group")
        put("10.0.0.6", "openai")                                  # 選了外部服務：不管位址都是外部
        self.assertEqual(scope(), "external")
        self.assertEqual(simple_routes.llm_scope("auto", ""), "internal")      # 還沒填位址：不亂報外部

    def test_pages_keep_the_r29_guards(self):
        """r29 的幾個保證寫在頁面裡，改版時不要不小心拿掉"""
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        self.assertNotIn("prompt(t('pw'))", live)                  # 字幕頁的密碼不用瀏覽器的 prompt（明文）
        self.assertIn('type="password" id="pwInput"', live)
        self.assertIn('role="log"', live)
        for page in (simple, live, admin):
            self.assertIn("prefers-reduced-motion:reduce){.ul-i *{animation:none!important}}", page)   # 動態圖示尊重系統設定
            self.assertIn("MIT License", page)                     # 圖示庫的授權聲明跟著圖示走
        for emoji in "💻🎧🏫📡🔊🌐":
            self.assertNotIn(emoji, simple)                        # 場合圖示是內嵌 SVG，不是 emoji
        self.assertIn('input[name=live][value="zh2${me}"]', simple)        # 外語同仁預設選好「對方說中文」
        self.assertIn("const quiet=!store.get('pcg_tour_done')||!!live.running", simple)   # 導覽、字幕進行中不跳建議視窗
        self.assertEqual(admin.count('data-fold="'), 4)
        self.assertIn('id="rvWarn"', admin)
        self.assertNotIn("存檔後立即生效", admin)

    def test_test_result_kind_is_translated(self):
        """2026-12-15：測試大模型時，伺服器回的類型和失敗原因（中文）在英文、印尼文畫面換成那一語言"""
        import re
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        routes = (ROOT / "group" / "simple_routes.py").read_text(encoding="utf-8")
        self.assertIn("type:kindName(j.llm.type)", admin)
        block = admin[admin.index("const KIND_NAMES="):admin.index("const kindName=")]
        self.assertIn("kindName(j.llm.detail)", admin)
        for kind in ("外部 AI 服務", "公司內部的 AI 閘道", "OpenAI 相容", "API 金鑰不正確、沒有權限或額度用完",
                     "API 金鑰不正確或沒有權限（Open WebUI：設定 → 帳號 → API 金鑰）", "連不上"):
            self.assertIn(f'"{kind}"', routes)                       # 伺服器真的會回這幾個名稱
            for lang in ("en", "id"):
                part = re.search(lang + r":\{([^}]*)\}", block).group(1)
                self.assertIn(f"'{kind}':", part)

    def test_pages_keep_the_r30_guards(self):
        """r30 的幾個保證：不再用瀏覽器內建的 confirm／prompt 做重要的事；字幕進行中也回得了首頁"""
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        self.assertNotIn("confirm(", live)                         # 停止字幕：頁面內的視窗，按鈕寫要做的事
        self.assertIn('id="stopDlg"', live)
        self.assertEqual(live.count("stop_yes:"), 5)               # 五種語言都有
        self.assertIn('id="homeBtn" href="/simple"', live)         # 進行中也有「回到首頁」
        self.assertIn("$('homeBtn').hidden=!state.local||state.ended", live)
        self.assertIn("box.replaceChild(", live)                   # 只換有變的那一句，不整段重畫
        self.assertNotIn("prompt(", admin)                         # 改 IT 密碼：正式的欄位、輸入兩次
        self.assertIn('type="password" id="cpAgain"', admin)
        self.assertIn('id="testLlm"', admin)
        self.assertIn('id="testGpu"', admin)
        self.assertNotIn('id="testBtn"', admin)
        self.assertIn("model_missing", admin)
        self.assertIn("m_err_github", admin)
        for wid in ("extWarn", "llmWarn", "asrWarn", "rvWarn"):
            self.assertRegex(admin, r'id="%s" class="res warn out"' % wid)     # 外送提醒用專屬的樣式
        self.assertIn("header .scope.ext{display:inline-block", simple)

    def test_pages_keep_the_r31_guards(self):
        """r31：同仁頁面不寫技術名稱；「顯示全部選項」用三選一，兩個打勾框只當內部狀態、不顯示"""
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        self.assertNotIn("Open WebUI", simple)
        self.assertEqual(simple.count('name="lmode"'), 3)
        self.assertIn('id="speakBox" hidden', simple)
        self.assertIn('id="roomBox" hidden', simple)
        self.assertIn("$('modeBox').hidden=!showAll", simple)

    def test_meeting_notes_reach_the_engine_and_stay_out_of_lists(self):
        """r32：這場會議的資料 → 開始字幕（或處理錄音）前寫成主程式讀的檔；不出現在工作清單裡"""
        notes_file = self.base / "group_data" / "meeting-notes.txt"
        r = self.c.post("/api/simple/live", json={"scenario": "id", "notes": "王小明、Budi Santoso\nPO-12345\n"}).json()
        self.assertTrue(r["ok"], r)
        self.assertEqual(notes_file.read_text(encoding="utf-8"), "王小明、Budi Santoso\nPO-12345\n")
        # 同一種語言還在跑：資料沒改就回到那一場；改了就重開（主程式開始時才讀）
        self.running, self.args = True, ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        n = len(self.started)
        r = self.c.post("/api/simple/live", json={"scenario": "id", "notes": "王小明、Budi Santoso\nPO-12345"}).json()
        self.assertTrue(r.get("already"), r)
        r = self.c.post("/api/simple/live", json={"scenario": "id", "notes": "換了一場"}).json()
        self.assertFalse(r.get("already"), r)
        self.assertEqual(len(self.started), n + 1)
        self.running = False
        # 沒填：上一場的資料清掉
        self.c.post("/api/simple/live", json={"scenario": "id"})
        self.assertFalse(notes_file.exists())
        # 錄音檔也可以帶；清單裡看不到內容
        r = self.submit(notes="料號 SKU 88-A").json()
        self.wait(r["id"])
        self.assertEqual(notes_file.read_text(encoding="utf-8"), "料號 SKU 88-A\n")
        self.assertNotIn("SKU 88-A", self.c.get("/api/simple/jobs", headers=self.h).text)
        self.wait(self.submit().json()["id"])            # 下一個沒帶資料的錄音：不沿用上一個的
        self.assertFalse(notes_file.exists())

    def test_typed_reply(self):
        """r32：打字回覆——只有收音的這台電腦、字幕進行中、這一場有翻譯時能用；方向照這一場的語言"""
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        say = lambda **b: self.c.post("/api/simple/say", json=b)
        self.assertEqual(say(text="你好").json()["code"], "say_not_running")
        self.running = True
        self.assertEqual(self.c.get("/api/simple/live").json()["reply"], {"me": "zh", "other": "id"})
        r = say(text="  請再說  一次 ").json()
        self.assertEqual((r["ok"], r["text"], r["src"], r["tgt"]), (True, "[zh2id] 請再說 一次", "zh", "id"))
        r = say(text="Tolong ulangi", swap=True).json()            # 對調：對方在這台電腦上打字
        self.assertEqual((r["src"], r["tgt"]), ("id", "zh"))
        self.assertEqual(say(text="   ").json()["code"], "say_empty")
        self.assertEqual(len(say(text="字" * 999).json()["text"]), len("[zh2id] ") + 300)
        r = say(text="TIMEOUT")
        self.assertEqual((r.status_code, r.json()["code"]), (504, "say_timeout"))
        # 外語同仁的電腦（對方說中文，翻成越南文）：打越南文翻成中文
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "zh2vi"]
        self.assertEqual(say(text="Xin chào").json()["tgt"], "zh")
        # 大家都說中文：這一場沒有翻譯
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "zh"]
        self.assertIsNone(self.c.get("/api/simple/live").json()["reply"])
        self.assertEqual(say(text="你好").json()["code"], "say_unsupported")
        # 正在處理錄音檔：不是即時字幕
        self.args = ["python", "translate_meeting.py", "--input", "a.mp3", "--mode", "id2zh"]
        self.assertEqual(say(text="你好").json()["code"], "say_not_running")
        # 分享出去的手機不能打字
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.local = False
        self.assertEqual(say(text="你好").status_code, 403)

    def _session(self, *lines, mode="id2zh"):
        """假裝開過一場字幕：主程式送來 started 和幾句字幕"""
        self.tr.on_event(json.dumps({"type": "started", "mode": mode}))
        for i, (a, b) in enumerate(lines):
            self.tr.on_event(json.dumps({"type": "transcription", "source": "main", "src_lang": "ID", "src_text": a,
                                         "dst_lang": "中", "dst_text": b, "timestamp": f"14:30:{i:02d}", "id": i + 1},
                                        ensure_ascii=False))
        return self.tr.sid

    def test_live_transcript_download_and_minutes(self):
        """r33：字幕結束後下載這一場的逐字稿；伺服器模式可以直接整理成會議紀錄（排進工作清單）"""
        self.assertEqual(self.c.get("/api/simple/live/transcripts").json()["sessions"], [])
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        sid = self._session(("Selamat pagi", "早安"), ("Terima kasih", "謝謝"))
        self.c.post("/api/simple/say", json={"text": "請再說一次"})
        j = self.c.get("/api/simple/live/transcripts").json()
        self.assertEqual((len(j["sessions"]), j["sessions"][0]["lines"], j["sessions"][0]["running"], j["minutes"]),
                         (1, 3, True, False))                      # 本機模式沒有大模型：不能整理會議紀錄
        r = self.c.get(f"/simple/live/transcript/{sid}.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r.headers["content-disposition"])
        text = r.content.decode("utf-8-sig")
        self.assertIn("[14:30:00] [ID] Selamat pagi\n[14:30:00] [中] 早安\n", text)
        self.assertIn("（打字）請再說一次", text)
        self.assertEqual(self.c.get("/simple/live/transcript/20260101_000000.txt").status_code, 404)
        self.assertEqual(self.c.post("/api/simple/live/minutes", headers=self.h, json={"id": sid}).json()["code"],
                         "minutes_local")
        # 伺服器模式：逐字稿交給主程式的 --summarize，結果出現在「我送出的錄音」
        self.running = False
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "summary_model": "deepseek"}}), encoding="utf-8")
        j = self.c.get("/api/simple/live/transcripts").json()
        self.assertEqual((j["minutes"], j["sessions"][0]["running"]), (True, False))
        r = self.c.post("/api/simple/live/minutes", headers=self.h, json={"id": sid}).json()
        self.assertTrue(r["ok"], r)
        job = self.wait(r["id"])
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(sorted(o["kind"] for o in job["outputs"]), ["minutes_html", "minutes_txt", "transcript_txt"])
        self.assertTrue(job["file"].startswith("即時字幕 "))
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        self.assertRegex(args, r"--summarize \S+即時字幕_時間逐字稿\.txt --summary-model deepseek")
        self.assertEqual(list((self.base / "logs").glob("摘要*")), [])      # 會議紀錄搬進這件工作自己的資料夾
        name = next(o["name"] for o in job["outputs"] if o["kind"] == "minutes_html")
        self.assertEqual(self.c.get(f"/simple/files/{r['id']}/{name}").status_code, 404)     # 沒有下載代號拿不到
        key = self.c.get(f"/api/simple/jobs/{r['id']}/link", headers=self.h).json()["key"]
        self.assertEqual(self.c.get(f"/simple/files/{r['id']}/{name}?k={key}").status_code, 200)
        # 大模型連不上：工作顯示失敗，不是卡住
        sid2 = self._session(("壞掉", "壞掉"))
        r = self.c.post("/api/simple/live/minutes", headers=self.h, json={"id": sid2}).json()
        self.assertEqual(self.wait(r["id"])["state"], "failed")
        # 分享出去的手機拿不到逐字稿
        self.local = False
        self.assertEqual(self.c.get("/api/simple/live/transcripts").status_code, 403)
        self.assertEqual(self.c.get(f"/simple/live/transcript/{sid}.txt").status_code, 403)
        self.assertEqual(self.c.post("/api/simple/live/minutes", headers=self.h, json={"id": sid}).status_code, 403)

    def test_explain_the_last_passage(self):
        """r34：沒看懂？AI 重新翻譯並解釋——伺服器模式、字幕進行中才有；看字幕的人（含分享出去的手機）都能按"""
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        ask = lambda h=None, **b: self.c.post("/api/simple/explain", headers=h or self.h, json=b)
        self.assertEqual(ask(lang="zh").json()["code"], "say_not_running")
        self.running = True
        self.assertFalse(self.c.get("/api/simple/live").json()["explain"])          # 本機模式沒有大模型
        self.assertEqual(ask(lang="zh").json()["code"], "explain_local")
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "password_hash": "h:staff1"}}), encoding="utf-8")
        self.assertTrue(self.c.get("/api/simple/live").json()["explain"])
        self.assertEqual(ask(lang="zh").json()["code"], "explain_empty")            # 還沒有字幕
        self._session(("Nomor pesanan PO-12345 dikirim hari Jumat.", "訂單 PO-12345 星期五出貨。"), ("Terima kasih", "謝謝"))
        other = {"X-Client-Id": "browserB5678"}
        r = ask(other, lang="vi").json()
        self.assertEqual((r["ok"], r["text"], r["lang"]), (True, "翻譯（vi）：…", "vi"))
        kind, text, tgt = self.said[-1]
        self.assertEqual((kind, tgt), ("explain", "vi"))
        self.assertEqual(text, "[ID] Nomor pesanan PO-12345 dikirim hari Jumat.\n[ID] Terima kasih")
        self.assertEqual(ask(other, lang="vi").status_code, 429)                    # 同一個人連按要等幾秒
        self.assertEqual(ask({"X-Client-Id": "browserC9012"}, lang="xx").json()["lang"], "zh")    # 不認得的語言用中文
        # 分享出去的手機：要同仁密碼（和看字幕一樣），有密碼就能按
        self.local = False
        phone = {"X-Client-Id": "phoneD345678"}
        self.assertEqual(ask(phone, lang="id").status_code, 401)
        self.assertTrue(ask({**phone, "X-Simple-Token": "staff1"}, lang="id").json()["ok"])

    def test_transcript_download_in_one_language(self):
        """r34：逐字稿可以只要一種語言的版本（?lang=）"""
        sid = self._session(("Selamat pagi", "早安"), ("Terima kasih", "謝謝"))
        s = self.c.get("/api/simple/live/transcripts").json()["sessions"][0]
        self.assertEqual(s["langs"], ["id", "zh"])
        r = self.c.get(f"/simple/live/transcript/{sid}.txt?lang=zh")
        text = r.content.decode("utf-8-sig")
        self.assertIn("[14:30:00] 早安\n[14:30:01] 謝謝\n", text)
        self.assertNotIn("Selamat", text)
        self.assertIn(f"PCG-transcript-{sid}-zh.txt", r.headers["content-disposition"])
        self.assertEqual(self.c.get(f"/simple/live/transcript/{sid}.txt?lang=vi").status_code, 404)
        self.assertIn("Selamat pagi", self.c.get(f"/simple/live/transcript/{sid}.txt?lang=../x").content.decode("utf-8-sig"))

    def test_live_notes_are_written_during_the_meeting(self):
        """r35：即時紀要——伺服器模式、字幕進行中，新的句子夠多就請大模型整理一次；看字幕的人都看得到"""
        import asyncio
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        tick = lambda now=None: asyncio.run(self.q.notes_tick(now))
        self._session(*[(f"Kalimat {i}", f"第 {i} 句") for i in range(1, 6)])
        self.assertFalse(self.c.get("/api/simple/live").json()["notes"])            # 本機模式沒有大模型
        self.assertIsNone(tick(time.time() + 300))
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "password_hash": "h:staff1"}}), encoding="utf-8")
        self.assertTrue(self.c.get("/api/simple/live").json()["notes"])
        self.assertEqual(self.c.get("/api/simple/live/notes", headers=self.h).json(), {"ok": True, "enabled": True, "notes": None, "stall": None})
        self.assertIsNone(tick(time.time() + 5))                                    # 才剛開始：等一下再整理
        self.assertEqual(self.said, [])
        self.assertIsNone(tick(time.time() + 60))                                   # 大模型沒有回應：這次沒有紀要
        self.assertEqual(self.said[-1][0], "llm")
        self.assertIn("#5 [14:30:04] 第 5 句", self.said[-1][1])
        self.llm_says = {"ok": True, "text": '{"summary":"談了五句。","topics":[{"title":"開場","at":1}],'
                                             '"decisions":[],"todos":[{"text":"確認出貨","who":"Budi","at":77}]}'}
        self.assertIsNone(tick(time.time() + 70))                                   # 剛失敗過：不會馬上再打一次
        now = time.time() + 200
        out = tick(now)
        self.assertEqual((out["summary"], out["upto"], out["lang"]), ("談了五句。", 5, "zh"))
        self.assertEqual(out["todos"], [{"text": "確認出貨", "at": None, "who": "Budi"}])      # 亂填的句子編號拿掉
        self.assertEqual(self.sent[-1], {"type": "pcg_notes", "notes": out})
        self.assertIsNone(tick(now + 300))                                          # 沒有新的句子：不整理
        self.tr.on_event(json.dumps({"type": "transcription", "source": "main", "src_lang": "ID", "src_text": "Terima kasih",
                                     "dst_lang": "中", "dst_text": "謝謝", "timestamp": "14:31:00", "id": 6}))
        # 大模型回簡體（2026-12-12 實測 Groq 的 Qwen）：中文的紀要轉成繁體再存、再送給字幕頁
        self.llm_says = {"ok": True, "text": '{"summary":"谈了六句。","topics":[],"decisions":[{"text":"星期五出货","at":6}]}'}
        n = len(self.said)
        self.assertIsNone(tick(now + 50))                                           # 只多一句：再等一下
        out = tick(now + 200)                                                       # 很久沒整理：一句也整理
        self.assertEqual(len(self.said), n + 1)
        self.assertIn("談了五句。", self.said[-1][1])                               # 上一版的摘要交給大模型接著寫
        self.assertNotIn("第 5 句", self.said[-1][1])                               # 只給新的句子
        self.assertEqual((out["summary"], out["upto"]), ("談了六句。", 6))
        self.assertEqual(out["decisions"], [{"text": "星期五出貨", "at": 6}])
        self.assertEqual(self.sent[-1]["notes"]["summary"], "談了六句。")
        self.assertEqual([x["text"] for x in out["topics"]], ["開場"])               # 舊的重點留著
        # 分享出去的手機：要同仁密碼；有密碼就看得到
        self.local = False
        phone = {"X-Client-Id": "phoneD345678"}
        self.assertEqual(self.c.get("/api/simple/live/notes", headers=phone).status_code, 401)
        got = self.c.get("/api/simple/live/notes", headers={**phone, "X-Simple-Token": "staff1"}).json()
        self.assertEqual(got["notes"]["summary"], "談了六句。")
        self.local = True
        # 下載的逐字稿最後面附紀要；只要一種語言的版本、交給大模型整理會議紀錄的那一份不附
        sid = self.tr.sid
        self.assertIn("- 星期五出貨", self.c.get(f"/simple/live/transcript/{sid}.txt").content.decode("utf-8-sig"))
        self.assertNotIn("即時紀要", self.c.get(f"/simple/live/transcript/{sid}.txt?lang=zh").content.decode("utf-8-sig"))
        # IT 關掉了、按了暫停、處理錄音檔：都不整理
        self.tr.on_event(json.dumps({"type": "transcription", "source": "main", "src_lang": "ID", "src_text": "Lagi",
                                     "dst_lang": "中", "dst_text": "再來", "timestamp": "14:32:00", "id": 7}))
        (self.base / ".webui_pause").write_text("1")
        self.assertIsNone(tick(now + 900))
        (self.base / ".webui_pause").unlink()
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "live_notes": False}}), encoding="utf-8")
        self.assertIsNone(tick(now + 900))
        self.assertFalse(self.c.get("/api/simple/live").json()["notes"])
        self.assertEqual(self.c.get("/api/simple/live/notes", headers=self.h).json()["notes"], None)

    def test_live_notes_say_so_when_they_keep_failing(self):
        """即時紀要連續整理不出來（2026-12-10 實測：模型把輸出額度用在思考上，答案是空的）：
        以前安靜跳過，看的人以為這幾分鐘沒有新的重點。現在連續 2 次就告訴字幕頁，整理成功就收回"""
        import asyncio
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server"}}), encoding="utf-8")
        self._session(*[(f"Kalimat {i}", f"第 {i} 句") for i in range(1, 6)])
        tick = lambda now: asyncio.run(self.q.notes_tick(now))
        stall = lambda: self.c.get("/api/simple/live/notes", headers=self.h).json()["stall"]
        now = time.time()
        self.llm_says = {"ok": True, "text": "", "cut": True}                       # 模型沒有答完
        self.assertIsNone(tick(now + 100))
        self.assertIsNone(stall())                                                  # 只失敗一次：不說（下一輪會補上）
        self.assertEqual(self.__dict__.get("sent", []), [])
        self.assertIsNone(tick(now + 300))
        self.assertEqual(stall(), {"n": 2, "why": "cut"})
        self.assertEqual(self.sent[-1], {"type": "pcg_notes_stall", "stall": {"n": 2, "why": "cut"}})
        self.llm_says = {"ok": True, "text": "我不知道要整理什麼"}                    # 有回答但看不懂
        self.assertIsNone(tick(now + 500))
        self.assertEqual(stall(), {"n": 3, "why": "bad"})
        self.llm_says = {"ok": False, "code": "say_timeout"}                        # 根本沒回來
        self.assertIsNone(tick(now + 700))
        self.assertEqual(stall(), {"n": 4, "why": "error"})
        self.llm_says = {"ok": True, "text": '{"summary":"談了五句。","topics":[],"decisions":[],"todos":[]}'}
        out = tick(now + 900)                                                       # 整理成功：提醒收回，紀要照常送出
        self.assertEqual(out["summary"], "談了五句。")
        self.assertIsNone(stall())
        self.assertEqual(self.sent[-2:], [{"type": "pcg_notes_stall", "stall": None}, {"type": "pcg_notes", "notes": out}])
        self.assertIn("第 1 句", [x for x in self.said if x[0] == "llm"][-1][1])     # 失敗那幾輪的句子沒有丟掉
        # 字幕頁：兩種原因各有一句話、五種語言都有
        html = (Path(simple_routes.__file__).parent / "live.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("notes_stall:'"), 5)
        self.assertEqual(html.count("notes_stall_cut:'"), 5)
        self.assertIn("pcg_notes_stall", html)

    def test_fix_answers_go_to_the_engine_only_from_this_computer(self):
        """r35：開會中改正聽錯的詞——同仁回答「是不是 ○○」或按「改回去」，交給主程式"""
        post = lambda **b: self.c.post("/api/simple/live/fix", json=b)
        self.assertEqual(post(id=3, **{"from": "布迪", "to": "Budi", "ok": True}).json()["code"], "say_not_running")
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        self.assertFalse(self.c.get("/api/simple/live").json()["fix"])              # 預設關
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "live_fix": True}}), encoding="utf-8")
        self.assertTrue(self.c.get("/api/simple/live").json()["fix"])
        self.assertTrue(post(id="3", **{"from": " 布迪 ", "to": "Budi", "ok": True}).json()["ok"])
        self.assertEqual(self.said[-1], ("fix_answer", "布迪", "Budi", {"ok": True, "line": 3}))
        self.assertTrue(post(**{"from": "寶城", "to": "寶成"}).json()["ok"])         # 改回去；沒有句子編號也可以
        self.assertEqual(self.said[-1], ("fix_answer", "寶城", "寶成", {"ok": False, "line": None}))
        self.assertEqual(post(id=1, **{"from": "", "to": "Budi"}).status_code, 400)
        self.assertEqual(post(id=1, **{"from": "FAIL", "to": "x"}).status_code, 502)
        self.local = False
        self.assertEqual(post(id=1, **{"from": "a", "to": "b"}).status_code, 403)

    def test_transcript_page_and_recording_replay(self):
        """r35：逐字稿畫面——每一句、即時紀要；有錄音的話點一句回放（瀏覽器會只要檔案的其中一段）"""
        sid = self._session(("Selamat pagi", "早安"), ("Terima kasih", "謝謝"))
        (self.base / "recordings").mkdir()
        audio = bytes(range(256)) * 40
        (self.base / "recordings" / "錄音_印尼翻中_20261129_143000.wav").write_bytes(audio)
        self.assertEqual(self.c.get(f"/simple/live/recording/{sid}/0").status_code, 404)     # 這一場還沒有錄音
        self.tr.on_event(json.dumps({"type": "pcg_rec", "t0": time.time() - 30, "run": None,
                                     "path": "recordings/錄音_印尼翻中_20261129_143000.wav"}, ensure_ascii=False))
        self.tr.set_notes({"summary": "打招呼。", "lang": "zh", "upto": 2, "topics": [{"text": "開場", "at": 1}]})
        self.assertIn("PCG", self.c.get(f"/simple/live/view/{sid}").text)
        d = self.c.get(f"/api/simple/live/transcript/{sid}").json()
        self.assertEqual((d["ok"], d["mode"], len(d["lines"]), d["langs"]), (True, "id2zh", 2, ["id", "zh"]))
        self.assertEqual(d["recs"], [{"n": 0, "ok": True, "name": "錄音_印尼翻中_20261129_143000.wav"}])
        self.assertEqual(d["lines"][0]["rec"], 0)
        self.assertGreaterEqual(d["lines"][0]["off"], 0)
        self.assertEqual(d["notes"]["topics"], [{"text": "開場", "at": 1}])
        self.assertFalse(d["running"])                                              # 沒有在跑字幕
        self.assertTrue(self.c.get("/api/simple/live/transcripts").json()["sessions"][0]["rec"])
        r = self.c.get(f"/simple/live/recording/{sid}/0")
        self.assertEqual((r.status_code, r.headers["accept-ranges"], r.headers["content-type"], r.content),
                         (200, "bytes", "audio/wav", audio))
        r = self.c.get(f"/simple/live/recording/{sid}/0", headers={"Range": "bytes=1000-1999"})
        self.assertEqual((r.status_code, r.headers["content-range"], r.content),
                         (206, f"bytes 1000-1999/{len(audio)}", audio[1000:2000]))
        r = self.c.get(f"/simple/live/recording/{sid}/0", headers={"Range": "bytes=-16"})
        self.assertEqual((r.status_code, r.content), (206, audio[-16:]))
        self.assertEqual(self.c.get(f"/simple/live/recording/{sid}/0", headers={"Range": "bytes=999999-"}).status_code, 416)
        self.assertEqual(self.c.get(f"/simple/live/recording/{sid}/1").status_code, 404)
        self.assertEqual(self.c.get("/api/simple/live/transcript/20200101_000000").status_code, 404)
        # 只能在收音的這台電腦上看、聽
        self.local = False
        self.assertEqual(self.c.get(f"/simple/live/view/{sid}").status_code, 403)
        self.assertEqual(self.c.get(f"/api/simple/live/transcript/{sid}").status_code, 403)
        self.assertEqual(self.c.get(f"/simple/live/recording/{sid}/0").status_code, 403)

    def test_pages_keep_the_r35_guards(self):
        """r35：問一次、改回去只在收音的這台電腦；紀要按鈕只在有大模型時出現；回放的位置來自伺服器的估算"""
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        view = (ROOT / "group" / "transcript.html").read_text(encoding="utf-8")
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        self.assertIn("function onFixAsk(ev){if(!state.local||", live)
        self.assertIn("state.local&&state.running&&!state.ended?`<button type=\"button\" data-fx=", live)
        self.assertIn("const on=!!state.notesOn&&(state.running||!!state.notes)&&!state.ended", live)
        self.assertIn("else if(ev.type==='transcription_fix')onFix(ev);", live)
        self.assertIn("au.currentTime=ln.off", view)
        self.assertIn("'/simple/live/recording/'+data.id+'/'+n", view)
        for box in ("liveNotes", "liveFix", "liveRec"):
            self.assertIn(f'id="{box}"', admin)

    def test_pages_keep_the_r34_guards(self):
        """r34：大字區與清單的順序、AI 解釋只在有大模型時出現、音量條沒有資料時不顯示"""
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        self.assertIn("body:not(.sub) .msgs{flex-direction:column-reverse}", live)
        self.assertIn("$('ask').hidden=!(state.explain&&state.running&&!state.ended&&events.some(e=>e.source!=='typed'))", live)
        self.assertIn("$('lvlW').hidden=!(state.lvlSeen&&state.running&&!state.ended&&!state.paused)", live)
        self.assertIn("'?lang='+w.value", live)
        self.assertIn("'?lang='+w.value", simple)

    def test_live_ends_by_itself_after_a_long_silence(self):
        """r33：太久沒有新的字幕就自動結束（預設 20 分鐘）；IT 可以改時間或關掉；按了暫停、處理錄音檔時不算"""
        import asyncio
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        now = time.time()
        self.assertEqual(self.q.idle_due(now), 0)                    # 沒有在跑
        self.running = True
        self.assertEqual(self.q.idle_due(now), 0)                    # 剛開始：從現在算
        self.assertEqual(self.q.idle_due(now + 19 * 60), 0)
        self.assertEqual(self.q.idle_due(now + 21 * 60), 20)
        self._session(("Selamat pagi", "早安"))                      # 有新的字幕：重新算
        self.assertEqual(self.q.idle_due(time.time() + 19 * 60), 0)
        (self.base / ".webui_pause").write_text("1")                 # 同仁按了暫停：不算
        self.assertEqual(self.q.idle_due(time.time() + 99 * 60), 0)
        (self.base / ".webui_pause").unlink()
        self.assertEqual(self.q.idle_due(time.time() + 99 * 60), 0)  # 繼續開會：從繼續的時候重新算
        self.cfg.write_text(json.dumps({"pcg_simple": {"live_idle_min": 0}}), encoding="utf-8")
        self.assertEqual(self.q.idle_due(time.time() + 999 * 60), 0)  # IT 關掉
        self.cfg.write_text(json.dumps({"pcg_simple": {"live_idle_min": 5}}), encoding="utf-8")
        self.assertEqual(self.q.idle_due(time.time() + 4 * 60), 0)
        far = time.time() + 6 * 60
        self.args = ["python", "translate_meeting.py", "--input", "a.mp3", "--mode", "id2zh"]
        self.assertEqual(self.q.idle_due(far), 0)                    # 處理錄音檔：不是即時字幕
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.assertEqual(self.q.idle_due(time.time()), 0)
        self.assertEqual(asyncio.run(self.q.idle_check(time.time() + 6 * 60)), 5)
        self.assertEqual((self.stopped, self.stop_why[-1], self.running), (1, ("idle", 5), False))
        self.assertEqual(asyncio.run(self.q.idle_check(time.time() + 60 * 60)), 0)     # 已經停了，不會再停一次

    def test_pages_keep_the_r33_guards(self):
        """r33：逐字稿只在收音的這台電腦出現；自動結束要說明原因；模型旁邊有實測數字"""
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        admin = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        self.assertIn("const tr=state.ended&&state.local?state.tr:null", live)
        self.assertIn("if(ev.reason==='idle')state.idleMin=ev.minutes||0", live)
        self.assertIn(".banner.end{background:#fff4d6;color:var(--warn);position:sticky;top:0", live)   # 字幕多時也看得到
        self.assertIn("if(j.local)loadLastTr()", simple)
        self.assertIn("live_idle_min:$('idleMin').value", admin)
        routes = (ROOT / "group" / "simple_routes.py").read_text(encoding="utf-8")
        self.assertNotIn("@app.on_event", routes)         # WebUI 用 lifespan 啟動，on_event 不會被呼叫（r33 實測抓到）
        self.assertEqual(routes.count("idle_watch()                     #"), 2)
        self.assertIn("${bench(p.id)}", admin)
        self.assertIn('id="asrUsage"', admin)

    def test_pages_keep_the_r32_guards(self):
        """r32：這場會議的資料要送出去、會外送時要提醒；打字回覆的結果不送給看字幕的人"""
        simple = (ROOT / "group" / "simple.html").read_text(encoding="utf-8")
        live = (ROOT / "group" / "live.html").read_text(encoding="utf-8")
        webui = (ROOT / "webui.py").read_text(encoding="utf-8")
        self.assertIn("notes:$('liveNotes').value", simple)
        self.assertIn("fd.append('notes',$('fileNotes').value)", simple)
        self.assertEqual(simple.count('data-t="notes_ext"'), 2)
        self.assertIn("/api/simple/say", live)
        self.assertIn("state.local&&!!state.reply&&state.running&&!state.ended", live)
        self.assertIn("if _pcg_on_event(msg):", webui)

    def test_version(self):
        """畫面上的版本：安裝檔寫的 group/version.json；原作者版本從 translate_meeting.py 讀"""
        simple_routes._VERSION.clear()
        (self.base / "group").mkdir(exist_ok=True)
        (self.base / "group" / "version.json").write_text('{"version": "2026.11.5.r5", "commit": "abc1234"}', encoding="utf-8")
        with open(self.base / "translate_meeting.py", "a", encoding="utf-8") as f:
            f.write('\nAPP_VERSION = "2.34.0"\n')
        v = self.c.get("/api/simple/config", headers=self.h).json()["version"]
        self.assertEqual(v, {"version": "2026.11.5.r5", "commit": "abc1234", "upstream": "2.34.0"})
        self.assertEqual(self.c.get("/api/simple/live").json()["version"]["version"], "2026.11.5.r5")
        simple_routes._VERSION.clear()
        (self.base / "group" / "version.json").unlink()
        self.assertEqual(self.c.get("/api/simple/config", headers=self.h).json()["version"]["version"], "dev")
        simple_routes._VERSION.clear()

    def test_live(self):
        info = self.c.get("/api/simple/live").json()
        self.assertTrue(info["local"])
        self.assertEqual(info["mode"], "id_zh")              # 精簡字幕頁顯示「印尼文 ↔ 中文」用
        page = self.c.get("/simple/live").text
        self.assertIn("/ws", page)
        self.assertIn("only_mine", page)
        r = self.c.post("/api/simple/live", json={"scenario": "vi", "speak": True, "topic": "週會"}).json()
        self.assertEqual(r["mode"], "vi_zh")
        self.assertEqual(self.started[-1]["mode"], "vi_zh")
        self.assertEqual(self.started[-1]["engine"], "nllb")     # 本機模式：走 nllb 路徑（集團版改用 M2M100）
        self.assertTrue(self.started[-1]["local_asr"])
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server"}}), encoding="utf-8")
        self.c.post("/api/simple/live", json={"scenario": "vi"})
        self.assertEqual(self.started[-1]["engine"], "llm")
        # 教室模式：同一支麥克風，模式是「印尼文→中文」加 room，一定本機辨識；跟「我也要說話」二選一
        r = self.c.post("/api/simple/live", json={"scenario": "id", "room": True, "speak": True}).json()
        self.assertEqual((r["mode"], r["room"]), ("id_zh", True))
        self.assertEqual((self.started[-1]["mode"], self.started[-1]["room"], self.started[-1]["local_asr"]), ("id2zh", True, True))
        self.assertFalse(self.c.post("/api/simple/live", json={"scenario": "ja", "room": True}).json()["room"])
        # 外語同仁自己的電腦：對方說中文，翻成印尼文（單向，沒有雙向）
        r = self.c.post("/api/simple/live", json={"scenario": "zh2id", "speak": True}).json()
        self.assertEqual(r["mode"], "zh2id")
        self.assertIsNotNone(self.started[-1]["engine"])
        self.assertIn("zh2vi", [x["id"] for x in self.c.get("/api/simple/live").json()["scenarios"]])
        r = self.c.post("/api/simple/live", json={"scenario": "zh", "speak": True}).json()
        self.assertEqual(r["mode"], "zh")                     # 中文沒有雙向
        self.assertIsNone(self.started[-1]["engine"])
        self.local = False
        self.assertEqual(self.c.post("/api/simple/live", json={"scenario": "id"}).status_code, 403)

    def test_live_foreign_pairs(self):
        """r17 外語對外語：外語同仁（me）跟說另一種外語的人開會，直接翻成自己的語言，不經過中文"""
        post = lambda **b: self.c.post("/api/simple/live", json=b).json()
        # 印尼同仁看越南同仁說話：越南文 → 印尼文
        r = post(scenario="vi", me="id")
        self.assertEqual((r["mode"], r["room"]), ("vi2id", False))
        self.assertEqual((self.started[-1]["mode"], self.started[-1]["room"]), ("vi2id", False))
        self.assertEqual(self.started[-1]["engine"], "nllb")
        # 我也要說話：系統音訊越南文、麥克風印尼文
        r = post(scenario="vi", me="id", speak=True)
        self.assertEqual(r["mode"], "vi_id")
        self.assertEqual(self.started[-1]["mode"], "vi_id")
        # 教室模式：越南文與印尼文互翻，本機辨識，畫面顯示「越南文 ↔ 印尼文」
        r = post(scenario="vi", me="id", room=True, speak=True)
        self.assertEqual((r["mode"], r["room"]), ("vi_id", True))
        self.assertEqual((self.started[-1]["mode"], self.started[-1]["room"], self.started[-1]["local_asr"]),
                         ("vi2id", True, True))
        # 和英文配對用既有的方向
        self.assertEqual(post(scenario="en", me="vi")["mode"], "en2vi")
        self.assertEqual(post(scenario="id", me="en")["mode"], "id2en")
        self.assertEqual(post(scenario="en", me="hi", speak=True)["mode"], "en_hi")
        # 外語同仁、對方說中文：單向；教室模式＝中文與自己的語言互翻
        self.assertEqual(post(scenario="zh2vi", me="vi", speak=True)["mode"], "zh2vi")
        r = post(scenario="zh2vi", me="vi", room=True)
        self.assertEqual((r["mode"], r["room"], self.started[-1]["mode"]), ("vi_zh", True, "vi2zh"))
        # 不支援的組合
        for bad in ({"scenario": "id", "me": "id"}, {"scenario": "ja", "me": "id"}, {"scenario": "zh2vi", "me": "id"}):
            self.assertEqual(self.c.post("/api/simple/live", json=bad).json()["code"], "pick_language", bad)
        # 不認得的 me：照中文同仁（原本的行為）
        self.assertEqual(post(scenario="vi", me="xx")["mode"], "vi2zh")
        self.assertEqual(post(scenario="vi")["mode"], "vi2zh")

    def test_live_info_for_meeting_room_scene(self):
        """會議室字幕機（r19）：同仁頁面要知道 IT 有沒有開分享（沒開就先提醒）、多語字幕有沒有開"""
        info = self.c.get("/api/simple/live").json()
        self.assertEqual((info["remote_view"], info["multi_lang"]), (False, True))
        self.cfg.write_text(json.dumps({"pcg_simple": {"allow_remote_view": True, "multi_lang": False}}), encoding="utf-8")
        info = self.c.get("/api/simple/live").json()
        self.assertEqual((info["remote_view"], info["multi_lang"]), (True, False))
        # 會議室字幕機選「大家都說中文」：一般中文字幕（外國同仁靠多語字幕看自己的語言）
        r = self.c.post("/api/simple/live", json={"scenario": "zh", "room": False}).json()
        self.assertEqual((r["mode"], r["room"]), ("zh", False))

    def test_live_foreign_pair_uses_language_pack(self):
        """單向外語對外語：對方語言的模型包照樣用；雙向、教室模式不用（另一路是別的語言）"""
        pack = self.base / "models" / "packs" / "phowhisper-small"
        pack.mkdir(parents=True)
        (pack / "pack.json").write_text(json.dumps({
            "id": "phowhisper-small", "name": "PhoWhisper small", "type": "asr", "engine": "faster-whisper",
            "languages": ["vi"], "purpose": ["live", "file"], "version": "1", "license": "BSD-3-Clause"}),
            encoding="utf-8")
        self.cfg.write_text(json.dumps({"pcg_simple": {"asr_packs": {"vi": {"live": "phowhisper-small"}}}}),
                            encoding="utf-8")
        self.c.post("/api/simple/live", json={"scenario": "vi", "me": "id"})
        self.assertEqual(self.started[-1]["model"], "pack:phowhisper-small")
        self.c.post("/api/simple/live", json={"scenario": "vi", "me": "id", "speak": True})
        self.assertNotEqual(self.started[-1]["model"], "pack:phowhisper-small")
        self.c.post("/api/simple/live", json={"scenario": "vi", "me": "id", "room": True})
        self.assertNotEqual(self.started[-1]["model"], "pack:phowhisper-small")
        self.c.post("/api/simple/live", json={"scenario": "vi", "room": True})        # 中文同仁的教室模式也不用
        self.assertNotEqual(self.started[-1]["model"], "pack:phowhisper-small")
        self.c.post("/api/simple/live", json={"scenario": "vi"})
        self.assertEqual(self.started[-1]["model"], "pack:phowhisper-small")

    def test_chinese_pack_is_used_when_listening_to_chinese(self):
        """中文模型包（Breeze ASR 25）：聽中文的單向字幕都用它——字幕機「大家都說中文」、外語同仁「對方說中文」；
        教室模式不用。這時收的是電腦播放的聲音，不帶麥克風（文件「情境九」照這個寫）"""
        pack = self.base / "models" / "packs" / "breeze-asr-25"
        pack.mkdir(parents=True)
        (pack / "pack.json").write_text(json.dumps({
            "id": "breeze-asr-25", "name": "Breeze ASR 25", "type": "asr", "engine": "faster-whisper",
            "languages": ["zh"], "purpose": ["live", "file"], "version": "1", "license": "apache-2.0"}),
            encoding="utf-8")
        self.cfg.write_text(json.dumps({"pcg_simple": {"asr_packs": {"zh": {"live": "breeze-asr-25"}}}}),
                            encoding="utf-8")
        self.c.post("/api/simple/live", json={"scenario": "zh"})                       # 大家都說中文
        st = self.started[-1]
        self.assertEqual((st["mode"], st["model"], st["room"]), ("zh", "pack:breeze-asr-25", False))
        self.assertNotIn("device", st)                                                 # 沒有指定麥克風：收電腦播放的聲音
        self.assertNotIn("mic_device", st)
        self.c.post("/api/simple/live", json={"scenario": "zh2id", "me": "id"})        # 印尼同仁聽中文
        self.assertEqual(self.started[-1]["model"], "pack:breeze-asr-25")
        self.c.post("/api/simple/live", json={"scenario": "zh2id", "me": "id", "room": True})
        self.assertNotEqual(self.started[-1]["model"], "pack:breeze-asr-25")           # 教室模式：兩種語言，用多語模型
        self.c.post("/api/simple/live", json={"scenario": "id"})                       # 台灣同仁聽印尼文：不是中文
        self.assertNotEqual(self.started[-1]["model"], "pack:breeze-asr-25")

    def test_it_page_can_assign_a_chinese_pack(self):
        """IT 設定頁「每種語言用哪個模型」要有中文那一列（r28）：少了它 IT 沒辦法指定 Breeze，
        按「套用模型設定」還會把推薦視窗設好的中文清掉"""
        html = (ROOT / "group" / "admin.html").read_text(encoding="utf-8")
        m = re.search(r"const LANGS3=\[([^\]]*)\]", html)
        self.assertIsNotNone(m)
        self.assertEqual([x.strip(" '\"") for x in m.group(1).split(",")], ["zh", "id", "vi", "hi"])
        self.assertEqual(html.count("m_lang_zh:"), 3)                  # 三種介面語言都有「中文」這一列的名稱

    def test_english_live_uses_moonshine(self):
        """對方說英文、本機辨識：有 Moonshine 模型就用它；雙向、教室模式、沒有模型、IT 關掉時用 Whisper"""
        self.c.post("/api/simple/live", json={"scenario": "en"})
        self.assertNotIn("asr", self.started[-1])                      # 還沒有模型
        (self.base / "models" / "moonshine").mkdir(parents=True)
        self.c.post("/api/simple/live", json={"scenario": "en"})
        self.assertEqual((self.started[-1]["asr"], self.started[-1]["moonshine_model"]), ("moonshine", "medium"))
        self.c.post("/api/simple/live", json={"scenario": "en", "speak": True})
        self.assertNotIn("asr", self.started[-1])                      # 雙向：麥克風是中文
        self.c.post("/api/simple/live", json={"scenario": "en", "room": True})
        self.assertNotIn("asr", self.started[-1])                      # 教室模式要判斷語言
        self.c.post("/api/simple/live", json={"scenario": "id"})
        self.assertNotIn("asr", self.started[-1])
        self.cfg.write_text(json.dumps({"pcg_simple": {"english_asr": "whisper"}}), encoding="utf-8")
        self.c.post("/api/simple/live", json={"scenario": "en"})
        self.assertNotIn("asr", self.started[-1])                      # IT 指定用 Whisper

    def test_live_switch_language_while_running(self):
        """上一場沒按停止：同一種語言回到那一場；換語言要換掉，不能回到舊的那一場"""
        self.running = True
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "zh2id"]
        r = self.c.post("/api/simple/live", json={"scenario": "zh2id"}).json()
        self.assertTrue(r.get("already"))
        self.assertEqual(self.started, [])
        r = self.c.post("/api/simple/live", json={"scenario": "en"}).json()
        self.assertFalse(r.get("already"))
        self.assertEqual(self.started[-1]["mode"], "en2zh")
        # 同一種語言，但這次要開教室模式：也要重開
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "en2zh"]
        self.c.post("/api/simple/live", json={"scenario": "en", "room": True})
        self.assertEqual((self.started[-1]["mode"], self.started[-1]["room"]), ("en2zh", True))
        # 正在處理錄音檔：不要把它停掉
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh", "--input", "a.mp3"]
        r = self.c.post("/api/simple/live", json={"scenario": "en"})
        self.assertEqual((r.status_code, r.json()["code"]), (409, "live_busy_file"))
        self.assertEqual(len(self.started), 2)

    def test_live_stop_from_home(self):
        """首頁「字幕進行中」旁的停止：只在這台電腦、沒在跑就不用停、處理錄音檔時不停"""
        self.assertFalse(self.c.post("/api/simple/live/stop").json()["stopped"])
        self.running = True
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh", "--input", "a.mp3"]
        self.assertEqual(self.c.post("/api/simple/live/stop").status_code, 409)
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "zh2id"]
        self.local = False
        self.assertEqual(self.c.post("/api/simple/live/stop").status_code, 403)
        self.local = True
        self.assertTrue(self.c.post("/api/simple/live/stop").json()["stopped"])
        self.assertEqual(self.stopped, 1)
        self.assertFalse(self.c.get("/api/simple/live").json()["running"])


class SplitEngine(SimpleFlow):
    """伺服器模式可以把字幕翻譯留在這台電腦，大模型只做會議紀錄與即時紀要（外部服務的免費方案每分鐘用量有上限）"""

    def test_profile(self):
        p = simple_routes.profile
        self.assertEqual((p({})["engine"], p({})["llm"], p({})["summarize"]), ("m2m", False, False))
        for gpu in (True, False):
            pf = p({"backend": "server"}, gpu)
            self.assertEqual((pf["engine"], pf["llm"], pf["summarize"]), ("llm", True, True))
            pf = p({"backend": "server", "translate_engine": "local"}, gpu)
            self.assertEqual((pf["engine"], pf["llm"], pf["summarize"], pf["backend"]), ("m2m", True, True, "server"))
        pf = p({"backend": "local", "translate_engine": "local"})          # 本機模式沒有大模型，這個選項沒有作用
        self.assertEqual((pf["engine"], pf["llm"], pf["summarize"]), ("m2m", False, False))

    def test_subtitles_local_but_notes_and_minutes_use_the_llm(self):
        import asyncio
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "translate_engine": "local",
                                                       "llm_model": "oss-20b", "summary_model": "oss-120b",
                                                       "password_hash": "h:staff1"}}), encoding="utf-8")
        self.c.post("/api/simple/live", json={"scenario": "vi"})
        self.assertEqual(self.started[-1]["engine"], "nllb")              # 字幕在這台電腦翻（集團版走 M2M100）
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        self._session(*[(f"Kalimat {i}", f"第 {i} 句") for i in range(1, 6)])
        info = self.c.get("/api/simple/live").json()
        self.assertTrue(info["notes"])                                    # 即時紀要、AI 解釋照樣有
        self.assertTrue(info["explain"])
        self.assertTrue(self.c.get("/api/simple/config", headers={**self.h, "X-Simple-Token": "staff1"}).json()["minutes"])
        asyncio.run(self.q.notes_tick(time.time() + 300))
        self.assertEqual(self.said[-1][0], "llm")
        self.assertEqual(self.said[-1][2], {"model": "oss-120b"})         # 用會議紀錄的那個模型
        # 錄音檔：翻譯用這台電腦，會議紀錄照樣交給大模型
        args = self.q._args({"path": "a.mp3", "mode": "id2zh"})
        self.assertEqual(args[args.index("-e") + 1], "m2m")
        self.assertNotIn("--llm-model", args)
        self.assertEqual(args[args.index("--summary-model") + 1], "oss-120b")
        self.assertIn("--summarize", args)

    def test_a_second_llm_for_minutes_takes_the_live_notes(self):
        """0.11.0：IT 另外設了「會議紀錄用的大模型」：即時紀要問那一台（帶 sum）、用會議紀錄的模型；同仁頁顯示兩台裡比較外面的去向"""
        import asyncio
        self.cfg.write_text(json.dumps({"llm_host": "10.1.2.3", "llm_port": 11434,
                                        "sum_llm_url": "https://api.groq.com/openai/v1", "sum_llm_api_style": "openai",
                                        "sum_llm_api_key": "gsk-x",
                                        "pcg_simple": {"backend": "server", "llm_model": "luna",
                                                       "summary_model": "qwen/qwen3.8-27b", "password_hash": "h:staff1"}}),
                            encoding="utf-8")
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        self._session(*[(f"Kalimat {i}", f"第 {i} 句") for i in range(1, 6)])
        asyncio.run(self.q.notes_tick(time.time() + 300))
        self.assertEqual(self.said[-1][2], {"model": "qwen/qwen3.8-27b", "sum": True})
        cfg = self.c.get("/api/simple/config", headers={**self.h, "X-Simple-Token": "staff1"}).json()
        self.assertEqual(cfg["data_scope"], "external")                   # 主要那台在公司內部，會議紀錄送到外部 → 顯示外部
        args = self.q._args({"path": "a.mp3", "mode": "id2zh"})
        self.assertEqual(args[args.index("--summary-model") + 1], "qwen/qwen3.8-27b")
        self.assertNotIn("gsk-x", " ".join(args))                        # 金鑰不放在命令列

    def test_normal_server_mode_keeps_using_the_translation_model_for_notes(self):
        import asyncio
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server", "llm_model": "luna",
                                                       "summary_model": "deepseek", "password_hash": "h:staff1"}}),
                            encoding="utf-8")
        self.args = ["python", "translate_meeting.py", "--webui", "--mode", "id2zh"]
        self.running = True
        self._session(*[(f"Kalimat {i}", f"第 {i} 句") for i in range(1, 6)])
        asyncio.run(self.q.notes_tick(time.time() + 300))
        self.assertEqual(len(self.said[-1]), 2)                           # 沒有指定模型＝用翻譯的那個（已經載入）
        args = self.q._args({"path": "a.mp3", "mode": "id2zh"})
        self.assertEqual((args[args.index("-e") + 1], args[args.index("--llm-model") + 1]), ("llm", "luna"))


class AdminPage(SimpleFlow):
    """IT 設定頁：一律要 IT 密碼、第一次只能在本機設定、存檔寫成主程式讀得懂的格式"""

    def test_translate_engine_is_saved_and_reported(self):
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = {"X-IT-Token": "itpass1"}
        self.assertEqual(self.c.get("/api/simple/admin/state", headers=tok).json()["state"]["translate_engine"], "llm")
        body = {"backend": "server", "llm_url": "http://10.1.2.3:11434", "llm_model": "m"}
        self.assertTrue(self.post("/api/simple/admin/save", {**body, "translate_engine": "local"}, "itpass1").json()["ok"])
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"]["translate_engine"], "local")
        self.assertEqual(self.c.get("/api/simple/admin/state", headers=tok).json()["state"]["translate_engine"], "local")
        self.assertTrue(self.post("/api/simple/admin/save", body, "itpass1").json()["ok"])          # 沒帶這一項：不動
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"]["translate_engine"], "local")
        self.assertTrue(self.post("/api/simple/admin/save", {**body, "translate_engine": "llm"}, "itpass1").json()["ok"])
        self.assertNotIn("translate_engine", json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"])
        page = self.c.get("/simple/admin").text
        self.assertIn('id="trEngine"', page)
        self.assertIn("translate_engine:$('trEngine').value", page)

    def post(self, path, body, token=None):
        return self.c.post(path, json=body, headers={"X-IT-Token": token} if token else {})

    def test_first_password_local_only(self):
        self.local = False
        r = self.c.get("/api/simple/admin/state").json()
        self.assertEqual((r["code"], r["can_set"]), ("it_password_unset", False))
        self.assertEqual(self.post("/api/simple/admin/password", {"new": "itpass1"}).status_code, 403)
        self.local = True
        self.assertTrue(self.c.get("/api/simple/admin/state").json()["can_set"])
        self.assertEqual(self.post("/api/simple/admin/password", {"new": "123"}).status_code, 400)
        self.assertTrue(self.post("/api/simple/admin/password", {"new": "itpass1"}).json()["ok"])
        # 設好之後本機也要密碼（同仁就坐在這台電腦前）
        self.assertEqual(self.c.get("/api/simple/admin/state").status_code, 401)
        self.assertEqual(self.c.get("/api/simple/admin/state", headers={"X-IT-Token": "wrong"}).status_code, 401)
        st = self.c.get("/api/simple/admin/state", headers={"X-IT-Token": "itpass1"}).json()
        self.assertEqual(st["state"]["backend"], "local")
        # 改密碼要舊密碼
        self.assertEqual(self.post("/api/simple/admin/password", {"new": "newpass2"}).status_code, 401)
        self.assertTrue(self.post("/api/simple/admin/password", {"new": "newpass2"}, "itpass1").json()["ok"])

    def test_it_switches_for_notes_corrections_and_recording(self):
        """r35：IT 設定頁的三個開關——即時紀要預設開，改正聽錯的詞、同時錄音預設關"""
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = {"X-IT-Token": "itpass1"}
        st = self.c.get("/api/simple/admin/state", headers=tok).json()["state"]
        self.assertEqual((st["live_notes"], st["live_fix"], st["live_record"]), (True, False, False))
        r = self.post("/api/simple/admin/save", {"backend": "local", "live_notes": False, "live_fix": True,
                                                  "live_record": True}, "itpass1")
        self.assertTrue(r.json()["ok"], r.text)
        s = json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"]
        self.assertEqual((s["live_notes"], s["live_fix"], s["live_record"]), (False, True, True))
        st = self.c.get("/api/simple/admin/state", headers=tok).json()["state"]
        self.assertEqual((st["live_notes"], st["live_fix"], st["live_record"]), (False, True, True))
        r = self.c.post("/api/simple/live", json={"scenario": "id"})
        self.assertTrue(r.json()["ok"], r.text)
        self.assertTrue(self.started[-1]["record"])                                 # 開始字幕時交代主程式錄音
        # 沒帶這幾個欄位的存檔（舊的頁面）不會動到它們
        self.assertTrue(self.post("/api/simple/admin/save", {"backend": "local"}, "itpass1").json()["ok"])
        s = json.loads(self.cfg.read_text(encoding="utf-8"))["pcg_simple"]
        self.assertEqual((s["live_notes"], s["live_fix"], s["live_record"]), (False, True, True))

    def test_save_switches_to_server(self):
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = "itpass1"
        r = self.post("/api/simple/admin/save", {"backend": "server", "gpu_host": "10.0.0.5", "llm_host": ""}, tok)
        self.assertEqual(r.json()["code"], "need_llm")          # 伺服器模式一定要有大模型伺服器；GPU 選填
        r = self.post("/api/simple/admin/save", {"backend": "server", "gpu_host": "10.0.0.5; rm -rf /",
                                                  "llm_host": "10.0.0.5"}, tok)
        self.assertEqual(r.json()["code"], "bad_host")
        r = self.post("/api/simple/admin/save", {
            "backend": "server", "gpu_host": "10.0.0.5", "gpu_port": 8978, "llm_host": "10.0.0.6", "llm_port": 11434,
            "llm_model": "gemma4:26b", "diarize": True, "staff_password": "staff99"}, tok).json()
        self.assertTrue(r["ok"], r)
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        # 主程式讀的就是這幾個欄位（translate_meeting.py 的 REMOTE_WHISPER_CONFIG、OLLAMA_HOST/PORT）
        self.assertEqual(cfg["remote_whisper"], {"host": "10.0.0.5", "whisper_port": 8978})
        self.assertEqual((cfg["llm_host"], cfg["llm_port"]), ("10.0.0.6", 11434))
        self.assertEqual(cfg["pcg_simple"]["backend"], "server")
        self.assertEqual(cfg["pcg_simple"]["password_hash"], "h:staff99")
        self.assertTrue(cfg["pcg_simple"]["it_password_hash"])
        # 存完下一件工作就用伺服器模式
        jid = self.submit().json()["id"]
        self.wait(jid)
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        self.assertIn("--summarize", args)
        self.assertIn("-e llm --llm-model gemma4:26b", args)
        # 切回本機
        r = self.post("/api/simple/admin/save", {"backend": "local", "gpu_host": "10.0.0.5", "llm_host": "10.0.0.6",
                                                  "local_live_model": "base"}, tok).json()
        self.assertEqual((r["state"]["backend"], r["state"]["local_live_model"]), ("local", "base"))

    def test_staff_password_is_view_password(self):
        """同仁密碼＝看分享字幕的密碼：寫進 WebUI 的唯讀密碼（設定檔與執行中的記憶體）"""
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.post("/api/simple/admin/save", {"backend": "local", "staff_password": "staff99"}, "itpass1")
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual(cfg["webui_passwords"]["read_sha256"], "h:staff99")
        self.assertEqual(self.view_pw[-1], "h:staff99")
        self.post("/api/simple/admin/save", {"backend": "local", "clear_staff_password": True}, "itpass1")
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual(cfg["webui_passwords"]["read_sha256"], "")
        self.assertEqual(self.view_pw[-1], "")
        # 其他設定存檔（沒動密碼）不會改到觀看密碼
        n = len(self.view_pw)
        self.post("/api/simple/admin/save", {"backend": "local"}, "itpass1")
        self.assertEqual(len(self.view_pw), n)

    def test_share(self):
        import os as _os
        r = self.c.get("/api/simple/share").json()
        self.assertFalse(r["allowed"])                       # 預設沒開放
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.post("/api/simple/admin/save", {"backend": "local", "allow_remote_view": True,
                                              "staff_password": "staff99"}, "itpass1")
        _os.environ["PCG_WEBUI_HOST"] = "127.0.0.1"         # 開放了但程式還沒重開
        try:
            self.assertFalse(self.c.get("/api/simple/share").json()["bound"])
        finally:
            _os.environ.pop("PCG_WEBUI_HOST", None)
        r = self.c.get("/api/simple/share").json()
        self.assertTrue(r["allowed"] and r["bound"] and r["password_set"])
        for u in r["urls"]:
            self.assertRegex(u, r"^http://[0-9.]+:\d+/simple/live$")
        qr = self.c.get("/api/simple/share/qr.svg", params={"u": "http://192.168.1.23:19781/simple/live"})
        self.assertEqual(qr.status_code, 200)
        self.assertIn("<svg", qr.text)
        # 只產生這台電腦自己的字幕網址（不能拿來做任意 QR Code）
        self.assertEqual(self.c.get("/api/simple/share/qr.svg", params={"u": "http://evil.example/"}).status_code, 400)
        self.local = False
        self.assertEqual(self.c.get("/api/simple/share").status_code, 403)

    def test_openwebui_without_gpu(self):
        """集團 Open WebUI：填完整網址＋API 金鑰；沒有 GPU 伺服器＝辨識在本機（小模型），翻譯與會議紀錄交給大模型"""
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = "itpass1"
        self.cfg.write_text(json.dumps({**json.loads(self.cfg.read_text(encoding="utf-8")),
                                        "remote_whisper": {"host": "10.9.9.9", "whisper_port": 8978}}), encoding="utf-8")
        r = self.post("/api/simple/admin/save", {
            "backend": "server", "gpu_host": "", "llm_url": "https://ai.example.com/", "llm_api_style": "openwebui",
            "llm_api_key": "sk-abc123", "llm_model": "luna", "summary_model": "deepseek-pro"}, tok).json()
        self.assertTrue(r["ok"], r)
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual((cfg["llm_url"], cfg["llm_host"], cfg["llm_port"]), ("https://ai.example.com", "ai.example.com", 443))
        self.assertEqual((cfg["llm_api_style"], cfg["llm_api_key"]), ("openwebui", "sk-abc123"))
        self.assertNotIn("remote_whisper", cfg)                 # 畫面上沒填 GPU＝不用舊的 GPU 設定
        st = r["state"]
        self.assertTrue(st["llm_api_key_set"])
        self.assertNotIn("sk-abc123", json.dumps(st))           # 金鑰不回給畫面
        self.assertEqual((st["llm_url"], st["llm_api_style"]), ("https://ai.example.com", "openwebui"))
        jid = self.submit().json()["id"]
        self.wait(jid)
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        for want in ("--summarize", "--local-asr", "-m small", "-e llm --llm-model luna", "--summary-model deepseek-pro"):
            self.assertIn(want, args)
        self.c.post("/api/simple/live", json={"scenario": "id"})
        self.assertEqual((self.started[-1]["engine"], self.started[-1]["local_asr"], self.started[-1]["model"]),
                         ("llm", True, "small"))
        # 存別的設定不會清掉金鑰；勾「刪除」才清
        self.post("/api/simple/admin/save", {"backend": "server", "llm_url": "https://ai.example.com"}, tok)
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8"))["llm_api_key"], "sk-abc123")
        self.post("/api/simple/admin/save", {"backend": "server", "llm_url": "10.0.0.6:11434", "llm_api_style": "auto",
                                              "clear_llm_api_key": True}, tok)
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        for k in ("llm_api_key", "llm_api_style", "llm_url"):
            self.assertNotIn(k, cfg)
        self.assertEqual((cfg["llm_host"], cfg["llm_port"]), ("10.0.0.6", 11434))
        for bad in ("ftp://x", "https://a b", "http://x:99999"):
            self.assertEqual(self.post("/api/simple/admin/save", {"backend": "server", "llm_url": bad}, tok).json()["code"],
                             "bad_host", bad)

    def test_gpu_down_falls_back_to_local(self):
        """GPU 伺服器有設但連不上：辨識改在本機用小模型（不要在 CPU 上硬跑 large-v3-turbo）"""
        self.gpu_up = False
        self.cfg.write_text(json.dumps({"pcg_simple": {"backend": "server"}, "llm_host": "10.0.0.6",
                                        "remote_whisper": {"host": "10.0.0.5", "whisper_port": 8978}}), encoding="utf-8")
        jid = self.submit().json()["id"]
        self.wait(jid)
        args = (self.base / "args.txt").read_text(encoding="utf-8")
        for want in ("--local-asr", "-m small", "--summarize", "-e llm"):
            self.assertIn(want, args)

    def test_external_ai(self):
        """外部 AI 服務（OpenAI 相容）：base URL 原樣保留（含 /v1）、一定要金鑰"""
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = "itpass1"
        body = {"backend": "server", "llm_url": "https://generativelanguage.googleapis.com/v1beta/openai",
                "llm_api_style": "openai", "llm_model": "gemini-2.5-flash"}
        self.assertEqual(self.post("/api/simple/admin/save", body, tok).json()["code"], "need_key")
        r = self.post("/api/simple/admin/save", {**body, "llm_api_key": "AIza-test"}, tok).json()
        self.assertTrue(r["ok"], r)
        cfg = json.loads(self.cfg.read_text(encoding="utf-8"))
        self.assertEqual((cfg["llm_url"], cfg["llm_api_style"]),
                         ("https://generativelanguage.googleapis.com/v1beta/openai", "openai"))
        self.post("/api/simple/admin/save", {**body, "llm_url": "https://api.openai.com/v1"}, tok)
        self.assertEqual(json.loads(self.cfg.read_text(encoding="utf-8"))["llm_url"], "https://api.openai.com/v1")
        self.assertEqual(self.post("/api/simple/admin/save", {}, tok).json().get("code"), None)
        # 內部伺服器（RTX Spark 上的 Ollama）不用金鑰
        r = self.post("/api/simple/admin/save", {"backend": "server", "llm_url": "192.168.1.60:11434",
                                                  "llm_api_style": "auto", "clear_llm_api_key": True}, tok).json()
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["state"]["llm_api_style"], "auto")
        # Open WebUI 沒金鑰也不行
        self.assertEqual(self.post("/api/simple/admin/save", {"backend": "server", "llm_url": "https://ai.example.com",
                                                               "llm_api_style": "openwebui"}, tok).json()["code"], "need_key")

    def test_second_llm_for_minutes_is_saved_checked_and_removed(self):
        """0.11.0：會議紀錄另外用一台大模型——存成主程式讀的欄位、金鑰不回給畫面、同一台不收、取消就整組拿掉"""
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        tok = "itpass1"
        main = {"backend": "server", "llm_url": "https://generativelanguage.googleapis.com/v1beta/openai",
                "llm_api_style": "openai", "llm_api_key": "g-key", "llm_model": "gemini-3.5-flash-lite"}
        groq = {"sum_llm_on": True, "sum_llm_url": "https://api.groq.com/openai/v1", "sum_llm_api_style": "openai"}
        read = lambda: json.loads(self.cfg.read_text(encoding="utf-8"))
        save = lambda extra: self.post("/api/simple/admin/save", {**main, **extra}, tok).json()
        self.assertEqual(save({**groq, "sum_llm_api_key": "gsk-1"})["code"], "sum_need_model")       # 會議紀錄模型一定要填
        self.assertEqual(save({**groq, "summary_model": "qwen/qwen3.8-27b"})["code"], "sum_need_key")
        self.assertEqual(save({**groq, "sum_llm_url": "ftp://x", "summary_model": "q"})["code"], "sum_bad_host")
        self.assertEqual(save({**groq, "sum_llm_url": "https://GenerativeLanguage.googleapis.com/v1", "sum_llm_api_key": "k",
                               "summary_model": "q"})["code"], "sum_same")                        # 跟主要那台同一個位址
        self.assertNotIn("sum_llm_url", read())
        r = save({**groq, "sum_llm_api_key": "gsk-1", "summary_model": "qwen/qwen3.8-27b"})
        self.assertTrue(r["ok"], r)
        cfg = read()
        self.assertEqual((cfg["sum_llm_url"], cfg["sum_llm_api_style"], cfg["sum_llm_api_key"], cfg["llm_api_key"]),
                         ("https://api.groq.com/openai/v1", "openai", "gsk-1", "g-key"))
        self.assertEqual(r["state"]["sum_llm"], {"url": "https://api.groq.com/openai/v1", "style": "openai", "gateway": False,
                                                 "key_set": True, "scope": "external"})
        self.assertNotIn("gsk-1", json.dumps(r["state"]))                                          # 金鑰不回給畫面
        self.assertTrue(save({**groq, "summary_model": "qwen/qwen3.8-27b"})["ok"])                 # 沒重填金鑰：照舊
        self.assertEqual(read()["sum_llm_api_key"], "gsk-1")
        self.assertTrue(save({"summary_model": "qwen/qwen3.8-27b"})["ok"])                         # 沒帶這一組（舊的頁面）：不動
        self.assertEqual(read()["sum_llm_url"], "https://api.groq.com/openai/v1")
        # 網址換到別的主機而沒有重填金鑰：舊的金鑰不可以跟著過去
        self.assertEqual(save({**groq, "sum_llm_url": "https://api.deepseek.com/v1", "summary_model": "d"})["code"], "sum_need_key")
        r = save({"sum_llm_on": True, "sum_llm_url": "192.168.1.60:11434", "sum_llm_api_style": "auto", "summary_model": "qwen3.8:27b"})
        self.assertTrue(r["ok"], r)                                                               # 內部伺服器不用金鑰
        cfg = read()
        self.assertEqual(cfg["sum_llm_url"], "http://192.168.1.60:11434")
        self.assertNotIn("sum_llm_api_key", cfg)
        self.assertNotIn("sum_llm_api_style", cfg)
        self.assertEqual(r["state"]["sum_llm"]["scope"], "internal")
        r = save({"sum_llm_on": False})
        self.assertTrue(r["ok"], r)
        cfg = read()
        self.assertFalse([k for k in cfg if k.startswith("sum_llm")])
        self.assertIsNone(r["state"]["sum_llm"])
        self.assertEqual(cfg["llm_api_key"], "g-key")
        page = self.c.get("/simple/admin").text
        for want in ('id="sumOn"', 'id="sumUrl"', 'id="sumKey"', 'id="testSum"', "sum_llm_on:"):
            self.assertIn(want, page)

    def test_setup_plans_fill_in_addresses_and_models_but_never_a_key(self):
        """組合方案（0.11.0）：設定頁列出實測過的搭配，按「帶入」只填網址與模型——每個方案三種語言的
        標題、說明、下一步都要有；方案裡不可以有金鑰；有第二台的方案，第二台不可以和主要那台同一個位址"""
        import re
        page = self.c.get("/simple/admin").text
        self.assertIn('id="planList"', page)
        block = page[page.index("const P_G="):page.index("function plansPaint")]
        ids = re.findall(r"\{id:'(\w+)'", block)
        self.assertEqual(ids, ["g_all", "g_groq", "local_asr", "own_gpu", "groq_free"])
        self.assertNotRegex(block, r"(?i)key|sk-|gsk_|AIza")
        cuts = [page.index(f"\n{x}:{{") for x in ("zh", "en", "id")] + [page.index("function plansPaint")]
        for n, lang in enumerate(("zh", "en", "id")):
            part = page[cuts[n]:cuts[n + 1]]
            for i in ids:
                for tail in ("t", "d", "k"):
                    self.assertRegex(part, rf'plan_{i}_{tail}:"[^"]{{8,}}"', (lang, i, tail))
        # Google＋Groq：兩台不同位址，會議紀錄模型是第二台的
        self.assertIn("alt:{style:'openai',url:P_GQ}", block)
        self.assertIn("P_GO=P_G+'/openai',P_GQ='https://api.groq.com/openai/v1'", block)
        # 數字要和實測報告對得上（改了報告要一起改）
        zh = page[cuts[0]:cuts[1]]
        for num in ("4.6%", "2.2%", "4.0%", "120 句明顯錯誤 6 句", "事件 9 條、待辦 7 條", "48 句裡約 35 句"):
            self.assertIn(num, zh)

    def test_openwebui_connection_test(self):
        """測試連線：帶 Bearer 金鑰查 /api/models，列出 luna、deepseek；金鑰錯時講清楚"""
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                if str(self.headers.get("User-Agent") or "").startswith("Python-urllib"):
                    body, code = b"error code: 1010", 403            # Cloudflare 擋 Python 預設的 User-Agent（Groq 就是這樣）
                elif self.path == "/google/models":                  # Google Gemini：名稱前面帶 models/
                    body, code = json.dumps({"data": [{"id": "models/gemini-3.5-flash-lite"}, {"id": "models/aqa"}]}).encode(), 200
                elif self.path != "/api/models":
                    body, code = b"<html>Open WebUI</html>", 200     # 前端頁面（SPA）
                elif self.headers.get("Authorization") != "Bearer sk-good":
                    body, code = b'{"detail":"Not authenticated"}', 401
                else:
                    body, code = json.dumps({"data": [{"id": "luna"}, {"id": "deepseek-pro"}]}).encode(), 200
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}"
            self.post("/api/simple/admin/password", {"new": "itpass1"})
            r = self.post("/api/simple/admin/test", {"llm_url": url, "llm_api_key": "sk-good"}, "itpass1").json()
            self.assertTrue(r["llm"]["ok"], r)
            self.assertEqual((r["llm"]["type"], r["llm"]["style"], r["llm"]["models"]),
                             ("Open WebUI", "openwebui", ["luna", "deepseek-pro"]))
            r = self.post("/api/simple/admin/test", {"llm_url": url, "llm_api_style": "openwebui",
                                                      "llm_api_key": "sk-bad"}, "itpass1").json()
            self.assertFalse(r["llm"]["ok"])
            self.assertIn("API 金鑰", r["llm"]["detail"])
            # 外部 AI 服務：base URL 後面直接接 /models
            r = self.post("/api/simple/admin/test", {"llm_url": url + "/api", "llm_api_style": "openai",
                                                      "llm_api_key": "sk-good"}, "itpass1").json()
            self.assertEqual((r["llm"]["ok"], r["llm"]["style"], r["llm"]["models"]), (True, "openai", ["luna", "deepseek-pro"]))
            # Google Gemini 的 models/ 前綴拿掉：設定頁帶入的 gemini-3.5-flash-lite 才不會被說「不在清單裡」
            r = self.post("/api/simple/admin/test", {"llm_url": url + "/google", "llm_api_style": "openai",
                                                      "llm_api_key": "sk-good"}, "itpass1").json()
            self.assertEqual(r["llm"]["models"], ["gemini-3.5-flash-lite", "aqa"])
            # 0.11.0：測「會議紀錄用的大模型」時沒填金鑰，用的是它自己存著的那一把；主要那台存著的金鑰不會拿去試
            cfg = json.loads(self.cfg.read_text(encoding="utf-8")) if self.cfg.exists() else {}
            cfg.update(llm_api_key="sk-good", sum_llm_url=url + "/api", sum_llm_api_key="sk-other")
            self.cfg.write_text(json.dumps(cfg), encoding="utf-8")
            body = {"llm_url": url + "/api", "llm_api_style": "openai", "sum": True}
            self.assertFalse(self.post("/api/simple/admin/test", body, "itpass1").json()["llm"]["ok"])      # sk-other 不對
            cfg["sum_llm_api_key"] = "sk-good"
            cfg["llm_api_key"] = "sk-main"
            self.cfg.write_text(json.dumps(cfg), encoding="utf-8")
            self.assertTrue(self.post("/api/simple/admin/test", body, "itpass1").json()["llm"]["ok"])
            cfg["sum_llm_url"] = "https://api.groq.com/openai/v1"                                         # 存著的金鑰是給別的主機的
            self.cfg.write_text(json.dumps(cfg), encoding="utf-8")
            self.assertFalse(self.post("/api/simple/admin/test", body, "itpass1").json()["llm"]["ok"])
        finally:
            srv.shutdown()

    def test_one_click_update(self):
        """一鍵更新：共用資料夾有較新的小更新包 → 同仁可以按；改成只有 IT 時要 IT 密碼；別台電腦不行"""
        import hashlib
        simple_routes._VERSION.clear()
        (self.base / "group").mkdir(exist_ok=True)
        (self.base / "group" / "version.json").write_text('{"version": "2026.11.5.r6"}', encoding="utf-8")
        share = self.base / "share"
        share.mkdir()
        data = b"MZ patch"
        (share / "PCG-Update-2026.11.5.r7.exe").write_bytes(data)
        (share / "PCG-Update-2026.11.5.r7.exe.sha256").write_text(hashlib.sha256(data).hexdigest())
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share)}, "itpass1")
        info = self.c.get("/api/simple/update?force=1").json()
        self.assertTrue(info["available"], info)
        self.assertEqual((info["latest"]["version"], info["latest"]["kind"], info["who"]), ("2026.11.5.r7", "patch", "staff"))
        log = self.base / "group_data" / "update.log"
        log.parent.mkdir(exist_ok=True)
        log.write_text("[2026-12-01 10:00:00] [錯誤] 上一次的失敗\n", encoding="utf-8")
        r = self.c.post("/api/simple/update", json={}).json()
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.launched[-1].name, "PCG-Update-2026.11.5.r7.exe")
        # 背景安裝（不跳視窗）：頁面帶 since=log_pos 問結果，只看這次新寫的
        self.assertEqual(r["log_pos"], log.stat().st_size)
        self.assertIsNone(self.c.get("/api/simple/update").json()["result"])
        self.assertIsNone(self.c.get(f"/api/simple/update?since={r['log_pos']}").json()["result"])
        with open(log, "a", encoding="utf-8") as f:
            f.write("[2026-12-18 09:00:30] [錯誤] 自我檢查沒有通過（結束代碼 1）\n")
        res = self.c.get(f"/api/simple/update?since={r['log_pos']}").json()["result"]
        self.assertEqual(res, {"state": "failed", "error": "自我檢查沒有通過（結束代碼 1）"})
        self.assertIsNone(self.c.get("/api/simple/update?since=abc").json()["result"])
        html = (Path(ROOT) / "group" / "simple.html").read_text(encoding="utf-8")
        self.assertIn("'/api/simple/update'+since", html)
        self.assertIn("t('upd_bad',{e:(c.result.error||'').trim().replace(/[.。]+$/,'')})", html)   # 原因結尾的句號拿掉，不會變成「..」
        # 只有 IT
        self.post("/api/simple/admin/save", {"backend": "local", "update_who": "it"}, "itpass1")
        self.assertEqual(self.c.post("/api/simple/update", json={}).status_code, 401)
        self.assertTrue(self.c.post("/api/simple/update", json={}, headers={"X-IT-Token": "itpass1"}).json()["ok"])
        # 別台電腦：看不到、不能按
        self.local = False
        self.assertFalse(self.c.get("/api/simple/update").json()["enabled"])
        self.assertEqual(self.c.post("/api/simple/update", json={}).status_code, 403)
        self.local = True
        # 關掉自動檢查
        self.post("/api/simple/admin/save", {"backend": "local", "update_check": False}, "itpass1")
        self.assertFalse(self.c.get("/api/simple/update").json()["enabled"])
        self.assertEqual(self.post("/api/simple/admin/save", {"backend": "local", "update_share": "a\nb"}, "itpass1")
                         .json()["code"], "bad_share")
        simple_routes._VERSION.clear()

    def test_install_roster(self):
        """安裝名冊（0.10.0）：共用資料夾裡有 roster 子資料夾才記；IT 才看得到名冊；別台電腦打開頁面不會登記"""
        import time as _t
        from group import roster
        simple_routes._VERSION.clear()
        (self.base / "group").mkdir(exist_ok=True)
        (self.base / "group" / "version.json").write_text('{"version": "0.9.0"}', encoding="utf-8")
        share = self.base / "share"
        share.mkdir()
        (share / "PCG-Update-0.10.0.exe").write_bytes(b"MZ")
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.assertEqual(self.c.get("/api/simple/admin/roster").status_code, 401)             # 要 IT 密碼
        hdr = {"X-IT-Token": "itpass1"}
        self.assertEqual(self.c.get("/api/simple/admin/roster", headers=hdr).json()["state"], "no_share")
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share)}, "itpass1")
        # 沒有 roster 子資料夾＝沒有開：打開同仁頁面不會寫任何東西，也不會自己建資料夾
        self.c.get("/api/simple/update?force=1")
        _t.sleep(0.3)
        self.assertEqual(sorted(p.name for p in share.iterdir()), ["PCG-Update-0.10.0.exe"])
        r = self.c.get("/api/simple/admin/roster", headers=hdr).json()
        self.assertEqual((r["state"], r["folder"]), ("no_folder", str(share / "roster")))
        self.assertEqual(sorted(p.name for p in share.iterdir()), ["PCG-Update-0.10.0.exe"])
        # IT 建了資料夾：別台電腦先放了兩筆
        (share / "roster").mkdir()
        roster.write(str(share), "0.10.0", raw="PC-NEW")
        roster.write(str(share), "2026.12.9.r39", raw="PC-OLD")
        # 別台電腦連進來看 IT 設定頁：看得到名冊，但不會把「這台」登記進去
        self.local = False
        r = self.c.get("/api/simple/admin/roster", headers=hdr).json()
        self.assertEqual((r["state"], r["count"], r["latest"]), ("ok", 2, "0.10.0"), r)
        self.local = True
        r = self.c.get("/api/simple/admin/roster", headers=hdr).json()
        self.assertEqual((r["count"], r["behind"], r["latest"], r["stale_days"]), (3, 2, "0.10.0", 30), r)
        me = next(x for x in r["rows"] if x["computer"] == r["me"])
        self.assertEqual((me["version"], me["behind"]), ("0.9.0", True))
        self.assertEqual([x["computer"] for x in r["rows"]][-1], "PC-NEW")                    # 已經是最新的排最後
        # 只有電腦名稱、版本、時間
        mine = json.loads((share / "roster" / roster.file_name()).read_text(encoding="utf-8"))
        self.assertEqual(sorted(mine), ["computer", "seen", "v", "version"])
        # 同仁頁面打開時也會登記（關掉自動檢查新版本也一樣）；換了共用資料夾會馬上寫到新的地方
        share2 = self.base / "share2"
        (share2 / "roster").mkdir(parents=True)
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share2), "update_check": False},
                  "itpass1")
        self.assertFalse(self.c.get("/api/simple/update").json()["enabled"])
        for _ in range(50):
            if (share2 / "roster" / roster.file_name()).is_file():
                break
            _t.sleep(0.1)
        self.assertTrue((share2 / "roster" / roster.file_name()).is_file())
        r = self.c.get("/api/simple/admin/roster", headers=hdr).json()
        self.assertEqual((r["count"], r["behind"], r["latest"]), (1, 0, "0.9.0"), r)          # 沒開檢查：只和自己這一版比
        # 別台電腦（手機看字幕）打開頁面：不登記
        self.local = False
        (share2 / "roster" / roster.file_name()).unlink()
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share2) + "/"}, "itpass1")
        self.c.get("/api/simple/update")
        _t.sleep(0.3)
        self.assertEqual(list((share2 / "roster").iterdir()), [])
        self.local = True
        simple_routes._VERSION.clear()

    def test_update_no_new_version_rechecks_after_10_minutes(self):
        """程式一直開著：之前查過「沒有新版」，新版發布後 10 分鐘內要看得到（以前要等 1 小時）"""
        import hashlib
        from unittest import mock
        simple_routes._VERSION.clear()
        (self.base / "group").mkdir(exist_ok=True)
        (self.base / "group" / "version.json").write_text('{"version": "2026.11.5.r9"}', encoding="utf-8")
        share = self.base / "share"
        share.mkdir()
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share)}, "itpass1")
        now = [1_000_000.0]
        with mock.patch.object(simple_routes.time, "time", lambda: now[0]):
            self.assertFalse(self.c.get("/api/simple/update").json()["available"])
            data = b"MZ patch"
            (share / "PCG-Update-2026.11.6.r10.exe").write_bytes(data)
            (share / "PCG-Update-2026.11.6.r10.exe.sha256").write_text(hashlib.sha256(data).hexdigest())
            now[0] += 300
            self.assertFalse(self.c.get("/api/simple/update").json()["available"])      # 5 分鐘：還是上次的結果
            self.assertTrue(self.c.get("/api/simple/update?force=1").json()["available"])  # 「檢查更新」馬上查
        simple_routes._VERSION.clear()

    def test_update_cache_expires(self):
        from unittest import mock
        import hashlib
        simple_routes._VERSION.clear()
        (self.base / "group").mkdir(exist_ok=True)
        (self.base / "group" / "version.json").write_text('{"version": "2026.11.5.r9"}', encoding="utf-8")
        share = self.base / "share"
        share.mkdir()
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        self.post("/api/simple/admin/save", {"backend": "local", "update_share": str(share)}, "itpass1")
        now = [2_000_000.0]
        with mock.patch.object(simple_routes.time, "time", lambda: now[0]):
            self.assertFalse(self.c.get("/api/simple/update").json()["available"])
            data = b"MZ patch"
            (share / "PCG-Update-2026.11.6.r10.exe").write_bytes(data)
            (share / "PCG-Update-2026.11.6.r10.exe.sha256").write_text(hashlib.sha256(data).hexdigest())
            now[0] += 601
            self.assertTrue(self.c.get("/api/simple/update").json()["available"])
        simple_routes._VERSION.clear()

    def test_connection_test_reports_failures(self):
        self.post("/api/simple/admin/password", {"new": "itpass1"})
        r = self.post("/api/simple/admin/test", {"gpu_host": "127.0.0.1", "gpu_port": 1,
                                                  "llm_host": "127.0.0.1", "llm_port": 1}, "itpass1").json()
        self.assertFalse(r["gpu"]["ok"])
        self.assertFalse(r["llm"]["ok"])


if __name__ == "__main__":
    unittest.main()
