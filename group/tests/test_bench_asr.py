"""辨識模型比較（group/bench_asr.py）：文字整理、錯字率、聲音讀取、報表。資料集與模型在 GitHub 上跑，這裡不下載"""
import io
import sys
import unittest
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from group import bench_asr as b  # noqa: E402


class Text(unittest.TestCase):
    def test_chinese_is_compared_by_character_ignoring_script_and_punctuation(self):
        self.assertEqual(b.tokens("大家好，今天開會。", "zh"), b.tokens("大家好 今天开会", "zh"))
        self.assertEqual(len(b.tokens("今天開會", "zh")), 4)

    def test_other_languages_are_compared_by_word(self):
        self.assertEqual(b.tokens("Selamat pagi, semuanya!", "id"), ["selamat", "pagi", "semuanya"])
        self.assertEqual(b.tokens("Hôm nay chúng ta họp.", "vi"), ["hôm", "nay", "chúng", "ta", "họp"])
        self.assertEqual(len(b.tokens("आज हम बैठक करेंगे।", "hi")), 4)            # 母音記號留在詞裡，句號不算
        self.assertEqual(b.tokens("It's 1.8 percent", "en"), ["it's", "1", "8", "percent"])

    def test_mixed_chinese_english(self):
        self.assertEqual(b.tokens("先請 QC 報告 IPQC 的不良率", "zh-en"),
                         ["先", "请", "qc", "报", "告", "ipqc", "的", "不", "良", "率"])

    def test_spelled_out_abbreviations_are_one_word(self):
        self.assertEqual(b.tokens("我专业是 i s m information systems", "zh-en"), b.tokens("我專業是ISM Information Systems", "zh-en"))
        self.assertEqual(b.tokens("a b c", "en"), ["abc"])
        self.assertEqual(b.tokens("I am a student", "en"), ["i", "am", "a", "student"])       # 中間隔著別的詞：不併

    def test_error_rate(self):
        self.assertEqual(b.edit_distance(list("abc"), list("abc")), 0)
        self.assertEqual(b.edit_distance(list("abc"), list("axc")), 1)
        self.assertEqual(b.edit_distance(list("abc"), list("ac")), 1)
        self.assertEqual(b.edit_distance([], list("ab")), 2)
        rate, err, total = b.error_rate([("今天開會", "今天开会"), ("大家早安", "大家晚安")], "zh")
        self.assertEqual((rate, err, total), (12.5, 1, 8))
        rate, err, total = b.error_rate([("selamat pagi semuanya", "selamat pagi"), ("", "x")], "id")
        self.assertEqual((err, total), (1, 3))                                   # 沒有標準答案的那一句不算
        self.assertEqual(b.error_rate([], "id")[0], None)


class Audio(unittest.TestCase):
    def wav(self, sr, ch, seconds=0.5):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.sin(np.arange(int(sr * seconds) * ch) / 9.0) * 8000).astype("<i2").tobytes())
        return buf.getvalue()

    def test_wav_is_read_as_16k_mono(self):
        a = b.wav_to_16k(self.wav(16000, 1))
        self.assertEqual((a.dtype, len(a)), (np.float32, 8000))
        self.assertEqual(len(b.wav_to_16k(self.wav(48000, 2))), 8000)             # 重新取樣、兩聲道混成一聲道
        self.assertLessEqual(float(np.abs(a).max()), 1.0)


