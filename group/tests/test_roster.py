"""安裝名冊（group/roster.py，0.10.0）：寫自己那一個檔、讀整個資料夾、不相信資料夾裡的內容"""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from group import roster

T0 = 1796860800.0        # 2026-12-10 00:00:00 UTC


class Write(unittest.TestCase):
    def setUp(self):
        self.share = Path(tempfile.mkdtemp())

    def test_no_share_no_folder(self):
        self.assertEqual(roster.write("", "0.10.0"), "no_share")
        self.assertEqual(roster.write(str(self.share), "0.10.0"), "no_folder")
        self.assertEqual(list(self.share.iterdir()), [])                       # 不會自己建 roster 資料夾
        self.assertEqual(roster.write(str(self.share / "nope"), "0.10.0"), "no_folder")

    def test_writes_only_name_version_time(self):
        (self.share / "roster").mkdir()
        self.assertEqual(roster.write(str(self.share), "0.10.0", now=T0, raw="PC-0012"), "ok")
        files = sorted(p.name for p in (self.share / "roster").iterdir())
        self.assertEqual(files, ["PC-0012.json"])                              # 沒有留下暫存檔
        obj = json.loads((self.share / "roster" / "PC-0012.json").read_text(encoding="utf-8"))
        self.assertEqual(obj, {"v": 1, "computer": "PC-0012", "version": "0.10.0", "seen": "2026-12-10T00:00:00Z"})
        # 再寫一次＝蓋掉同一個檔
        self.assertEqual(roster.write(str(self.share), "0.10.1", now=T0 + 60, raw="PC-0012"), "ok")
        self.assertEqual(len(list((self.share / "roster").iterdir())), 1)

    def test_odd_computer_names_do_not_collide(self):
        a, b = roster.file_name("會議室一"), roster.file_name("會議室二")
        self.assertNotEqual(a, b)
        for n in (a, b, roster.file_name("x" * 200), roster.file_name("a b/..\\c"), roster.file_name("")):
            self.assertRegex(n, roster.NAME_RE)
        self.assertEqual(roster.file_name("PC_1-a"), "PC_1-a.json")

    @unittest.skipIf(os.name == "nt", "Windows 建立捷徑要系統管理員權限")
    def test_does_not_write_through_a_planted_link(self):
        d = self.share / "roster"
        d.mkdir()
        victim = self.share / "victim.txt"
        victim.write_text("keep", encoding="utf-8")
        os.symlink(str(victim), str(d / "PC-1.json"))
        self.assertEqual(roster.write(str(self.share), "0.10.0", raw="PC-1"), "ok")
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep")           # 沒有順著捷徑寫出去
        self.assertFalse((d / "PC-1.json").is_symlink())

    def test_unwritable_is_error_not_crash(self):
        (self.share / "roster").write_text("我是檔案不是資料夾", encoding="utf-8")
        self.assertEqual(roster.write(str(self.share), "0.10.0"), "no_folder")


class Read(unittest.TestCase):
    def setUp(self):
        self.share = Path(tempfile.mkdtemp())
        self.d = self.share / "roster"
        self.d.mkdir()

    def put(self, name, obj):
        (self.d / name).write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")

    def test_states(self):
        self.assertEqual(roster.read("")["state"], "no_share")
        self.assertEqual(roster.read(str(self.share / "x"))["state"], "no_folder")
        r = roster.read(str(self.share), "0.10.0")
        self.assertEqual((r["state"], r["rows"], r["count"]), ("ok", [], 0))

    def test_rows_behind_first(self):
        roster.write(str(self.share), "0.10.0", now=T0, raw="PC-B")
        roster.write(str(self.share), "2026.12.9.r39", now=T0 - 40 * 86400, raw="PC-C")
        roster.write(str(self.share), "0.9.0", now=T0 - 86400, raw="pc-a")
        roster.write(str(self.share), "dev", now=T0, raw="PC-D")
        r = roster.read(str(self.share), "0.10.0", now=T0 + 3600)
        self.assertEqual([(x["computer"], x["version"], x["behind"], x["days"], x["stale"]) for x in r["rows"]],
                         [("pc-a", "0.9.0", True, 1, False), ("PC-C", "2026.12.9.r39", True, 40, True),
                          ("PC-D", "dev", None, 0, False), ("PC-B", "0.10.0", False, 0, False)])
        self.assertEqual((r["count"], r["behind"], r["stale"]), (4, 2, 1))

    def test_untrusted_files(self):
        """別台電腦寫的檔案：太大、不是 JSON、檔名奇怪、欄位亂填 → 跳過或清掉，不會出錯"""
        self.put("big.json", json.dumps({"computer": "x" * 5000}))
        self.put("bad.json", "{不是 json")
        self.put("list.json", "[1,2]")
        self.put("note.txt", json.dumps({"computer": "T", "version": "0.10.0"}))
        self.put("a b.json", json.dumps({"computer": "S", "version": "0.10.0"}))
        self.put(".PC-1.abcd.tmp", "{}")
        self.put("evil.json", {"computer": "<img src=x onerror=alert(1)>\n\x00" + "A" * 200, "version": "999.0.0<script>",
                               "seen": "昨天", "extra": {"a": 1}})
        self.put("future.json", {"computer": "PC-F", "version": "0.10.0", "seen": "2099-01-01T00:00:00Z"})
        r = roster.read(str(self.share), "0.10.0", now=T0)
        got = {x["computer"]: x for x in r["rows"]}
        self.assertEqual(len(got), 2, got)
        evil = next(x for x in r["rows"] if x["computer"].startswith("<img"))
        self.assertLessEqual(len(evil["computer"]), 64)
        self.assertNotIn("\n", evil["computer"])
        self.assertNotIn("\x00", evil["computer"])
        self.assertEqual((evil["version"], evil["seen"], evil["days"], evil["behind"]), ("?", "", None, None))
        self.assertEqual(got["PC-F"]["days"], 0)                                 # 時間寫在未來：當成今天

    def test_latest_is_not_taken_from_files(self):
        """有人寫一個很大的版本號，不會讓別台看起來都沒更新"""
        self.put("liar.json", {"computer": "liar", "version": "99.0.0", "seen": "2026-12-10T00:00:00Z"})
        roster.write(str(self.share), "0.10.0", now=T0, raw="PC-1")
        r = roster.read(str(self.share), "0.10.0", now=T0)
        self.assertEqual({x["computer"]: x["behind"] for x in r["rows"]}, {"liar": False, "PC-1": False})

    def test_too_many_files(self):
        old = roster.MAX_FILES
        roster.MAX_FILES = 5
        try:
            for i in range(9):
                roster.write(str(self.share), "0.10.0", now=T0, raw=f"PC-{i}")
            r = roster.read(str(self.share), "0.10.0", now=T0)
            self.assertEqual((r["count"], r["more"]), (5, True))
        finally:
            roster.MAX_FILES = old

    def test_register_then_read(self):
        r = roster.read_with_timeout(str(self.share), "0.10.0", register="0.9.0")
        self.assertEqual((r["count"], r["rows"][0]["version"], r["rows"][0]["behind"]), (1, "0.9.0", True))

    def test_timeout_gives_error(self):
        old = roster.read
        roster.read = lambda *a, **k: time.sleep(2)
        try:
            self.assertEqual(roster.read_with_timeout(str(self.share), "0.10.0", timeout=0.1)["state"], "error")
        finally:
            roster.read = old


