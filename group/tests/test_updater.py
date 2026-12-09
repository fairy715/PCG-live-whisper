"""一鍵更新（updater.py 與 /api/simple/update）的檢查。不連網：GitHub 回應與啟動安裝程式都用假的。"""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from group import updater  # noqa: E402

PATCH = b"MZ fake patch"
SHA = hashlib.sha256(PATCH).hexdigest()


def gh_release(ver, patch=True, digest=True, url=None):
    assets = [{"name": f"PCG-Meeting-Translator-Setup-{ver}.exe",
               "browser_download_url": f"{updater.GITHUB_DL_PREFIX}v{ver}/PCG-Meeting-Translator-Setup-{ver}.exe"}]
    if patch:
        assets.append({"name": f"PCG-Update-{ver}.exe", "size": len(PATCH),
                       "browser_download_url": url or f"{updater.GITHUB_DL_PREFIX}v{ver}/PCG-Update-{ver}.exe",
                       "digest": f"sha256:{SHA}" if digest else None})
    return {"tag_name": f"v{ver}", "html_url": "https://github.com/x", "assets": assets}


class Updater(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_versions(self):
        self.assertEqual(updater.parse_ver("v2026.11.5.r7"), (0, 2026, 11, 5, 7))
        self.assertIsNone(updater.parse_ver("dev"))
        self.assertGreater(updater.parse_ver("2026.11.5.r10"), updater.parse_ver("2026.11.5.r9"))

    def test_new_style_versions(self):
        """r39：先認得之後要換的「1.0.0」寫法，下一版才能真的換（裝好的電腦看不懂就收不到更新）"""
        self.assertEqual(updater.parse_ver("v1.2.3"), (1, 1, 2, 3, 0))
        self.assertGreater(updater.parse_ver("1.0.0"), updater.parse_ver("2026.12.9.r39"))      # 新寫法一定比舊寫法新
        self.assertGreater(updater.parse_ver("1.0.10"), updater.parse_ver("1.0.9"))
        self.assertGreater(updater.parse_ver("1.1.0"), updater.parse_ver("1.0.10"))
        self.assertGreater(updater.parse_ver("2.0.0"), updater.parse_ver("1.9.9"))
        for bad in ("0.0.0", "1.0", "1.0.0.0", "2026.12.9", "1.0.0-beta", "1.0.x", "", None):   # 2026.12.9 少了 .rN：不能被當成新寫法
            self.assertIsNone(updater.parse_ver(bad), bad)
        # 舊版本號的電腦看得到新寫法的發布（GitHub 與共用資料夾），小更新包照樣比對指紋
        r = updater.check("2026.12.9.r39", github_fetch=lambda u: gh_release("1.0.0"))
        self.assertEqual((r["available"], r["latest"]["version"], r["latest"]["kind"], r["latest"]["sha256"]), (True, "1.0.0", "patch", SHA))
        self.assertFalse(updater.check("1.0.0", github_fetch=lambda u: gh_release("1.0.0"))["available"])
        self.assertFalse(updater.check("1.0.0", github_fetch=lambda u: gh_release("2026.12.9.r39"))["available"])   # 不會退回舊版
        self.assertTrue(updater.check("1.0.0", github_fetch=lambda u: gh_release("1.0.1"))["available"])
        share = self.tmp / "share2"
        share.mkdir()
        for v in ("2026.12.9.r39", "1.0.0"):
            (share / f"PCG-Update-{v}.exe").write_bytes(PATCH)
            (share / f"PCG-Update-{v}.exe.sha256").write_text(SHA + f"  PCG-Update-{v}.exe\n")
        (share / "PCG-Update-1.0.0.whats-new.json").write_text(json.dumps({"version": "1.0.0", "zh": ["正式版"]}), encoding="utf-8")
        r = updater.check("2026.12.8.r38", share=str(share), use_github=False)
        self.assertEqual((r["latest"]["version"], r["latest"]["kind"], r["latest"]["highlights"]), ("1.0.0", "patch", {"zh": ["正式版"]}))
        self.assertEqual(updater.download(r["latest"], self.tmp / "dl9").name, "PCG-Update-1.0.0.exe")

    def test_github(self):
        r = updater.check("2026.11.5.r6", github_fetch=lambda u: gh_release("2026.11.5.r7"))
        self.assertTrue(r["available"])
        self.assertEqual((r["latest"]["kind"], r["latest"]["sha256"]), ("patch", SHA))
        # 已經最新、dev 版、只有完整安裝檔、沒有指紋、網址不是這個 repo、連不上
        self.assertFalse(updater.check("2026.11.5.r7", github_fetch=lambda u: gh_release("2026.11.5.r7"))["available"])
        self.assertFalse(updater.check("dev", github_fetch=lambda u: gh_release("2026.11.5.r7"))["available"])
        self.assertEqual(updater.check("2026.11.5.r6", github_fetch=lambda u: gh_release("2026.11.5.r7", patch=False))
                         ["latest"]["kind"], "full")
        self.assertFalse(updater.check("2026.11.5.r6", github_fetch=lambda u: gh_release("2026.11.5.r7", digest=False))
                         ["available"])
        self.assertFalse(updater.check("2026.11.5.r6", github_fetch=lambda u: gh_release(
            "2026.11.5.r7", url="https://evil.example/PCG-Update-2026.11.5.r7.exe"))["available"])

        def down(u):
            raise OSError("offline")
        self.assertFalse(updater.check("2026.11.5.r6", github_fetch=down)["available"])

    def test_share_and_download(self):
        share = self.tmp / "share"
        share.mkdir()
        (share / "PCG-Update-2026.11.5.r8.exe").write_bytes(PATCH)
        (share / "PCG-Update-2026.11.5.r8.exe.sha256").write_text(SHA + "  PCG-Update-2026.11.5.r8.exe\n")
        (share / "PCG-Meeting-Translator-Setup-2026.11.5.r8.exe").write_bytes(b"full")
        (share / "readme.txt").write_text("x")
        r = updater.check("2026.11.5.r6", share=str(share), github_fetch=lambda u: gh_release("2026.11.5.r7"))
        self.assertEqual((r["latest"]["version"], r["latest"]["source"], r["latest"]["kind"]), ("2026.11.5.r8", "share", "patch"))
        exe = updater.download(r["latest"], self.tmp / "dl")
        self.assertEqual(exe.read_bytes(), PATCH)
        # 指紋不符：刪掉、不安裝
        (share / "PCG-Update-2026.11.5.r8.exe").write_bytes(b"tampered")
        with self.assertRaises(RuntimeError):
            updater.download(updater.from_share(str(share)), self.tmp / "dl2")
        self.assertFalse(any((self.tmp / "dl2").glob("*.exe")))
        # GitHub 下載：照 digest 比對
        latest = updater.check("2026.11.5.r6", github_fetch=lambda u: gh_release("2026.11.5.r7"))["latest"]
        exe = updater.download(latest, self.tmp / "dl3", opener=lambda u: io.BytesIO(PATCH))
        self.assertEqual(exe.name, "PCG-Update-2026.11.5.r7.exe")
        with self.assertRaises(RuntimeError):
            updater.download(latest, self.tmp / "dl4", opener=lambda u: io.BytesIO(b"other"))


if __name__ == "__main__":
    unittest.main()
