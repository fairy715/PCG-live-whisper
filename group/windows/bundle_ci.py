"""PCG 集團版：在 GitHub Actions 上製作離線資源包（包一層 build_bundle.py，下載比較耐操）。

    python group/windows/bundle_ci.py --out dist/PCG-offline [build_bundle.py 的其他參數]

2026-11-08：BtbN 的 ffmpeg「latest」下載點一直回 504 Gateway Time-out，資源包做不出來，
安裝測試與發布全部停住。這裡把 build_bundle.py 的下載換成：
  1. ffmpeg 優先從我們自己的備份下載（deps-ffmpeg 發布頁，.github/workflows/deps-ffmpeg.yml 建的），
     比對旁邊 .sha256 的指紋；備份沒有或不對，才用 BtbN 的「latest」
  2. 每個網址失敗會重試（等 15、45 秒）；404（檔案不存在）不重試，直接換下一個
  3. BtbN 的「latest」也不能用時，用 GitHub API 找 BtbN 最近幾次自動建置裡同一種檔案
     （master、win64、LGPL、shared），一樣是 LGPL 版
不直接改 build_bundle.py：它的內容（指紋）決定已裝的電腦能不能用小更新包，改了就要全部重裝完整安裝檔。

2026-12-13：語音辨識模型在資源包裡有兩份（hf_cache 925 MB，應該是一半），完整安裝檔離 GitHub 的 2 GB
上限只剩 36 MB。原因：新版 huggingface_hub 把大檔案另外放在整個快取共用的 hf_cache/blobs/（「shared blobs」），
build_bundle.py 把 snapshots 裡的捷徑換成實體檔案之後，只會刪舊位置 models--*/blobs，共用的那一份留著。
這裡：
  4. 下載前設 HF_HUB_DISABLE_SHARED_BLOBS=1（用回舊的放法，build_bundle.py 本來就會清乾淨）
  5. 寫 manifest.json 之前再檢查一次：hf_cache/blobs 還在、而且已經沒有捷徑指向它，就刪掉
程式載入模型只看 refs 與 snapshots（跟以前一樣），不受影響。
"""
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_bundle as bb  # noqa: E402

BTBN_API = "https://api.github.com/repos/BtbN/FFmpeg-Builds/releases?per_page=10"
REPO = os.environ.get("GITHUB_REPOSITORY") or "fairy715/PCG-live-whisper"
MIRROR = f"https://github.com/{REPO}/releases/download/deps-ffmpeg/ffmpeg-master-latest-win64-lgpl-shared.zip"
FFMPEG_ASSET = re.compile(r"^ffmpeg-(?:master-latest|N-[\w.-]+)-win64-lgpl-shared\.zip$")
WAITS = (15, 45)
_orig_download = bb.download
_orig_manifest = bb.write_manifest


def _api_json(url):
    headers = {"User-Agent": "pcg-bundle-builder", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def ffmpeg_fallbacks(api_json=_api_json):
    """BtbN 最近幾次自動建置裡的 master／win64／LGPL／shared 壓縮檔（新的在前）"""
    try:
        releases = api_json(BTBN_API)
    except Exception as e:  # noqa: BLE001
        print(f"   [注意] 查不到 BtbN 的版本清單：{e}", flush=True)
        return []
    out = []
    for rel in releases or []:
        for a in rel.get("assets") or []:
            name = a.get("name") or ""
            url = a.get("browser_download_url") or ""
            if FFMPEG_ASSET.match(name) and url and url != bb.FFMPEG_URL and url not in out:
                out.append(url)
    return out


def mirror_sha256(fetch_text=None):
    """備份旁邊的 .sha256（第一個欄位）；拿不到 → ""（備份就不用）"""
    try:
        if fetch_text is None:
            req = urllib.request.Request(MIRROR + ".sha256", headers={"User-Agent": "pcg-bundle-builder"})
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read(4096).decode("utf-8", "replace")
        else:
            text = fetch_text(MIRROR + ".sha256")
        h = (text.split() or [""])[0].lower()
        return h if len(h) == 64 else ""
    except Exception:  # noqa: BLE001
        return ""


def _mirror_ok(dest, want):
    got = bb.sha256(dest)
    if got != want:
        print(f"   [注意] 備份的指紋不符（{got[:12]}… ≠ {want[:12]}…），改用 BtbN", flush=True)
        return False
    print("   備份指紋相符", flush=True)
    return True


def download(url, dest, sleep=time.sleep, fallbacks=ffmpeg_fallbacks, mirror_hash=mirror_sha256):
    last = None
    urls = [url]
    if url == bb.FFMPEG_URL:
        want = mirror_hash()
        if want:
            urls.insert(0, MIRROR)
        else:
            print("   [注意] 我們的 ffmpeg 備份（deps-ffmpeg）還沒有或讀不到指紋，用 BtbN", flush=True)
    tried_fallbacks = False
    i = 0
    while i < len(urls):
        u = urls[i]
        for n, wait in enumerate((0,) + WAITS):
            if wait:
                print(f"   {wait} 秒後重試（第 {n + 1} 次）", flush=True)
                sleep(wait)
            try:
                res = _orig_download(u, dest)
                if u == MIRROR and not _mirror_ok(dest, want):
                    break
                return res
            except (urllib.error.URLError, OSError) as e:   # HTTPError 也是 URLError
                last = e
                print(f"   [注意] 下載失敗：{e}", flush=True)
                if getattr(e, "code", None) == 404:
                    break
        if url == bb.FFMPEG_URL and not tried_fallbacks:
            tried_fallbacks = True
            more = fallbacks()
            if more:
                print(f"   改用 BtbN 最近的自動建置：{more[0]}", flush=True)
            urls += more[:3]
        i += 1
    raise last


def drop_shared_blobs(cache):
    """hf_cache/blobs（huggingface_hub 的共用 blobs）沒有人用了就刪掉，回傳省下的位元組數。
    models--* 底下還有捷徑（symlink）時不刪：那代表 snapshots 還靠它，刪了模型會讀不到"""
    cache = Path(cache)
    store = cache / "blobs"
    if not store.is_dir():
        return 0
    for p in cache.glob("models--*/**/*"):
        if p.is_symlink():
            print(f"   [注意] {p.relative_to(cache)} 還是捷徑，hf_cache/blobs 先留著", flush=True)
            return 0
    size = sum(f.stat().st_size for f in store.rglob("*") if f.is_file())
    shutil.rmtree(store)
    print(f"   hf_cache/blobs 是多的一份（{size / 1048576:.0f} MB），已刪除", flush=True)
    return size


def write_manifest(out, models):
    drop_shared_blobs(Path(out) / "hf_cache")
    return _orig_manifest(out, models)


def main(argv=None):
    os.environ["HF_HUB_DISABLE_SHARED_BLOBS"] = "1"
    bb.download = download
    bb.write_manifest = write_manifest
    sys.argv = ["build_bundle.py"] + list(sys.argv[1:] if argv is None else argv)
    bb.main()


if __name__ == "__main__":
    main()
