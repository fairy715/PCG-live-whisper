"""集團版 r35：開會中改正聽錯的詞、即時紀要、逐字稿點一句回放錄音。

不需要 AI 模型：大模型與翻譯器用假的代替，只檢查規則、流程與記錄的內容。
執行（在專案根目錄）：
    python3 -m unittest group/tests/test_livefix.py -v
"""
import asyncio
import json
import os
import queue
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for _name in ("ctranslate2", "sentencepiece"):
    sys.modules.setdefault(_name, types.ModuleType(_name))
sys.argv = [sys.argv[0]]

import translate_meeting as t  # noqa: E402
from group import livefix as lf  # noqa: E402
from group import livenotes as ln  # noqa: E402
from group import reply  # noqa: E402
from group import simple_routes  # noqa: E402
from group import transcript as tr  # noqa: E402


class Rules(unittest.TestCase):
    """大模型只提議，改不改看這裡：寧可少改"""
    KNOWN = {"sukabumi", "寶成", "ipqc"}

    def test_sound_turns_chinese_into_pinyin(self):
        self.assertEqual(lf.sound("蘇卡布米"), lf.sound("Sukabumi"))
        self.assertEqual(lf.sound("寶城"), lf.sound("寶成"))
        self.assertTrue(lf.sounds_alike("在見", "再見", 0.9))
        self.assertFalse(lf.sounds_alike("明天", "後天"))

    def test_glossary_terms_that_sound_alike_are_applied(self):
        self.assertEqual(lf.decide("蘇卡布米", "Sukabumi", 0.7, self.KNOWN), "apply")
        self.assertEqual(lf.decide("Sukhbami", "Sukabumi", 0.7, self.KNOWN), "apply")
        self.assertEqual(lf.decide("寶城", "寶成", 0.7, self.KNOWN), "apply")
        self.assertEqual(lf.decide("品管", "IPQC", 0.95, self.KNOWN), "drop")        # 在詞庫裡，但讀音不像＝不是聽錯

    def test_homophones_are_applied_but_rewording_is_not(self):
        self.assertEqual(lf.decide("在見", "再見", 0.8), "apply")
        self.assertEqual(lf.decide("明天", "後天", 0.99), "drop")                    # 意思不一樣的不是聽錯
        self.assertEqual(lf.decide("我們", "我們大家", 0.99), "drop")                # 補字
        self.assertEqual(lf.decide("the", "then", 0.95), "drop")                    # 一般的英文單字不自動改
        self.assertEqual(lf.decide("Sukabumy", "Sukabumi", 0.9), "ask")             # 不在詞庫的專有名詞：差一個字母也先問
        self.assertEqual(lf.decide("Sukabumy", "Sukabumi", 0.7), "drop")            # 而且要很有把握才問
        self.assertEqual(lf.decide("Bandung", "Badung", 0.95), "ask")               # 可能是另一個地方：不自動改

    def test_a_new_name_is_asked_once_and_translations_are_not(self):
        self.assertEqual(lf.decide("布迪", "Budi", 0.9), "ask")
        self.assertEqual(lf.decide("布迪", "Budi", 0.7), "drop")
        self.assertEqual(lf.decide("馬來西亞", "Malaysia", 0.95), "drop")           # 這是翻譯，不是聽錯

    def test_what_staff_answered_wins(self):
        key = {("布迪", "budi")}
        self.assertEqual(lf.decide("布迪", "Budi", 0.1, accepted=key), "apply")
        self.assertEqual(lf.decide("布迪", "Budi", 0.99, refused=key), "drop")
        self.assertEqual(lf.decide("寶城", "寶成", 0.9, self.KNOWN, refused={("寶城", "寶成")}), "drop")

    def test_low_confidence_empty_and_identical_are_dropped(self):
        self.assertEqual(lf.decide("寶城", "寶成", 0.3, self.KNOWN), "drop")
        self.assertEqual(lf.decide("寶城", "寶成", "很有把握", self.KNOWN), "drop")
        self.assertEqual(lf.decide("", "寶成", 0.9, self.KNOWN), "drop")
        self.assertEqual(lf.decide("Budi", "budi", 0.9), "drop")
        self.assertEqual(lf.decide("x" * 50, "寶成", 0.9, self.KNOWN), "drop")

    def test_parse_reads_the_models_answer_and_survives_rubbish(self):
        out = lf.parse('<think>想一下</think>好的：\n{"edits":[{"from":"寶城","to":"寶成","confidence":0.9},'
                       '{"from":"","to":"x"},{"from":"a","to":"b","confidence":"高"}]}')
        self.assertEqual(out, [("寶城", "寶成", 0.9), ("a", "b", 0.0)])
        self.assertEqual(lf.parse("沒有要改的"), [])
        self.assertEqual(lf.parse('{"edits":"none"}'), [])
        self.assertEqual(lf.parse('{"edits":[1,2]}'), [])
        many = json.dumps({"edits": [{"from": f"a{i}", "to": f"b{i}", "confidence": 1} for i in range(9)]})
        self.assertEqual(len(lf.parse(many)), lf.MAX_EDITS)

    def test_apply_replaces_only_what_is_there(self):
        self.assertEqual(lf.apply_edits("寶城的訂單送到寶城", [("寶城", "寶成"), ("沒有", "有")]),
                         ("寶成的訂單送到寶成", [("寶城", "寶成")]))

    def test_the_prompt_carries_context_and_terms_and_asks_for_json(self):
        p = lf.prompt("訂單送到寶城", ["上一句", "再上一句"], ["寶成", "Sukabumi"], "設備驗收", "中")
        for part in ("訂單送到寶城", "上一句", "寶成、Sukabumi", "設備驗收", '"edits"', "不要翻譯"):
            self.assertIn(part, p)


