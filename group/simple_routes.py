"""PCG 集團版：給一般同仁用的簡易頁面（/simple）。

同仁只要做三件事：選錄音檔 → 選「錄音裡主要說什麼語言」→ 送出，等一下就能下載會議紀錄。
辨識模型、翻譯模型、LLM 伺服器、講者辨識這些設定全部由 IT 在 config.json 的 "pcg_simple" 統一設定。

設計：
- 所有程式都在 group/ 裡，webui.py 只多幾行把路由掛上來，同步上游新版時不容易衝突
- 自己的工作佇列，一次只處理一件（GPU 與 LLM 伺服器同時跑多件只會一起變慢），其他人排隊
- 跟完整 WebUI 的「開始／停止」互不干擾：這裡自己啟動 translate_meeting.py，不經過 WebUI 的子程序
- 每台瀏覽器有自己的代號（存在瀏覽器裡），只列出自己送的工作。這只是方便，不是權限控管：
  真正的門檻是 IT 設的「同仁密碼」與 WebUI 原本的來源 IP 限制

config.json 範例（都可省略，省略時用括號裡的預設）：
    "pcg_simple": {
        "password": "大家共用的密碼",        // 第一次啟動時自動換成雜湊存回（空＝不需要密碼）
        "asr_model": "large-v3-turbo",       // 辨識模型（large-v3-turbo）
        "llm_model": "gemma4:26b",           // 翻譯模型（主程式預設）
        "summary_model": "",                 // 摘要模型（主程式預設）
        "diarize": true,                     // 講者辨識（true）
        "keep_days": 14,                     // 工作紀錄保留天數；錄音與產出檔不會自動刪（14）
        "scenarios": [ ... ]                 // 自訂情境，格式同下方 DEFAULT_SCENARIOS
    }
LLM 伺服器與 GPU 伺服器沿用 config.json 原本的 llm_host／remote_whisper 設定。
"""
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import shutil
import time
from pathlib import Path

try:
    from group import model_packs
    from group import diagnostics
    from group import glossary
    from group import asr_api
    from group import audio_test
    from group import meeting_notes
    from group import reply as reply_mod
    from group import transcript as transcript_mod
    from group import model_bench
    from group import explain as explain_mod
    from group import livenotes
    from group import asr_server
except ImportError:                     # 測試時直接 import simple_routes
    import model_packs
    import diagnostics
    import glossary
    import asr_api
    import audio_test
    import meeting_notes
    import reply as reply_mod
    import transcript as transcript_mod
    import model_bench
    import explain as explain_mod
    import livenotes
    import asr_server

# 情境：同仁看到的是「錄音裡主要說什麼語言 → 拿到什麼」，背後對應主程式的模式代號
DEFAULT_SCENARIOS = [
    {"id": "zh", "mode": "zh", "title": "中文", "subtitle": "中文逐字稿", "flag": "中"},
    {"id": "id2zh", "mode": "id2zh", "title": "印尼文", "subtitle": "翻成中文", "flag": "ID"},
    {"id": "vi2zh", "mode": "vi2zh", "title": "越南文", "subtitle": "翻成中文", "flag": "VI"},
    {"id": "hi2zh", "mode": "hi2zh", "title": "印地語", "subtitle": "印度・翻成中文", "flag": "HI"},
    {"id": "en2zh", "mode": "en2zh", "title": "英文", "subtitle": "翻成中文", "flag": "EN"},
    {"id": "ja2zh", "mode": "ja2zh", "title": "日文", "subtitle": "翻成中文", "flag": "日"},
    {"id": "ko2zh", "mode": "ko2zh", "title": "韓文", "subtitle": "翻成中文", "flag": "韓"},
]

# 即時字幕：選「對方說什麼語言」，勾「我也要說話」就改用雙向（我說中文翻成對方的語言，需要麥克風）
LIVE_SCENARIOS = [
    {"id": "id", "title": "對方說印尼文", "flag": "ID", "mode": "id2zh", "bidi": "id_zh"},
    {"id": "vi", "title": "對方說越南文", "flag": "VI", "mode": "vi2zh", "bidi": "vi_zh"},
    {"id": "hi", "title": "對方說印地語", "flag": "HI", "mode": "hi2zh", "bidi": "hi_zh"},
    {"id": "en", "title": "對方說英文", "flag": "EN", "mode": "en2zh", "bidi": "en_zh"},
    {"id": "ja", "title": "對方說日文", "flag": "日", "mode": "ja2zh", "bidi": "ja_zh"},
    {"id": "ko", "title": "對方說韓文", "flag": "韓", "mode": "ko2zh", "bidi": "ko_zh"},
    {"id": "zh", "title": "大家都說中文", "flag": "中", "mode": "zh", "bidi": None},
    # 外語同仁自己的電腦：對方（例如老師）說中文，翻成自己的語言看
    {"id": "zh2id", "title": "對方說中文，翻成印尼文", "flag": "→ID", "mode": "zh2id", "bidi": None},
    {"id": "zh2vi", "title": "對方說中文，翻成越南文", "flag": "→VI", "mode": "zh2vi", "bidi": None},
    {"id": "zh2hi", "title": "對方說中文，翻成印地語", "flag": "→HI", "mode": "zh2hi", "bidi": None},
    {"id": "zh2en", "title": "對方說中文，翻成英文", "flag": "→EN", "mode": "zh2en", "bidi": None},
]

# 教室模式（同一支麥克風，中文與這些語言互相翻譯）可以用的情境
ROOM_SCENARIOS = ("id", "vi", "hi", "en")

# 外語對外語（r17）：「你說什麼語言」選了這些語言時，對方說另一種外語也能直接翻成你的語言（不經過中文）
FOREIGN_ME = ("id", "vi", "hi", "en")


def live_mode(sc_id, me="zh", speak=False, room=False):
    """即時字幕的情境 → (主程式的 --mode, 是否教室模式, 畫面上顯示的模式)；不支援回傳 None。
    me＝同仁自己說的語言。中文（預設）照原本的情境表；外語同仁：
      - 對方說中文（zh2<me>）：單向翻成自己的語言；教室模式＝中文與自己的語言互翻
      - 對方說另一種外語 A：單向 A→me；「我也要說話」＝雙向 A_me；教室模式＝A 與 me 互翻"""
    if me not in FOREIGN_ME:
        sc = next((x for x in LIVE_SCENARIOS if x["id"] == sc_id), None)
        if not sc:
            return None
        room = bool(room) and sc["id"] in ROOM_SCENARIOS
        mode = sc["mode"] if room else (sc["bidi"] if (speak and sc["bidi"]) else sc["mode"])
        return mode, room, (f"{sc['id']}_zh" if room else mode)
    if sc_id == f"zh2{me}":
        return (f"{me}2zh", True, f"{me}_zh") if room else (sc_id, False, sc_id)
    if sc_id in FOREIGN_ME and sc_id != me:
        one = f"{sc_id}2{me}"
        if room:
            return one, True, f"{sc_id}_{me}"
        if speak:
            return f"{sc_id}_{me}", False, f"{sc_id}_{me}"
        return one, False, one
    return None

_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".mp4", ".mkv", ".webm", ".avi", ".aac", ".wma", ".mov"}
_MAX_UPLOAD_MB = int(os.environ.get("PCG_SIMPLE_MAX_UPLOAD_MB", "2048"))
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_SESSION_RE = re.compile(r"記錄檔\s+(\S+?)/?\s*$")
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

# 產出檔的顯示名稱（依檔名開頭判斷，排序也照這個順序）
# kind 是給畫面翻譯用的代碼（多國語言），label 是中文的備用名稱
_OUTPUT_KINDS = [
    ("摘要", ".html", "會議紀錄（網頁）", "primary", "minutes_html"),
    ("摘要", ".txt", "會議紀錄（文字檔）", "", "minutes_txt"),
    ("時間逐字稿", ".html", "逐字稿（可點時間播放錄音）", "", "transcript_html"),
    ("時間逐字稿", ".txt", "逐字稿（文字檔）", "", "transcript_txt"),
    ("時間逐字稿", ".srt", "字幕檔 SRT", "", "srt"),
    ("時間逐字稿", ".vtt", "字幕檔 VTT", "", "vtt"),
]


def llm_scope(style, host, internal=False, gateway=False):
    """翻譯與會議紀錄的文字送到哪裡：group＝集團 Open WebUI；external＝公司外部；internal＝公司內部的伺服器。
    r29：類型選「內部伺服器」但位址是公司外部的網域或公網 IP 時照外部處理（原本只看 IT 選的類型，
    填了外部網址同仁頁面還是顯示「公司內部」）。內部服務用網域名稱時 IT 勾「這是公司內部的伺服器」。
    r37：類型選「公司內部的 AI 閘道」（OpenAI 相容的路徑，例如 LiteLLM；設定檔記 pcg_simple.llm_gateway）是公司內部；
    選「外部 AI 服務」的不管位址都是外部"""
    if style == "openwebui":
        return "group"
    if style == "openai":
        return "internal" if gateway else "external"
    host = str(host or "").strip()
    if host and not internal and not asr_api._private_host(host):
        return "external"
    return "internal"


SCOPE_ORDER = ("local", "internal", "group", "external")


def sum_llm(cfg):
    """會議紀錄另外用的那一台大模型（0.11.0）→ {"url", "style", "gateway", "key_set", "scope"}；沒設、或不是伺服器模式 → None。
    style：openwebui／openai／auto（跟主要那一台同樣的寫法）"""
    cfg = cfg if isinstance(cfg, dict) else {}
    s = cfg.get("pcg_simple") if isinstance(cfg.get("pcg_simple"), dict) else {}
    url = str(cfg.get("sum_llm_url") or "").strip()
    if not url or s.get("backend") != "server":
        return None
    style = cfg.get("sum_llm_api_style") if cfg.get("sum_llm_api_style") in LLM_STYLES else "auto"
    gateway = bool(s.get("sum_llm_gateway")) and style == "openai"
    host = parse_llm(url, keep_v1=True)[1]
    return {"url": url, "style": style, "gateway": gateway,
            "key_set": bool(str(cfg.get("sum_llm_api_key") or "").strip()),
            "scope": llm_scope(None if style == "auto" else style, host, False, gateway)}


def worst_scope(*scopes):
    """幾個「資料送到哪裡」裡最外面的那一個（同仁頁只顯示一個）"""
    return max((x for x in scopes if x in SCOPE_ORDER), key=SCOPE_ORDER.index, default="local")


def asr_api_on(s):
    """語音辨識 API（r24）：IT 開了而且填了網址"""
    a = (s or {}).get("asr_api")
    return bool(isinstance(a, dict) and a.get("enabled") and str(a.get("url") or "").strip())


def asr_api_scope(s):
    """語音辨識 API 把聲音送到哪裡："" （沒開）／"internal"／"external" """
    if not asr_api_on(s):
        return ""
    a = s["asr_api"]
    return asr_api.scope(a.get("url"), bool(a.get("internal")))


IDLE_DEFAULT_MIN = 20


def idle_minutes(s):
    """太久沒有字幕自動結束（r33）：幾分鐘（0＝不自動結束）。IT 設定頁可以改，沒設過用 20 分鐘"""
    try:
        v = int(float((s or {}).get("live_idle_min", IDLE_DEFAULT_MIN)))
    except (TypeError, ValueError):
        v = IDLE_DEFAULT_MIN
    return max(0, min(600, v))


def glossary_sync(base_dir, s):
    """詞庫（r23）：把 IT 設定頁填的＋公司共用資料夾的 glossary.txt 寫成主程式讀的檔。出錯不影響字幕與錄音"""
    try:
        return glossary.sync(base_dir, s)
    except Exception:  # noqa: BLE001
        return {"count": 0, "share_count": 0}


def local_model_ok(base_dir, name):
    """本機辨識模型：pack:<id> 要真的裝在這台；沒有（被移除、設定檔從別台複製）就用內建的 small，不讓字幕或錄音失敗。
    "auto"（r21，即時字幕預設）：依這台電腦的規格選（group/hwtier.py）"""
    if name == "auto":
        from group import hwtier
        name = hwtier.pick(base_dir)["model"]
    if isinstance(name, str) and name.startswith("pack:") and not model_packs.find(base_dir, name[5:], "asr"):
        return "small"
    return name


def profile(s, has_gpu=True):
    """混合模式：依 pcg_simple.backend 決定怎麼跑。
    - "local"（預設，沒有 GPU 伺服器時）：全部在這台電腦的 CPU 上跑。辨識用小模型、翻譯用 M2M100（可商用），
      不產出 AI 會議紀錄（摘要要大模型，CPU 太慢、品質太差）；只出翻譯好的逐字稿與字幕檔
    - "server"：辨識交給 GPU 伺服器（config.json 的 remote_whisper）、翻譯與會議紀錄交給 LLM 伺服器（llm_host）
    IT 之後有了 GPU 伺服器，把 backend 改成 "server"、填好兩台伺服器的位址就切過去，同仁電腦不用重裝
    回傳的 engine＝字幕與逐字稿用什麼翻譯；llm＝有沒有大模型可以用（會議紀錄、即時紀要、AI 解釋、改正聽錯的詞）。
    伺服器模式可以把翻譯留在這台電腦（translate_engine = "local"）：大模型只做會議紀錄那些，
    適合每分鐘用量有上限的外部服務（免費方案撐不住每一句都翻）"""
    local = (s.get("backend") or "local") != "server"
    if local:
        return {"backend": "local", "engine": "m2m", "llm": False, "summarize": False,
                "file_model": s.get("local_file_model") or "small",
                "live_model": s.get("local_live_model") or "auto",
                "diarize": bool(s.get("diarize", False)), "local_asr": True}
    engine = "m2m" if s.get("translate_engine") == "local" else "llm"
    if not has_gpu:
        # 伺服器模式但只接大模型伺服器（例如集團的 Open WebUI）：辨識留在這台電腦（小模型），翻譯與會議紀錄交給大模型
        return {"backend": "server", "engine": engine, "llm": True, "summarize": True,
                "file_model": s.get("local_file_model") or "small",
                "live_model": s.get("local_live_model") or "auto",
                "diarize": bool(s.get("diarize", False)), "local_asr": True}
    return {"backend": "server", "engine": engine, "llm": True, "summarize": True,
            "file_model": s.get("asr_model") or "large-v3-turbo",
            "live_model": s.get("live_model") or s.get("asr_model") or "large-v3-turbo",
            "diarize": bool(s.get("diarize", True)), "local_asr": False}


def _strip_name(name):
    """上傳檔名只留檔名本身，去掉目錄成分與危險字元；副檔名必須是音訊／影片"""
    base = os.path.basename((name or "").replace("\\", "/")).strip()
    stem, ext = os.path.splitext(base)
    if ext.lower() not in _AUDIO_EXTS:
        return None
    stem = re.sub(r"[^\w一-鿿\-. ]+", "_", stem).strip(" ._") or "錄音"
    return stem[:80] + ext.lower()