class Reporter(unittest.TestCase):
    def test_throttle(self):
        calls, now, res = [], [1000.0], ["ok"]
        rp = roster.Reporter(writer=lambda s, v: (calls.append((s, v)), res[0])[1], clock=lambda: now[0])
        self.assertFalse(rp.kick("", "0.10.0", wait=True))                       # 沒有共用資料夾：不做
        self.assertTrue(rp.kick("S", "0.10.0", wait=True))
        self.assertFalse(rp.kick("S", "0.10.0", wait=True))                      # 剛寫過
        now[0] += roster.EVERY - 1
        self.assertFalse(rp.kick("S", "0.10.0", wait=True))
        now[0] += 2
        self.assertTrue(rp.kick("S", "0.10.0", wait=True))                       # 過了 6 小時
        self.assertTrue(rp.kick("S", "0.10.1", wait=True))                       # 版本變了：馬上寫
        self.assertTrue(rp.kick("S2", "0.10.1", wait=True))                      # 資料夾換了：馬上寫
        self.assertEqual(calls, [("S", "0.10.0"), ("S", "0.10.0"), ("S", "0.10.1"), ("S2", "0.10.1")])

    def test_retry_sooner_after_error(self):
        now, res = [1000.0], ["error"]
        rp = roster.Reporter(writer=lambda s, v: res[0], clock=lambda: now[0])
        self.assertTrue(rp.kick("S", "0.10.0", wait=True))
        self.assertEqual(rp.last, "error")
        now[0] += roster.RETRY + 1
        res[0] = "no_folder"
        self.assertTrue(rp.kick("S", "0.10.0", wait=True))                       # 10 分鐘後再試
        now[0] += roster.RETRY + 1
        self.assertFalse(rp.kick("S", "0.10.0", wait=True))                      # IT 沒有開：6 小時後才再看

    def test_writer_crash_is_swallowed(self):
        def boom(s, v):
            raise RuntimeError("x")
        rp = roster.Reporter(writer=boom)
        self.assertTrue(rp.kick("S", "0.10.0", wait=True))
        self.assertEqual(rp.last, "error")

    def test_slow_writer_does_not_pile_up(self):
        import threading
        gate, n = threading.Event(), []
        rp = roster.Reporter(writer=lambda s, v: (n.append(1), gate.wait(5), "ok")[2])
        self.assertTrue(rp.kick("S", "0.10.0"))
        self.assertFalse(rp.kick("S", "0.10.0"))                                 # 上一次還沒寫完：不再開一條
        self.assertFalse(rp.kick("S", "0.10.1"))
        gate.set()
        time.sleep(0.2)
        self.assertEqual(len(n), 1)



class Page(unittest.TestCase):
    def test_admin_page(self):
        """IT 設定頁：有「看名冊」；名冊內容是別台電腦寫的，只能用 textContent 放進畫面"""
        admin = (Path(__file__).resolve().parents[1] / "admin.html").read_text(encoding="utf-8")
        self.assertIn('id="roLoad"', admin)
        self.assertIn("api('/api/simple/admin/roster')", admin)
        body = admin.split("function roPaint(){", 1)[1].split("$('supMake').onclick", 1)[0]
        self.assertNotIn("innerHTML", body)
        self.assertNotIn("insertAdjacentHTML", body)
        for L in ("zh", "en", "id"):
            self.assertRegex(admin, r"(?s)\n%s:\{.*?ro_no_folder:" % L)

    def test_docs_say_what_is_recorded(self):
        root = Path(__file__).resolve().parents[2]
        for f in ("group/INSTALL.md", "group/IT-GUIDE-en.md", "group/IT-GUIDE-id.md", "group/IT-GUIDE-vi.md", "README.md"):
            self.assertIn("`roster`", (root / f).read_text(encoding="utf-8"), f)

if __name__ == "__main__":
    unittest.main()
