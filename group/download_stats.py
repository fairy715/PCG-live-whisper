"""集團版：下載統計 —— 從 GitHub 發布頁的公開數字，整理出每一版被下載了幾次。

  python -m group.download_stats                 印出 Markdown 表格
  python -m group.download_stats --json out.json 另存一份原始數字

也可以在 GitHub 的 Actions 頁按「下載統計」執行（.github/workflows/download-stats.yml），結果在那次執行的摘要。

這些數字只能看「大概」，不是安裝台數：
  · GitHub 只記「這個檔案被下載了幾次」，不記是誰、哪一台電腦；同一個人下載兩次算兩次
  · 從公司共用資料夾安裝或更新的電腦，GitHub 完全看不到
  · 一個安裝檔可以拿去裝很多台
要知道「哪幾台電腦裝了、各是哪一版」，看 IT 設定頁的「安裝名冊」（0.10.0 起）。

不需要金鑰（公開專案的公開數字）；有 GITHUB_TOKEN 環境變數就帶上，只是為了不撞到 GitHub 的次數上限。
"""
import argparse
import json
import os
import re
import sys
import urllib.request

REPO = "fairy715/PCG-live-whisper"
API = "https://api.github.com/repos/{repo}/releases?per_page=100&page={page}"

_VER = r"(\d{4}\.\d{1,2}\.\d{1,2}\.r\d+|\d{1,3}\.\d{1,3}\.\d{1,3})"
FULL_RE = re.compile(rf"^PCG-Meeting-Translator-Setup-{_VER}\.exe$")
PATCH_RE = re.compile(rf"^PCG-Update-{_VER}\.exe$")
GPU_RE = re.compile(r"^PCG-GPU-Pack-.+\.exe$")
MODEL_RE = re.compile(r"^(.+)\.zip(\.\d{3})?$")


def classify(name):
    """檔名 → 種類：full（完整安裝檔）、patch（小更新包）、gpu（顯示卡加速包）、model（模型包）、
    whats（這一版新增的功能，程式檢查更新時讀的）、None（不算：.sha256、ffmpeg 這些）"""
    name = str(name or "")
    if name.endswith(".sha256") or name.startswith("ffmpeg-"):
        return None
    if FULL_RE.match(name):
        return "full"
    if PATCH_RE.match(name):
        return "patch"
    if GPU_RE.match(name):
        return "gpu"
    if name == "whats-new.json":
        return "whats"
    if MODEL_RE.match(name):
        return "model"
    return None


def _n(v):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def summarize(releases):
    """GitHub 的發布清單 → {"versions": [{tag, date, full, patch, whats}], "extras": [{name, kind, n}], "total": {…}}

    versions 照發布時間新到舊；草稿不算。模型包分成好幾塊（.zip.001、.zip.002）的只算第一塊。"""
    versions, extras = [], {}
    for r in releases or []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        row = {"tag": str(r.get("tag_name") or ""), "date": str(r.get("published_at") or "")[:10],
               "full": 0, "patch": 0, "whats": 0}
        has = False
        for a in r.get("assets") or []:
            name = str(a.get("name") or "")
            kind = classify(name)
            n = _n(a.get("download_count"))
            if kind in ("full", "patch", "whats"):
                row[kind] += n
                has = has or kind in ("full", "patch")
            elif kind == "gpu":
                extras[name] = {"name": name, "kind": "gpu", "n": extras.get(name, {}).get("n", 0) + n}
            elif kind == "model":
                m = MODEL_RE.match(name)
                if m.group(2) and m.group(2) != ".001":
                    continue
                key = m.group(1)
                extras[key] = {"name": key, "kind": "model", "n": extras.get(key, {}).get("n", 0) + n}
        if has:
            versions.append(row)
    versions.sort(key=lambda x: x["date"], reverse=True)
    ex = sorted(extras.values(), key=lambda x: (x["kind"], -x["n"], x["name"]))
    return {"versions": versions, "extras": ex,
            "total": {"full": sum(v["full"] for v in versions), "patch": sum(v["patch"] for v in versions),
                      "gpu": sum(e["n"] for e in ex if e["kind"] == "gpu")}}