class SimpleQueue:
    """簡易版的工作佇列：一次處理一件，狀態存在 group_data/jobs.json（重新啟動後還看得到結果）"""

    def __init__(self, base_dir: Path, settings_fn, has_gpu_fn=lambda: True):
        self.base = base_dir
        self.settings = settings_fn
        self.has_gpu = has_gpu_fn
        self.data_dir = base_dir / "group_data"
        self.upload_dir = base_dir / "recordings" / "simple"
        self.data_dir.mkdir(exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.db = self.data_dir / "jobs.json"
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.jobs = self._load()
        self.proc = None
        threading.Thread(target=self._worker, daemon=True, name="pcg-simple-worker").start()

    # ── 狀態存取 ──
    def _load(self):
        try:
            jobs = json.loads(self.db.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        for j in jobs.values():
            if j.get("state") == "running":      # 上次處理到一半伺服器就重新啟動了
                j.update(state="failed", error="處理途中伺服器重新啟動，請重新送出", error_code="restarted",
                         finished=time.time())
        return jobs

    def _save(self):
        tmp = self.db.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.jobs, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.db)

    def _prune(self):
        keep = float(self.settings().get("keep_days", 14)) * 86400
        now = time.time()
        for jid in [k for k, j in self.jobs.items()
                    if j.get("finished") and now - j["finished"] > keep]:
            del self.jobs[jid]

    def add(self, owner, filename, path, scenario, topic, speakers, notes=""):
        jid = time.strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(3)
        with self.lock:
            self._prune()
            self.jobs[jid] = {"id": jid, "owner": owner, "file": filename, "path": str(path),
                              "scenario": scenario["id"], "mode": scenario["mode"],
                              "scenario_title": f"{scenario['title']}會議" if not scenario["title"].endswith("會議")
                              else scenario["title"], "topic": topic, "speakers": speakers,
                              "notes": notes,        # 這場會議的資料（r32）：只給主程式用，不放進清單
                              "state": "queued", "created": time.time(), "started": None, "finished": None,
                              "error": "", "out_dir": "", "stage": ""}
            self._save()
        self.wake.set()
        return jid

    def add_minutes(self, owner, text, title, mode):
        """r33：即時字幕的逐字稿 → 會議紀錄（主程式的 --summarize；只在伺服器模式）。
        逐字稿先寫到 logs/live_<編號>/，處理完會議紀錄也搬到同一個資料夾"""
        jid = time.strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(3)
        d = self.base / "logs" / f"live_{jid}"
        d.mkdir(parents=True, exist_ok=True)
        src = d / "即時字幕_時間逐字稿.txt"
        src.write_text(text, encoding="utf-8")
        with self.lock:
            self._prune()
            self.jobs[jid] = {"id": jid, "owner": owner, "file": title, "path": str(src), "kind": "minutes",
                              "scenario": "live", "mode": mode, "scenario_title": "即時字幕",
                              "topic": "", "speakers": None, "notes": "",
                              "state": "queued", "created": time.time(), "started": None, "finished": None,
                              "error": "", "out_dir": "", "stage": ""}
            self._save()
        self.wake.set()
        return jid

    def _collect_minutes(self, job):
        """--summarize 把會議紀錄寫在 logs/ 最上層（摘要_日期時間.txt／.html）：搬到這件工作自己的資料夾"""
        d = Path(job["path"]).parent
        logs = self.base / "logs"
        since = (job.get("started") or time.time()) - 2
        try:
            for f in logs.iterdir():
                if f.is_file() and "摘要" in f.name and f.suffix.lower() in (".txt", ".html") \
                        and f.stat().st_mtime >= since:
                    f.replace(d / f.name)
        except OSError:
            pass
        return str(d.relative_to(self.base)).replace("\\", "/")

    def list_for(self, owner):
        with self.lock:
            queued = sorted((j for j in self.jobs.values() if j["state"] == "queued"), key=lambda j: j["created"])
            pos = {j["id"]: i + 1 for i, j in enumerate(queued)}
            running = any(j["state"] == "running" for j in self.jobs.values())
            out = []
            for j in sorted(self.jobs.values(), key=lambda j: j["created"], reverse=True):
                if j["owner"] != owner:
                    continue
                item = {k: j.get(k, "") for k in ("id", "file", "scenario", "scenario_title", "topic", "state",
                                                  "created", "started", "finished", "error", "error_code",
                                                  "stage")}
                if j["state"] == "queued":
                    item["ahead"] = pos[j["id"]] - 1 + (1 if running else 0)
                if j["state"] == "done":
                    item["outputs"] = self.outputs(j)
                out.append(item)
            return out

    def get(self, jid):
        with self.lock:
            return dict(self.jobs[jid]) if jid in self.jobs else None

    def cancel(self, jid, owner):
        with self.lock:
            j = self.jobs.get(jid)
            if not j or j["owner"] != owner:
                return False
            if j["state"] == "queued":
                j.update(state="cancelled", finished=time.time())
                self._save()
                return True
            if j["state"] == "running" and self.proc and self.proc.poll() is None:
                j["cancel"] = True
                self.proc.terminate()
                return True
            return False

    def outputs(self, job):
        """這件工作產出的檔案（會議紀錄、逐字稿、字幕）"""
        d = self.out_path(job)
        if not d:
            return []
        files = []
        for prefix, ext, label, style, kind in _OUTPUT_KINDS:
            for f in sorted(d.iterdir()):
                # 檔名像「印尼翻中_摘要_會議_20261104.html」「印尼翻中_時間逐字稿_會議_….srt」
                is_kind = ("_摘要" in f.name or f.name.startswith("摘要")) if prefix == "摘要" \
                    else ("時間逐字稿" in f.name and "摘要" not in f.name)
                if f.suffix.lower() == ext and is_kind and not any(x["name"] == f.name for x in files):
                    files.append({"name": f.name, "label": label, "style": style, "kind": kind,
                                  "size_kb": round(f.stat().st_size / 1024, 1)})
        return files

    def out_path(self, job):
        rel = job.get("out_dir")
        if not rel:
            return None
        d = (self.base / rel).resolve()
        logs = (self.base / "logs").resolve()
        if logs not in d.parents or not d.is_dir():
            return None
        return d

    # ── 背景處理 ──
    def _next(self):
        with self.lock:
            queued = sorted((j for j in self.jobs.values() if j["state"] == "queued"), key=lambda j: j["created"])
            if not queued:
                return None
            j = queued[0]
            j.update(state="running", started=time.time(), stage="prepare")
            self._save()
            return dict(j)

    def _args(self, job):
        s = self.settings()
        if job.get("kind") == "minutes":           # r33：即時字幕的逐字稿 → 會議紀錄（不用辨識）
            args = [sys.executable, str(self.base / "translate_meeting.py"), "--summarize", job["path"]]
            if s.get("summary_model"):
                args += ["--summary-model", s["summary_model"]]
            return args
        glossary_sync(self.base, s)                # 詞庫（r23）：主程式讀 group_data/glossary.txt
        meeting_notes.save(self.base, job.get("notes") or "")     # 這場會議的資料（r32）；沒有就清掉上一場的
        pf = profile(s, self.has_gpu())
        args = [sys.executable, str(self.base / "translate_meeting.py"),
                "--input", job["path"], "--mode", job["mode"], "-m",
                local_model_ok(self.base, pf["file_model"]) if pf["local_asr"] else pf["file_model"]]
        if pf["summarize"]:
            args.append("--summarize")
            if s.get("summary_model"):
                args += ["--summary-model", s["summary_model"]]
        if pf["local_asr"]:
            args.append("--local-asr")
            # IT 指定的語言模型包（例如越南文用 PhoWhisper）：只用在「對方的語言」錄音（id2zh、vi2zh、hi2zh 與轉錄）
            # r25：中文也可以指定（Breeze ASR 25）；雙向的模式（有底線）兩種語言都有，照舊用多語模型
            _m = job["mode"]
            lang = (_m.split("2")[0] if "2" in _m else _m) if "_" not in _m else ""
            lang = lang if lang in ("id", "vi", "hi", "zh") else ""
            pack = lang and model_packs.asr_model_for(self.base, s, lang, "file")
            if pack:
                args[args.index("-m") + 1] = pack
        if job["mode"] not in ("zh", "en", "ja", "ko", "id", "vi", "hi"):
            args += ["-e", pf["engine"]]
            if pf["engine"] == "llm" and s.get("llm_model"):
                args += ["--llm-model", s["llm_model"]]
        if pf["diarize"]:
            args.append("--diarize")
            if job.get("speakers"):
                args += ["--num-speakers", str(int(job["speakers"]))]
        if job.get("topic"):
            args += ["--topic", job["topic"]]
        return args

    def _worker(self):
        while True:
            job = self._next()
            if job is None:
                self.wake.wait(timeout=5)
                self.wake.clear()
                continue
            self._run(job)

    def _run(self, job):
        log_path = self.data_dir / f"job_{job['id']}.log"
        out_dir, tail = "", []
        rc = -1
        try:
            # PCG_NONINTERACTIVE：處理完不開視窗、不等「按 ESC 鍵退出」（否則工作永遠不會結束）
            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1",
                       PCG_NONINTERACTIVE="1")
            with open(log_path, "w", encoding="utf-8") as log:
                self.proc = subprocess.Popen(self._args(job), cwd=str(self.base), env=env,
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                             errors="replace", bufsize=1)
                try:                                  # 主程式偶爾會問「確定開始？」之類的問題：一律回答 y
                    self.proc.stdin.write("y\n" * 40)
                    self.proc.stdin.close()
                except OSError:
                    pass
                for line in self.proc.stdout:
                    clean = _ANSI.sub("", line).rstrip()
                    log.write(clean + "\n")
                    if not clean.strip():
                        continue
                    tail = (tail + [clean.strip()])[-12:]
                    m = _SESSION_RE.search(clean)
                    if m and not out_dir:
                        out_dir = m.group(1).rstrip("/")
                    stage = _stage_of(clean)
                    if stage:
                        with self.lock:
                            if job["id"] in self.jobs:
                                self.jobs[job["id"]]["stage"] = stage
                rc = self.proc.wait()
                self.proc.stdout.close()
        except Exception as e:                         # 啟動不了（找不到 Python 之類）
            tail.append(f"{type(e).__name__}: {e}")
        finally:
            self.proc = None
        with self.lock:
            j = self.jobs.get(job["id"])
            if j is None:
                return
            if j.get("kind") == "minutes" and rc == 0:
                out_dir = self._collect_minutes(j)
            j["out_dir"] = out_dir
            j["finished"] = time.time()
            if j.get("cancel"):
                j.update(state="cancelled", error="已取消")
            elif rc == 0 and self.outputs(j):
                j.update(state="done", stage="done")
            else:
                code, msg = _error_of(tail, rc)
                j.update(state="failed", error=msg, error_code=code)
            self._save()


def _stage_of(line):
    """從主程式的輸出猜目前在做什麼（給同仁看的進度，不求精確）。回傳代碼，畫面依語言顯示"""
    for key, code in (("轉檔", "convert"), ("講者辨識", "diarize"), ("Diariz", "diarize"),
                      ("翻譯", "translate"), ("校正", "correct"), ("會議分析", "summary"),
                      ("摘要", "summary"), ("辨識", "asr"), ("處理完成", "finishing")):
        if key in line:
            return code
    return ""


def _error_of(tail, rc):
    """回傳 (代碼, 細節)：代碼給畫面翻譯，細節是主程式的原文（給 IT 查問題）"""
    for line in reversed(tail):
        if "[錯誤]" in line or "Error" in line or "錯誤" in line:
            return "detail", re.sub(r"^\[錯誤\]\s*", "", line)[:200]
    if rc == 0:
        return "no_output", "處理完成但沒有產出檔案：可能是錄音的語言選錯，或錄音沒有人聲"
    return "failed", f"處理失敗（錯誤碼 {rc}），請把這件工作的編號告訴 IT"


_VERSION = {}


