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

    def test_background_install(self):
        """2026-12-18：一鍵更新在背景安裝（不跳安裝視窗）；舊版用 /SILENT 叫起來時，安裝程式改成背景重跑自己"""
        self.assertEqual(updater.PATCH_ARGS, ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"))
        src = (Path(ROOT) / "group" / "updater.py").read_text(encoding="utf-8")
        self.assertIn("args = [str(exe), *PATCH_ARGS]", src)
        self.assertNotIn('"/SILENT"', src)
        iss = (Path(ROOT) / "group" / "windows" / "PCG-Setup.iss").read_text(encoding="utf-8-sig")
        # 重跑時用的參數跟 PATCH_ARGS 一樣；只在一鍵更新（/RELAUNCH=1）而且不是 /VERYSILENT 時重跑
        self.assertIn("if WantRelaunch() and not HasParam('/VERYSILENT') then", iss)
        # 不能直接 Exec {srcexe}（Inno Setup 在安裝開始前擋掉，回 ERROR_ACCESS_DENIED）：經過 cmd 的 start
        self.assertIn("'/c start \"\" \"' + ExpandConstant('{srcexe}') + '\" " + " ".join(updater.PATCH_ARGS) + "'", iss)
        self.assertNotIn("Exec(ExpandConstant('{srcexe}')", iss)
        # 重跑要放在小更新包的檢查之後（檢查沒過照樣跳訊息），在 #ifdef PatchOnly 裡面
        init = iss[iss.index("function InitializeSetup"):]
        init = init[:init.index("#endif")]
        self.assertLess(init.index("NeedFull"), init.index("HasParam('/VERYSILENT')"))
        # 不跳訊息時，失敗原因要寫進 update.log（同仁頁面讀得到）
        self.assertIn("LogUpdate(PrevDir, '[錯誤] ' + OneLine(CustomMessage('NeedFull')))", iss)
        self.assertIn("SaveStringsToUTF8File(AddBackslash(AppDir) + 'group_data\\update.log', Lines, True)", iss)
        self.assertIn(b"\r\n", (Path(ROOT) / "group" / "windows" / "PCG-Setup.iss").read_bytes())
        # Pascal 的 { } 註解裡不能再有大括號（2026-12-18 在註解裡寫了 {srcexe}，編譯失敗）
        import re
        code = re.sub(r"'[^'\r\n]*'", "''", iss[iss.index("[Code]"):])
        depth = 0
        for ch in code:
            if ch == "{":
                self.assertEqual(depth, 0, "安裝腳本的註解裡有大括號")
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)

    def test_update_result_from_log(self):
        """一鍵更新的結果：只看按下更新之後 update.log 新寫的部分"""
        base = self.tmp
        self.assertEqual(updater.log_size(base), 0)
        self.assertIsNone(updater.update_result(base, 0))                       # 還沒有記錄
        log = base / "group_data" / "update.log"
        log.parent.mkdir()
        old = "\ufeff[2026-12-01 10:00:00] === 小更新包：更新到 0.10.0 ===\n[2026-12-01 10:00:09] [錯誤] 自我檢查沒有通過（結束代碼 1）\n"
        log.write_text(old, encoding="utf-8")
        self.assertEqual(updater.update_result(base, 0)["state"], "failed")
        pos = updater.log_size(base)
        self.assertIsNone(updater.update_result(base, pos))                     # 上一次的失敗不算
        with open(log, "a", encoding="utf-8") as f:
            f.write("[2026-12-18 09:00:00] 改在背景安裝（不顯示安裝視窗）\n"
                    "[2026-12-18 09:00:05] === 小更新包：更新到 0.12.0 ===\n自我檢查...\n")
        self.assertIsNone(updater.update_result(base, pos))                     # 還在跑
        with open(log, "a", encoding="utf-8") as f:
            f.write("[2026-12-18 09:00:40] === 更新完成 ===\n")
        self.assertEqual(updater.update_result(base, pos), {"state": "done"})
        pos = updater.log_size(base)
        with open(log, "a", encoding="utf-8-sig") as f:                         # 安裝程式寫的那一行（可能帶 BOM）
            f.write("[2026-12-18 10:00:00] [錯誤] 這次更新包含新的套件或模型，只有完整安裝檔才有。 請改用完整安裝檔\n")
        r = updater.update_result(base, pos)
        self.assertEqual(r["state"], "failed")
        self.assertTrue(r["error"].startswith("這次更新包含新的套件或模型"), r)
        self.assertEqual(updater.update_result(base, 10 ** 9)["state"], "failed")   # 記錄被換過（比記下的小）：從頭看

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