class FakeTr:
    def __init__(self, direction):
        self.direction = direction

    def translate(self, text):
        return f"[{self.direction}] {text}"


class Engine(unittest.TestCase):
    """主程式：每一句字幕多問大模型一次，該改的改掉、重新翻譯、送出 transcription_fix"""

    def setUp(self):
        self._old = (t._webui_queue, t._pcg_extra, t._pcg_tr_note["tr"], t.call_ollama_raw, t._PCG_GLOSS[0],
                     t._PCG_NOTES[0], t._pcg_livefix)
        t._webui_queue = queue.Queue()
        t._pcg_extra = t._PcgExtraSubs()
        t._pcg_extra.translator = FakeTr
        t._pcg_extra.enabled = False
        from group import glossary
        t._PCG_GLOSS[0] = glossary.Glossary(glossary.parse("寶成\nSukabumi\n"))
        t._PCG_NOTES[0] = "與會者：王小明"
        t._pcg_tr_note["tr"] = t.OllamaTranslator("qwen", host="10.0.0.9", port=8000, direction="zh2id",
                                                  skip_check=True, server_type="openai")
        self.answers = []
        self.asked = []

        def fake_llm(prompt, model, host, port, **kw):
            self.asked.append(prompt)
            return self.answers.pop(0) if self.answers else '{"edits":[]}'
        t.call_ollama_raw = fake_llm
        self.fx = t._PcgLiveFix()
        self.fx.on = True
        t._pcg_livefix = self.fx

    def tearDown(self):
        (t._webui_queue, t._pcg_extra, t._pcg_tr_note["tr"], t.call_ollama_raw, t._PCG_GLOSS[0], t._PCG_NOTES[0],
         t._pcg_livefix) = self._old

    def line(self, eid, text, dst="x"):
        ev = {"type": "transcription", "id": eid, "source": "main", "src_lang": "中", "src_text": text,
              "dst_lang": "ID", "dst_text": dst}
        self.fx.lines[eid] = {"src": text, "dst": dst, "orig": (text, dst), "src_lang": "中", "dst_lang": "ID",
                              "source": "main", "edits": []}
        self.fx.order.append(eid)
        return ev

    def sent(self):
        out = []
        while True:
            try:
                out.append(t._webui_queue.get_nowait())
            except queue.Empty:
                return out

    def test_a_glossary_term_is_corrected_and_retranslated(self):
        self.line(1, "上一句")
        self.line(2, "訂單送到寶城的倉庫")
        self.answers = ['{"edits":[{"from":"寶城","to":"寶成","confidence":0.8}]}']
        self.fx.check(2)
        ev = self.sent()
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["type"], ev[0]["id"], ev[0]["src_text"], ev[0]["dst_text"], ev[0]["orig_src"]),
                         ("transcription_fix", 2, "訂單送到寶成的倉庫", "[zh2id] 訂單送到寶成的倉庫", "訂單送到寶城的倉庫"))
        self.assertEqual(ev[0]["edits"], [{"from": "寶城", "to": "寶成"}])
        self.assertIn("上一句", self.asked[0])                  # 前面幾句當前後文
        self.assertIn("寶成", self.asked[0])                    # 詞庫的詞
        self.assertIn("王小明", self.asked[0])                  # 這場會議資料裡的詞

    def test_a_new_name_is_asked_once_then_applied_everywhere_after_yes(self):
        self.line(1, "請布迪確認")
        self.answers = ['{"edits":[{"from":"布迪","to":"Budi","confidence":0.9}]}'] * 2
        self.fx.check(1)
        ev = self.sent()
        self.assertEqual(ev, [{"type": "pcg_fix_ask", "id": 1, "from": "布迪", "to": "Budi"}])
        self.fx.check(1)
        self.assertEqual(self.sent(), [])                       # 同一個詞不會問第二次
        self.fx.answer("布迪", "Budi", True, 1)                  # 同仁按「對」：問的那一句改掉
        ev = self.sent()
        self.assertEqual((ev[0]["type"], ev[0]["src_text"]), ("transcription_fix", "請 Budi 確認".replace(" ", "")))
        self.line(2, "布迪明天到")
        self.answers = ['{"edits":[{"from":"布迪","to":"Budi","confidence":0.2}]}']     # 之後不管把握多少都照改
        self.fx.check(2)
        self.assertEqual(self.sent()[0]["src_text"], "Budi明天到")
        self.assertIn("Budi", self.asked[-1])                   # 答應過的寫法也告訴大模型

    def test_undo_restores_the_line_and_stops_that_correction(self):
        self.line(1, "寶城的訂單", "pesanan")
        self.answers = ['{"edits":[{"from":"寶城","to":"寶成","confidence":0.9}]}'] * 2
        self.fx.check(1)
        self.sent()
        self.fx.answer("寶城", "寶成", False, 1)
        ev = self.sent()
        self.assertEqual((ev[0]["src_text"], ev[0]["dst_text"], ev[0]["edits"]), ("寶城的訂單", "pesanan", []))
        self.line(2, "寶城那邊")
        self.fx.check(2)
        self.assertEqual(self.sent(), [])                       # 改回去以後這個改法不再用
        self.fx.answer("", "寶成", True, 2)                      # 少了詞：不理
        self.fx.answer("寶城", "寶成", False, 99)                # 找不到那一句：只記下來
        self.assertEqual(self.sent(), [])

    def test_nothing_happens_when_the_answer_is_rubbish_or_nothing_matches(self):
        self.line(1, "今天開會")
        self.answers = ["我覺得沒問題", '{"edits":[{"from":"不在句子裡","to":"寶成","confidence":0.9}]}']
        self.fx.check(1)
        self.fx.check(1)
        self.assertEqual(self.sent(), [])

    def test_only_with_an_llm_and_when_it_turned_it_on(self):
        ev = {"type": "transcription", "id": 5, "src_lang": "中", "src_text": "寶城", "dst_lang": "ID", "dst_text": "x"}
        self.fx.on = False
        self.fx.feed(dict(ev))
        self.assertEqual(self.fx.lines, {})
        self.fx.on = True
        t._pcg_tr_note["tr"] = None                              # 本機模式：沒有大模型
        self.fx.feed(dict(ev))
        self.assertEqual(self.fx.lines, {})
        fresh = t._PcgLiveFix()                                  # 沒設定＝關
        old = t._config.get("pcg_simple")
        try:
            t._config["pcg_simple"] = {}
            self.assertFalse(fresh.enabled())
            fresh.on = None
            t._config["pcg_simple"] = {"live_fix": True}
            t._pcg_tr_note["tr"] = self._old[2] if isinstance(self._old[2], t.OllamaTranslator) else \
                t.OllamaTranslator("qwen", host="h", port=1, direction="zh2id", skip_check=True, server_type="openai")
            self.assertTrue(fresh.enabled())
        finally:
            if old is None:
                t._config.pop("pcg_simple", None)
            else:
                t._config["pcg_simple"] = old

    def test_feed_queues_lines_and_drops_old_ones_when_the_llm_is_slow(self):
        started = []
        self.fx._run = lambda: started.append(1)                 # 不真的跑背景工作
        self.fx.worker = types.SimpleNamespace(is_alive=lambda: True)
        for i in range(1, 10):
            self.fx.feed({"id": i, "src_lang": "中", "src_text": f"第{i}句", "dst_lang": "ID", "dst_text": "x"})
        self.assertEqual(self.fx.queue, [6, 7, 8, 9])            # 來不及檢查的舊句子丟掉
        self.assertEqual(len(self.fx.lines), 9)
        self.fx.feed({"id": None, "src_text": "沒有編號"})
        self.fx.feed({"id": 10, "src_text": "  "})
        self.assertEqual(len(self.fx.lines), 9)

    def test_other_languages_being_watched_are_translated_again(self):
        again = []
        t._pcg_extra.spread = again.append
        self.line(1, "寶城的訂單")
        self.fx.apply(1, [("寶城", "寶成")])
        self.assertEqual((again[0]["id"], again[0]["src_text"], again[0]["src_lang"]), (1, "寶成的訂單", "中"))


