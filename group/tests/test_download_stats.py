"""下載統計（group/download_stats.py）：檔名分類、加總、表格"""
import io
import json
import unittest
from pathlib import Path

from group import download_stats as ds

ROOT = Path(__file__).resolve().parents[2]


def rel(tag, date, assets, draft=False):
    return {"tag_name": tag, "published_at": date + "T01:02:03Z", "draft": draft,
            "assets": [{"name": n, "download_count": c} for n, c in assets]}


SAMPLE = [
    rel("v2026.12.9.r39", "2026-12-09", [("PCG-Meeting-Translator-Setup-2026.12.9.r39.exe", 2),
                                          ("PCG-Update-2026.12.9.r39.exe", 3),
                                          ("PCG-Update-2026.12.9.r39.exe.sha256", 9), ("whats-new.json", 15)]),
    rel("v0.9.0", "2026-12-10", [("PCG-Meeting-Translator-Setup-0.9.0.exe", 4), ("PCG-Update-0.9.0.exe", 1),
                                  ("whats-new.json", 0)]),
    rel("gpu-pack-v1", "2026-08-01", [("PCG-GPU-Pack-cuda12-v1.exe", 5), ("PCG-GPU-Pack-cuda12-v1.exe.sha256", 7)]),
    rel("models-v1", "2026-07-01", [("whisper-base.zip", 6), ("madlad400-3b.zip.001", 2), ("madlad400-3b.zip.002", 2),
                                     ("catalog.json", 99)]),
    rel("deps-ffmpeg", "2026-06-01", [("ffmpeg-master-latest-win64-lgpl-shared.zip", 50)]),
    rel("v9.9.9", "2026-12-11", [("PCG-Meeting-Translator-Setup-9.9.9.exe", 100)], draft=True),
]


class Classify(unittest.TestCase):
    def test_kinds(self):
        for name, want in [("PCG-Meeting-Translator-Setup-2026.12.9.r39.exe", "full"),
                           ("PCG-Meeting-Translator-Setup-0.9.0.exe", "full"),
                           ("PCG-Update-0.10.0.exe", "patch"), ("PCG-Update-2026.7.1.r3.exe", "patch"),
                           ("PCG-Update-0.9.0.exe.sha256", None), ("PCG-GPU-Pack-cuda12-v1.exe", "gpu"),
                           ("whats-new.json", "whats"), ("whisper-base.zip", "model"),
                           ("madlad400-3b.zip.002", "model"), ("catalog.json", None),
                           ("ffmpeg-master-latest-win64-lgpl-shared.zip", None), ("", None), (None, None)]:
            self.assertEqual(ds.classify(name), want, name)


class Summarize(unittest.TestCase):
    def test_totals_and_order(self):
        s = ds.summarize(SAMPLE)
        self.assertEqual([v["tag"] for v in s["versions"]], ["v0.9.0", "v2026.12.9.r39"])   # 新到舊；草稿不算
        self.assertEqual(s["versions"][1], {"tag": "v2026.12.9.r39", "date": "2026-12-09",
                                             "full": 2, "patch": 3, "whats": 15})
        self.assertEqual(s["total"], {"full": 6, "patch": 4, "gpu": 5})                     # .sha256 不算
        self.assertEqual(s["extras"], [{"name": "PCG-GPU-Pack-cuda12-v1.exe", "kind": "gpu", "n": 5},
                                       {"name": "whisper-base", "kind": "model", "n": 6},
                                       {"name": "madlad400-3b", "kind": "model", "n": 2}])   # 分塊的只算第一塊

    def test_bad_input_does_not_crash(self):
        self.assertEqual(ds.summarize(None)["versions"], [])
        s = ds.summarize(["x", {"tag_name": "v1.0.0", "assets": [{"name": "PCG-Update-1.0.0.exe",
                                                                  "download_count": "abc"}, {}]}])
        self.assertEqual(s["versions"][0]["patch"], 0)


class Markdown(unittest.TestCase):
    def test_table(self):
        md = ds.markdown(ds.summarize(SAMPLE), "2026-12-10")
        self.assertIn("# 靈咕會議翻譯：下載統計（2026-12-10）", md)
        self.assertIn("完整安裝檔一共被下載 **6** 次，小更新包 **4** 次，顯示卡加速包 **5** 次", md)
        self.assertIn("| v0.9.0 | 2026-12-10 | 4 | 1 | — |", md)
        self.assertIn("| v2026.12.9.r39 | 2026-12-09 | 2 | 3 | 15 |", md)
        self.assertIn("不是安裝台數", md)
        self.assertIn("| whisper-base | 模型包 | 6 |", md)

    def test_empty(self):
        self.assertIn("還沒有發布過", ds.markdown(ds.summarize([])))


class Fetch(unittest.TestCase):
    def test_pages_and_token(self):
        seen = []

        class Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=0):
            seen.append((req.full_url, req.get_header("Authorization")))
            page = int(req.full_url.rsplit("=", 1)[1])
            return Resp(json.dumps([{"tag_name": f"v{page}.{i}.0"} for i in range(100 if page == 1 else 3)]).encode())

        out = ds.fetch("a/b", "tok", opener=opener)
        self.assertEqual(len(out), 103)
        self.assertEqual(seen, [("https://api.github.com/repos/a/b/releases?per_page=100&page=1", "Bearer tok"),
                                ("https://api.github.com/repos/a/b/releases?per_page=100&page=2", "Bearer tok")])


class Workflow(unittest.TestCase):
    def test_workflow_is_manual_and_read_only(self):
        y = (ROOT / ".github/workflows/download-stats.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", y)
        self.assertIn("contents: read", y)
        self.assertIn("python -m group.download_stats", y)
        self.assertIn("GITHUB_STEP_SUMMARY", y)
        self.assertNotIn("schedule:", y)


if __name__ == "__main__":
    unittest.main()
