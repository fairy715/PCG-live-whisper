"""集團版：大模型的回答被截斷（finish_reason: length）要說出來，不能安靜地當成「沒有內容」。

2026-12-10 用 Groq 的 GPT OSS 20B 實測：整理決議與待辦的那一次請求，模型把輸出額度全用在思考上，答案是空的。
產品把空答案當成「這場會議沒有決議、沒有待辦」，會議紀錄缺了一大塊卻沒有任何提醒。

用一台假的 OpenAI 相容伺服器（在這台電腦上、不連外）：
  - 會後的會議紀錄：有回答被截斷 → 紀錄（文字與網頁）最上面寫「可能不完整」；沒有被截斷就不寫
  - 即時紀要：主程式把「被截斷」帶回去給 WebUI（連續整理不出來時字幕頁會說，測試在 test_simple.py）
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_llm_cut.py -v
"""
import json
import os
import sys
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
for _name in ("ctranslate2", "sentencepiece"):
    sys.modules.setdefault(_name, types.ModuleType(_name))
sys.argv = [sys.argv[0]]

import translate_meeting as t  # noqa: E402
from group import bench_llm  # noqa: E402  （借用它編的那一份逐字稿）


class Fake(BaseHTTPRequestHandler):
    """cut_first=True：第一次請求回空答案、finish_reason=length（實測 GPT OSS 20B 的樣子），之後正常"""
    cut_first = False
    always_cut = False
    no_brace = False          # 回答少了結尾的 }（2026-12-12 實測 Gemini 3.5 Flash-Lite 寫摘要時的樣子）
    seen = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append(body)
        cut = Fake.always_cut or (Fake.cut_first and len(Fake.seen) == 1)
        text = "" if cut else '{"summary":"談了出貨。","topics":[],"decisions":[],"todos":[]}'
        finish = "length" if cut else "stop"
        if Fake.no_brace:
            prompt = body["messages"][-1]["content"]
            text = ('{"summary":"決定膠水溫度固定在一百六十度。" Br}' if '{"summary"' in prompt and len(Fake.seen) % 2 else
                    '{"summary":"決定膠水溫度固定在一百六十度。"' if '{"summary"' in prompt else
                    '{"decisions":[{"text":"膠水溫度固定在一百六十度，每兩個小時量一次，記錄在表單上","segment_ids":[5]}],'
                    '"actions":[],"risks":[],"open_questions":[]}' if "decisions" in prompt else "{}")
        if body.get("stream"):
            chunks = [{"choices": [{"delta": {"content": text}, "finish_reason": None}]}] if text else []
            chunks.append({"choices": [{"delta": {}, "finish_reason": finish}]})
            data = "".join("data: " + json.dumps(c, ensure_ascii=False) + "\n\n" for c in chunks) + "data: [DONE]\n\n"
            data = data.encode("utf-8")
            ctype = "text/event-stream"
        else:
            data = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": finish}]},
                              ensure_ascii=False).encode("utf-8")
            ctype = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Cut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]
        os.environ["JTLW_LLM_API_STYLE"] = "openai"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        os.environ.pop("JTLW_LLM_API_STYLE", None)

    def setUp(self):
        Fake.cut_first = Fake.always_cut = Fake.no_brace = False
        Fake.seen = []

    def _analyse(self):
        segs, measured = t.meeting_segments_from_log(bench_llm.MEETING)
        pub = t.meeting_analysis(segs, "m1", "127.0.0.1", self.port, "openai", context=t.meeting_context(None))
        return pub, segs, measured

    def test_minutes_say_so_when_an_answer_was_cut_off(self):
        Fake.cut_first = True
        pub, segs, measured = self._analyse()
        self.assertEqual(pub["llm_cut"], 1)
        md = t.meeting_summary_markdown(pub, segs, measured)
        self.assertTrue(md.startswith("> ⚠ 這份會議紀錄可能不完整"), md[:80])
        self.assertIn("有 1 次沒有答完", md)
        self.assertLess(md.index("可能不完整"), md.index("## 重點摘要"))      # 寫在最上面，不是埋在最後
        html = t._meeting_html_body(pub, segs, measured)
        self.assertIn('<p class="warn">⚠ 這份會議紀錄可能不完整', html)
        self.assertLess(html.index("可能不完整"), html.index("<h2>重點摘要</h2>"))

    def test_no_warning_when_every_answer_finished(self):
        pub, segs, measured = self._analyse()
        self.assertEqual(pub["llm_cut"], 0)
        self.assertNotIn("可能不完整", t.meeting_summary_markdown(pub, segs, measured))
        self.assertNotIn("可能不完整", t._meeting_html_body(pub, segs, measured))

    def test_json_missing_its_closing_brace_is_still_read(self):
        """模型的 JSON 少了結尾的括號：補上再讀，不要把 {"summary":"… 原樣印在重點摘要裡"""
        f = t._pcg_json_close
        self.assertEqual(f('{"summary":"談了出貨。"'), '{"summary":"談了出貨。"}')
        self.assertEqual(f('{"items":[{"a":1}'), '{"items":[{"a":1}]}')
        self.assertEqual(f('{"summary":"談了出貨'), '{"summary":"談了出貨"}')
        # 同一天第二次實測的樣子：引號後面多了不相干的字
        self.assertEqual(f('{"summary":"談了出貨，Budi 說「好」。" Br}'), '{"summary":"談了出貨，Budi 說「好」。"}')
        self.assertEqual(f('{"summary":"他說 \\"好\\"。" x'), '{"summary":"他說 \\"好\\"。"}')
        self.assertEqual(f('{"summary":"好", "topics":[壞掉'), '{"summary":"好", "topics":[壞掉')     # 還有別的欄位：不動
        for same in ('{"summary":"好"}', "", "不是 JSON", '{"a":1} 後面還有字', '```json\n{"a":1}\n```', '{"a":[1,{"b":'):
            self.assertEqual(f(same), same)
        Fake.no_brace = True
        pub, segs, measured = self._analyse()
        asked = [b for b in Fake.seen if '{"summary"' in b["messages"][-1]["content"]]
        if not asked:                                   # 這份假答案沒有讓分析走到寫摘要那一步：測試本身要修
            self.fail("沒有送出寫摘要的請求：" + json.dumps(pub.get("items"), ensure_ascii=False)[:300])
        self.assertEqual(pub["summary"]["text"], "決定膠水溫度固定在一百六十度。")
        self.assertNotIn("summary", pub["summary"].get("unsupported") or [])
        md = t.meeting_summary_markdown(pub, segs, measured)
        self.assertNotIn('{"summary"', md)
        self.assertEqual(pub["llm_cut"], 0)
        Fake.seen = [{"messages": [{"content": ""}]}]            # 請求數的奇偶換一下：另一種壞法也要讀得懂
        pub2, _, _ = self._analyse()
        self.assertEqual(pub2["summary"]["text"], "決定膠水溫度固定在一百六十度。")

    def test_old_results_without_the_count_still_render(self):
        pub, segs, measured = self._analyse()
        pub.pop("llm_cut")                                   # 舊版存下來的分析結果沒有這一欄
        self.assertNotIn("可能不完整", t.meeting_summary_markdown(pub, segs, measured))

    def test_generate_remembers_why_the_model_stopped(self):
        for stream in (False, True):
            Fake.always_cut = False
            out = t._llm_generate("你好", "m1", "127.0.0.1", self.port, "openai", stream=stream, timeout=20)
            self.assertIn("談了出貨", out)
            self.assertFalse(t._pcg_llm_was_cut(), stream)
            Fake.always_cut = True
            self.assertEqual(t._llm_generate("你好", "m1", "127.0.0.1", self.port, "openai", stream=stream, timeout=20), "")
            self.assertTrue(t._pcg_llm_was_cut(), stream)
        # 另一條執行緒的請求被截斷，不會算到這一條頭上
        Fake.always_cut = False
        t._llm_generate("你好", "m1", "127.0.0.1", self.port, "openai", stream=False, timeout=20)
        Fake.always_cut = True
        th = threading.Thread(target=lambda: t._llm_generate("你好", "m1", "127.0.0.1", self.port, "openai", timeout=20))
        th.start()
        th.join()
        self.assertFalse(t._pcg_llm_was_cut())

    def test_live_notes_reply_carries_the_cut_flag(self):
        desk = t._PcgReply.__new__(t._PcgReply)
        base = types.SimpleNamespace(model="m1", host="127.0.0.1", port=self.port, server_type="openai")
        old = t._pcg_llm_base
        t._pcg_llm_base = lambda: base
        try:
            ev = desk.llm(7, "整理一下")
            self.assertEqual((ev["ok"], ev.get("cut")), (True, None))
            self.assertIn("談了出貨", ev["text"])
            Fake.always_cut = True
            ev = desk.llm(8, "整理一下")
            self.assertEqual((ev["ok"], ev["text"], ev.get("cut")), (True, "", True))
        finally:
            t._pcg_llm_base = old


if __name__ == "__main__":
    unittest.main()