class EngineChannel(unittest.TestCase):
    """主程式的請求通道：直接問大模型（即時紀要）、同仁對「是不是 ○○」的回答；背景通道用另一個檔案"""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self._old = (t._PCG_SAY_FLAG, t._webui_queue, t._pcg_tr_note["tr"], t.call_ollama_raw, t._pcg_livefix)
        t._PCG_SAY_FLAG = os.path.join(self.dir, ".pcg_say")
        t._webui_queue = queue.Queue()

    def tearDown(self):
        t._PCG_SAY_FLAG, t._webui_queue, t._pcg_tr_note["tr"], t.call_ollama_raw, t._pcg_livefix = self._old

    def ask(self, r, path, **req):
        Path(path).write_text(json.dumps({"at": time.time(), **req}, ensure_ascii=False), encoding="utf-8")
        r.poll()
        try:
            return t._webui_queue.get_nowait()
        except queue.Empty:
            return None

    def test_llm_requests_go_to_the_running_model_through_the_background_file(self):
        bg = os.path.join(self.dir, ".pcg_bg")
        r = t._PcgReply(bg)
        t._pcg_tr_note["tr"] = None
        self.assertEqual(self.ask(r, bg, id=1, kind="llm", text="整理一下")["code"], "explain_local")
        t._pcg_tr_note["tr"] = t.OllamaTranslator("qwen", host="10.0.0.9", port=8000, direction="id2zh",
                                                  skip_check=True, server_type="openai")
        seen = []
        t.call_ollama_raw = lambda p, m, h, port, **kw: seen.append((p, m, h, port)) or '{"summary":"好"}'
        ev = self.ask(r, bg, id=2, kind="llm", text="x" * 30000)             # 提示很長也讀得完整
        self.assertEqual((ev["ok"], ev["text"]), (True, '{"summary":"好"}'))
        self.assertEqual((len(seen[0][0]), seen[0][1:]), (30000, ("qwen", "10.0.0.9", 8000)))
        self.assertEqual(self.ask(r, bg, id=3, kind="llm", text=" ")["code"], "explain_empty")
        self.assertIsNone(self.ask(t._PcgReply(), bg, id=4, kind="llm", text="另一個通道看不到"))
        self.assertEqual(os.path.basename(t._pcg_reply_bg.flag), reply.BG_FILE_NAME)

    def test_a_chinese_only_meeting_uses_the_configured_llm(self):
        """r35：大家都說中文的會議沒有翻譯器；IT 設的是伺服器模式時照設定檔連同一台大模型（紀要、改正才有得用）"""
        old = (t._config.get("pcg_simple"), t._config.get("llm_url"), dict(t._PCG_LLM_FB), t._detect_llm_server)
        seen = []
        try:
            t._pcg_tr_note["tr"] = None
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=False)
            t._config["pcg_simple"] = {"backend": "local", "llm_model": "qwen"}
            self.assertIsNone(t._pcg_llm_base())                    # 本機模式：沒有大模型
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=False)
            t._config["pcg_simple"] = {"backend": "server", "llm_model": "qwen"}
            t._config["llm_url"] = "https://ai.example.com/llm"
            t._detect_llm_server = lambda h, p: seen.append((h, p)) or None
            self.assertIsNone(t._pcg_llm_base())                    # 連不上
            self.assertIsNone(t._pcg_llm_base())
            self.assertEqual(seen, [("ai.example.com", 443)])       # 一分鐘內不重試
            t._PCG_LLM_FB["at"] = 0.0
            t._detect_llm_server = lambda h, p: "openai"
            base = t._pcg_llm_base()
            self.assertEqual((base.model, base.host, base.port, base.server_type), ("qwen", "ai.example.com", 443, "openai"))
            asked = []
            t.call_ollama_raw = lambda p, m, h, port, **kw: asked.append((m, h, port, kw.get("server_type"))) or "好"
            r = t._PcgReply()
            self.assertTrue(self.ask(r, t._PCG_SAY_FLAG, id=31, kind="llm", text="整理一下")["ok"])
            self.assertEqual(asked, [("qwen", "ai.example.com", 443, "openai")])
            fx = t._PcgLiveFix()
            fx.on = True
            self.assertTrue(fx.enabled())
            # 送字幕的那條路不等連線：還沒找過時先當作沒有，背景去找
            t._PCG_LLM_FB.update(at=0.0, base=None, busy=True)
            self.assertIsNone(t._pcg_llm_base(wait=False))
            # 本機的翻譯模型在用：不去連大模型
            t._pcg_tr_note["tr"] = object()
            self.assertIsNone(t._pcg_llm_base())
        finally:
            t._detect_llm_server = old[3]
            t._PCG_LLM_FB.clear()
            t._PCG_LLM_FB.update(old[2])
            for k, v in (("pcg_simple", old[0]), ("llm_url", old[1])):
                if v is None:
                    t._config.pop(k, None)
                else:
                    t._config[k] = v

    def test_a_fix_answer_reaches_the_corrector(self):
        got = []
        t._pcg_livefix = types.SimpleNamespace(answer=lambda *a: got.append(a))
        r = t._PcgReply()
        ev = self.ask(r, t._PCG_SAY_FLAG, id=5, kind="fix_answer", src="布迪", tgt="Budi", ok=True, line=7)
        self.assertEqual((ev["type"], ev["ok"]), ("pcg_reply", True))
        self.assertEqual(got, [("布迪", "Budi", True, 7)])


