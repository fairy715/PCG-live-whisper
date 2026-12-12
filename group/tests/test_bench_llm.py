"""集團版：group/bench_llm.py（大模型實測工具）的檢查。

用一台假的 OpenAI 相容伺服器（在這台電腦上、不連外）跑一遍：不認得的參數回 400、偶爾回 429，
確認工具走的是產品自己的翻譯流程、被擋會等一下再送、報告寫得出來。
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_bench_llm.py -v
"""
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from group import bench_llm as b  # noqa: E402

NOTES = {"summary": "討論三號線良率與交期。", "topics": [{"title": "三號線良率", "at": 2}],
         "decisions": [{"text": "膠水溫度固定在 160 度", "at": 5}],
         "todos": [{"text": "寄檢驗報告", "who": "Budi", "at": 999}]}


class Fake(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def _send(self, code, obj, headers=()):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("x-ratelimit-limit-tokens", "8000")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if str(self.headers.get("User-Agent") or "").startswith("Python-urllib"):
            # Cloudflare 擋 Python 預設的 User-Agent：2026-12-10 用真的 Groq 金鑰實測，每一個請求都是這個結果
            data = b"error code: 1010"
            self.send_response(403)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if body.get("model") == "spent" and len([x for x in Fake.seen if x["body"].get("model") == "spent"]) > 3:
            # Google 免費方案一天的次數用完時回的樣子（2026-12-12）：等再久也沒用
            return self._send(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message":
                                              "Quota exceeded for metric: generate_content_free_tier_requests, limit: 20",
                                              "details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}},
                              [("retry-after", "30")])
        if body.get("reasoning_effort") == "none":
            return self._send(400, {"error": {"message": "reasoning_effort must be low, medium or high"}})
        if len(Fake.seen) % 5 == 0:
            return self._send(429, {"error": {"message": "rate limit"}}, [("retry-after", "0")])
        prompt = body["messages"][-1]["content"]
        if "即時紀要" in prompt:
            text = "<think>想一下</think>" + json.dumps(NOTES, ensure_ascii=False)
        else:
            text = "（不知道）"
            for s in b.SENTENCES:
                if prompt.rstrip().endswith(s["id"]):
                    text = s["zh"]
                elif prompt.rstrip().endswith(s["zh"]):
                    text = s["en"].replace("4500123456", "45001")      # 故意把單號弄錯一句
        self._send(200, {"choices": [{"message": {"content": text, "reasoning": "x" * 40}, "finish_reason": "stop"}],
                         "usage": {"prompt_tokens": 300, "completion_tokens": 50,
                                   "completion_tokens_details": {"reasoning_tokens": 30}}})


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/openai/v1"
        os.environ["JTLW_LLM_API_KEY"] = "test-key"
        os.environ["JTLW_LLM_API_STYLE"] = "openai"
        cls.t = b.load_product()
        cls.host, cls.port, err = cls.t._parse_llm_host(cls.url)
        assert not err, err
        b._OPTS["sleep"] = lambda s: None

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.t.urllib.request.urlopen = b._REAL_URLOPEN      # 還原：別的測試不要經過這支工具的記錄器
        b._OPTS["sleep"] = __import__("time").sleep
        os.environ.pop("JTLW_LLM_API_KEY", None)
        os.environ.pop("JTLW_LLM_API_STYLE", None)

    def test_kept(self):
        self.assertEqual(b.kept("dari 5.000 pasang menjadi 8,000 pasang", ["5000", "8000"]), [])
        self.assertEqual(b.kept("PO 45001 di SAP", ["SAP", "4500123456"]), ["4500123456"])

    def test_sentences_complete(self):
        for s in b.SENTENCES:
            for lang in ("zh", "en", "id", "vi", "hi"):
                self.assertTrue(s[lang].strip())
            for w in s.get("keep") or []:
                for lang in ("en", "id", "vi", "hi"):
                    self.assertIn(w, s[lang], (w, lang))
        for d in b.DIRECTIONS:
            a, c = d.split("2")
            self.assertIn(a, b.LANG_NAME)
            self.assertIn(c, b.LANG_NAME)

    def test_meeting_text_parses(self):
        segs, measured = self.t.meeting_segments_from_log(b.MEETING)
        self.assertTrue(measured)
        self.assertGreaterEqual(len(segs), 10)
        self.assertEqual(len(b._lines()), len(b.MEETING.strip().splitlines()))

    def test_daily_quota_stops_at_once(self):
        """一天的額度用完：不等、後面的句子不送，已經翻好的幾句照樣留在結果裡（2026-12-12 有一輪就是卡在這裡）"""
        self.assertTrue(b.spent('{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}'))
        self.assertTrue(b.spent("Quota exceeded ... limit: 0, model: gemini-4-neon"))
        self.assertTrue(b.spent("Rate limit reached on tokens per day (TPD): Limit 100000"))
        self.assertFalse(b.spent("Quota exceeded ... limit: 5, GenerateRequestsPerMinutePerProjectPerModel-FreeTier"))
        self.assertFalse(b.spent("rate limit"))
        # 拒絕訊息裡的帳號代號不留（報表會放進公開的專案）
        self.assertEqual(b.hide_ids("for model `qwen/qwen3.8-27b` in organization `org_01abcdefgh2345678` service tier"),
                         "for model `qwen/qwen3.8-27b` in organization `org_…` service tier")
        self.assertEqual(b.hide_ids("limit: 20, model: gemini-3.5-flash"), "limit: 20, model: gemini-3.5-flash")
        Fake.seen.clear()
        slept, old = [], b._OPTS["sleep"]
        b._OPTS["sleep"] = slept.append
        b.STATS.update({"calls": [], "429": 0, "400": 0, "errors": 0, "limits": {}, "waited": 0.0, "exhausted": "", "blocked": []})
        try:
            logs = []
            tr = b.run_translate(self.t, "spent", self.host, self.port, ["id2zh", "zh2en"], log=logs.append)
        finally:
            b._OPTS["sleep"] = old
        mine = [x for x in Fake.seen if x["body"].get("model") == "spent"]
        self.assertEqual(len(mine), 4)                    # 第 4 次被擋之後就沒有再送
        self.assertEqual([d["direction"] for d in tr], ["id2zh"])
        self.assertEqual(len(tr[0]["rows"]), 2)           # 第 1 次是 400（關閉思考的參數）、第 2、3 次各翻好一句
        self.assertTrue(all("fail" not in r for r in tr[0]["rows"]))
        self.assertIn("PerDay", b.STATS["exhausted"])
        self.assertEqual(len(b.STATS["blocked"]), 1)      # 伺服器說的原文留一份：上限的數字在裡面
        self.assertIn("limit: 20", b.STATS["blocked"][0])
        self.assertFalse([w for w in slept if w > 5])     # 沒有照 retry-after 去等 30 秒
        self.assertTrue(any("今天的額度用完" in x for x in logs))
        md = b.report({"model": "spent", "url": self.url, "date": "2026-12-12", "translate": tr,
                       "stats": {"calls": 2, "429": 1, "400": 1, "errors": 0, "waited": 0.0, "limits": {},
                                 "exhausted": b.STATS["exhausted"], "blocked": list(b.STATS["blocked"]),
                                 "in": 1, "out": 1, "think_tokens": 0}})
        self.assertIn("今天的額度用完了", md)
        self.assertIn("被擋時伺服器說的原文（第 1 種）", md)
        self.assertIn("generate_content_free_tier_requests, limit: 20", md)
        b.STATS["exhausted"] = ""

    def test_two_servers_each_gets_its_own_key(self):
        """翻譯一台、會議紀錄另一台（0.11.0）：實測工具照產品的走法分開送，並檢查兩把金鑰沒有送錯台"""
        class Second(BaseHTTPRequestHandler):
            seen = []

            def log_message(self, *a):
                pass

            def _send(self, obj):
                data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                Second.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": {}})
                self._send({"object": "list", "data": [{"id": "big"}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                Second.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
                self._send({"choices": [{"message": {"content": json.dumps(NOTES, ensure_ascii=False)}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 5}})

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Second)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url2 = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        Fake.seen.clear()
        os.environ["JTLW_SUM_LLM_API_KEY"] = "second-key"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(b.main(["--url", self.url, "--model", "m1", "--sum-model", "big", "--out", tmp]), 2)   # 要一起給
                rc = b.main(["--url", self.url, "--model", "m1", "--sum-url", url2, "--sum-model", "big",
                             "--only", "translate,live", "--dirs", "id2zh", "--out", tmp])
                md = (Path(tmp) / "m1.md").read_text(encoding="utf-8")
                res = json.loads((Path(tmp) / "m1.json").read_text(encoding="utf-8"))
            self.assertEqual(rc, 0)
            # 主要那一台：只有翻譯、只看到自己的金鑰
            self.assertTrue(Fake.seen)
            self.assertEqual({x["auth"] for x in Fake.seen}, {"Bearer test-key"})
            self.assertEqual({x["body"].get("model") for x in Fake.seen}, {"m1"})
            self.assertFalse([x for x in Fake.seen if "即時紀要" in x["body"]["messages"][-1]["content"]])
            # 會議紀錄那一台：即時紀要四次，用的是它的模型與它的金鑰，路徑照它的網址
            posts = [x for x in Second.seen if x["body"]]
            self.assertEqual(len(posts), 4)
            self.assertEqual({x["auth"] for x in Second.seen}, {"Bearer second-key"})
            self.assertEqual({x["body"]["model"] for x in posts}, {"big"})
            self.assertEqual({x["path"] for x in posts}, {"/v1/chat/completions"})
            hosts = res["stats"]["hosts"]
            self.assertEqual(len(hosts), 2)
            self.assertTrue(all(r["other_key"] == 0 and r["no_key"] == 0 and r["own_key"] == r["calls"] for r in hosts.values()), hosts)
            for want in ("兩台大模型：翻譯一台、會議紀錄另一台", "每個請求帶的都是那一台自己的金鑰", "模型 `big`", "即時紀要"):
                self.assertIn(want, md)
            self.assertNotIn("second-key", md)
            self.assertNotIn("test-key", md)
            # 帶錯金鑰看得出來：報表用粗體寫出來
            res["stats"]["hosts"][next(iter(hosts))]["other_key"] = 2
            self.assertIn("有請求帶了另一台的金鑰", b.report(res))
        finally:
            srv.shutdown()
            srv.server_close()
            for k in ("JTLW_SUM_LLM_API_KEY", "JTLW_SUM_LLM_URL", "JTLW_SUM_LLM_API_STYLE"):
                os.environ.pop(k, None)
            self.t._PCG_SUM_EP.clear()
            b._OPTS.pop("keys", None)
            b.STATS.pop("hosts", None)

    def test_translate_live_and_report(self):
        Fake.seen.clear()
        b.STATS.update({"calls": [], "429": 0, "400": 0, "errors": 0, "limits": {}, "waited": 0.0, "exhausted": "", "blocked": []})
        logs = []
        tr = b.run_translate(self.t, "m1", self.host, self.port, ["id2zh", "zh2en"], log=logs.append)
        self.assertEqual([d["direction"] for d in tr], ["id2zh", "zh2en"])
        for d in tr:
            self.assertEqual(len(d["rows"]), len(b.SENTENCES))
            self.assertTrue(all("fail" not in r for r in d["rows"]), d["rows"])
        self.assertEqual(tr[0]["rows"][0]["out"], b.SENTENCES[0]["zh"])
        self.assertEqual([r.get("missing") for r in tr[1]["rows"] if "missing" in r], [["4500123456"]])
        self.assertIsNone(self.t._pcg_tr_note.get("tr"))      # 沒有把測試用的翻譯器記成「主程式正在用的」
        self.assertEqual(Fake.seen[0]["path"], "/openai/v1/chat/completions")
        self.assertEqual(Fake.seen[0]["auth"], "Bearer test-key")
        self.assertEqual(b.STATS["blocked"], ['{"error": {"message": "rate limit"}}'])      # 每分鐘的上限：原文也留著，同樣的只留一份
        self.assertGreater(b.STATS["429"], 0)            # 被擋過，而且等一下再送之後每一句都有譯文
        self.assertEqual(b.STATS["400"], 1)              # 第一句帶「關閉思考」被拒絕，之後產品就不再送
        live = b.run_live(self.t, "m1", self.host, self.port, log=logs.append)
        self.assertEqual([x["lang"] for x in live], ["zh", "id"])
        self.assertTrue(all(r["ok"] for x in live for r in x["rounds"]))
        self.assertIn("160", live[0]["text"])
        self.assertIsNone(live[0]["notes"]["todos"][0]["at"])      # 大模型亂填的句子編號要拿掉
        self.assertEqual(live[0]["rounds"][0]["finish"], "stop")
        self.assertIn("summary", b.STATS["calls"][-1]["reply"])     # 模型的原始回答有記下來
        think = b.run_think(self.t, "m1", self.host, self.port, log=logs.append)
        self.assertFalse(think[0]["ok"])
        self.assertIn("HTTP 400", think[0]["error"])
        self.assertTrue(think[2]["ok"])
        self.assertEqual(think[2]["think_tokens"], 30)
        calls = b.STATS["calls"]
        res = {"model": "m1", "url": self.url, "date": "2026-12-10", "think": think, "translate": tr, "live": live,
               "notes": {"ok": False, "error": "沒有跑"},
               "stats": {"calls": len(calls), "429": b.STATS["429"], "400": b.STATS["400"], "errors": 0,
                         "waited": 0.0, "limits": dict(b.STATS["limits"]), "in": 1, "out": 2, "think_tokens": 3}}
        md = b.report(res)
        self.assertFalse(any(r.get("s2t") for x in live for r in x["rounds"]))        # 假伺服器回的本來就是繁體
        for want in ("id2zh", "zh2en", "即時紀要", "x-ratelimit-limit-tokens", "少了 4500123456", "思考模式",
                     "這幾次模型自己就寫繁體"):
            self.assertIn(want, md)
        # 結果怪的時候要看得到模型原本回了什麼：格式壞掉的即時紀要、會議紀錄每一次的回答
        bad = {"lang": "zh", "text": "", "notes": None,
               "rounds": [{"ok": False, "error": "", "raw": '{"summary":"壞掉的' + "字" * 600, "finish": "length", "ms": 1}]}
        res["live"] = [bad]
        res["notes"] = {"ok": True, "segments": 1, "calls": 1, "wall_s": 1.0, "tok_in": 1, "tok_out": 1, "blocked": 0,
                        "found": {"決定：x": False}, "markdown": "（空）",
                        "replies": [{"finish": "stop", "reply": '{"decisions": []}'}, {"finish": "", "reply": ""}]}
        md = b.report(res)
        self.assertIn("模型停下來的原因：length", md)
        self.assertIn("字" * 600, md)                                # 不再只印前 400 個字
        self.assertIn('第 1 次（停下來的原因：stop）', md)
        self.assertIn('{"decisions": []}', md)
        self.assertIn("（空的）", md)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "r.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
