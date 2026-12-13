"""PCG 集團版：語音辨識模型只留一份（刪掉 hf_cache\\blobs 裡多的那一份）。

    python group/windows/hf_dedup.py <hf_cache 資料夾>

0.11.0 以前的完整安裝檔，Whisper 模型在 hf_cache 裡有兩份（原因寫在 bundle_ci.py 開頭）：
  hf_cache/models--…/snapshots/…/model.bin   程式讀的是這一份
  hf_cache/blobs/42/429f…                     多的一份（huggingface_hub 的「共用 blobs」），沒有人讀
三個地方用到這支：
  bundle_ci.py      製作資源包時，寫 manifest.json 之前
  pcg-update.ps1    小更新包：把已安裝電腦上多的那一份刪掉（約 460 MB 硬碟空間）
  pcg-install.ps1   用新的完整安裝檔蓋掉舊版時，舊版留下的那一份也刪掉
寧可不刪也不能刪錯，兩個條件都成立才動手：
  1. hf_cache 裡（blobs 以外）沒有任何捷徑（symlink）：有捷徑代表模型還靠 blobs 裡的檔案
  2. blobs 裡每個模型檔，在 blobs 以外都找得到一樣大小的實體檔案
刪不掉（檔案被占用、沒有權限）只印一行說明，不當成錯誤：多一份不影響使用。
"""
import os
import re
import shutil
import sys
from pathlib import Path

_BLOB = re.compile(r"[0-9a-f]{64}")


def drop_shared_blobs(cache):
    """回傳省下的位元組數（沒有刪就是 0）"""
    cache = Path(cache)
    store = cache / "blobs"
    if not store.is_dir():
        return 0
    sizes = set()
    for root, dirs, files in os.walk(cache):
        here = Path(root)
        if here == cache:
            dirs[:] = [d for d in dirs if d != "blobs"]
        for name in dirs + files:
            p = here / name
            if p.is_symlink():
                print(f"   [注意] {p.relative_to(cache)} 是捷徑，hf_cache/blobs 先留著", flush=True)
                return 0
        for name in files:
            sizes.add((here / name).stat().st_size)
    total = 0
    for f in store.rglob("*"):
        if not f.is_file():
            continue
        size = f.stat().st_size
        total += size
        if _BLOB.fullmatch(f.name) and size not in sizes:
            print(f"   [注意] hf_cache/blobs 裡的 {f.name[:12]}… 在別處找不到同一個檔案，先留著", flush=True)
            return 0
    try:
        shutil.rmtree(store)
    except OSError as e:
        print(f"   [注意] hf_cache/blobs 刪不掉（{e}），先留著，不影響使用", flush=True)
        return 0
    print(f"   hf_cache/blobs 是多的一份（{total / 1048576:.0f} MB），已刪除", flush=True)
    return total


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("用法：python hf_dedup.py <hf_cache 資料夾>")
        return 2
    try:
        if not drop_shared_blobs(args[0]):
            print("   語音辨識模型只有一份，不用整理", flush=True)
    except Exception as e:  # noqa: BLE001 — 整理失敗不能擋住更新
        print(f"   [注意] 整理語音辨識模型時出錯（{e}），略過", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