def markdown(summary, today=""):
    vs, t = summary["versions"], summary["total"]
    out = ["# 靈咕會議翻譯：下載統計" + (f"（{today}）" if today else ""), "",
           f"- 完整安裝檔一共被下載 **{t['full']}** 次，小更新包 **{t['patch']}** 次，顯示卡加速包 **{t['gpu']}** 次。",
           "- 這是「檔案被下載的次數」，**不是安裝台數**：同一個人下載兩次算兩次；一個安裝檔可以裝很多台；"
           "從公司共用資料夾安裝或更新的電腦，這裡完全看不到。",
           "- 幾乎每一版都有的 1～2 次，可能是發布後的檢查或網路上的自動程式（GitHub 不提供是誰下載的），不能當成有人安裝。",
           "- 要知道哪幾台電腦裝了、各是哪一版，看 IT 設定頁的「安裝名冊」（0.10.0 起）。", "",
           "## 每一版", "",
           "| 版本 | 發布日期 | 完整安裝檔 | 小更新包 | 檢查更新時讀到這一版 |",
           "|---|---|---:|---:|---:|"]
    for v in vs:
        out.append(f"| {v['tag']} | {v['date']} | {v['full']} | {v['patch']} | {v['whats'] or '—'} |")
    if not vs:
        out.append("| （還沒有發布過） | | | | |")
    out += ["", "「檢查更新時讀到這一版」＝電腦上的程式檢查更新、發現這一版比較新時，會讀一次這一版新增了什麼。"
                "同一台電腦會讀很多次，所以只能看「有沒有電腦在問」，不能當台數。r18 以前沒有這個檔案。"]
    gpu = [e for e in summary["extras"] if e["kind"] == "gpu"]
    models = [e for e in summary["extras"] if e["kind"] == "model"]
    if gpu or models:
        out += ["", "## 另外下載的東西", "", "| 檔案 | 種類 | 下載次數 |", "|---|---|---:|"]
        out += [f"| {e['name']} | 顯示卡加速包 | {e['n']} |" for e in gpu]
        out += [f"| {e['name']} | 模型包 | {e['n']} |" for e in models]
    return "\n".join(out) + "\n"


def fetch(repo=REPO, token="", opener=None, max_pages=10):
    """把發布清單全部讀回來（一頁 100 筆）"""
    opener = opener or urllib.request.urlopen
    out = []
    for page in range(1, max_pages + 1):
        req = urllib.request.Request(API.format(repo=repo, page=page),
                                     headers={"Accept": "application/vnd.github+json",
                                              "User-Agent": "download-stats"})
        if token:
            req.add_header("Authorization", "Bearer " + token)
        with opener(req, timeout=30) as resp:
            part = json.loads(resp.read().decode("utf-8"))
        if not isinstance(part, list) or not part:
            break
        out += part
        if len(part) < 100:
            break
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="靈咕會議翻譯：下載統計（GitHub 發布頁的公開數字）")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--from-file", help="不上網，改讀一份已經存下來的發布清單（JSON）")
    ap.add_argument("--json", help="把整理好的數字另存成 JSON")
    ap.add_argument("--today", default="")
    a = ap.parse_args(argv)
    if a.from_file:
        with open(a.from_file, encoding="utf-8") as f:
            rel = json.load(f)
    else:
        try:
            rel = fetch(a.repo, os.environ.get("GITHUB_TOKEN", ""))
        except Exception as e:
            print(f"讀不到 GitHub 的發布清單：{e}", file=sys.stderr)
            return 1
    s = summarize(rel)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
    sys.stdout.write(markdown(s, a.today))
    return 0


if __name__ == "__main__":
    sys.exit(main())