class Report(unittest.TestCase):
    def test_report_sorts_by_error_rate_and_lists_skipped(self):
        res = {"n": 2, "skipped": ["x 載入失敗"], "sets": {"id": {"count": 2, "seconds": 10.0, "rows": [
            {"id": "a", "name": "模型甲", "rate": 20.0, "err": 2, "total": 10, "rtf": 0.5},
            {"id": "b", "name": "模型乙", "rate": 5.0, "err": 1, "total": 20, "rtf": 1.5}]}, "vi": {"count": 0, "seconds": 0, "rows": []}}}
        md = b.report_md(res)
        self.assertLess(md.index("模型乙"), md.index("模型甲"))
        self.assertIn("沒有跑成的", md)
        self.assertNotIn("越南文", md)                                           # 沒有結果的語言不列

    def test_every_pack_model_exists_in_the_pack_builder(self):
        from group import build_model_packs as bp
        ids = {p["id"] for p in bp.PACKS}
        for m in b.MODELS:
            if m.get("pack"):
                self.assertIn(m["pack"], ids, m["id"])

    def test_candidates_run_only_when_named_and_say_where_they_come_from(self):
        """候選模型（還沒做成模型包）：平常「全部」不跑，--models 指名才跑；每一個都要寫來源與原版 Whisper"""
        cands = [m for m in b.MODELS if m.get("candidate") and not m.get("api")]
        self.assertTrue(cands)
        for m in cands:
            self.assertTrue(m["id"].startswith("cand-"), m["id"])      # 流程看到 cand- 才裝轉檔工具
            self.assertRegex(m["repo"], r"^[\w.-]+/[\w.-]+$")
            self.assertTrue(m["base"].startswith("openai/whisper-"))
            self.assertNotIn("pack", m)
        wf = (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "asr-benchmark.yml").read_text(encoding="utf-8")
        self.assertIn('case "$IN_MODELS" in *cand-*)', wf)

    def test_a_downloaded_repo_is_used_as_is_when_it_is_already_converted(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        self.assertIsNone(b.ct2_dir(root))                              # 只有原始權重：要自己轉
        (root / "model.safetensors").write_bytes(b"x")
        self.assertIsNone(b.ct2_dir(root))
        (root / "ct2" / "int8").mkdir(parents=True)
        (root / "ct2" / "int8" / "model.bin").write_bytes(b"x")
        (root / "ct2" / "model.bin").write_bytes(b"x")
        self.assertEqual(b.ct2_dir(root), root / "ct2")                 # 轉好的在子資料夾：取最上面那一層
        (root / "model.bin").write_bytes(b"x")
        self.assertEqual(b.ct2_dir(root), root)



class CloudApi(unittest.TestCase):
    """0.10.0：雲端的語音辨識（Google）也能一起比。這裡不連網路，送出去的那一段用替身"""

    def test_trace_lines_fold_repeats(self):
        lines = b.trace_lines([(0.1, "inputTranscription='訂單'"), (0.2, "modelTurn(聲音 960 字元）"),
                               (0.3, "modelTurn(聲音 1280 字元）"), (0.4, "modelTurn(聲音 640 字元）"),
                               (2.0, "turnComplete=true usageMetadata")])
        self.assertEqual(lines, ["  0.10s inputTranscription='訂單'", "  0.20s modelTurn(聲音 960 字元） ×3",
                                 "  2.00s turnComplete=true usageMetadata"])
        self.assertEqual(b.trace_lines([]), [])
        self.assertEqual(len(b.trace_lines([(i, f"a{'b' * i}") for i in range(60)], limit=5)), 6)

    def test_cloud_models_run_only_when_named_and_need_a_key(self):
        import os
        apis = [m for m in b.MODELS if m.get("api")]
        self.assertEqual({m["id"] for m in apis}, {"google-transcribe", "google-live-translate",
                                                   "google-live-translate-4", "google-transcribe-live"})
        for m in apis:
            self.assertTrue(m.get("candidate"), m["id"])                # 平常「全部」不跑：聲音會送到公司以外、要金鑰
            self.assertTrue(m["id"].startswith("google-"))
        old = os.environ.pop(b.API_KEY_ENV, None)
        try:
            with self.assertRaises(RuntimeError):
                b.open_model(apis[0], "x")
            os.environ[b.API_KEY_ENV] = "K"
            model, done = b.open_model(apis[0], "x")
            self.assertEqual(model.cfg, {"url": "https://generativelanguage.googleapis.com/v1beta",
                                         "model": "gemini-3.5-transcribe", "key": "K"})
        finally:
            os.environ.pop(b.API_KEY_ENV, None)
            if old is not None:
                os.environ[b.API_KEY_ENV] = old

    def test_api_model_retries_limits_and_counts_failures(self):
        import numpy as np
        from group import asr_api
        calls, slept = [], []
        script = [asr_api.ApiError(429, "quota", 7), {"text": " 你好 ", "translation": "Hello"},
                  asr_api.ApiError(401, "bad key")]

        def sender(cfg, wav, lang, prompt, timeout):
            calls.append((cfg["model"], lang, wav[:4]))
            r = script.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        m = b.ApiModel("gemini-3.5-live-translate-preview", "K", sender=sender, sleep=slept.append)
        audio = np.zeros(1600, np.float32)
        self.assertEqual(b.transcribe(m, audio, "zh-en"), "你好")        # 429：等伺服器說的秒數再送一次
        self.assertEqual(slept, [7.0])
        self.assertEqual(calls[-1], ("gemini-3.5-live-translate-preview", "zh", b"RIFF"))
        self.assertEqual(m.translations, ["Hello"])
        self.assertEqual(b.transcribe(m, audio, "zh"), "")               # 金鑰不對：不重試，記一筆
        self.assertEqual((m.failed, m.streak), (1, 1))
        self.assertIn("bad key", m.errors[0])
        m.streak = b.API_MAX_FAIL                                        # 連續失敗太多：不再送
        n = len(calls)
        self.assertEqual(b.transcribe(m, audio, "zh"), "")
        self.assertEqual((len(calls), m.failed), (n, 2))
        self.assertTrue(m.last_failed)

    def test_daily_quota_stops_at_once(self):
        """實測 2026-12-10：免費方案一天 25 次，用完以後原本每一句還等兩次 65 秒（40 句等了半小時）"""
        import numpy as np
        from group import asr_api
        calls, slept = [], []

        def sender(cfg, wav, lang, prompt, timeout):
            calls.append(lang)
            if len(calls) == 1:
                return {"text": "好"}
            raise asr_api.ApiError(429, "Rate limit exceeded (limit: 25 requests per day on Free Tier). Please retry in 22h", 79200)

        m = b.ApiModel("gemini-3.5-transcribe", "K", sender=sender, sleep=slept.append)
        audio = np.zeros(1600, np.float32)
        self.assertEqual((b.transcribe(m, audio, "zh"), m.last_failed), ("好", False))
        self.assertEqual((b.transcribe(m, audio, "zh"), m.last_failed), ("", True))
        self.assertEqual((b.transcribe(m, audio, "id"), m.last_failed), ("", True))     # 換語言也不再送
        self.assertEqual((len(calls), slept, m.failed), (2, [], 2))
        self.assertIn("per day", m.exhausted)

    def test_report_says_how_many_did_not_answer(self):
        res = {"n": 2, "skipped": [], "sets": {"zh": {"count": 2, "seconds": 10.0, "rows": [
            {"id": "google-transcribe", "name": "Google（API）", "rate": 50.0, "err": 5, "total": 10, "rtf": 0.2, "failed": 1},
            {"id": "w", "name": "Whisper", "rate": 10.0, "err": 1, "total": 10, "rtf": 1.5}]}}}
        md = b.report_md(res)
        self.assertIn("| Google（API）（1 句沒有回應，沒有算進去） | 50.0% |", md)
        self.assertIn("| Whisper | 10.0% |", md)
        self.assertIn("名稱有（API）的是雲端服務", md)

    def test_workflows_use_only_the_chosen_key(self):
        root = Path(__file__).resolve().parents[2] / ".github" / "workflows"
        asr = (root / "asr-benchmark.yml").read_text(encoding="utf-8")
        self.assertIn("PCG_BENCH_GOOGLE_KEY: ${{ secrets.LLM_BENCH_KEY_GEMINI }}", asr)
        self.assertIn('case "$IN_MODELS" in *google-*)', asr)
        llm = (root / "llm-benchmark.yml").read_text(encoding="utf-8")
        # 選 gemini 而那一把沒設定時，不可以退回另一家的金鑰（會把別家的金鑰送到 Google）
        self.assertNotIn("secrets.LLM_BENCH_KEY_GEMINI || secrets.LLM_BENCH_KEY }}", llm)
        self.assertIn("inputs.key != 'gemini' && secrets.LLM_BENCH_KEY || ''", llm)

if __name__ == "__main__":
    unittest.main()