class EngineRecording(unittest.TestCase):
    """主程式：第一次寫入聲音時告訴 WebUI 錄音從什麼時候開始（只說一次），started 帶這一次執行的編號"""

    def test_the_first_audio_written_reports_where_and_when(self):
        import numpy as np
        d = tempfile.mkdtemp()
        old = (t.RECORDING_DIR, t._webui_queue, t._pcg_reply)
        t.RECORDING_DIR, t._webui_queue = os.path.join(d, "recordings"), queue.Queue()
        t._pcg_reply = types.SimpleNamespace(start=lambda: None)
        try:
            rec = t._AudioRecorder(16000, 1, fmt="wav", mode="id2zh")
            self.assertTrue(t._webui_queue.empty())                 # 還沒有聲音：不說
            before = time.time()
            rec.write(np.zeros(1600, dtype=np.float32))
            rec.write_raw(np.zeros(1600, dtype=np.float32))
            got = []
            while not t._webui_queue.empty():
                got.append(t._webui_queue.get_nowait())
            marks = [e for e in got if e["type"] == "pcg_rec"]
            self.assertEqual(len(marks), 1)
            self.assertEqual(marks[0]["run"], os.getpid())
            self.assertTrue(before <= marks[0]["t0"] <= time.time())
            self.assertTrue(marks[0]["path"].endswith(os.path.basename(rec.path)))
            self.assertNotIn("\\", marks[0]["path"])
            t._webui_send({"type": "started", "mode": "id2zh"})
            self.assertEqual(t._webui_queue.get_nowait()["run"], os.getpid())
            rec._f.close()
        finally:
            t.RECORDING_DIR, t._webui_queue, t._pcg_reply = old