def app_version(base_dir: Path):
    """顯示在畫面上的版本：安裝檔版本（發布流程寫進 group/version.json）、commit、原作者版本。
    沒有 version.json（git 直接拿來用、CI 測試包）時顯示 dev＋commit"""
    key = str(base_dir)
    if key in _VERSION:
        return _VERSION[key]
    v = {"version": "dev", "commit": "", "upstream": ""}
    try:
        v.update({k: str(x) for k, x in json.loads((base_dir / "group" / "version.json").read_text(encoding="utf-8")).items()
                  if k in v and x})
    except (OSError, ValueError):
        pass
    if not v["commit"] and (base_dir / ".git").exists():
        try:
            v["commit"] = subprocess.run(["git", "-C", str(base_dir), "rev-parse", "--short", "HEAD"], capture_output=True,
                                         text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        with open(base_dir / "translate_meeting.py", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'APP_VERSION = "([^"]+)"', line)
                if m:
                    v["upstream"] = m.group(1)
                    break
    except OSError:
        pass
    _VERSION[key] = v
    return v


LLM_STYLES = ("openwebui", "openai")    # 沒設＝內部 Ollama／OpenAI 相容自動偵測（RTX Spark、自建伺服器）


def parse_llm(text, keep_v1=False):
    """大模型伺服器位址 → (base_url, host, port, None)；格式不對 → (None, None, None, 說明)。
    可填「主機」「主機:連接埠」（Ollama，預設 11434）或完整網址 http(s)://主機[:連接埠][/路徑]（Open WebUI、反向代理）。
    keep_v1：外部 AI 服務的 base URL 原樣保留（…/v1、…/v1beta/openai），程式直接在後面接 /chat/completions"""
    s = (text or "").strip().rstrip("/")
    if not s:
        return None, None, None, "沒有填位址"
    scheme, given = "http", False
    low = s.lower()
    if low.startswith(("http://", "https://")):
        scheme, given = ("https" if low.startswith("https://") else "http"), True
        s = s.split("://", 1)[1]
    elif "://" in s:
        return None, None, None, "只支援 http:// 或 https://"
    hostport, _, path = s.partition("/")
    path = ("/" + path.strip("/")) if path.strip("/") else ""
    if path.lower().endswith("/v1") and not keep_v1:
        path = path[:-3]
    if not re.fullmatch(r"[A-Za-z0-9._\-/~%]*", path):
        return None, None, None, "路徑格式不正確"
    m = re.fullmatch(r"(\[[0-9A-Fa-f:.]+\]|[A-Za-z0-9.\-]{1,253})(?::(\d{1,5}))?", hostport)
    if not m:
        return None, None, None, f"位址格式不正確：{text.strip()}"
    host = m.group(1)
    port = int(m.group(2)) if m.group(2) else ((443 if scheme == "https" else 80) if given else 11434)
    if not 1 <= port <= 65535:
        return None, None, None, f"連接埠 {port} 超出範圍"
    hp = host if (scheme, port) in (("http", 80), ("https", 443)) else f"{host}:{port}"
    return f"{scheme}://{hp}{path}", host, port, None


_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")


def parse_range(header, size):
    """HTTP Range 標頭 → (開始, 結束)（含頭含尾）；沒有標頭回 None；範圍不對回 False"""
    if not header:
        return None
    m = _RANGE_RE.match(str(header).strip())
    if not m or (not m.group(1) and not m.group(2)) or size <= 0:
        return False
    if not m.group(1):                                # bytes=-500：最後 500 個位元組
        n = int(m.group(2))
        return (max(0, size - n), size - 1) if n > 0 else False
    a = int(m.group(1))
    b = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
    return (a, b) if a <= b and a < size else False


def ranged_file(path, range_header, media_type):
    """送出一個檔案，支援 Range（錄音回放要跳到中間：瀏覽器會只要其中一段）。
    錄音進行中檔案還在變大：大小以這一刻為準"""
    from fastapi.responses import Response, StreamingResponse
    size = Path(path).stat().st_size
    rng = parse_range(range_header, size)
    base = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    if rng is False:
        return Response(status_code=416, headers={**base, "Content-Range": f"bytes */{size}"})
    a, b = rng if rng else (0, size - 1)

    def chunks():
        left = b - a + 1
        with open(path, "rb") as f:
            f.seek(a)
            while left > 0:
                buf = f.read(min(262144, left))
                if not buf:
                    return
                left -= len(buf)
                yield buf
    headers = {**base, "Content-Length": str(max(0, b - a + 1))}
    if rng:
        headers["Content-Range"] = f"bytes {a}-{b}/{size}"
    return StreamingResponse(chunks(), status_code=206 if rng else 200, media_type=media_type, headers=headers)


def register(app, base_dir: Path, is_local, pw_hash, pw_match, config_file: Path, write_config,
             start_live=None, live_running=None, live_args=None, set_view_password=None, gpu_alive=None,
             update_hooks=None, stop_live=None, reply=None, transcript=None, reply_bg=None, broadcast=None):
    """把簡易版的路由掛到 WebUI 的 FastAPI app 上（webui.py 呼叫）。
    start_live(body)：用 WebUI 原本的方式啟動即時字幕；live_running()：WebUI 是否正在跑；
    stop_live()：停止即時字幕（首頁「字幕進行中」旁的停止按鈕）"""
    from fastapi import File, Form, Request, UploadFile
    from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

    def _gpu_alive(host, port):
        import urllib.request
        try:
            with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=2) as r:
                return r.status == 200
        except Exception:
            return False
    alive_fn = gpu_alive or _gpu_alive
    _alive_cache = {}

    def has_gpu():
        """有設 GPU 伺服器、而且現在連得上。連不上（關機、斷線）就照「沒有 GPU」處理：辨識改在這台電腦用小模型，
        不要讓主程式在 CPU 上硬跑 large-v3-turbo（i5 筆電會慢到不能用）。結果記 20 秒，避免每次都等逾時"""
        try:
            c = json.loads(config_file.read_text(encoding="utf-8")) if config_file.exists() else {}
        except (OSError, ValueError):
            c = {}
        if asr_api_on(c.get("pcg_simple")):
            return False                # 語音辨識 API（r24）優先：主程式走「這台電腦辨識」的流程，每一段送 API、失敗才真的在本機辨識
        rw = c.get("remote_whisper")
        if not (isinstance(rw, dict) and rw.get("host")):
            return False
        key = (str(rw["host"]), int(rw.get("whisper_port") or 8978))
        hit = _alive_cache.get(key)
        if hit and time.time() - hit[0] < 20:
            return hit[1]
        ok = bool(alive_fn(*key))
        _alive_cache[key] = (time.time(), ok)
        return ok

    def settings():
        try:
            cfg = json.loads(config_file.read_text(encoding="utf-8")) if config_file.exists() else {}
        except (OSError, ValueError):
            cfg = {}
        s = cfg.get("pcg_simple") or {}
        return s if isinstance(s, dict) else {}

    def migrate_password():
        """設定檔裡的明文密碼換成雜湊（比照 WebUI 的做法）"""
        try:
            cfg = json.loads(config_file.read_text(encoding="utf-8")) if config_file.exists() else {}
            s = cfg.get("pcg_simple")
            if isinstance(s, dict) and s.get("password"):
                s["password_hash"] = pw_hash(s.pop("password"))
                write_config(cfg)
        except (OSError, ValueError):
            pass

    # 佇列（含背景執行緒）與密碼轉換都等第一次有人用到才做：import webui（例如測試）時不改設定檔、不開執行緒
    _state = {}
    _state_lock = threading.Lock()

    def ensure():
        with _state_lock:
            if "q" not in _state:
                migrate_password()
                _state["q"] = SimpleQueue(base_dir, settings, has_gpu)
        return _state["q"]

    class _LazyQueue:
        def __getattr__(self, name):
            return getattr(ensure(), name)

    queue = _LazyQueue()
    html_path = Path(__file__).with_name("simple.html")

    def scenarios():
        sc = settings().get("scenarios")
        return sc if isinstance(sc, list) and sc else DEFAULT_SCENARIOS

    def auth(request: Request):
        """回傳 (owner, 錯誤回應)；owner 是瀏覽器自己產生的代號"""
        ensure()                       # 先把設定檔的明文密碼換成雜湊，否則剛設好密碼後的第一個請求會不用密碼就通過
        h = settings().get("password_hash", "")
        if h and not is_local(request) and not pw_match(request.headers.get("X-Simple-Token", ""), h):
            return None, JSONResponse({"ok": False, "need_password": True, "code": "need_password",
                                       "error": "請輸入同仁密碼"}, status_code=401)
        owner = request.headers.get("X-Client-Id", "")
        if not _ID_RE.match(owner):
            return None, JSONResponse({"ok": False, "code": "bad_client", "error": "瀏覽器代號不正確，請重新整理頁面"},
                                    status_code=400)
        return owner, None

    # r39：靈咕（Lingu，戴耳機的貓頭鷹小精靈）的圖：頁面標題、等待字幕、導覽、分頁圖示。
    # 公開的圖，不需要密碼（來源 IP 限制照樣適用）；只給 group/lingu 裡的 lingu-*.png
    lingu_dir = Path(__file__).with_name("lingu")

    @app.get("/simple/lingu/{name}")
    async def simple_lingu(name: str):
        p = lingu_dir / name
        if not re.fullmatch(r"lingu-[a-z0-9]+\.png", name) or not p.is_file():
            return JSONResponse({"ok": False, "code": "not_found", "error": "找不到圖"}, status_code=404)
        return FileResponse(str(p), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/simple", response_class=HTMLResponse)
    async def simple_page():
        return HTMLResponse(html_path.read_text(encoding="utf-8"))

    @app.get("/simple/live", response_class=HTMLResponse)
    async def simple_live_page():
        """精簡字幕畫面（五種語言、我要看的語言）。字幕內容沿用 WebUI 的 /ws 即時推送"""
        return HTMLResponse(Path(__file__).with_name("live.html").read_text(encoding="utf-8"))

    @app.get("/api/simple/config")
    async def simple_config(request: Request):
        owner, err = auth(request)
        if err:
            return err
        pf = profile(settings(), has_gpu())
        return {"ok": True, "scenarios": [{k: s.get(k, "") for k in ("id", "title", "subtitle", "flag")}
                                          for s in scenarios()],
                "max_upload_mb": _MAX_UPLOAD_MB, "backend": pf["backend"], "minutes": pf["summarize"],
                "version": app_version(base_dir), "data_scope": data_scope(pf),
                "asr_scope": asr_api_scope(settings()),
                "support": str(settings().get("support_contact") or "")}

    def data_scope(pf):
        """畫面上「資料送到哪裡」：local＝只在這台電腦；internal＝這台＋公司內部伺服器；
        group＝集團 Open WebUI；external＝公司外部的 AI 服務（IT 設定頁選的伺服器類型）"""
        if pf["backend"] != "server":
            return "local"
        cfg = read_cfg()
        s = settings()
        main = llm_scope(cfg.get("llm_api_style"), cfg.get("llm_host"), s.get("llm_internal"), s.get("llm_gateway"))
        alt = sum_llm(cfg)                         # 0.11.0：會議紀錄另外用一台時，顯示兩台裡比較外面的那個
        return worst_scope(main, alt["scope"]) if alt else main

    @app.get("/api/simple/jobs")
    async def simple_jobs(request: Request):
        owner, err = auth(request)
        if err:
            return err
        return {"ok": True, "jobs": queue.list_for(owner)}

    @app.post("/api/simple/jobs")
    async def simple_submit(request: Request, file: UploadFile = File(...), scenario: str = Form(...),
                            topic: str = Form(""), speakers: str = Form(""), notes: str = Form("")):
        owner, err = auth(request)
        if err:
            return err
        sc = next((s for s in scenarios() if s.get("id") == scenario), None)
        if not sc:
            return JSONResponse({"ok": False, "code": "pick_language", "error": "請選擇錄音的語言"}, status_code=400)
        name = _strip_name(file.filename)
        if not name:
            return JSONResponse({"ok": False, "code": "bad_file", "error": "只接受錄音或影片檔（mp3、m4a、wav、mp4…）"},
                                status_code=400)
        spk = int(speakers) if speakers.strip().isdigit() and 1 <= int(speakers) <= 20 else None
        dest_dir = queue.upload_dir / (time.strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(3))
        dest_dir.mkdir(parents=True)
        dest = dest_dir / name
        limit, size = _MAX_UPLOAD_MB * 1048576, 0
        try:
            with open(dest, "wb") as f:
                while True:
                    chunk = await file.read(1048576)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > limit:
                        raise ValueError(f"檔案超過上限 {_MAX_UPLOAD_MB} MB")
                    f.write(chunk)
        except ValueError as e:
            dest.unlink(missing_ok=True)
            dest_dir.rmdir()
            return JSONResponse({"ok": False, "code": "too_large", "error": str(e)}, status_code=413)
        jid = queue.add(owner, name, dest, sc, topic.strip()[:60], spk, meeting_notes.clean(notes))
        return {"ok": True, "id": jid}

    @app.post("/api/simple/jobs/{jid}/cancel")
    async def simple_cancel(request: Request, jid: str):
        owner, err = auth(request)
        if err:
            return err
        return {"ok": queue.cancel(jid, owner)}

    @app.get("/simple/files/{jid}/{name}")
    async def simple_file(request: Request, jid: str, name: str):
        # 逐字稿 HTML 用相對路徑載入同資料夾的錄音：瀏覽器帶不了標頭，所以這條用網址上的 ?k=（工作的下載代號）
        job = queue.get(jid)
        # 還沒產生過下載代號的工作一律拿不到（r33：原本兩邊都是空字串會比對成功，接著出錯變成 500）
        if not job or not job.get("dl_key") or not secrets.compare_digest(
                request.query_params.get("k", "") or request.cookies.get(f"pcg_{jid}", ""), job["dl_key"]):
            return JSONResponse({"ok": False, "error": "找不到檔案或連結已失效"}, status_code=404)
        d = queue.out_path(job)
        target = (d / name).resolve() if d else None
        if not target or target.parent != d or not target.is_file():
            return JSONResponse({"ok": False, "error": "找不到檔案"}, status_code=404)
        resp = FileResponse(str(target))
        resp.set_cookie(f"pcg_{jid}", job["dl_key"], httponly=True, samesite="strict", path=f"/simple/files/{jid}/")
        return resp

    @app.get("/api/simple/jobs/{jid}/link")
    async def simple_link(request: Request, jid: str):
        """下載連結（每件工作一組隨機代號，只有送件的瀏覽器拿得到）"""
        owner, err = auth(request)
        if err:
            return err
        with queue.lock:
            j = queue.jobs.get(jid)
            if not j or j["owner"] != owner:
                return JSONResponse({"ok": False, "error": "找不到這件工作"}, status_code=404)
            if not j.get("dl_key"):
                j["dl_key"] = secrets.token_urlsafe(18)
                queue._save()
            return {"ok": True, "key": j["dl_key"]}

    def _lan_ips():
        """這台電腦在區網上的 IPv4（給別台電腦連進來用）"""
        import socket
        ips = []
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ips.append(info[4][0])
        except OSError:
            pass
        try:                                  # 預設路由那張網卡（不會真的送封包）
            s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s_.connect(("10.255.255.255", 1))
            ips.insert(0, s_.getsockname()[0])
            s_.close()
        except OSError:
            pass
        out = []
        for ip in ips:
            if ip not in out and not ip.startswith(("127.", "169.254.")):
                out.append(ip)
        return out

    @app.get("/api/simple/share")
    async def simple_share(request: Request):
        """分享字幕（只在這台電腦上）：別台電腦要用的網址、目前能不能連進來、有沒有密碼"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only"}, status_code=403)
        cfg = read_cfg()
        s = cfg.get("pcg_simple") or {}
        port = request.url.port or 19781
        return {"ok": True, "allowed": bool(s.get("allow_remote_view")), "bound": bound_all(),
                "can_restart": can_restart(),
                "password_set": bool(s.get("password_hash") or (cfg.get("webui_passwords") or {}).get("read_sha256")),
                "urls": [f"http://{ip}:{port}/simple/live" for ip in _lan_ips()]}

    def bound_all():
        """這次啟動有沒有開放其他電腦連進來（launch.ps1 依 IT 設定給 PCG_WEBUI_HOST）"""
        return (os.environ.get("PCG_WEBUI_HOST") or "0.0.0.0") not in ("127.0.0.1", "localhost", "::1")

    # ─── 程式自己重新啟動（r20）：IT 改了「允許其他電腦或手機連進來看字幕」之後，同仁按一下就生效，不用去關 python.exe ───
    from group import restart as _restart
    _rs = {"on": False}

    def can_restart():
        return bool((update_hooks or {}).get("restart")) or _restart.supported(base_dir)

    @app.post("/api/simple/restart")
    async def simple_restart(request: Request, body: dict = {}):
        """只能在這台電腦上按。body.stop_live：即時字幕進行中也要重開（先停字幕）；處理錄音檔時不重開"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "restart_remote", "error": "只能在這台電腦上重新啟動"}, status_code=403)
        if not can_restart():
            return JSONResponse({"ok": False, "code": "restart_unsupported",
                                 "error": "這台電腦不能自動重新啟動，請重新開機"}, status_code=503)
        if _rs["on"]:
            return {"ok": True, "already": True}
        q = _state.get("q")
        if (q and any(j.get("state") == "running" for j in q.jobs.values())) \
                or "--input" in (((live_args() if live_args else None) or []) if live_running and live_running() else []):
            return JSONResponse({"ok": False, "code": "restart_busy_file",
                                 "error": "正在處理錄音檔，處理完再重新啟動"}, status_code=409)
        if live_running and live_running():
            if not (isinstance(body, dict) and body.get("stop_live")) or stop_live is None:
                return JSONResponse({"ok": False, "code": "restart_live",
                                     "error": "即時字幕進行中，要先停止字幕"}, status_code=409)
            await stop_live()
        hooks_ = update_hooks or {}
        try:
            (hooks_.get("restart") or _restart.relaunch)(base_dir, os.getpid(), request.url.port or 19781)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "code": "restart_failed", "error": str(e)[:300]}, status_code=500)
        _rs["on"] = True
        import asyncio
        asyncio.get_running_loop().call_later(0.8, hooks_.get("exit") or (lambda: os._exit(0)))
        return {"ok": True}

    @app.get("/api/simple/share/qr.svg")
    async def simple_share_qr(request: Request, u: str = ""):
        """QR Code（SVG，本機產生、不連網）。只接受這台電腦自己的分享網址"""
        if not is_local(request) or not re.fullmatch(r"http://[0-9.]{7,15}:\d{2,5}/simple/live", u):
            return JSONResponse({"ok": False}, status_code=400)
        try:
            import qrcode
            import qrcode.image.svg
        except ImportError:
            return JSONResponse({"ok": False, "code": "no_qrcode"}, status_code=404)
        img = qrcode.make(u, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
        return Response(img.to_string(), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})

    def notes_on():
        s = settings()
        return bool(reply_bg is not None and transcript is not None and s.get("live_notes", True) is not False
                    and profile(s, has_gpu())["llm"])

    def fix_on():
        s = settings()
        return bool(reply is not None and s.get("live_fix", False) and profile(s, has_gpu())["llm"])

    @app.get("/api/simple/live")
    async def simple_live_info(request: Request):
        """即時字幕只能在自己的電腦上開（要抓這台電腦播出來的聲音）"""
        idle_watch()                     # 太久沒有字幕自動結束（r33）
        args = live_args() if live_args else None
        mode = args[args.index("--mode") + 1] if args and "--mode" in args[:-1] else ""
        return {"ok": True, "local": bool(is_local(request)), "available": start_live is not None,
                "running": bool(live_running and live_running()),
                "mode": mode, "is_file": bool(args and "--input" in args), "version": app_version(base_dir),
                "multi_lang": settings().get("multi_lang", True) is not False,
                # 會議室字幕機（r19）：IT 有沒有開「允許其他電腦或手機連進來看字幕」，沒開就先提醒
                "remote_view": bool(settings().get("allow_remote_view", False)),
                # 設定改了但還沒重新啟動（r20）：頁面要先重開程式，手機才連得進來（或關掉分享後才真的關上）
                "bound": bound_all(), "can_restart": can_restart(),
                # 打字回覆（r32）：這一場是哪兩種語言（只辨識不翻譯的沒有）；只有收音的這台電腦能用
                "reply": (reply_mod.pair(mode) if reply is not None and args and "--input" not in args else None),
                # 沒看懂？AI 重新翻譯並解釋（r34）：伺服器模式（有大模型）才有；看字幕的人都能按
                "explain": bool(reply is not None and transcript is not None
                                and profile(settings(), has_gpu())["llm"]),
                # 即時紀要、開會中改正聽錯的詞（r35）：伺服器模式而且 IT 沒有關掉／有打開
                "notes": notes_on(), "fix": fix_on(),
                "scenarios": [{k: s[k] for k in ("id", "title", "flag")}
                              | {"can_bidi": bool(s["bidi"]), "can_room": s["id"] in ROOM_SCENARIOS}
                              for s in LIVE_SCENARIOS]}

    # ─── 聲音與麥克風（r24）：列出裝置、指定麥克風／喇叭、聲音測試（只能在這台電腦上） ───
    _meter = audio_test.Meter(backend=(update_hooks or {}).get("audio_backend"))

    def _audio_state():
        s = settings()
        d = _meter.devices()
        return {"ok": True, **d, "mic": str(s.get("mic_name") or ""), "speaker": str(s.get("speaker_name") or ""),
                "live": bool(live_running and live_running())}

    @app.get("/api/simple/audio")
    async def simple_audio(request: Request):
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "audio_remote", "error": "只能在這台電腦上設定"}, status_code=403)
        import asyncio
        return await asyncio.to_thread(_audio_state)

    @app.post("/api/simple/audio")
    async def simple_audio_save(request: Request, body: dict = {}):
        """同仁指定麥克風與喇叭（空字串＝自動，跟著 Windows 的預設裝置）。下一場字幕生效"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "audio_remote", "error": "只能在這台電腦上設定"}, status_code=403)
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        for key, field in (("mic", "mic_name"), ("speaker", "speaker_name")):
            if key in body:
                raw = str(body.get(key) or "")
                name = audio_test.clean_name(raw)
                if raw.strip() and not name:
                    return JSONResponse({"ok": False, "code": "bad_device", "error": "裝置名稱格式不正確"}, status_code=400)
                if name:
                    s[field] = name
                else:
                    s.pop(field, None)
        write_config(cfg)
        return {"ok": True, "mic": str(s.get("mic_name") or ""), "speaker": str(s.get("speaker_name") or "")}

    @app.post("/api/simple/audio/test")
    async def simple_audio_test(request: Request, body: dict = {}):
        """聲音測試：action=start 開始量（mic／speaker 是畫面上現在選的，還沒存也可以測）、stop 停止"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "audio_remote", "error": "只能在這台電腦上測試"}, status_code=403)
        import asyncio
        if body.get("action") == "stop":
            return {"ok": True, **(await asyncio.to_thread(_meter.stop))}
        if live_running and live_running():
            return JSONResponse({"ok": False, "code": "audio_live", "error": "字幕進行中，停止後再測試"}, status_code=409)
        res = await asyncio.to_thread(_meter.start, body.get("mic") or "", body.get("speaker") or "",
                                      body.get("seconds") or 12)
        return {"ok": True, **res}

    @app.get("/api/simple/audio/level")
    async def simple_audio_level(request: Request):
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "audio_remote"}, status_code=403)
        return {"ok": True, **_meter.levels()}

    # ─── 偵測到 NVIDIA 顯示卡、還沒裝 GPU 加速包：同仁頁面跳出建議（r25，只在這台電腦上） ───
    _gpus = {"list": None}

    def _gpu_hint_state():
        from group import hwtier
        if _gpus["list"] is None:
            fn = (update_hooks or {}).get("gpus") or hwtier.nvidia_gpus
            try:
                _gpus["list"] = list(fn() or [])
            except Exception:  # noqa: BLE001
                _gpus["list"] = []
        s = settings()
        h = hwtier.gpu_hint(base_dir, s, time.time(), _gpus["list"])
        return {"ok": True, **h, "url": hwtier.GPU_PACK_URL, "page": hwtier.GPU_PACK_PAGE, "mb": hwtier.GPU_PACK_MB,
                "who": "it" if s.get("update_who") == "it" else "staff"}

    @app.get("/api/simple/gpu-hint")
    async def simple_gpu_hint(request: Request):
        if not is_local(request):
            return {"ok": True, "show": False, "why": "remote"}
        import asyncio
        return await asyncio.to_thread(_gpu_hint_state)

    @app.post("/api/simple/gpu-hint")
    async def simple_gpu_hint_save(request: Request, body: dict = {}):
        """同仁按「下次再說」（7 天後再提醒）或「不要再提醒」"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only"}, status_code=403)
        from group import hwtier
        act = body.get("action")
        if act not in ("later", "never"):
            return JSONResponse({"ok": False, "code": "bad_action"}, status_code=400)
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        s["gpu_hint"] = {"off": True} if act == "never" else {"until": int(time.time()) + hwtier.HINT_LATER_DAYS * 86400}
        write_config(cfg)
        return {"ok": True}

    # ─── 開啟程式時推薦更適合的語音模型包（r25，只在這台電腦上） ───
    _mh = {"assign": {}}

    def _model_hint_state(src=""):
        from group import hwtier
        s = settings()
        now = time.time()
        if not _cat_cache.get("at") or now - _cat_cache["at"] > 600:
            cat, errs = model_packs.catalog(share=str(s.get("update_share") or ""),
                                            fetch=(update_hooks or {}).get("models_fetch"))
            _cat_cache.update(at=now, cat=cat, errs=errs)
        inst = model_packs.installed(base_dir)
        # 推薦安裝的語言模型包裝好了：指定給那個語言用（IT 還沒指定的才設）
        for pid, lang in list(_mh["assign"].items()):
            if (model_packs.JOBS.get(pid) or {}).get("state") == "done" and any(m["id"] == pid for m in inst):
                cfg = read_cfg()
                ps = cfg.setdefault("pcg_simple", {})
                cur = ps.setdefault("asr_packs", {}).setdefault(lang, {})
                for purpose in ("live", "file"):
                    cur.setdefault(purpose, pid)
                write_config(cfg)
                _mh["assign"].pop(pid, None)
        try:
            free_mb = shutil.disk_usage(base_dir).free // 1048576
        except OSError:
            free_mb = None
        src = src if src in model_packs.LANGS else ""
        hw = (update_hooks or {}).get("hw") or hwtier.probe(base_dir)
        h = hwtier.model_hint(settings(), now, hw, _cat_cache.get("cat") or {}, inst, src, free_mb)
        jobs = {k: dict(v) for k, v in model_packs.JOBS.items()}
        return {"ok": True, **h, "who": "it" if s.get("update_who") == "it" else "staff", "jobs": jobs}

    @app.get("/api/simple/model-hint")
    async def simple_model_hint(request: Request):
        if not is_local(request):
            return {"ok": True, "show": False}
        import asyncio
        return await asyncio.to_thread(_model_hint_state, str(request.query_params.get("src") or ""))

    @app.post("/api/simple/model-hint")
    async def simple_model_hint_act(request: Request, body: dict = {}):
        """同仁對推薦的回應：install（只能裝這次推薦的那一個）、later（7 天後再提醒這一個）、never（不再推薦）"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only"}, status_code=403)
        from group import hwtier
        import asyncio
        act, pid = body.get("action"), str(body.get("id") or "")
        if act == "never":
            cfg = read_cfg()
            cfg.setdefault("pcg_simple", {})["model_hint"] = {"off": True}
            write_config(cfg)
            return {"ok": True}
        st = await asyncio.to_thread(_model_hint_state, str(body.get("src") or ""))
        if not st.get("show") or st.get("id") != pid:
            return JSONResponse({"ok": False, "code": "no_pack", "error": "這個模型包現在沒有推薦"}, status_code=409)
        if act == "later":
            cfg = read_cfg()
            mh = cfg.setdefault("pcg_simple", {}).setdefault("model_hint", {})
            mh.setdefault("until", {})[pid] = int(time.time()) + hwtier.HINT_LATER_DAYS * 86400
            write_config(cfg)
            return {"ok": True}
        if act != "install":
            return JSONResponse({"ok": False, "code": "bad_action"}, status_code=400)
        if st["who"] == "it":
            return JSONResponse({"ok": False, "code": "it_only", "error": "請找 IT 安裝"}, status_code=403)
        p = (_cat_cache.get("cat") or {}).get(pid)
        if not p or not model_packs.install_async(base_dir, p, opener=(update_hooks or {}).get("models_opener")):
            return JSONResponse({"ok": False, "code": "busy", "error": "這個模型包正在安裝"}, status_code=409)
        if st.get("lang"):
            _mh["assign"][pid] = st["lang"]
        return {"ok": True}

    def use_moonshine(s):
        """英文即時字幕要不要用 Moonshine：模型在（離線資源包附）、IT 沒有關掉（english_asr = "whisper"）"""
        if asr_api_on(s):
            return False                # 語音辨識 API（r24）：英文也送 API
        return s.get("english_asr") != "whisper" and (Path(base_dir) / "models" / "moonshine").is_dir()

    @app.post("/api/simple/live/stop")
    async def simple_live_stop(request: Request):
        """首頁的「停止」：只能在這台電腦上按；正在處理錄音檔時不停"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "live_remote", "error": "只能在這台電腦上停止"}, status_code=403)
        if stop_live is None:
            return JSONResponse({"ok": False, "code": "live_unavailable", "error": "這個版本不支援"}, status_code=503)
        if not (live_running and live_running()):
            return {"ok": True, "stopped": False}
        if "--input" in ((live_args() if live_args else None) or []):
            return JSONResponse({"ok": False, "code": "live_busy_file",
                                 "error": "這台電腦正在處理錄音檔，處理完再開即時字幕"}, status_code=409)
        await stop_live()
        return {"ok": True, "stopped": True}

    @app.post("/api/simple/live")
    async def simple_live_start(request: Request, body: dict = {}):
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "live_remote", "error": "即時字幕要在自己的電腦上開：請在這台電腦安裝靈咕會議翻譯，"
                                                       "用桌面捷徑開啟"}, status_code=403)
        if start_live is None:
            return JSONResponse({"ok": False, "code": "live_unavailable", "error": "這個版本不支援即時字幕"}, status_code=503)
        me = body.get("me") if body.get("me") in FOREIGN_ME else "zh"
        picked = live_mode(body.get("scenario"), me, bool(body.get("speak")), bool(body.get("room")))
        if not picked:
            return JSONResponse({"ok": False, "code": "pick_language", "error": "請選擇對方說的語言"}, status_code=400)
        s = settings()
        mode, room, shown = picked
        # 「大家都說中文」用麥克風收音（r28）：場合是「同一間教室」或「會議室字幕機」時頁面會帶 mic。
        # 其他場合收電腦播放的聲音（例如字幕機加入 Teams 聽老師的聲音）
        zh_mic = mode == "zh" and bool(body.get("mic"))
        if live_running and live_running():
            # 上一場沒按「停止」還在跑：同一種語言就回到那一場；換了語言就換掉（start_live 會先停掉舊的），
            # 不然選「對方說英文」會回到還在跑的「中文 → 印尼文」
            cur = (live_args() if live_args else None) or []
            if "--input" in cur:
                return JSONResponse({"ok": False, "code": "live_busy_file",
                                     "error": "這台電腦正在處理錄音檔，處理完再開即時字幕"}, status_code=409)
            cur_mode = cur[cur.index("--mode") + 1] if "--mode" in cur[:-1] else None
            same_src = mode != "zh" or ("-d" in cur) == zh_mic       # 中文：收電腦的聲音和收麥克風是兩回事
            # 這場會議的資料（r32）改了也要重開：主程式開始時才讀
            same_notes = meeting_notes.clean(body.get("notes")) == meeting_notes.load(base_dir)
            if cur_mode is None or (cur_mode == mode and ("--room" in cur) == room and same_src and same_notes):
                return {"ok": True, "already": True}
        pf = profile(s, has_gpu())
        if room:
            # 教室模式：每一句要先判斷語言，只做在這台電腦的辨識（GPU 伺服器不支援），用本機的即時字幕模型
            pf = {**pf, "local_asr": True, "live_model": s.get("local_live_model") or "auto"}
        start = {
            "mode": mode,
            "room": room,
            "model": local_model_ok(base_dir, pf["live_model"]) if pf["local_asr"] else pf["live_model"],
            "scene": s.get("live_scene") or "meeting",
            # 本機模式：WebUI 的 nllb 路徑在集團版會改用 M2M100（見 translate_meeting.py 的 NllbTranslator.__new__）
            "engine": None if mode == "zh" else ("llm" if pf["engine"] == "llm" else "nllb"),
            "local_asr": pf["local_asr"],
            # 不帶 llm_host：主程式用 config.json 的 llm_host／llm_port（IT 在 /simple/admin 設定）
            "llm_host": "",
            "llm_model": s.get("llm_model") or "",
            "topic": (body.get("topic") or "").strip()[:60],
            "record": bool(s.get("live_record", False)),
            "denoise": True,
            "subtitle_overlay": bool(body.get("overlay")),
        }
        src = mode.split("2")[0] if "2" in mode else (mode if mode in model_packs.LANGS else "")
        if src in ("id", "vi", "hi", "zh") and not room and pf["local_asr"]:
            # 單向「對方說印尼文／越南文／印地語」（翻成中文或其他語言）：IT 指定的語言模型包
            # （雙向、教室模式的麥克風那邊是另一種語言，照舊用多語 Whisper）
            pack = model_packs.asr_model_for(base_dir, s, src, "live")
            if pack:
                start["model"] = pack
        if mode == "en2zh" and not room and pf["local_asr"] and use_moonshine(s):
            # 對方說英文、在這台電腦辨識：用 Moonshine（英文專用，延遲低、CPU 輕很多）；雙向、教室模式照舊用 Whisper
            start.update(asr="moonshine", moonshine_model="medium")
        import asyncio
        await asyncio.to_thread(glossary_sync, base_dir, s)      # 詞庫（r23）
        await asyncio.to_thread(meeting_notes.save, base_dir, body.get("notes"))     # 這場會議的資料（r32）
        # 聲音與麥克風（r24）：同仁指定的麥克風（存的是名稱）換成編號交給主程式；找不到（拔掉了）就用預設
        if room or "_" in mode:
            await asyncio.to_thread(_meter.stop)
            mi = await asyncio.to_thread(_meter.mic_index, s.get("mic_name"))
            if mi is not None:
                start["device" if room else "mic_device"] = mi
        elif zh_mic:
            # 只說中文、用麥克風：主程式沒有指定裝置時收的是電腦播放的聲音，所以一定要給麥克風的編號
            await asyncio.to_thread(_meter.stop)
            mi = await asyncio.to_thread(_meter.mic_index, s.get("mic_name"))
            if mi is None:
                mi = await asyncio.to_thread(_meter.default_mic_index)
            if mi is None:
                return JSONResponse({"ok": False, "code": "no_mic",
                                     "error": "找不到麥克風。請接上麥克風，或到「聲音與麥克風」選一支再試"}, status_code=409)
            start["device"] = mi
        idle_watch()                     # 太久沒有字幕自動結束（r33）
        try:
            await start_live(start)
        except Exception as e:
            return JSONResponse({"ok": False, "code": "live_failed", "error": f"啟動失敗：{e}"}, status_code=500)
        return {"ok": True, "mode": shown, "room": room}

    # ─── 太久沒有字幕自動結束（r33）：字幕機忘了關會一直佔著 CPU、顯示卡（用語音辨識 API 還會一直用額度） ───
    _idle = {"since": None, "key": None}

    def idle_due(now=None):
        """現在該不該自動結束：字幕進行中（不是處理錄音檔）、沒有按暫停、超過 IT 設定的分鐘數沒有新的字幕。
        回傳超過的分鐘數（該結束）或 0"""
        now = time.time() if now is None else now
        args = (live_args() if live_args else None) or []
        if transcript is None or not (live_running and live_running()) or "--input" in args:
            _idle.update(since=None, key=None)
            return 0
        key = tuple(args)
        if _idle["key"] != key:                      # 新的一場：從現在開始算（載入模型的時間不算）
            _idle.update(since=now, key=key)
        limit = idle_minutes(settings())
        if not limit or (Path(base_dir) / ".webui_pause").exists():
            _idle["since"] = now                     # 關掉了、或同仁按了暫停：不算，繼續開會後重新算
            return 0
        quiet = now - max(_idle["since"], transcript.last or 0)
        return limit if quiet >= limit * 60 else 0

    async def idle_check(now=None):
        mins = idle_due(now)
        if mins and stop_live is not None:
            try:
                await stop_live(reason="idle", minutes=mins)
            except TypeError:                        # 舊的 stop_live 不收參數
                await stop_live()
            _idle.update(since=None, key=None)
        return mins

    async def _idle_loop():
        import asyncio
        while True:
            await asyncio.sleep(30)
            try:
                await idle_check()
            except Exception:  # noqa: BLE001
                pass

    def idle_watch():
        """開始定時檢查（重複呼叫沒關係）。WebUI 用 lifespan 啟動，on_event("startup") 不會被呼叫，
        所以在有人打開字幕頁或按開始時才啟動；要在事件迴圈裡呼叫"""
        import asyncio
        task = _idle.get("task")
        if task is None or task.done():
            _idle["task"] = asyncio.create_task(_idle_loop())
        task = _notes.get("task")
        if task is None or task.done():
            _notes["task"] = asyncio.create_task(_notes_loop())

    queue.idle_check, queue.idle_due = idle_check, idle_due      # 測試用

    # ─── 即時紀要（r35，group/livenotes.py）：開會中每隔一兩分鐘把新的字幕交給大模型整理 ───
    _notes = {"busy": False, "sid": None, "since": 0.0, "fails": 0, "why": ""}

    def notes_stall():
        """即時紀要連續整理不出來（2 次以上）→ {"n", "why"}，字幕頁要告訴同仁；正常回 None。
        只失敗一次不說：下一輪會把這一輪的句子一起整理，內容不會少"""
        if _notes["fails"] < livenotes.STALL_AFTER or _notes["sid"] != transcript.sid:
            return None
        return {"n": _notes["fails"], "why": _notes["why"]}

    async def _notes_say(msg):
        if broadcast is not None:
            try:
                await broadcast(json.dumps(msg, ensure_ascii=False))
            except Exception:  # noqa: BLE001
                pass

    async def notes_tick(now=None):
        """該整理就整理一次。回傳新的紀要；沒做回 None"""
        import asyncio
        now = time.time() if now is None else now
        args = (live_args() if live_args else None) or []
        if _notes["busy"] or not notes_on() or not (live_running and live_running()) or "--input" in args:
            return None
        if (Path(base_dir) / ".webui_pause").exists():
            return None
        header, lines = await asyncio.to_thread(transcript.current)
        if header is None:
            return None
        if _notes["sid"] != transcript.sid:               # 新的一場：從這一場開始的時間算
            _notes.update(sid=transcript.sid, since=header.get("started") or now, fails=0, why="")
        cur = await asyncio.to_thread(transcript.notes) or {}
        upto = cur.get("upto") or 0
        new = [ln for ln in lines if ln.get("k") == "s" and (ln.get("id") or 0) > upto]
        if not livenotes.due(len(new), now - max(_notes["since"], cur.get("t") or 0)):
            return None
        new = new[-livenotes.MAX_LINES:]
        mode = args[args.index("--mode") + 1] if "--mode" in args[:-1] else ""
        lang = (reply_mod.pair(mode) or {}).get("me") or "zh"
        lang = lang if lang in livenotes.HEADS else "zh"
        _notes["busy"] = True
        try:
            # 用翻譯的那個模型（已經載入）：換成別的模型，伺服器可能要先把翻譯的模型卸下來，字幕會卡住
            # 字幕翻譯留在這台電腦時（translate_engine = "local"）大模型沒有在翻譯，就用會議紀錄的那個模型
            # 0.11.0：IT 另外設了「會議紀錄用的大模型」：即時紀要問那一台、用會議紀錄的模型（不會跟翻譯搶同一台）
            _s = settings()
            _alt = sum_llm(read_cfg()) if _s.get("summary_model") else None
            _m = (_s.get("summary_model") or _s.get("llm_model") or "") if (_alt or _s.get("translate_engine") == "local") else ""
            _x = {"model": _m, **({"sum": True} if _alt else {})} if _m else None
            ev = await reply_bg.ask(livenotes.prompt(cur, new, lang, meeting_notes.load(base_dir)), "", "",
                                    timeout=110, kind="llm", extra=_x)
        finally:
            _notes["busy"] = False
            _notes["since"] = now                         # 失敗也等一下再試，不要一直打大模型
        got = livenotes.parse(ev.get("text")) if ev.get("ok") else None
        if got is not None and lang == "zh":
            # 大模型（尤其是 Qwen 這一類）提示寫了繁體還是會回簡體：中文的紀要一律轉成台灣繁體（2026-12-12）
            got = await asyncio.to_thread(livenotes.to_traditional, got)
        if transcript.sid != _notes["sid"]:
            return None
        if got is None:
            # 整理不出來：模型沒有答完（cut）、回答看不懂（bad）、或根本沒回來（error）
            _notes["fails"] += 1
            _notes["why"] = "cut" if ev.get("cut") else ("bad" if ev.get("ok") else "error")
            if notes_stall():
                await _notes_say({"type": "pcg_notes_stall", "stall": notes_stall()})
            return None
        was = notes_stall()
        _notes.update(fails=0, why="")
        out = livenotes.merge(cur, got, new[-1]["id"], lang, now, valid={ln["id"] for ln in new})
        await asyncio.to_thread(transcript.set_notes, out)
        if was:
            await _notes_say({"type": "pcg_notes_stall", "stall": None})
        await _notes_say({"type": "pcg_notes", "notes": out})
        return out

    async def _notes_loop():
        import asyncio
        while True:
            await asyncio.sleep(15)
            try:
                await notes_tick()
            except Exception:  # noqa: BLE001
                pass

    queue.notes_tick = notes_tick                                 # 測試用

    @app.get("/api/simple/live/notes")
    async def simple_live_notes(request: Request):
        """目前的即時紀要：看字幕的人（含分享出去的手機）都能看"""
        owner, err = auth(request)
        if err:
            return err
        import asyncio
        on = notes_on()
        notes = await asyncio.to_thread(transcript.notes) if on and live_running and live_running() else None
        return {"ok": True, "enabled": on, "notes": notes,
                "stall": notes_stall() if on and live_running and live_running() else None}

    @app.post("/api/simple/live/fix")
    async def simple_live_fix(request: Request, body: dict = {}):
        """開會中改正聽錯的詞（r35）：同仁回答「是不是 ○○」（ok），或把自動改的那一句改回去（ok=false）"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only", "error": "只能在收音的這台電腦上使用"}, status_code=403)
        args = (live_args() if live_args else None) or []
        if reply is None or not (live_running and live_running()) or "--input" in args:
            return JSONResponse({"ok": False, "code": "say_not_running", "error": "字幕進行中才能用"}, status_code=409)
        frm, to = reply_mod.clean(body.get("from"))[:40], reply_mod.clean(body.get("to"))[:40]
        if not frm or not to:
            return JSONResponse({"ok": False, "code": "bad_request", "error": "少了要改的詞"}, status_code=400)
        try:
            line = int(body.get("id"))
        except (TypeError, ValueError):
            line = None
        ev = await reply.ask("", frm, to, timeout=40, kind="fix_answer",
                             extra={"ok": bool(body.get("ok")), "line": line})
        if not ev.get("ok"):
            return JSONResponse({"ok": False, "code": ev.get("code") or "fix_failed", "error": "沒有改成功，請再試一次"},
                                status_code=504 if ev.get("code") == "say_timeout" else 502)
        return {"ok": True}

    @app.post("/api/simple/say")
    async def simple_say(request: Request, body: dict = {}):
        """打字回覆（r32）：把同仁打的句子翻成對方的語言。交給正在跑字幕的主程式翻（group/reply.py）"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only", "error": "只能在收音的這台電腦上打字"}, status_code=403)
        args = (live_args() if live_args else None) or []
        if reply is None or not (live_running and live_running()) or "--input" in args:
            return JSONResponse({"ok": False, "code": "say_not_running", "error": "字幕進行中才能用"}, status_code=409)
        pr = reply_mod.pair(args[args.index("--mode") + 1] if "--mode" in args[:-1] else "")
        if not pr:
            return JSONResponse({"ok": False, "code": "say_unsupported", "error": "這一場沒有翻譯"}, status_code=400)
        text = reply_mod.clean(body.get("text"))
        if not text:
            return JSONResponse({"ok": False, "code": "say_empty", "error": "請先打字"}, status_code=400)
        src, tgt = (pr["other"], pr["me"]) if body.get("swap") else (pr["me"], pr["other"])
        ev = await reply.ask(text, src, tgt)
        if not ev.get("ok"):
            return JSONResponse({"ok": False, "code": ev.get("code") or "say_failed", "error": "沒有翻成功，請再試一次"},
                                status_code=504 if ev.get("code") == "say_timeout" else 502)
        out = str(ev.get("text") or "")
        if transcript is not None:
            transcript.typed(src, tgt, text, out)          # 逐字稿（r33）也記下打字的句子
        return {"ok": True, "text": out, "src": src, "tgt": tgt}

    # ─── 沒看懂？AI 重新翻譯並解釋（r34，group/explain.py）：看字幕的人（含分享出去的手機）都能按 ───
    _explain_last = {}

    @app.post("/api/simple/explain")
    async def simple_explain(request: Request, body: dict = {}):
        owner, err = auth(request)               # 分享出去的手機：要同仁密碼（和看字幕一樣）
        if err:
            return err
        args = (live_args() if live_args else None) or []
        if reply is None or transcript is None or not (live_running and live_running()) or "--input" in args:
            return JSONResponse({"ok": False, "code": "say_not_running", "error": "字幕進行中才能用"}, status_code=409)
        if not profile(settings(), has_gpu())["llm"]:
            return JSONResponse({"ok": False, "code": "explain_local",
                                 "error": "本機模式沒有大模型，不能重新翻譯"}, status_code=409)
        now = time.time()
        if now - _explain_last.get(owner, 0) < 6:            # 同一個人連按：每 6 秒一次（每一次都要大模型算一段）
            return JSONResponse({"ok": False, "code": "explain_wait", "error": "請等幾秒再按"}, status_code=429)
        if len(_explain_last) > 500:
            _explain_last.clear()
        _explain_last[owner] = now
        import asyncio
        lines = await asyncio.to_thread(transcript.recent)
        text = explain_mod.passage(lines)
        if not text:
            return JSONResponse({"ok": False, "code": "explain_empty", "error": "還沒有字幕"}, status_code=400)
        tgt = str(body.get("lang") or "").strip().lower()
        tgt = tgt if tgt in explain_mod.LANG_NAME else "zh"
        ev = await reply.ask(text, "", tgt, timeout=80, kind="explain")
        if not ev.get("ok"):
            code = ev.get("code") or "explain_failed"
            return JSONResponse({"ok": False, "code": "explain_failed" if code.startswith("say_") else code,
                                 "error": "沒有翻成功，請再試一次", "detail": str(ev.get("error") or code)[:200]},
                                status_code=504 if code == "say_timeout" else 502)
        return {"ok": True, "text": str(ev.get("text") or ""), "lang": tgt}

    # ─── 即時字幕的逐字稿（r33，group/transcript.py）：只能在收音的這台電腦上拿 ───
    def _local_only(request):
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only", "error": "只能在收音的這台電腦上使用"}, status_code=403)
        if transcript is None:
            return JSONResponse({"ok": False, "code": "live_unavailable", "error": "這個版本不支援"}, status_code=503)
        return None

    @app.get("/api/simple/live/transcripts")
    async def simple_transcripts(request: Request):
        err = _local_only(request)
        if err:
            return err
        import asyncio
        items = await asyncio.to_thread(transcript.sessions)
        running = bool(live_running and live_running()) and "--input" not in ((live_args() if live_args else None) or [])
        for x in items:
            x["running"] = bool(x.pop("current", False) and running)
        return {"ok": True, "sessions": items, "minutes": bool(profile(settings(), has_gpu())["summarize"])}

    @app.get("/simple/live/transcript/{sid}.txt")
    async def simple_transcript_file(request: Request, sid: str):
        err = _local_only(request)
        if err:
            return err
        import asyncio
        # ?lang=zh|id|…（r34）：只要那一種語言的版本；不帶就是原文與譯文對照
        only = str(request.query_params.get("lang") or "").strip().lower()
        only = only if re.fullmatch(r"[a-z]{2,3}", only) else ""
        text = await asyncio.to_thread(transcript.text, sid, only or None, not only)     # 對照版最後面附即時紀要（r35）
        if text is None:
            return JSONResponse({"ok": False, "code": "not_found", "error": "找不到這一場的逐字稿"}, status_code=404)
        # 開頭加 BOM：舊版記事本、Excel 才會當成 UTF-8
        name = f"PCG-transcript-{sid}" + (f"-{only}" if only else "")
        return Response(("\ufeff" + text).encode("utf-8"), media_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}.txt"',
                                 "Cache-Control": "no-store"})

    @app.get("/simple/live/view/{sid}", response_class=HTMLResponse)
    async def simple_transcript_page(request: Request, sid: str):
        """逐字稿畫面（r35）：這一場的每一句、即時紀要；有錄音的話點一句就回放那一段"""
        if not is_local(request):
            return HTMLResponse("<h3>Only on the subtitle computer / 只能在收音的這台電腦上打開</h3>", status_code=403)
        return HTMLResponse(Path(__file__).with_name("transcript.html").read_text(encoding="utf-8"))

    @app.get("/api/simple/live/transcript/{sid}")
    async def simple_transcript_detail(request: Request, sid: str):
        err = _local_only(request)
        if err:
            return err
        import asyncio
        d = await asyncio.to_thread(transcript.detail, sid)
        if d is None:
            return JSONResponse({"ok": False, "code": "not_found", "error": "找不到這一場的逐字稿"}, status_code=404)
        running = bool(live_running and live_running()) and "--input" not in ((live_args() if live_args else None) or [])
        d["running"] = bool(d["running"] and running)
        return {"ok": True, **d, "minutes": bool(profile(settings(), has_gpu())["summarize"]),
                "version": app_version(base_dir)}

    @app.get("/simple/live/recording/{sid}/{n}")
    async def simple_transcript_rec(request: Request, sid: str, n: int):
        """這一場的錄音（只能在收音的這台電腦上聽）。支援 Range：瀏覽器要它才能跳到中間播"""
        err = _local_only(request)
        if err:
            return err
        import asyncio
        f = await asyncio.to_thread(transcript.rec_path, sid, n)
        if f is None:
            return JSONResponse({"ok": False, "code": "not_found", "error": "找不到這一場的錄音"}, status_code=404)
        return ranged_file(f, request.headers.get("range"), transcript_mod.REC_MIME.get(f.suffix.lower(), "audio/mpeg"))

    @app.post("/api/simple/live/minutes")
    async def simple_live_minutes(request: Request, body: dict = {}):
        """這一場的逐字稿 → 會議紀錄（排進「我送出的錄音」；只有伺服器模式有大模型可以整理）"""
        err = _local_only(request)
        if err:
            return err
        owner, err = auth(request)
        if err:
            return err
        if not profile(settings(), has_gpu())["summarize"]:
            return JSONResponse({"ok": False, "code": "minutes_local", "error": "本機模式沒有大模型，不能整理會議紀錄"},
                                status_code=409)
        import asyncio
        sid = str(body.get("id") or "")
        text = await asyncio.to_thread(transcript.text, sid)
        if text is None:
            return JSONResponse({"ok": False, "code": "not_found", "error": "找不到這一場的逐字稿"}, status_code=404)
        info = next((x for x in transcript.sessions() if x["id"] == sid), {})
        title = "即時字幕 " + time.strftime("%m/%d %H:%M", time.localtime(info.get("started") or time.time()))
        return {"ok": True, "id": queue.add_minutes(owner, text, title, info.get("mode") or "")}

    # ─── 一鍵更新（小更新包）：來源是 IT 設定的共用資料夾，或 GitHub 發布頁（見 updater.py） ───
    from group import updater as _upd
    hooks = update_hooks or {}
    _upd_cache = {"at": 0.0, "key": None, "result": None}
    _upd_lock = threading.Lock()
    _upd_busy = {"on": False}

    def upd_settings():
        s = settings()
        return {"check": bool(s.get("update_check", True)), "who": "it" if s.get("update_who") == "it" else "staff",
                "share": str(s.get("update_share") or "")}

    def upd_check(force=False):
        us = upd_settings()
        cur = app_version(base_dir)["version"]
        key = (cur, us["share"])
        # 有新版記 1 小時；沒有新版只記 10 分鐘：程式一直開著時，新版發布後不用等太久就會看到
        ttl = 3600 if (_upd_cache["result"] or {}).get("available") else 600
        if not force and _upd_cache["key"] == key and time.time() - _upd_cache["at"] < ttl:
            return _upd_cache["result"]
        res = _upd.check(cur, share=us["share"], github_fetch=hooks.get("github_fetch"))
        _upd_cache.update(at=time.time(), key=key, result=res)
        return res

    # ─── 安裝名冊（0.10.0，group/roster.py）：共用資料夾裡有 roster 子資料夾（IT 建的）才記；
    #     只寫電腦名稱、版本、最後打開的時間，在背景寫，連不上也不影響使用 ───
    from group import roster as _roster_mod
    _roster = _roster_mod.Reporter(writer=hooks.get("roster_writer") or _roster_mod.write)

    def roster_kick():
        try:
            _roster.kick(upd_settings()["share"], app_version(base_dir)["version"])
        except Exception:  # noqa: BLE001
            pass

    def busy_now():
        if live_running and live_running():
            return True
        q = _state.get("q")
        return bool(q) and any(j.get("state") == "running" for j in q.jobs.values())

    @app.get("/api/simple/update")
    async def update_info(request: Request):
        """同仁頁面打開時問一次：有沒有新版、是小更新包還是要完整安裝檔、誰可以按"""
        if not is_local(request):
            return {"ok": True, "enabled": False}
        roster_kick()                              # 安裝名冊（0.10.0）：和「自動檢查新版本」的開關無關
        us = upd_settings()
        if not us["check"]:
            return {"ok": True, "enabled": False}
        import asyncio
        res = await asyncio.to_thread(upd_check, request.query_params.get("force") == "1")
        latest = res.get("latest") or {}
        return {"ok": True, "enabled": True, "current": app_version(base_dir)["version"],
                "available": bool(res.get("available")),
                "latest": {k: latest.get(k) for k in ("version", "kind", "source", "notes_url", "highlights")}
                if latest else None,
                "who": us["who"], "installing": _upd_busy["on"], "result": upd_result(request)}

    def upd_result(request):
        """一鍵更新在背景安裝（不跳視窗）：頁面帶 since=按下更新時 update.log 的大小，這裡回那之後的結果（成功、失敗或還沒好）"""
        since = request.query_params.get("since")
        if since is None or not since.isdigit():
            return None
        return _upd.update_result(base_dir, int(since))

    @app.post("/api/simple/update")
    async def update_install(request: Request):
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "update_remote", "error": "只能在這台電腦上更新"}, status_code=403)
        if upd_settings()["who"] == "it":
            err = admin_auth(request)
            if err:
                return err
        if busy_now():
            return JSONResponse({"ok": False, "code": "update_busy",
                                 "error": "正在進行即時字幕或處理錄音，結束後再更新"}, status_code=409)
        if not _upd_lock.acquire(blocking=False):
            return JSONResponse({"ok": False, "code": "update_busy", "error": "已經在更新了"}, status_code=409)
        try:
            import asyncio
            res = await asyncio.to_thread(upd_check, True)
            latest = res.get("latest")
            if not res.get("available") or not latest:
                return JSONResponse({"ok": False, "code": "update_none", "error": "已經是最新版"}, status_code=409)
            if latest.get("kind") != "patch":
                return JSONResponse({"ok": False, "code": "update_full",
                                     "error": "這一版需要完整安裝檔，請找 IT 更新"}, status_code=409)
            try:
                exe = await asyncio.to_thread(_upd.download, latest, base_dir / "group_data" / "updates",
                                              hooks.get("opener"))
                log_pos = _upd.log_size(base_dir)
                (hooks.get("launch") or _upd.launch)(exe)
            except Exception as e:  # noqa: BLE001
                return JSONResponse({"ok": False, "code": "update_failed", "error": str(e)[:300]}, status_code=500)
            _upd_busy["on"] = True
            return {"ok": True, "version": latest["version"], "log_pos": log_pos}
        finally:
            _upd_lock.release()

    # ─── 回報問題：把版本、電腦規格、設定（遮掉金鑰與密碼）、模型、工作狀態、程式記錄打包成 zip 給瀏覽器下載 ───
    def make_report(body):
        body = body if isinstance(body, dict) else {}
        q = _state.get("q")
        with (q.lock if q else threading.Lock()):
            jobs = {k: dict(v) for k, v in (q.jobs if q else {}).items()}
        running = bool(live_running and live_running())
        return diagnostics.build(
            base_dir, description=str(body.get("desc") or ""), client=body.get("client") or {},
            with_logs=body.get("logs", True) is not False, config=read_cfg(), version=app_version(base_dir),
            packs=model_packs.installed(base_dir), jobs=jobs,
            live={"running": running, "args": (live_args() if running and live_args else None)})

    def report_response(path):
        return FileResponse(path, media_type="application/zip", filename=path.name)

    @app.post("/api/simple/report")
    async def report(request: Request, body: dict = {}):
        """同仁按「回報問題」：只能在這台電腦上（記錄是這台電腦的）"""
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "report_remote", "error": "只能在這台電腦上產生診斷檔"},
                                status_code=403)
        import asyncio
        try:
            path = await asyncio.to_thread(make_report, body)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "code": "report_failed", "error": str(e)[:300]}, status_code=500)
        return report_response(path)

    @app.post("/api/simple/admin/report")
    async def admin_report(request: Request, body: dict = {}):
        """IT 設定頁的「產生診斷檔」：要 IT 密碼；IT 打開「允許其他電腦觀看字幕」時也能從自己的電腦拿"""
        err = admin_auth(request)
        if err:
            return err
        import asyncio
        try:
            path = await asyncio.to_thread(make_report, body)
        except Exception as e:  # noqa: BLE001
            return JSONResponse({"ok": False, "code": "report_failed", "error": str(e)[:300]}, status_code=500)
        return report_response(path)

    # ─── IT 設定頁（/simple/admin）：切換本機／伺服器、填伺服器位址、測試連線、設定密碼 ───
    # 一律要 IT 密碼（同仁就坐在這台電腦前，「本機」不能當成 IT）。還沒設定時，只能在本機設定第一組密碼
    admin_html = Path(__file__).with_name("admin.html")

    def _glossary_info(s):
        """詞庫（r23）：這台填了幾個詞、共用資料夾上次讀到幾個（顯示用，不去連共用資料夾）"""
        try:
            cache = base_dir / "group_data" / "glossary-share.txt"
            share = len(glossary.parse(cache.read_text(encoding="utf-8"))) if cache.is_file() and s.get("update_share") else 0
            return {"local": len(glossary.parse(s.get("glossary") or "")), "share": share,
                    "max_chars": glossary.MAX_TEXT, "max_entries": glossary.MAX_ENTRIES}
        except Exception:  # noqa: BLE001
            return {"local": 0, "share": 0, "max_chars": 20000, "max_entries": 500}

    def _live_auto():
        """IT 設定頁「自動」這台電腦會選哪一個（顯示用）"""
        try:
            from group import hwtier
            r = hwtier.pick(base_dir)
            return {"model": r["model"], "reason": r["reason"], "suggest": r["suggest"],
                    "physical": r["hw"].get("physical"), "logical": r["hw"].get("logical"), "gpu": r["hw"].get("gpu")}
        except Exception:  # noqa: BLE001
            return None

    def read_cfg():
        try:
            return json.loads(config_file.read_text(encoding="utf-8")) if config_file.exists() else {}
        except (OSError, ValueError):
            return {}

    def admin_auth(request: Request):
        h = (read_cfg().get("pcg_simple") or {}).get("it_password_hash", "")
        if not h:
            return JSONResponse({"ok": False, "code": "it_password_unset",
                                 "error": "還沒有設定 IT 密碼"}, status_code=401)
        if not pw_match(request.headers.get("X-IT-Token", ""), h):
            return JSONResponse({"ok": False, "code": "it_password_wrong", "error": "IT 密碼不正確"}, status_code=401)
        return None

    def admin_state():
        cfg = read_cfg()
        s = cfg.get("pcg_simple") or {}
        rw = cfg.get("remote_whisper") or {}
        return {"backend": "server" if s.get("backend") == "server" else "local",
                "gpu_host": rw.get("host", ""), "gpu_port": rw.get("whisper_port", 8978),
                "llm_host": cfg.get("llm_host", ""), "llm_port": cfg.get("llm_port", 11434),
                "llm_url": cfg.get("llm_url") or (f"{cfg['llm_host']}:{cfg.get('llm_port', 11434)}"
                                                  if cfg.get("llm_host") else ""),
                "llm_api_style": cfg.get("llm_api_style") if cfg.get("llm_api_style") in LLM_STYLES else "auto",
                "llm_internal": bool(s.get("llm_internal")),
                "llm_gateway": bool(s.get("llm_gateway")) and cfg.get("llm_api_style") == "openai",
                "llm_scope": llm_scope(cfg.get("llm_api_style"), cfg.get("llm_host"), s.get("llm_internal"),
                                       s.get("llm_gateway")),
                "llm_api_key_set": bool(str(cfg.get("llm_api_key") or "").strip()),
                "llm_model": s.get("llm_model", ""), "summary_model": s.get("summary_model", ""),
                "sum_llm": sum_llm(dict(cfg, pcg_simple=dict(s, backend="server"))),     # 本機模式也把填過的帶回畫面
                "translate_engine": "local" if s.get("translate_engine") == "local" else "llm",
                "asr_model": s.get("asr_model", "large-v3-turbo"),
                "local_file_model": s.get("local_file_model", "small"),
                "local_live_model": s.get("local_live_model", "auto"),
                "live_auto": _live_auto(),
                "diarize": bool(s.get("diarize", s.get("backend") == "server" and bool(rw.get("host")))),
                "staff_password_set": bool(s.get("password_hash") or s.get("password")),
                "allow_remote_view": bool(s.get("allow_remote_view", False)),
                "remote_bound": bound_all(), "can_restart": can_restart(),
                # r38：辨識伺服器也要開放別台電腦連進來（和「允許其他電腦或手機連進來看字幕」同一個監聽位址）
                "want_bound": bool(s.get("allow_remote_view") or asr_srv_cfg().get("enabled")),
                "asr_server": asr_srv_state(),
                "multi_lang": s.get("multi_lang", True) is not False,
                "live_idle_min": idle_minutes(s),                      # 太久沒有字幕自動結束（r33；0＝不自動結束）
                # r35：即時紀要（預設開）、開會中改正聽錯的詞（預設關：每一句多問大模型一次）、即時字幕同時錄音（預設關）
                "live_notes": s.get("live_notes", True) is not False, "live_fix": bool(s.get("live_fix", False)),
                "live_record": bool(s.get("live_record", False)),
                "asr_usage": asr_api.usage_today(base_dir),            # 語音辨識 API 今天送了多少（r33，只算這台電腦）
                "m2m_installed": (base_dir / "models" / "m2m100_418m" / "model.bin").is_file(),
                "update_check": bool(s.get("update_check", True)),
                "update_who": "it" if s.get("update_who") == "it" else "staff",
                "update_share": str(s.get("update_share") or ""),
                "support_contact": str(s.get("support_contact") or ""),
                "glossary": str(s.get("glossary") or ""), "glossary_info": _glossary_info(s),
                "asr_api": {"enabled": asr_api_on(s),
                            "url": str((s.get("asr_api") or {}).get("url") or asr_api.DEFAULT_URL),
                            "model": str((s.get("asr_api") or {}).get("model")
                                         or asr_api.default_model((s.get("asr_api") or {}).get("url"))),
                            "internal": bool((s.get("asr_api") or {}).get("internal")),
                            "key_set": bool(str(s.get("asr_api_key") or "").strip()),
                            "scope": asr_api_scope(s)},
                "version": app_version(base_dir)}

    @app.get("/simple/admin", response_class=HTMLResponse)
    async def admin_page():
        return HTMLResponse(admin_html.read_text(encoding="utf-8"))

    @app.get("/api/simple/admin/state")
    async def admin_get(request: Request):
        ensure()
        h = (read_cfg().get("pcg_simple") or {}).get("it_password_hash", "")
        if not h:
            return {"ok": False, "code": "it_password_unset", "can_set": bool(is_local(request))}
        err = admin_auth(request)
        if err:
            return err
        return {"ok": True, "state": admin_state()}

    @app.get("/api/simple/admin/roster")
    async def admin_roster(request: Request):
        """安裝名冊（0.10.0）：共用資料夾的 roster 子資料夾裡有哪幾台電腦、各是哪一版。
        最新版本用這台電腦查到的（更新檢查的結果），不從名冊裡的檔案推算"""
        err = admin_auth(request)
        if err:
            return err
        import asyncio
        us = upd_settings()
        cur = app_version(base_dir)["version"]
        latest = cur
        if us["check"]:
            try:
                res = await asyncio.to_thread(upd_check)
                if res.get("available") and (res.get("latest") or {}).get("version"):
                    latest = str(res["latest"]["version"])
            except Exception:  # noqa: BLE001
                pass

        # IT 這一台先登記，打開就看得到自己（從別台電腦連進來看設定頁時不登記）
        res = await asyncio.to_thread(_roster_mod.read_with_timeout, us["share"], latest, 8.0,
                                      cur if is_local(request) else None)
        res.update(ok=True, latest=latest, me=_roster_mod.record(cur)["computer"],
                   folder=str(_roster_mod.folder(us["share"]) or ""), stale_days=_roster_mod.STALE_DAYS)
        return res

    @app.post("/api/simple/admin/password")
    async def admin_password(request: Request, body: dict = {}):
        new = str(body.get("new") or "").strip()
        if len(new) < 6:
            return JSONResponse({"ok": False, "code": "too_short", "error": "密碼至少 6 個字"}, status_code=400)
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        if s.get("it_password_hash"):
            err = admin_auth(request)               # 改密碼：要知道舊的（放在 X-IT-Token）
            if err:
                return err
        elif not is_local(request):
            return JSONResponse({"ok": False, "code": "local_only",
                                 "error": "第一次設定 IT 密碼只能在這台電腦上操作"}, status_code=403)
        s["it_password_hash"] = pw_hash(new)
        write_config(cfg)
        return {"ok": True}

    def _probe(url, timeout=4, headers=None):
        import urllib.request
        # 一定要帶 User-Agent：Python 預設的「Python-urllib/3.x」會被 Cloudflare 擋掉（Groq 回 403「error code: 1010」）
        hdr = {"User-Agent": "pcg-meeting-translator", **(headers or {})}
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "{}")

    # ─── 辨識伺服器（r38，group/asr_server.py）：這台有顯示卡的電腦幫其他同仁的電腦做語音辨識 ───
    # 同仁那一端就是語音辨識 API（r24）：網址填 http://這台的IP:19781/v1。這裡是伺服器這一端，OpenAI 相容的兩支 API。
    def asr_srv_cfg():
        a = settings().get("asr_server")
        return a if isinstance(a, dict) else {}

    def _asr_srv_pick(lang):
        """這種語言用哪個模型：IT 在「每種語言用哪個模型」指定的；沒有就用這台「即時字幕」的模型"""
        s = settings()
        return (model_packs.asr_model_for(base_dir, s, lang, "live")
                or local_model_ok(base_dir, s.get("local_live_model") or "auto"))

    _srv_hooks = update_hooks or {}
    _asr_srv = asr_server.Server(_srv_hooks.get("asr_server_pick") or _asr_srv_pick,
                                 _srv_hooks.get("asr_server_load") or asr_server.engine_model,
                                 _srv_hooks.get("asr_server_decode") or asr_server.engine_decode)
    queue.asr_server = _asr_srv                                   # 測試用

    def _oai_error(status, message, kind, headers=None):
        """OpenAI 的錯誤格式（同仁端的 asr_api.post 讀 error.message）"""
        return JSONResponse({"error": {"message": message, "type": kind}}, status_code=status, headers=headers)

    def _asr_srv_auth(request):
        a = asr_srv_cfg()
        if not a.get("enabled"):
            return _oai_error(503, "這台電腦沒有開辨識伺服器（IT 設定頁）", "server_off")
        if is_local(request):
            return None                                           # 這台自己（IT 設定頁的測試）
        if not asr_server.key_ok(asr_server.bearer(request.headers.get("authorization")), a.get("key_hash")):
            return _oai_error(401, "金鑰不對", "invalid_api_key")
        return None

    @app.get("/v1/models")
    async def asr_srv_models(request: Request):
        err = _asr_srv_auth(request)
        if err:
            return err
        return {"object": "list", "data": [{"id": asr_server.MODEL_ID, "object": "model", "owned_by": "pcg"}]}

    @app.post("/v1/audio/transcriptions")
    async def asr_srv_transcribe(request: Request, file: UploadFile = File(...), model: str = Form(""),
                                 language: str = Form(""), prompt: str = Form(""), response_format: str = Form("json")):
        """同仁的電腦送來一句聲音 → 文字。聲音只在記憶體裡，不存檔"""
        err = _asr_srv_auth(request)
        if err:
            return err
        import asyncio
        raw = await file.read(asr_server.MAX_BYTES + 1)
        who = (request.client.host if request.client else "") or "?"
        verbose = str(response_format or "").strip().lower() == "verbose_json"
        try:
            out = await asyncio.to_thread(_asr_srv.transcribe, raw, str(language or "").strip().lower(), prompt, who, verbose)
        except asr_server.BadAudio as e:
            return _oai_error(400, str(e), "invalid_request_error")
        except asr_server.Busy as e:
            return _oai_error(429, f"辨識伺服器忙碌中（{e}）", "server_busy", {"Retry-After": str(asr_server.BUSY_RETRY)})
        except Exception as e:  # noqa: BLE001
            return _oai_error(500, f"辨識失敗：{type(e).__name__}: {str(e)[:200]}", "server_error")
        if not verbose:
            return {"text": out["text"]}
        return {"task": "transcribe", "language": out["language"], "duration": out["duration"], "text": out["text"],
                "segments": [{"id": i, **s} for i, s in enumerate(out.get("segments") or [])]}

    # 容量實測：模擬幾台電腦同時送聲音（一次只跑一個；字幕進行中不跑，會搶顯示卡）
    _srv_bench = {"running": False, "rows": [], "error": "", "clip": None, "capacity": None, "at": 0.0}

    def _srv_speak():
        """實測用的聲音：Windows 語音合成念一句話（有中文語音就念中文）。回傳 (WAV 位元組, 語言)"""
        hook = _srv_hooks.get("asr_server_speak")
        if hook:
            return hook()
        if sys.platform != "win32":
            raise RuntimeError("只有 Windows 有內建的語音合成；其他系統請用命令列加 --wav 測試")
        import tempfile
        wav = Path(tempfile.gettempdir()) / "pcg_asr_server_test.wav"
        zh, en = "各位同仁早安，今天的會議要討論下個月的生產排程，還有新設備的驗收進度。", \
                 "Good morning everyone, today we will review the production schedule and the new equipment."
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'zh-*' } | Select-Object -First 1; "
              f"$s.SetOutputToWaveFile('{wav}'); "
              f"if ($v) {{ $s.SelectVoice($v.VoiceInfo.Name); $s.Speak('{zh}'); Write-Output 'zh' }} "
              f"else {{ $s.Speak('{en}'); Write-Output 'en' }}; $s.Dispose()")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=120, capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        raw = wav.read_bytes()
        try:
            wav.unlink()
        except OSError:
            pass
        return raw, ("zh" if "zh" in (r.stdout or "") else "en")

    def _srv_bench_run():
        b = _srv_bench
        try:
            raw, spoken = _srv_speak()
            secs = len(asr_server.read_audio(raw, _asr_srv.decode)) / float(asr_server.SR)
            b["clip"] = {"seconds": round(secs, 1), "spoken": spoken, "model": _asr_srv.pick("zh")}
            _asr_srv.transcribe(raw, "zh", "", "bench", count=False)   # 先跑一次：載入模型的時間不算在裡面

            def send():
                t0 = time.time()
                try:
                    _asr_srv.transcribe(raw, "zh", "", "bench", count=False)    # 一律當中文送：量的是最重的中文模型
                    return "ok", time.time() - t0
                except asr_server.Busy:
                    return "busy", time.time() - t0
            rows = asr_server.load_test(send, secs, _srv_hooks.get("asr_server_levels") or asr_server.LEVELS,
                                        _srv_hooks.get("asr_server_level_seconds") or asr_server.LEVEL_SECONDS,
                                        on_level=lambda r: b["rows"].append(r))
            b["capacity"] = asr_server.capacity(rows)
        except Exception as e:  # noqa: BLE001
            b["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        finally:
            b["running"], b["at"] = False, time.time()

    def _asr_srv_models(s):
        """給設定頁看：每種語言現在會用哪個模型（預設的那個只算一次：「自動」要查這台的硬體）"""
        if _srv_hooks.get("asr_server_pick"):
            return {l: _asr_srv.pick(l) for l in ("zh", "id", "vi", "hi", "en")}
        default = local_model_ok(base_dir, s.get("local_live_model") or "auto")
        return {l: model_packs.asr_model_for(base_dir, s, l, "live") or default for l in ("zh", "id", "vi", "hi", "en")}

    def asr_srv_state():
        a = asr_srv_cfg()
        s = settings()
        return {"enabled": bool(a.get("enabled")), "key_set": bool(a.get("key_hash")),
                "urls": [f"http://{ip}:{os.environ.get('PCG_WEBUI_PORT') or 19781}/v1" for ip in _lan_ips()],
                "model_id": asr_server.MODEL_ID,
                "gpu": bool((_srv_hooks.get("asr_server_gpu") or asr_server.engine_gpu_ok)()),
                "models": _asr_srv_models(s),
                "loaded": _asr_srv.loaded(), "stats": _asr_srv.stats.snapshot(),
                "api_on": asr_api_on(s),                              # 這台自己又把辨識交給別的 API：沒有意義，提醒 IT
                "bench": {k: _srv_bench[k] for k in ("running", "rows", "error", "clip", "capacity", "at")}}

    @app.post("/api/simple/admin/asr-server/key")
    async def admin_asr_server_key(request: Request):
        """產生新的金鑰：只在這一次的回應看得到，設定檔只存雜湊。舊的金鑰立刻失效"""
        err = admin_auth(request)
        if err:
            return err
        key = asr_server.new_key()
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        a = s.get("asr_server") if isinstance(s.get("asr_server"), dict) else {}
        s["asr_server"] = {**a, "key_hash": asr_server.hash_key(key)}
        write_config(cfg)
        return {"ok": True, "key": key, "state": admin_state()}

    @app.post("/api/simple/admin/asr-server/bench")
    async def admin_asr_server_bench(request: Request):
        """容量實測：這台大約能同時服務幾場會議（要幾分鐘，在背景跑；結果在設定頁的狀態裡）"""
        err = admin_auth(request)
        if err:
            return err
        if _srv_bench["running"]:
            return {"ok": True, "already": True, "state": admin_state()}
        if live_running and live_running():
            return JSONResponse({"ok": False, "code": "srv_bench_busy", "error": "這台正在跑字幕或處理錄音，結束後再測"},
                                status_code=409)
        _srv_bench.update(running=True, rows=[], error="", clip=None, capacity=None)
        threading.Thread(target=_srv_bench_run, daemon=True, name="pcg-asr-bench").start()
        return {"ok": True, "state": admin_state()}

    @app.post("/api/simple/admin/asr-test")
    async def admin_asr_test(request: Request, body: dict = {}):
        """語音辨識 API（r24）的「測試連線」：送 1 秒的靜音，確認網址、金鑰、模型。金鑰沒填就用已經存的"""
        err = admin_auth(request)
        if err:
            return err
        internal = bool(body.get("asr_api_internal"))
        url, bad = asr_api.check_url(body.get("asr_api_url") or asr_api.DEFAULT_URL, internal)
        if bad:
            return {"ok": False, "code": bad, "status": 0, "message": ""}
        key = str(body.get("asr_api_key") or "").strip() or str(settings().get("asr_api_key") or "").strip()
        asked = str(body.get("asr_api_model") or "").strip()
        cfg = {"url": url, "model": asked or asr_api.default_model(url), "key": key}
        import asyncio
        # r36：順便問伺服器有哪些模型，頁面上用選的（公司的閘道模型名稱是自己取的，不用照著打）
        models = await asyncio.to_thread((update_hooks or {}).get("asr_models") or asr_api.list_models, cfg)
        extra = {"scope": asr_api.scope(url, internal), "models": models,
                 "speech": sum(1 for m in models if asr_api.speech_like(m))}
        if not asked and models and cfg["model"] not in models:
            # 模型沒填、內建的預設名稱這台伺服器也沒有：不用試了，請 IT 先從清單選一個
            return {"ok": False, "code": "asr_pick_first", "status": 0, "message": "", **extra}
        res = await asyncio.to_thread((update_hooks or {}).get("asr_test") or asr_api.test, cfg)
        return {"ok": bool(res.get("ok")), "status": res.get("status") or 0, "message": str(res.get("message") or "")[:300],
                **extra}

    @app.post("/api/simple/admin/test")
    async def admin_test(request: Request, body: dict = {}):
        """測試 GPU 伺服器（語音辨識服務的 /health）與 LLM 伺服器（Ollama 或 OpenAI 相容），回傳可選的模型"""
        err = admin_auth(request)
        if err:
            return err
        import asyncio
        out = {"ok": True}
        gh, gp = str(body.get("gpu_host") or "").strip(), int(body.get("gpu_port") or 8978)
        if gh:
            try:
                h = await asyncio.to_thread(_probe, f"http://{gh}:{gp}/health")
                out["gpu"] = {"ok": True, "detail": " / ".join(str(h.get(k)) for k in ("backend", "device", "version")
                                                               if h.get(k))}
            except Exception as e:
                out["gpu"] = {"ok": False, "detail": f"{type(e).__name__}: {e}"[:200]}
        raw = str(body.get("llm_url") or "").strip()
        if not raw and body.get("llm_host"):
            raw = f"{str(body['llm_host']).strip()}:{int(body.get('llm_port') or 11434)}"
        if raw:
            base, _h, _p, perr = parse_llm(raw)
            if perr:
                out["llm"] = {"ok": False, "detail": perr}
                return out
            # 0.11.0：測「會議紀錄用的大模型」（body.sum）時，沒填金鑰用的是它自己存著的那一把，不可以拿主要那台的去試
            _c = read_cfg()
            if body.get("sum"):                      # 存著的那一把只給原來那個主機用
                _same = str(parse_llm(str(_c.get("sum_llm_url") or ""), keep_v1=True)[1] or "").lower() == str(_h or "").lower()
                _stored = str(_c.get("sum_llm_api_key") or "").strip() if _same else ""
            else:
                _stored = str(_c.get("llm_api_key") or "").strip()
            key = str(body.get("llm_api_key") or "").strip() or _stored
            hdr = {"Authorization": f"Bearer {key}"} if key else {}
            style = body.get("llm_api_style") if body.get("llm_api_style") in LLM_STYLES else "auto"
            if style == "openai":
                base = parse_llm(raw, keep_v1=True)[0]

            def ids(d):
                # Google Gemini 的名稱前面帶 models/：拿掉，和設定裡填的、主程式查到的寫法一致（2026-12-12）
                got = [str(m.get("id")) for m in (d.get("data") or []) if isinstance(m, dict) and m.get("id")]
                return [x[len("models/"):] if x.startswith("models/") else x for x in got]
            tries = ([("Open WebUI", "/api/models")] if style == "openwebui" else
                     [("公司內部的 AI 閘道" if body.get("llm_gateway") else "外部 AI 服務", "/models")] if style == "openai" else
                     [("Ollama", "/api/tags"), ("OpenAI 相容", "/v1/models"), ("Open WebUI", "/api/models")])
            first = None
            for kind, path in tries:
                try:
                    d = await asyncio.to_thread(_probe, base + path, 6, hdr)
                    models = ([m.get("name") for m in d.get("models", []) if m.get("name")]
                              if path == "/api/tags" else ids(d))
                    if path == "/api/tags" and not d.get("models") and "models" not in d:
                        raise ValueError("不是 Ollama")
                    out["llm"] = {"ok": True, "type": kind, "models": models,
                                  "style": {"Open WebUI": "openwebui", "外部 AI 服務": "openai",
                                            "公司內部的 AI 閘道": "openai"}.get(kind, "auto")}
                    break
                except Exception as e:
                    code = getattr(e, "code", None)
                    if code in (401, 403):
                        first = ("API 金鑰不正確或沒有權限（Open WebUI：設定 → 帳號 → API 金鑰）" if style != "openai"
                                 else "API 金鑰不正確、沒有權限或額度用完")
                    elif first is None:
                        first = f"{type(e).__name__}: {e}"[:200]
            else:
                out["llm"] = {"ok": False, "detail": first or "連不上"}
        return out

    # ─── 模型管理（模型包）───
    def models_state(force_catalog=False):
        s = settings()
        inst = model_packs.installed(base_dir)
        now = time.time()
        if force_catalog or not _cat_cache.get("at") or now - _cat_cache["at"] > 600:
            cat, errs = model_packs.catalog(share=str(s.get("update_share") or ""),
                                            fetch=(update_hooks or {}).get("models_fetch"))
            _cat_cache.update(at=now, cat=cat, errs=errs)
        cat = _cat_cache.get("cat") or {}
        have = {m["id"]: m for m in inst}
        avail = []
        for pid, p in sorted(cat.items()):
            cur = have.get(pid)
            avail.append({k: p.get(k) for k in ("id", "name", "type", "languages", "purpose", "version", "size_mb",
                                                 "license", "note", "source_kind")}
                         | {"installed_version": cur.get("version") if cur else None,
                            "update": bool(cur and str(cur.get("version")) != str(p.get("version")))})
        try:
            free = shutil.disk_usage(base_dir).free
        except OSError:
            free = 0
        return {"ok": True, "installed": [{k: m.get(k) for k in ("id", "name", "type", "languages", "purpose", "version",
                                                                  "size_mb", "license", "note")} for m in inst],
                "available": avail, "catalog_errors": _cat_cache.get("errs") or [],
                "jobs": {k: dict(v) for k, v in model_packs.JOBS.items()},
                "asr_packs": s.get("asr_packs") or {}, "mt_pack": s.get("mt_pack") or "",
                "bench": model_bench.summary(),            # 實測錯誤率（r33）：顯示在每個模型旁邊
                "disk_free_gb": round(free / 1073741824, 1)}

    _cat_cache = {}

    @app.get("/api/simple/admin/models")
    async def admin_models(request: Request):
        err = admin_auth(request)
        if err:
            return err
        import asyncio
        return await asyncio.to_thread(models_state, request.query_params.get("refresh") == "1")

    @app.post("/api/simple/admin/models/install")
    async def admin_models_install(request: Request, body: dict = {}):
        err = admin_auth(request)
        if err:
            return err
        if not is_local(request):
            return JSONResponse({"ok": False, "code": "models_remote", "error": "只能在這台電腦上安裝模型"}, status_code=403)
        pid = str(body.get("id") or "")
        p = (_cat_cache.get("cat") or {}).get(pid)
        if not p:
            return JSONResponse({"ok": False, "code": "no_pack", "error": "清單裡沒有這個模型包，請重新整理"}, status_code=404)
        if not model_packs.install_async(base_dir, p, opener=(update_hooks or {}).get("models_opener")):
            return JSONResponse({"ok": False, "code": "busy", "error": "這個模型包正在安裝"}, status_code=409)
        return {"ok": True}

    @app.post("/api/simple/admin/models/remove")
    async def admin_models_remove(request: Request, body: dict = {}):
        err = admin_auth(request)
        if err:
            return err
        pid = str(body.get("id") or "")
        if live_running and live_running():
            return JSONResponse({"ok": False, "code": "busy", "error": "即時字幕進行中，結束後再移除"}, status_code=409)
        try:
            model_packs.remove(base_dir, pid)
        except RuntimeError as e:
            return JSONResponse({"ok": False, "code": "remove_failed", "error": str(e)}, status_code=400)
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        ap = s.get("asr_packs") or {}
        for lang, d in list(ap.items()):        # 用到它的設定一起拿掉
            for k in [k for k, v in d.items() if v == pid]:
                d.pop(k)
            if not d:
                ap.pop(lang)
        if not ap:
            s.pop("asr_packs", None)
        if s.get("mt_pack") == pid:
            s.pop("mt_pack")
        for k in ("local_live_model", "local_file_model"):        # 本機辨識模型用的是它：改回內建的 small
            if s.get(k) == f"pack:{pid}":
                s.pop(k)
        write_config(cfg)
        return {"ok": True}

    @app.post("/api/simple/admin/models/use")
    async def admin_models_use(request: Request, body: dict = {}):
        """每種語言用哪個模型包：{"asr_packs": {"vi": {"live": id, "file": id}}, "mt_pack": id 或 ""}"""
        err = admin_auth(request)
        if err:
            return err
        asr_in = body.get("asr_packs") if isinstance(body.get("asr_packs"), dict) else {}
        asr = {}
        for lang, d in asr_in.items():
            if lang not in model_packs.LANGS or not isinstance(d, dict):
                continue
            for purpose in ("live", "file"):
                pid = str(d.get(purpose) or "")
                if not pid:
                    continue
                if not model_packs.find(base_dir, pid, "asr", lang, purpose):
                    return JSONResponse({"ok": False, "code": "bad_pack",
                                         "error": f"{pid} 沒有裝，或不能用在這個語言"}, status_code=400)
                asr.setdefault(lang, {})[purpose] = pid
        mt = str(body.get("mt_pack") or "")
        if mt and not model_packs.find(base_dir, mt, "mt"):
            return JSONResponse({"ok": False, "code": "bad_pack", "error": f"{mt} 沒有裝"}, status_code=400)
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        if asr:
            s["asr_packs"] = asr
        else:
            s.pop("asr_packs", None)
        if mt:
            s["mt_pack"] = mt
        else:
            s.pop("mt_pack", None)
        write_config(cfg)
        return {"ok": True}

    @app.post("/api/simple/admin/save")
    async def admin_save(request: Request, body: dict = {}):
        err = admin_auth(request)
        if err:
            return err
        backend = "server" if body.get("backend") == "server" else "local"
        gh = str(body.get("gpu_host") or "").strip()
        raw_llm = str(body.get("llm_url") or "").strip()
        if not raw_llm and str(body.get("llm_host") or "").strip():
            raw_llm = f"{str(body['llm_host']).strip()}:{int(body.get('llm_port') or 11434)}"
        # 伺服器模式只一定要有大模型伺服器；GPU 伺服器選填（沒填＝語音辨識留在這台電腦）
        if backend == "server" and not raw_llm:
            return JSONResponse({"ok": False, "code": "need_llm",
                                 "error": "伺服器模式要填大模型伺服器（例如集團的 Open WebUI 網址）"}, status_code=400)
        if gh and not re.fullmatch(r"[A-Za-z0-9.\-:\[\]]{1,253}", gh):
            return JSONResponse({"ok": False, "code": "bad_host", "error": f"位址格式不正確：{gh}"},
                                status_code=400)
        style = body.get("llm_api_style") if "llm_api_style" in body else read_cfg().get("llm_api_style")
        style = style if style in LLM_STYLES else ""
        llm = None
        if raw_llm:
            base, lh, lp, perr = parse_llm(raw_llm, keep_v1=(style == "openai"))
            if perr:
                return JSONResponse({"ok": False, "code": "bad_host", "error": perr}, status_code=400)
            llm = (base, lh, lp)
        key = str(body.get("llm_api_key") or "").strip()
        if key and (len(key) > 512 or any(c.isspace() for c in key)):
            return JSONResponse({"ok": False, "code": "bad_key", "error": "API 金鑰格式不正確"}, status_code=400)
        has_key = bool(key) or (bool(str(read_cfg().get("llm_api_key") or "").strip())
                                and not body.get("clear_llm_api_key"))
        if backend == "server" and style and not has_key:
            # Open WebUI 與外部 AI 服務一定要金鑰；內部 Ollama／RTX Spark 不用
            return JSONResponse({"ok": False, "code": "need_key",
                                 "error": "這種伺服器要填 API 金鑰"}, status_code=400)
        # 0.11.0：會議紀錄另外用一台大模型
        alt = None
        if "sum_llm_on" in body and body.get("sum_llm_on") and backend == "server":
            a_style = body.get("sum_llm_api_style") if body.get("sum_llm_api_style") in LLM_STYLES else ""
            a_base, a_host, a_port, perr = parse_llm(str(body.get("sum_llm_url") or ""), keep_v1=(a_style == "openai"))
            if perr:
                return JSONResponse({"ok": False, "code": "sum_bad_host", "error": f"會議紀錄用的大模型：{perr}"},
                                    status_code=400)
            if llm and (a_host.lower(), a_port) == (llm[1].lower(), llm[2]):
                return JSONResponse({"ok": False, "code": "sum_same",
                                     "error": "會議紀錄用的大模型和上面那一台是同一個位址，不用另外填"}, status_code=400)
            a_key = str(body.get("sum_llm_api_key") or "").strip()
            if a_key and (len(a_key) > 512 or any(c.isspace() for c in a_key)):
                return JSONResponse({"ok": False, "code": "bad_key", "error": "API 金鑰格式不正確"}, status_code=400)
            # 存著的金鑰只留給原來那個主機：網址換到別的主機而沒有重新填金鑰時，舊的金鑰不可以跟著送過去
            _old = read_cfg()
            a_keep = (str(parse_llm(str(_old.get("sum_llm_url") or ""), keep_v1=True)[1] or "").lower() == a_host.lower()
                      and bool(str(_old.get("sum_llm_api_key") or "").strip()) and not body.get("clear_sum_llm_api_key"))
            a_has = bool(a_key) or a_keep
            if a_style and not a_has:
                return JSONResponse({"ok": False, "code": "sum_need_key",
                                     "error": "會議紀錄用的大模型：這種伺服器要填 API 金鑰"}, status_code=400)
            if not str(body.get("summary_model") or "").strip():
                return JSONResponse({"ok": False, "code": "sum_need_model",
                                     "error": "另外用一台做會議紀錄時，「會議紀錄模型」一定要填"}, status_code=400)
            alt = {"url": a_base, "style": a_style, "key": a_key, "keep": a_keep, "gateway": bool(body.get("sum_llm_gateway")) and a_style == "openai"}
        cfg = read_cfg()
        s = cfg.setdefault("pcg_simple", {})
        s["backend"] = backend
        if "sum_llm_on" in body:
            if alt:
                cfg["sum_llm_url"] = alt["url"]
                if alt["style"]:
                    cfg["sum_llm_api_style"] = alt["style"]
                else:
                    cfg.pop("sum_llm_api_style", None)
                if alt["key"]:
                    cfg["sum_llm_api_key"] = alt["key"]
                elif not alt["keep"]:
                    cfg.pop("sum_llm_api_key", None)
                if alt["gateway"]:
                    s["sum_llm_gateway"] = True
                else:
                    s.pop("sum_llm_gateway", None)
            elif not body.get("sum_llm_on"):            # 取消勾選：網址、類型、金鑰都拿掉（金鑰不留在設定檔裡）
                for k in ("sum_llm_url", "sum_llm_api_style", "sum_llm_api_key"):
                    cfg.pop(k, None)
                s.pop("sum_llm_gateway", None)
        if "translate_engine" in body:              # 字幕翻譯用大模型（預設）或留在這台電腦
            if body.get("translate_engine") == "local":
                s["translate_engine"] = "local"
            else:
                s.pop("translate_engine", None)
        for k in ("llm_model", "summary_model", "asr_model", "local_file_model", "local_live_model"):
            if k in body:
                v = str(body.get(k) or "").strip()[:120]
                if v:
                    s[k] = v
                else:
                    s.pop(k, None)
        s["diarize"] = bool(body.get("diarize"))
        if "update_check" in body:
            s["update_check"] = bool(body.get("update_check"))
        if "update_who" in body:
            s["update_who"] = "it" if body.get("update_who") == "it" else "staff"
        if "update_share" in body:
            share = str(body.get("update_share") or "").strip()
            if len(share) > 260 or any(c in share for c in "\r\n\t\"<>|?*"):
                return JSONResponse({"ok": False, "code": "bad_share", "error": "共用資料夾路徑格式不正確"}, status_code=400)
            if share:
                s["update_share"] = share
            else:
                s.pop("update_share", None)
        if "asr_api_enabled" in body:
            # 語音辨識 API（r24）：OpenAI 相容的 /audio/transcriptions；金鑰留空＝不變
            on = bool(body.get("asr_api_enabled"))
            internal = bool(body.get("asr_api_internal"))
            url, bad = asr_api.check_url(body.get("asr_api_url") or asr_api.DEFAULT_URL, internal)
            if on and bad:
                msg = "外部的語音辨識服務要用 https 網址" if bad == "asr_url_https" else "語音辨識 API 的網址格式不正確"
                return JSONResponse({"ok": False, "code": bad, "error": msg}, status_code=400)
            model = str(body.get("asr_api_model") or "").strip()[:80]
            if any(c in model for c in "\r\n\t\"<>"):
                return JSONResponse({"ok": False, "code": "bad_asr_model", "error": "模型名稱格式不正確"}, status_code=400)
            key = str(body.get("asr_api_key") or "").strip()
            if len(key) > 400 or any(c in key for c in "\r\n\t "):
                return JSONResponse({"ok": False, "code": "bad_asr_key", "error": "金鑰格式不正確"}, status_code=400)
            if key:
                s["asr_api_key"] = key
            elif body.get("clear_asr_api_key"):
                s.pop("asr_api_key", None)
            if on and asr_api.scope(url, internal) == "external" and not str(s.get("asr_api_key") or "").strip():
                return JSONResponse({"ok": False, "code": "asr_key_required", "error": "外部的語音辨識服務要填金鑰"},
                                    status_code=400)
            s["asr_api"] = {"enabled": on, "url": url if not bad else asr_api.DEFAULT_URL,
                            "model": model or asr_api.default_model(url), "internal": internal}
        if "asr_server_enabled" in body:                          # r38：辨識伺服器的開關（金鑰另外產生）
            a = s.get("asr_server") if isinstance(s.get("asr_server"), dict) else {}
            on = bool(body.get("asr_server_enabled"))
            if on and not a.get("key_hash"):
                return JSONResponse({"ok": False, "code": "srv_key_first", "error": "請先產生辨識伺服器的金鑰"},
                                    status_code=400)
            s["asr_server"] = {**a, "enabled": on}
            if not on:
                _asr_srv.unload()                                   # 把顯示記憶體讓出來
        if "glossary" in body:
            gl = str(body.get("glossary") or "").replace("\r\n", "\n").strip()
            if len(gl) > 20000:
                return JSONResponse({"ok": False, "code": "bad_glossary", "error": "詞庫太長（上限 20000 字）"}, status_code=400)
            if gl:
                s["glossary"] = gl
            else:
                s.pop("glossary", None)
        if "support_contact" in body:
            sc = str(body.get("support_contact") or "").strip()
            if len(sc) > 200 or any(c in sc for c in "\r\n\t<>"):
                return JSONResponse({"ok": False, "code": "bad_contact", "error": "聯絡方式格式不正確"}, status_code=400)
            if sc:
                s["support_contact"] = sc
            else:
                s.pop("support_contact", None)
        s["allow_remote_view"] = bool(body.get("allow_remote_view"))
        if "llm_internal" in body:
            if body.get("llm_internal"):
                s["llm_internal"] = True
            else:
                s.pop("llm_internal", None)
        # r37：類型「公司內部的 AI 閘道」＝OpenAI 相容的路徑＋公司內部。只有類型是 openai 時才有意義；換成別的類型就拿掉
        if "llm_gateway" in body or style != "openai":
            if body.get("llm_gateway") and style == "openai":
                s["llm_gateway"] = True
            else:
                s.pop("llm_gateway", None)
        if "multi_lang" in body:
            s["multi_lang"] = bool(body.get("multi_lang"))
        for k in ("live_notes", "live_fix", "live_record"):           # r35
            if k in body:
                s[k] = bool(body.get(k))
        if "live_idle_min" in body:
            try:
                s["live_idle_min"] = max(0, min(600, int(float(body.get("live_idle_min") or 0))))
            except (TypeError, ValueError):
                pass
        if gh:
            rw = cfg.get("remote_whisper") if isinstance(cfg.get("remote_whisper"), dict) else {}
            rw.update(host=gh, whisper_port=int(body.get("gpu_port") or 8978))
            cfg["remote_whisper"] = rw
        elif "remote_whisper" in cfg and (backend == "server" or body.get("clear_gpu")):
            # 伺服器模式沒填 GPU 伺服器＝辨識在本機：拿掉舊的設定，畫面上看到的就是實際用的
            cfg.pop("remote_whisper")
        if llm:
            base, lh, lp = llm
            cfg["llm_host"], cfg["llm_port"] = lh, lp
            if base == f"http://{lh}:{lp}" and style != "openai":
                cfg.pop("llm_url", None)
            else:
                cfg["llm_url"] = base          # https、路徑：主程式從 llm_url 解析
        if style:
            cfg["llm_api_style"] = style
        else:
            cfg.pop("llm_api_style", None)
        if key:
            cfg["llm_api_key"] = key
        elif body.get("clear_llm_api_key"):
            cfg.pop("llm_api_key", None)
        sp = str(body.get("staff_password") or "").strip()
        view_hash = None
        if sp:
            s["password_hash"] = view_hash = pw_hash(sp)
            s.pop("password", None)
        elif body.get("clear_staff_password"):
            s.pop("password_hash", None)
            s.pop("password", None)
            view_hash = ""
        if view_hash is not None:
            # 同仁密碼也是「觀看字幕」的密碼（WebUI 的唯讀密碼，/ws 用它驗證）：同一組，IT 只要設一次
            wp = cfg.get("webui_passwords") if isinstance(cfg.get("webui_passwords"), dict) else {}
            wp["read_sha256"] = view_hash
            cfg["webui_passwords"] = wp
        write_config(cfg)
        if view_hash is not None and set_view_password:
            set_view_password(view_hash)
        import asyncio
        await asyncio.to_thread(glossary_sync, base_dir, s)      # 詞庫（r23）：存檔就寫好，下一場字幕生效
        return {"ok": True, "state": admin_state()}

    return queue
