"""PCG 集團版：這台電腦的翻譯模型（M2M100、MADLAD-400）實測。

    python -m group.bench_mt --out bench-mt [--models m2m100,madlad] [--dirs id2zh,zh2id]

跟大模型實測（group/bench_llm.py）用同一套 12 句、同樣的 10 個方向，譯文並排，方便跟大模型的結果比。
翻譯走產品自己的翻譯器（translate_meeting.py 的 M2M100Translator、MadladTranslator：同樣的斷句、重複偵測、簡轉繁），
在沒有顯示卡的機器上跑。模型從 Hugging Face 下載（跟安裝檔、模型包同一個來源）；句子是程式作者編的，不會用到公司的資料。
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from group import bench_llm

MODELS = {
    "m2m100": {"name": "M2M100 418M（安裝檔內建）", "cls": "M2M100Translator"},
    "madlad": {"name": "MADLAD-400 3B（模型包）", "cls": "MadladTranslator"},
}


def fetch(model, root):
    """下載模型 → 資料夾（來源同 group/windows/build_bundle.py、group/build_model_packs.py）"""
    from huggingface_hub import hf_hub_download, snapshot_download
    dest = Path(root) / model
    dest.mkdir(parents=True, exist_ok=True)
    if model == "m2m100":
        snapshot_download("michaelfeil/ct2fast-m2m100_418M", local_dir=str(dest),
                          allow_patterns=["model.bin", "*.json", "*.txt", "*.model"])
        hf_hub_download("facebook/m2m100_418M", "sentencepiece.bpe.model", local_dir=str(dest))
    else:
        snapshot_download("Nextcloud-AI/madlad400-3b-mt-ct2-int8", local_dir=str(dest))
        if (dest / "spiece.model").is_file() and not (dest / "sentencepiece.model").is_file():
            (dest / "spiece.model").rename(dest / "sentencepiece.model")
    return dest


def make(t, model, direction):
    """建一個產品的本機翻譯器"""
    return getattr(t, MODELS[model]["cls"])(direction)


def run(make_tr, models, dirs, log=print):
    """每個方向、每一句、每個模型各翻一次 → [{"direction", "rows": [{"src", "ref", "out": {模型: 譯文}, "ms": {…}, "missing": {…}}]}]"""
    out = []
    for d in dirs:
        src, tgt = d.split("2")
        rows = [{"src": s[src], "ref": s[tgt], "keep": s.get("keep") or [], "out": {}, "ms": {}, "missing": {}}
                for s in bench_llm.SENTENCES]
        for m in models:
            tr = make_tr(m, d)
            for r in rows:
                t0 = time.monotonic()
                try:
                    got = str(tr.translate(r["src"]) or "")
                except Exception as e:                      # 一句壞掉不要讓整個實測停下來
                    got = ""
                    r.setdefault("error", {})[m] = f"{type(e).__name__}: {e}"[:200]
                r["ms"][m] = int((time.monotonic() - t0) * 1000)
                r["out"][m] = got
                miss = bench_llm.kept(got, r["keep"]) if got else []
                if tgt == "zh":
                    miss = [w for w in miss if not w.isdigit()]      # 翻成中文時數字可能寫成國字
                if miss:
                    r["missing"][m] = miss
            n = len(rows)
            log(f"  {d}　{m}：{sum(bool(r['out'][m]) for r in rows)}/{n} 句有譯文，平均 {sum(r['ms'][m] for r in rows) // n} 毫秒")
        out.append({"direction": d, "rows": rows})
    return out


def report(res):
    cell = bench_llm._cell
    models = res["models"]
    L = ["# 這台電腦的翻譯模型實測：" + "、".join(MODELS[m]["name"] for m in models), "",
         f"日期：{res['date']}　機器：{res['cpu']} 個邏輯核心、沒有顯示卡（GitHub 的機器）；"
         f"執行緒數照產品的規則（語音辨識 {res['threads'][0]}、翻譯 {res['threads'][1]}；MADLAD-400 用前面那個數字）", "",
         "句子與大模型實測（`group/bench_llm.py`）是同一套：12 句、程式作者編的，不是母語者寫的。", "",
         "## 速度與有沒有譯文", "", "| 方向 | " + " | ".join(f"{m}：有譯文／少了該留的字／平均／最慢" for m in models) + " |",
         "|---|" + "---|" * len(models)]
    for d in res["translate"]:
        rows = d["rows"]
        cols = []
        for m in models:
            ms = [r["ms"][m] for r in rows]
            cols.append(f"{sum(bool(r['out'][m]) for r in rows)}/{len(rows)}／{sum(m in r['missing'] for r in rows)}／"
                        f"{sum(ms) // len(ms)} 毫秒／{max(ms)} 毫秒")
        L.append(f"| {d['direction']} | " + " | ".join(cols) + " |")
    L.append("")
    for d in res["translate"]:
        L += [f"### {d['direction']}", "", "| 原文 | " + " | ".join(models) + " | 對照（作者寫的） |",
              "|---|" + "---|" * len(models) + "---|"]
        for r in d["rows"]:
            outs = []
            for m in models:
                note = ("（少了 " + "、".join(r["missing"][m]) + "）") if m in r["missing"] else ""
                outs.append(cell(r["out"][m] or "（沒有譯文）" + (r.get("error") or {}).get(m, "")) + note)
            L.append(f"| {cell(r['src'])} | " + " | ".join(outs) + f" | {cell(r['ref'])} |")
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="這台電腦的翻譯模型實測")
    ap.add_argument("--out", default="bench-mt")
    ap.add_argument("--models", default="m2m100,madlad")
    ap.add_argument("--dirs", default="")
    a = ap.parse_args(argv)
    models = [m for m in (x.strip() for x in a.models.split(",")) if m in MODELS] or list(MODELS)
    dirs = [d for d in (x.strip() for x in a.dirs.split(",")) if d in bench_llm.DIRECTIONS] or list(bench_llm.DIRECTIONS)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    where = {m: fetch(m, out / "models") for m in models}
    if "m2m100" in where:
        os.environ["PCG_M2M_DIR"] = str(where["m2m100"])       # 要在匯入產品之前設定
    t = bench_llm.load_product()
    if "madlad" in where:
        t._pcg_mt_pack = lambda: str(where["madlad"])          # 產品是看 IT 設定頁選的模型包；這裡直接指到下載的資料夾
    res = {"date": time.strftime("%Y-%m-%d"), "models": models, "cpu": os.cpu_count(), "threads": list(t._pcg_cpu_threads()),
           "translate": run(lambda m, d: make(t, m, d), models, dirs)}
    (out / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "results.md").write_text(report(res), encoding="utf-8")
    print(f"結果：{out / 'results.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