class Desk(unittest.TestCase):
    def test_two_channels_do_not_take_each_others_answers(self):
        d = tempfile.mkdtemp()
        a = reply.Desk(d)
        b = reply.Desk(d, reply.BG_FILE_NAME, first=2_000_000_000)
        self.assertNotEqual(a.flag, b.flag)

        async def go():
            task = asyncio.create_task(b.ask("提示", "", "", timeout=5, kind="llm", extra={"model": "m"}))
            await asyncio.sleep(0.05)
            req = json.loads(b.flag.read_text(encoding="utf-8"))
            self.assertEqual((req["kind"], req["text"], req["model"]), ("llm", "提示", "m"))
            self.assertGreaterEqual(req["id"], 2_000_000_000)
            line = json.dumps({"type": "pcg_reply", "id": req["id"], "ok": True, "text": "好"})
            self.assertTrue(a.on_event(line))           # 另一個通道：是回覆（不轉給看字幕的人），但不是它在等的
            self.assertFalse(task.done())
            self.assertTrue(b.on_event(line))
            return await task
        self.assertEqual(asyncio.run(go())["text"], "好")


class Notes(unittest.TestCase):
    LINES = [{"k": "s", "id": 3, "ts": "10:00:05", "src_tag": "ID", "src": "Pesanan dikirim Jumat", "dst_tag": "中",
              "dst": "訂單星期五出貨"},
             {"k": "s", "id": 4, "ts": "10:00:20", "src_tag": "中", "src": "好，王小明負責確認", "dst_tag": "ID",
              "dst": "Baik, Wang yang konfirmasi"}]

    def test_due_waits_for_enough_new_lines_or_enough_time(self):
        self.assertFalse(ln.due(0, 999))
        self.assertFalse(ln.due(10, 10))
        self.assertTrue(ln.due(ln.MIN_NEW, ln.MIN_GAP))
        self.assertFalse(ln.due(1, ln.MIN_GAP))
        self.assertTrue(ln.due(1, ln.MAX_GAP))

    def test_the_prompt_numbers_the_lines_in_the_notes_language(self):
        p = ln.prompt({"summary": "先談了交期", "decisions": [{"text": "週五出貨"}]}, self.LINES, "zh", "與會者：王小明")
        for part in ("#3 [10:00:05] 訂單星期五出貨", "#4 [10:00:20] 好，王小明負責確認", "先談了交期", "週五出貨",
                     "繁體中文", "與會者：王小明", '"todos"'):
            self.assertIn(part, p)
        self.assertNotIn("Pesanan", p)                          # 有中文的版本就不放印尼文
        self.assertIn("Bahasa Indonesia", ln.prompt({}, self.LINES, "id"))
        self.assertIn("#3 [10:00:05] Pesanan dikirim Jumat", ln.prompt({}, self.LINES, "id"))

    def test_parse_and_merge_keep_old_items_and_drop_made_up_line_numbers(self):
        got = ln.parse('<think>…</think>```json\n{"summary":"訂單星期五出貨。","topics":[{"title":"交期","at":"#3"}],'
                       '"decisions":["星期五出貨"],"todos":[{"text":"確認出貨","who":"王小明","at":99}]}\n```')
        self.assertEqual(got["topics"], [{"text": "交期", "at": 3}])
        self.assertEqual(got["decisions"], [{"text": "星期五出貨", "at": None}])
        prev = {"summary": "舊的", "decisions": [{"text": "星期五出貨", "at": 1}], "todos": [{"text": "寄報價", "at": 2}]}
        out = ln.merge(prev, got, 4, "zh", now=100.0, valid={3, 4})
        self.assertEqual((out["summary"], out["upto"], out["t"], out["lang"]), ("訂單星期五出貨。", 4, 100.0, "zh"))
        self.assertEqual(out["decisions"], [{"text": "星期五出貨", "at": 1}])            # 一樣的不重複
        self.assertEqual(out["todos"], [{"text": "寄報價", "at": 2}, {"text": "確認出貨", "at": None, "who": "王小明"}])
        self.assertIsNone(ln.parse("好的"))
        self.assertIsNone(ln.parse('{"summary":"","topics":[]}'))
        self.assertIsNone(ln.parse("[1,2]"))
        self.assertEqual(ln.merge({"summary": "留著"}, {"summary": ""}, 5)["summary"], "留著")

    def test_simplified_chinese_in_the_notes_becomes_traditional(self):
        """中文的即時紀要：大模型寫的簡體轉成台灣繁體（2026-12-12 實測 Groq 的 Qwen：摘要後半段是簡體）"""
        got = ln.parse('{"summary":"於下週一起從夜班調兩人至包裝站以应对八千双订单产能需求，周六加班事宜留待下次会议决定。",'
                       '"topics":[{"title":"仓库系统故障","at":3}],"decisions":[{"text":"从夜班调两个人到包装站","at":4}],'
                       '"todos":[{"text":"统筹客户稽核准备并于下周会议报告","who":"小陈","at":5}]}')
        out = ln.to_traditional(got)
        self.assertEqual(out["summary"], "於下週一起從夜班調兩人至包裝站以應對八千雙訂單產能需求，週六加班事宜留待下次會議決定。")
        self.assertEqual(out["topics"][0], {"text": "倉庫系統故障", "at": 3})
        self.assertEqual(out["decisions"][0]["text"], "從夜班調兩個人到包裝站")
        self.assertEqual(out["todos"][0], {"text": "統籌客戶稽核準備並於下週會議報告", "at": 5, "who": "小陳"})
        self.assertEqual(got["todos"][0]["who"], "小陈")                    # 傳進來的那一份不動
        # 本來就是繁體的不能被改壞（s2twp 會把「干擾」轉成「幹擾」）；英文、數字、料號照舊
        same = {"summary": "膠水溫度太高會干擾良率，PO-12345 星期五出貨 500 雙。", "topics": [], "todos": [],
                "decisions": [{"text": "若干訂單往後排", "at": None}]}
        self.assertEqual(ln.to_traditional(same), same)
        self.assertIsNone(ln.to_traditional(None))
        # 只有中文的紀要才轉：設定頁的大模型回的是印尼文時不經過這裡
        src = (ROOT / "group" / "simple_routes.py").read_text(encoding="utf-8")
        self.assertIn('if got is not None and lang == "zh":', src)
        self.assertIn("livenotes.to_traditional, got", src)

    def test_to_text_goes_at_the_end_of_the_transcript(self):
        text = ln.to_text({"summary": "訂單星期五出貨。", "lang": "zh", "todos": [{"text": "確認出貨", "who": "王小明"}],
                           "decisions": [], "topics": [{"text": "交期"}]})
        for part in ("即時紀要", "訂單星期五出貨。", "- 確認出貨（王小明）", "- 交期"):
            self.assertIn(part, text)
        self.assertNotIn("決定的事", text)
        self.assertEqual(ln.to_text({}), "")
        self.assertIn("To-dos", ln.to_text({"todos": [{"text": "x"}], "lang": "en"}))


