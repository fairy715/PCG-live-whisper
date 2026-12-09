"""集團版 r39：靈咕（Lingu）的圖——頁面用到的圖都要在、路由只給 lingu-*.png、不需要密碼。

執行（在專案根目錄）：
    python3 -m unittest group/tests/test_lingu.py -v
"""
import json
import re
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for _name in ("ctranslate2", "sentencepiece"):
    sys.modules.setdefault(_name, types.ModuleType(_name))
sys.argv = [sys.argv[0]]

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from group import simple_routes  # noqa: E402

PAGES = ("simple.html", "live.html", "admin.html", "transcript.html")


class Lingu(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, ignore_errors=True)
        cfg = self.base / "config.json"
        cfg.write_text(json.dumps({"pcg_simple": {"password_hash": "h:staff"}}), encoding="utf-8")
        app = FastAPI()
        simple_routes.register(app, self.base, lambda r: False, lambda p: "h:" + p, lambda p, h: "h:" + p == h,
                               cfg, lambda c: cfg.write_text(json.dumps(c), encoding="utf-8"),
                               start_live=lambda b: None, live_running=lambda: False, live_args=lambda: None)
        self.c = TestClient(app)

    def test_pages_only_use_images_that_exist(self):
        used = set()
        for page in PAGES:
            html = (ROOT / "group" / page).read_text(encoding="utf-8")
            names = re.findall(r"/simple/lingu/([A-Za-z0-9.-]+)", html)
            self.assertTrue(names, f"{page} 沒有用到靈咕的圖（至少要有分頁圖示）")
            self.assertNotIn('href="/favicon.png"', html, f"{page} 的分頁圖示還是原作者的")
            used.update(names)
        for name in used:
            self.assertTrue((ROOT / "group" / "lingu" / name).is_file(), f"group/lingu/{name} 不存在")

    def test_route_serves_png_without_password(self):
        r = self.c.get("/simple/lingu/lingu-icon.png")          # 不是本機、沒帶密碼也拿得到（跟分頁圖示一樣是公開的圖）
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "image/png")
        self.assertTrue(r.content.startswith(b"\x89PNG"))

    def test_route_only_serves_lingu_png(self):
        for name in ("lingu.ico", "nothing.png", "lingu-nope.png", "..%2Fsimple.html", "lingu-..%2Fx.png"):
            self.assertEqual(self.c.get("/simple/lingu/" + name).status_code, 404, name)

    def test_installer_uses_lingu_icon_and_removes_old_shortcuts(self):
        iss = (ROOT / "group" / "windows" / "PCG-Setup.iss").read_text(encoding="utf-8-sig")
        self.assertIn(r"SetupIconFile=..\lingu\lingu.ico", iss)
        self.assertTrue((ROOT / "group" / "lingu" / "lingu.ico").is_file())
        for f in re.findall(r"wizard\\([a-z0-9-]+\.bmp)", iss):
            self.assertTrue((ROOT / "group" / "windows" / "wizard" / f).is_file(), f)
        for old in ("PCG 會議翻譯", "PCG Meeting Translator", "Penerjemah Rapat PCG", "Phiên dịch cuộc họp PCG",
                    "PCG मीटिंग अनुवादक"):                        # 改名後舊捷徑要刪掉，不然桌面會有兩個圖示
            for where in ("autodesktop", "autoprograms"):
                self.assertIn(f'Type: files; Name: "{{{where}}}\\{old}.lnk"', iss)
        self.assertIn("AppId=PCG-live-whisper", iss)             # AppId 不能改：改了更新會變成另外裝一份
        self.assertIn("OutputBaseFilename=PCG-Update-", iss)     # 檔名不能改：已安裝的電腦靠這個檔名找更新


if __name__ == "__main__":
    unittest.main()
