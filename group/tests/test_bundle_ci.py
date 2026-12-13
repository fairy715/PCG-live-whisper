"""集團版：CI 製作資源包時的下載重試、ffmpeg 備援、語音模型只留一份（group/windows/bundle_ci.py）。

執行（在專案根目錄）：
    python3 -m unittest group/tests/test_bundle_ci.py -v
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "group" / "windows"))

import bundle_ci  # noqa: E402
import hf_dedup  # noqa: E402

LATEST = bundle_ci.bb.FFMPEG_URL


def err504(u):
    return urllib.error.HTTPError(u, 504, "Gateway Time-out", {}, None)


class Download(unittest.TestCase):
    def setUp(self):
        self.calls, self.slept = [], []
        self._orig = bundle_ci._orig_download

    def tearDown(self):
        bundle_ci._orig_download = self._orig

    def fake(self, bad):
        def dl(u, dest):
            self.calls.append(u)
            if u in bad:
                raise err504(u)
            return "ok"
        bundle_ci._orig_download = dl

    def test_mirror_first_when_hash_known(self):
        self.fake(set())
        self._sha = bundle_ci.bb.sha256
        bundle_ci.bb.sha256 = lambda p: "a" * 64
        try:
            self.assertEqual(bundle_ci.download(LATEST, Path("d"), sleep=self.slept.append, fallbacks=lambda: [],
                                                mirror_hash=lambda: "a" * 64), "ok")
            self.assertEqual(self.calls, [bundle_ci.MIRROR])
            # 指紋不符：不用備份，改 BtbN
            self.calls.clear()
            self.assertEqual(bundle_ci.download(LATEST, Path("d"), sleep=self.slept.append, fallbacks=lambda: [],
                                                mirror_hash=lambda: "b" * 64), "ok")
            self.assertEqual(self.calls, [bundle_ci.MIRROR, LATEST])
        finally:
            bundle_ci.bb.sha256 = self._sha

    def test_404_is_not_retried(self):
        def dl(u, dest):
            self.calls.append(u)
            if u == bundle_ci.MIRROR:
                raise urllib.error.HTTPError(u, 404, "Not Found", {}, None)
            return "ok"
        bundle_ci._orig_download = dl
        self.assertEqual(bundle_ci.download(LATEST, Path("d"), sleep=self.slept.append, fallbacks=lambda: [],
                                            mirror_hash=lambda: "a" * 64), "ok")
        self.assertEqual(self.calls, [bundle_ci.MIRROR, LATEST])
        self.assertEqual(self.slept, [])

    def test_mirror_hash_parsing(self):
        self.assertEqual(bundle_ci.mirror_sha256(lambda u: "A" * 64 + "  f.zip\n"), "a" * 64)
        self.assertEqual(bundle_ci.mirror_sha256(lambda u: "nope"), "")

        def boom(u):
            raise OSError("404")
        self.assertEqual(bundle_ci.mirror_sha256(boom), "")

    def test_retries_then_succeeds(self):
        n = {"i": 0}

        def dl(u, dest):
            n["i"] += 1
            self.calls.append(u)
            if n["i"] < 3:
                raise err504(u)
        bundle_ci._orig_download = dl
        bundle_ci.download("https://x/model.bin", Path("d"), sleep=self.slept.append, fallbacks=lambda: [])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.slept, [15, 45])

    def test_ffmpeg_falls_back_to_recent_build(self):
        alt = "https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-x/ffmpeg-N-1-gabc-win64-lgpl-shared.zip"
        self.fake({LATEST})
        self.assertEqual(bundle_ci.download(LATEST, Path("d"), sleep=self.slept.append, fallbacks=lambda: [alt],
                                            mirror_hash=lambda: ""), "ok")
        self.assertEqual(self.calls, [LATEST] * 3 + [alt])

    def test_other_files_have_no_fallback(self):
        self.fake({"https://x/a"})
        with self.assertRaises(urllib.error.HTTPError):
            bundle_ci.download("https://x/a", Path("d"), sleep=self.slept.append, fallbacks=lambda: ["https://y"])
        self.assertEqual(self.calls, ["https://x/a"] * 3)

    def test_gives_up_with_last_error(self):
        self.fake({LATEST, "https://alt"})
        with self.assertRaises(urllib.error.HTTPError):
            bundle_ci.download(LATEST, Path("d"), sleep=self.slept.append, fallbacks=lambda: ["https://alt"],
                               mirror_hash=lambda: "")


class Fallbacks(unittest.TestCase):
    def test_only_master_win64_lgpl_shared_zip(self):
        rel = [{"assets": [
            {"name": "ffmpeg-master-latest-win64-gpl-shared.zip", "browser_download_url": "https://g/gpl"},
            {"name": "ffmpeg-N-121-gabc-win64-lgpl-shared.zip", "browser_download_url": "https://g/ok1"},
            {"name": "ffmpeg-n7.1-123-win64-lgpl-shared-7.1.zip", "browser_download_url": "https://g/branch"},
            {"name": "ffmpeg-N-121-gabc-linux64-lgpl-shared.tar.xz", "browser_download_url": "https://g/linux"},
            {"name": "ffmpeg-master-latest-win64-lgpl-shared.zip", "browser_download_url": bundle_ci.bb.FFMPEG_URL},
        ]}, {"assets": [{"name": "ffmpeg-master-latest-win64-lgpl-shared.zip",
                         "browser_download_url": "https://g/ok2"}]}]
        self.assertEqual(bundle_ci.ffmpeg_fallbacks(lambda u: rel), ["https://g/ok1", "https://g/ok2"])

    def test_api_failure(self):
        def boom(u):
            raise OSError("403")
        self.assertEqual(bundle_ci.ffmpeg_fallbacks(boom), [])


if __name__ == "__main__":
    unittest.main()


class OneCopyOfTheSpeechModel(unittest.TestCase):
    """2026-12-13：新版 huggingface_hub 的共用 blobs（hf_cache/blobs）讓語音模型在安裝檔裡變兩份（多約 460 MB）"""
    SNAP = "models--Systran--faster-whisper-small/snapshots/536b"

    def cache(self, root, shared=True):
        """照 huggingface_hub 2.7 在支援捷徑的電腦上的放法：snapshots → models--*/blobs → hf_cache/blobs"""
        c = Path(root) / "hf_cache"
        repo = c / "models--Systran--faster-whisper-small"
        (repo / "snapshots" / "536b").mkdir(parents=True)
        (repo / "blobs").mkdir()
        (repo / "refs").mkdir()
        (repo / "refs" / "main").write_text("536b")
        if shared:
            (c / "blobs" / "42").mkdir(parents=True)
            (c / "blobs" / ".huggingface-shared-blobs").write_text("1")
            real = c / "blobs" / "42" / "429f"
            (c / "blobs" / "42" / "429f.refs").write_text("x")
            real.write_bytes(b"m" * 4096)
            os.symlink(os.path.relpath(real, repo / "blobs"), repo / "blobs" / "etag")
        else:
            (repo / "blobs" / "etag").write_bytes(b"m" * 4096)
        os.symlink("../../blobs/etag", repo / "snapshots" / "536b" / "model.bin")
        return c

    def quiet(self, fn, *a):
        with contextlib.redirect_stdout(io.StringIO()):
            return fn(*a)

    def test_the_extra_copy_is_removed_and_the_model_stays(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.cache(d)
            bundle_ci.bb.materialize_hf_cache(c)        # build_bundle.py 做完：模型兩份
            self.assertTrue((c / "blobs" / "42" / "429f").is_file())
            freed = self.quiet(bundle_ci.drop_shared_blobs, c)
            self.assertGreaterEqual(freed, 4096)
            self.assertFalse((c / "blobs").exists())
            model = c / self.SNAP / "model.bin"
            self.assertFalse(model.is_symlink())
            self.assertEqual(model.read_bytes(), b"m" * 4096)
            self.assertEqual((c / "models--Systran--faster-whisper-small" / "refs" / "main").read_text(), "536b")

    def test_kept_while_something_still_points_at_it(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.cache(d)                           # 還沒換成實體檔案：刪了模型就讀不到
            self.assertEqual(self.quiet(bundle_ci.drop_shared_blobs, c), 0)
            self.assertEqual((c / self.SNAP / "model.bin").read_bytes(), b"m" * 4096)

    def test_nothing_to_do_with_the_old_layout_or_without_a_cache(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(bundle_ci.drop_shared_blobs(Path(d) / "hf_cache"), 0)
            c = self.cache(d, shared=False)
            bundle_ci.bb.materialize_hf_cache(c)
            self.assertEqual(bundle_ci.drop_shared_blobs(c), 0)
            self.assertEqual((c / self.SNAP / "model.bin").read_bytes(), b"m" * 4096)

    def test_the_bundle_list_has_one_copy_and_downloads_use_the_old_layout(self):
        keep = {k: getattr(bundle_ci.bb, k) for k in ("download", "write_manifest")}
        env = os.environ.pop("HF_HUB_DISABLE_SHARED_BLOBS", None)
        argv = sys.argv
        try:
            with tempfile.TemporaryDirectory() as d:
                c = self.cache(d)
                bundle_ci.bb.materialize_hf_cache(c)
                self.quiet(bundle_ci.main, ["--out", d, "--skip", "python,wheels,whisper,m2m,moonshine,ffmpeg"])
                self.assertEqual(os.environ.get("HF_HUB_DISABLE_SHARED_BLOBS"), "1")
                files = json.loads((Path(d) / "manifest.json").read_text(encoding="utf-8"))["files"]
                self.assertIn("hf_cache/" + self.SNAP + "/model.bin", files)
                self.assertEqual([f for f in files if f.startswith("hf_cache/blobs/")], [])
        finally:
            sys.argv = argv
            for k, v in keep.items():
                setattr(bundle_ci.bb, k, v)
            os.environ.pop("HF_HUB_DISABLE_SHARED_BLOBS", None)
            if env is not None:
                os.environ["HF_HUB_DISABLE_SHARED_BLOBS"] = env

    def test_kept_when_the_model_has_no_other_copy(self):
        """已安裝的電腦上：blobs 裡的檔案在別處找不到一樣大小的，就不是「多的一份」，不能刪"""
        with tempfile.TemporaryDirectory() as d:
            c = self.cache(d)
            bundle_ci.bb.materialize_hf_cache(c)
            (c / "blobs" / "42" / ("ab" * 32)).write_bytes(b"x" * 999)
            self.assertEqual(self.quiet(hf_dedup.drop_shared_blobs, c), 0)
            self.assertTrue((c / "blobs" / "42" / "429f").is_file())

    def test_real_names_on_an_installed_pc(self):
        """0.11.0 裝好的樣子（robocopy 複製過去，都是實體檔案）：小更新包跑完只剩 snapshots 那一份"""
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "hf_cache"
            snap = c / "models--Systran--faster-whisper-small" / "snapshots" / "536b0662"
            snap.mkdir(parents=True)
            (snap / "model.bin").write_bytes(b"m" * 5000)
            (snap / "config.json").write_text("{}")
            (c / "blobs" / "42").mkdir(parents=True)
            blob = "429ffc84492c1122da005d7274fc397bf142fe12066eb7e4612dc25c579db2ea"
            (c / "blobs" / "42" / blob).write_bytes(b"m" * 5000)
            (c / "blobs" / "42" / (blob + ".refs")).write_text("models--Systran--faster-whisper-small/blobs/x")
            (c / "blobs" / ".huggingface-shared-blobs").write_text("1")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(hf_dedup.main([str(c)]), 0)
                self.assertEqual(hf_dedup.main([str(c)]), 0)        # 再跑一次（下一版的小更新包）也沒事
                self.assertEqual(hf_dedup.main([str(Path(d) / "nope")]), 0)
            self.assertIn("已刪除", out.getvalue())
            self.assertFalse((c / "blobs").exists())
            self.assertEqual((snap / "model.bin").read_bytes(), b"m" * 5000)

    def test_a_failure_never_stops_the_update(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.cache(d)
            bundle_ci.bb.materialize_hf_cache(c)
            keep = hf_dedup.shutil.rmtree
            hf_dedup.shutil.rmtree = lambda p: (_ for _ in ()).throw(PermissionError("檔案使用中"))
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(hf_dedup.main([str(c)]), 0)
            finally:
                hf_dedup.shutil.rmtree = keep
            self.assertIn("刪不掉", out.getvalue())
            self.assertEqual((c / self.SNAP / "model.bin").read_bytes(), b"m" * 4096)

    def test_the_update_and_the_installer_clean_up_before_the_self_check(self):
        win = ROOT / "group" / "windows"
        for name in ("pcg-update.ps1", "pcg-install.ps1"):
            raw = (win / name).read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), name)      # PowerShell 5.1 沒有 BOM 會把中文讀壞
            src = raw.decode("utf-8-sig")
            self.assertEqual(src.count("hf_dedup.py"), 2 if name == "pcg-update.ps1" else 1, name)
            call = src.index('group\\windows\\hf_dedup.py")')
            self.assertLess(call, src.index('group\\windows\\selftest.py")'), name)
            self.assertLess(src.index("PYTHONUTF8"), call, name)
        up = (win / "pcg-update.ps1").read_bytes()
        self.assertEqual(up.count(b"\n"), up.count(b"\r\n"))              # 原本就是 CRLF，不要混用
        # hf_dedup.py 要跟著程式一起裝進去（安裝檔的 Excludes 沒有排除它）
        ex = [ln for ln in (win / "PCG-Setup.iss").read_text(encoding="utf-8-sig").splitlines()
              if ln.startswith('Source: "..\\..\\*"')][0]
        self.assertNotIn("hf_dedup", ex)
        self.assertNotIn("\\group\\windows\\*", ex)

    def test_build_bundle_itself_is_not_changed(self):
        """改了 build_bundle.py，已安裝的電腦就不能用小更新包：這次的修正只能在 bundle_ci.py"""
        src = (ROOT / "group" / "windows" / "build_bundle.py").read_text(encoding="utf-8")
        self.assertNotIn("SHARED_BLOBS", src)
        for wf in ("release.yml", "windows-installer.yml"):
            self.assertIn("python group/windows/bundle_ci.py --out dist/PCG-offline",
                          (ROOT / ".github" / "workflows" / wf).read_text(encoding="utf-8"))


class WizardLanguages(unittest.TestCase):
    """r35：安裝畫面的語言檔放在版本庫（以前打包時才下載，下載不到就少了繁體中文和印地語）"""
    NAMES = {"ChineseTraditional": "繁體中文", "Indonesian": "Bahasa Indonesia", "Vietnamese": "Tiếng Việt",
             "Hindi": "<0939><093F><0902><0926><0940>"}

    def test_the_four_files_are_here_and_read_as_utf8_by_any_inno_setup(self):
        for name, shown in self.NAMES.items():
            raw = (ROOT / "group" / "windows" / "lang" / f"{name}.isl").read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), name)          # 有 BOM：不會被當成 Big5／1258 讀成亂碼
            text = raw.decode("utf-8-sig")
            self.assertIn("[LangOptions]", text, name)
            self.assertIn(f"LanguageName={shown}", text, name)
            self.assertIn("\nButtonNext=", text, name)

    def test_the_installer_script_and_both_workflows_use_them_without_downloading(self):
        iss = (ROOT / "group" / "windows" / "PCG-Setup.iss").read_text(encoding="utf-8-sig")
        for name in self.NAMES:
            self.assertIn(f'MessagesFile: "{{#LangDir}}\\{name}.isl"', iss)
        for wf in ("release.yml", "windows-installer.yml"):
            text = (ROOT / ".github" / "workflows" / wf).read_text(encoding="utf-8")
            self.assertNotIn("Files/Languages", text, wf)                  # 不再從網路下載
            self.assertIn("throw \"少了安裝畫面的語言檔", text, wf)          # 少一個就不打包
        self.assertFalse((ROOT / "group" / "windows" / ".gitignore").exists())