def ev(**kw):
    return json.dumps({"type": "transcription", **kw}, ensure_ascii=False)


class Transcript(unittest.TestCase):
    """逐字稿記下改正、錄音位置與即時紀要"""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.r = tr.Recorder(self.base)
        self.r.on_event(json.dumps({"type": "started", "mode": "id2zh", "run": 111}))

    def rec(self, name="錄音_20261129_100000.wav", t0=None, run=111):
        (self.base / "recordings").mkdir(exist_ok=True)
        (self.base / "recordings" / name).write_bytes(b"RIFF" + bytes(range(256)) * 4)
        return self.r.on_event(json.dumps({"type": "pcg_rec", "t0": t0 or time.time() - 60, "path": "recordings/" + name,
                                           "run": run}))

    def test_a_recording_that_starts_before_the_session_is_attached_to_the_right_one(self):
        """主程式常常先開始錄音、後送 started：等這一場開始再記；上一次執行留下來的不可以記到這一場"""
        self.r.on_event(ev(id=1, source="main", src_lang="中", src_text="上一場"))
        old = self.r.sid
        self.assertTrue(self.rec("錄音_下一場.wav", run=222))          # 新的一次執行：started 還沒到
        self.assertEqual(self.r.detail(old)["recs"], [])               # 沒有記到上一場
        time.sleep(1.1)                                                # 場次編號到秒
        self.r.on_event(json.dumps({"type": "started", "mode": "id2zh", "run": 222}))
        self.r.on_event(ev(id=1, source="main", src_lang="中", src_text="這一場"))
        self.assertEqual(self.r.detail(self.r.sid)["recs"], [{"n": 0, "ok": True, "name": "錄音_下一場.wav"}])
        self.rec("錄音_別人的.wav", run=333)                           # 對不上的：留著等，不記
        self.assertEqual(len(self.r.detail(self.r.sid)["recs"]), 1)
        self.assertTrue(self.rec("錄音_麥克風.wav", run=222))          # 同一次執行後來才開始的（雙向的另一路）
        self.assertEqual(len(self.r.detail(self.r.sid)["recs"]), 2)

    def test_a_correction_replaces_the_line_and_undo_restores_it(self):
        self.r.on_event(ev(id=1, source="main", src_lang="中", src_text="寶城的訂單", dst_lang="ID", dst_text="pesanan A"))
        self.r.on_event(json.dumps({"type": "transcription_fix", "id": 1, "src_text": "寶成的訂單", "dst_text": "pesanan B",
                                    "orig_src": "寶城的訂單", "edits": [{"from": "寶城", "to": "寶成"}]}))
        text = self.r.text(self.r.sid)
        self.assertIn("[中] 寶成的訂單", text)
        self.assertIn("[ID] pesanan B", text)
        self.assertNotIn("寶城", text)
        d = self.r.detail(self.r.sid)
        self.assertEqual(d["lines"][0]["fixed"], {"orig": "寶城的訂單", "edits": [{"from": "寶城", "to": "寶成"}]})
        self.r.on_event(json.dumps({"type": "transcription_fix", "id": 1, "src_text": "寶城的訂單", "dst_text": "pesanan A",
                                    "orig_src": "寶城的訂單", "edits": []}))
        self.assertIn("[中] 寶城的訂單", self.r.text(self.r.sid))
        self.assertNotIn("fixed", self.r.detail(self.r.sid)["lines"][0])
        self.r.on_event(json.dumps({"type": "transcription_fix", "id": 99, "src_text": "找不到的句子", "edits": []}))
        self.assertEqual(len(self.r.detail(self.r.sid)["lines"]), 1)

    def test_recording_position_is_estimated_from_when_the_line_arrived(self):
        self.assertEqual(tr.speech_len("一二三四五六七八"), 2.0)
        self.assertEqual(tr.speech_len("x"), 1.0)
        self.assertEqual(tr.speech_len("字" * 200), 15.0)
        line = {"t": 1100.0, "lag": 2.5, "src": "一二三四五六七八"}
        self.assertEqual(tr.offset(line, 1000.0), 100 - 2.5 - 2.0 - tr.LEAD)
        self.assertEqual(tr.offset({"t": 1001.0, "src": "好"}, 1000.0), 0.0)            # 不會是負的
        self.assertIsNone(tr.offset(line, None))
        self.assertEqual(tr.pick_rec([{"path": "a_系統音訊.wav"}, {"path": "a_麥克風.wav"}], "mic"), 1)
        self.assertEqual(tr.pick_rec([{"path": "a_系統音訊.wav"}, {"path": "a_麥克風.wav"}], "loopback"), 0)
        self.assertEqual(tr.pick_rec([{"path": "a.wav"}], "mic"), 0)
        self.assertIsNone(tr.pick_rec([], "main"))

    def test_the_recording_event_is_kept_private_and_lines_get_a_position(self):
        self.assertTrue(self.rec())                              # 檔案路徑不轉給看字幕的人
        self.assertFalse(self.r.on_event(ev(id=1, source="main", src_lang="ID", src_text="Selamat pagi", dst_lang="中",
                                            dst_text="早安", asr_time=0.8, translate_time=0.4)))
        self.r.typed("zh", "id", "請再說一次", "Tolong ulangi")
        d = self.r.detail(self.r.sid)
        self.assertEqual(d["recs"], [{"n": 0, "ok": True, "name": "錄音_20261129_100000.wav"}])
        self.assertEqual(d["lines"][0]["rec"], 0)
        self.assertTrue(50 < d["lines"][0]["off"] < 60)
        self.assertNotIn("off", d["lines"][1])                   # 打字的句子沒有聲音
        self.assertEqual([v["lang"] for v in d["lines"][0]["v"]], ["id", "zh"])
        self.assertTrue(self.r.sessions()[0]["rec"])
        self.assertEqual(self.r.rec_path(self.r.sid, 0).name, "錄音_20261129_100000.wav")
        self.assertIsNone(self.r.rec_path(self.r.sid, 1))
        self.assertIsNone(self.r.rec_path(self.r.sid, "x"))
        self.assertIsNone(self.r.rec_path("../x", 0))

    def test_after_conversion_the_mp3_is_found_and_other_folders_are_refused(self):
        self.rec()
        wav = self.base / "recordings" / "錄音_20261129_100000.wav"
        wav.rename(wav.with_suffix(".mp3"))                      # 錄完主程式會轉檔
        self.assertEqual(self.r.rec_path(self.r.sid, 0).suffix, ".mp3")
        wav.with_suffix(".mp3").unlink()
        self.r.on_event(ev(id=1, source="main", src_lang="中", src_text="好"))
        d = self.r.detail(self.r.sid)
        self.assertEqual(d["recs"], [{"n": 0, "ok": False, "name": ""}])               # 檔案不在了
        self.assertNotIn("off", d["lines"][0])
        (self.base / "secret.wav").write_bytes(b"x")
        self.r.on_event(json.dumps({"type": "pcg_rec", "t0": 1.0, "path": "secret.wav", "run": 111}))
        self.r.on_event(json.dumps({"type": "pcg_rec", "t0": 1.0, "path": "recordings/../secret.wav", "run": 111}))
        self.assertIsNone(self.r.rec_path(self.r.sid, 1))        # 只認 recordings 資料夾裡的
        self.assertIsNone(self.r.rec_path(self.r.sid, 2))

    def test_notes_are_kept_with_the_session_and_follow_the_download(self):
        self.r.on_event(ev(id=1, source="main", src_lang="ID", src_text="Pesanan", dst_lang="中", dst_text="訂單"))
        self.assertIsNone(self.r.notes())
        self.r.set_notes({"summary": "第一版", "lang": "zh", "upto": 1})
        self.r.set_notes({"summary": "談到訂單。", "lang": "zh", "upto": 1, "todos": [{"text": "確認出貨"}]})
        self.assertEqual(self.r.notes()["summary"], "談到訂單。")
        self.assertTrue(self.r.sessions()[0]["notes"])
        self.assertNotIn("即時紀要", self.r.text(self.r.sid))                   # 交給大模型整理會議紀錄的那一份不帶
        full = self.r.text(self.r.sid, notes=True)
        self.assertTrue(full.index("[中] 訂單") < full.index("即時紀要") < full.index("- 確認出貨"))
        self.assertEqual(self.r.detail(self.r.sid)["notes"]["summary"], "談到訂單。")
        header, lines = self.r.current()
        self.assertEqual((header["mode"], len(lines)), ("id2zh", 1))
        again = tr.Recorder(self.base)                           # 程式重開：沒有進行中的場次
        self.assertEqual(again.current(), (None, []))
        self.assertIsNone(again.notes())
        self.assertEqual(again.notes(self.r.sid)["summary"], "談到訂單。")


class Ranges(unittest.TestCase):
    """錄音回放要跳到中間：瀏覽器只要其中一段"""

    def test_parse_range(self):
        P = simple_routes.parse_range
        self.assertIsNone(P(None, 100))
        self.assertEqual(P("bytes=0-", 100), (0, 99))
        self.assertEqual(P("bytes=10-19", 100), (10, 19))
        self.assertEqual(P("bytes=90-500", 100), (90, 99))
        self.assertEqual(P("bytes=-10", 100), (90, 99))
        for bad in ("bytes=100-", "bytes=5-2", "bytes=-", "items=0-1", "bytes=0-1,5-6", "bytes=-0"):
            self.assertIs(P(bad, 100), False, bad)
        self.assertIs(P("bytes=0-", 0), False)


if __name__ == "__main__":
    unittest.main()
