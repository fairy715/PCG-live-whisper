"""本機翻譯模型實測（group/bench_mt.py）：不下載模型，用假的翻譯器確認量測與報表"""
import unittest

from group import bench_llm, bench_mt


class Fake:
    def __init__(self, model, direction):
        self.model, self.direction = model, direction

    def translate(self, text):
        if self.model == "madlad" and "4500123456" in text:
            return "單號不見了"                       # 少了該留的字
        if self.model == "m2m100" and self.direction == "zh2id" and "92" in text:
            raise RuntimeError("壞掉")               # 一句壞掉不能讓整個實測停下來
        return f"[{self.direction}] {text}"


class BenchMt(unittest.TestCase):
    def test_every_sentence_goes_through_every_model(self):
        logs = []
        got = bench_mt.run(Fake, ["m2m100", "madlad"], ["id2zh", "zh2id"], log=logs.append)
        self.assertEqual([d["direction"] for d in got], ["id2zh", "zh2id"])
        for d in got:
            self.assertEqual(len(d["rows"]), len(bench_llm.SENTENCES))
            for r in d["rows"]:
                self.assertEqual(set(r["out"]), {"m2m100", "madlad"})
        zh2id = got[1]["rows"]
        self.assertTrue(any(r["out"]["m2m100"] == "" and "RuntimeError" in r["error"]["m2m100"] for r in zh2id))
        self.assertTrue(any("4500123456" in r["missing"].get("madlad", []) for r in zh2id))
        self.assertFalse(any("m2m100" in r["missing"] for r in zh2id))
        self.assertEqual(len(logs), 4)
        md = bench_mt.report({"date": "2026-12-12", "models": ["m2m100", "madlad"], "cpu": 4, "threads": [3, 1], "translate": got})
        for want in ("### id2zh", "### zh2id", "（少了 SAP、4500123456、20）", "（沒有譯文）RuntimeError", "11/12", "毫秒"):
            self.assertIn(want, md)


if __name__ == "__main__":
    unittest.main()
