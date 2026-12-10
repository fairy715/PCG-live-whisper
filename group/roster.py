"""集團版：安裝名冊（0.10.0）—— 讓 IT 知道哪幾台電腦裝了、各是哪一版、誰還沒更新。

做法（不需要另外架伺服器）：
  · IT 在「公司共用資料夾」（IT 設定頁「更新」那一格）裡建一個叫 roster 的子資料夾，開放同仁寫入。
    **沒有這個子資料夾就完全不記**：建不建由 IT 決定，程式不會自己建。
  · 每台電腦打開同仁頁面時（最多幾個小時一次），在 roster 裡寫一個小檔 <電腦名稱>.json：
    只有電腦名稱、版本號、最後一次打開的時間。沒有帳號、沒有會議內容、不會送到公司以外。
  · IT 設定頁「更新」區塊列出這個資料夾裡的電腦，比對最新版本。

共用資料夾裡的檔案是別台電腦寫的，一律當成不可信的資料：檔名、大小、欄位都有限制，內容只當純文字顯示。
寫入用「先寫暫存檔再改名」，不會順著別人預先放好的捷徑寫到別的地方。
"""
import hashlib
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from group import updater

DIR_NAME = "roster"
EVERY = 6 * 3600          # 寫過之後多久再寫一次（秒）
RETRY = 600               # 沒寫成功，多久之後再試
MAX_FILES = 3000          # 讀名冊時最多看幾個檔
MAX_BYTES = 2048          # 一個檔案最大多少（正常不到 200 位元組）
STALE_DAYS = 30           # 這麼多天沒打開過：可能已經沒在用
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,60}\.json$")
VER_RE = re.compile(r"^(\d{4}\.\d{1,2}\.\d{1,2}\.r\d{1,4}|\d{1,3}\.\d{1,3}\.\d{1,3}|dev)$")


def _raw_name():
    import platform
    return str(os.environ.get("COMPUTERNAME") or platform.node() or "pc")


def file_name(raw=None):
    """這台電腦在名冊裡的檔名。電腦名稱有中文或符號時會被換成底線，
    為了不和別台撞名，後面加一小段由原名算出來的碼"""
    raw = _raw_name() if raw is None else str(raw)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", raw)[:40] or "pc"
    if safe != raw:
        safe += "-" + hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:6]
    return safe + ".json"


def _clean(s, n):
    return "".join(c for c in str(s or "") if c.isprintable()).strip()[:n]


def folder(share):
    """名冊資料夾；沒有設定共用資料夾 → None"""
    share = str(share or "").strip()
    return Path(share) / DIR_NAME if share else None


def record(version, now=None, raw=None):
    now = time.time() if now is None else now
    return {"v": 1, "computer": _clean(_raw_name() if raw is None else raw, 64) or "pc",
            "version": _clean(version, 24),
            "seen": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def write(share, version, now=None, raw=None):
    """在名冊資料夾寫這台電腦的那一個檔。回傳 "ok"／"no_share"／"no_folder"（IT 沒有建，＝沒有開）／"error"。
    不會建立 roster 資料夾"""
    d = folder(share)
    if d is None:
        return "no_share"
    try:
        if not d.is_dir():
            return "no_folder"
    except OSError:
        return "error"
    dest = d / file_name(raw)
    tmp = d / f".{dest.stem}.{secrets.token_hex(4)}.tmp"
    data = json.dumps(record(version, now, raw), ensure_ascii=False).encode("utf-8")
    try:
        # O_EXCL：暫存檔一定是自己新建的（不會寫進別人預先放的檔案或捷徑）；改名會換掉目的地本身，不會順著捷徑走
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
        os.replace(str(tmp), str(dest))
        return "ok"
    except OSError:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        return "error"


def _days(seen, now):
    try:
        t = datetime.strptime(seen, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None
    return max(0, int((now - t) // 86400))


def read(share, latest="", now=None):
    """讀名冊 → {"state": "ok"／"no_share"／"no_folder"／"error", "rows": [...], "count", "behind", "stale", "more"}

    rows 每一筆：{"computer", "version", "seen", "days", "behind"（True／False／None＝版本看不懂）, "stale"}；
    還沒更新的排前面，再照電腦名稱。latest 是「最新版本」（由呼叫的人決定，不從名冊裡的檔案推算：
    那些檔案是別台電腦寫的，寫一個很大的版本號就會讓每一台看起來都沒更新）"""
    now = time.time() if now is None else now
    out = {"state": "ok", "rows": [], "count": 0, "behind": 0, "stale": 0, "more": False}
    d = folder(share)
    if d is None:
        out["state"] = "no_share"
        return out
    try:
        if not d.is_dir():
            out["state"] = "no_folder"
            return out
        names = []
        with os.scandir(str(d)) as it:
            for e in it:
                if NAME_RE.match(e.name):
                    names.append(e.name)
                    if len(names) > MAX_FILES:
                        out["more"] = True
                        break
    except OSError:
        out["state"] = "error"
        return out
    want = updater.parse_ver(latest)
    rows = []
    for n in sorted(names)[:MAX_FILES]:
        p = d / n
        try:
            if p.is_symlink() or not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
            obj = json.loads(p.read_bytes()[:MAX_BYTES].decode("utf-8-sig"))
        except (OSError, ValueError):
            continue
        if not isinstance(obj, dict):
            continue
        ver = _clean(obj.get("version"), 24)
        if not VER_RE.match(ver):
            ver = "?"
        seen = _clean(obj.get("seen"), 20)
        days = _days(seen, now)
        if days is None:
            seen = ""
        have = updater.parse_ver(ver)
        behind = None if (have is None or want is None) else have < want
        rows.append({"computer": _clean(obj.get("computer"), 64) or n[:-5], "version": ver, "seen": seen,
                     "days": days, "behind": behind, "stale": days is not None and days >= STALE_DAYS})
    rows.sort(key=lambda r: (0 if r["behind"] else 1 if r["behind"] is None else 2, r["computer"].lower()))
    out.update(rows=rows, count=len(rows), behind=sum(1 for r in rows if r["behind"]),
               stale=sum(1 for r in rows if r["stale"]))
    return out


def read_with_timeout(share, latest="", timeout=8.0, register=None):
    """共用資料夾連不上時 Windows 會卡很久：最多等 timeout 秒，等不到就回 error。
    register＝這台電腦的版本號：讀之前先把這一台登記進去（IT 打開名冊就看得到自己這一台）"""
    box = []

    def work():
        if register is not None:
            write(share, register)
        box.append(read(share, latest))

    th = threading.Thread(target=work, daemon=True)
    th.start()
    th.join(timeout)
    return box[0] if box else {"state": "error", "rows": [], "count": 0, "behind": 0, "stale": 0, "more": False}


class Reporter:
    """每台電腦用一個：該寫的時候在背景寫一次（不擋畫面；共用資料夾連不上也不會讓程式變慢）"""

    def __init__(self, writer=write, clock=time.time):
        self._writer, self._clock = writer, clock
        self._lock = threading.Lock()
        self._busy = False
        self._next = 0.0
        self._key = None
        self.last = ""          # 上一次的結果（IT 設定頁顯示用）

    def due(self, share, version):
        return bool(str(share or "").strip()) and ((share, version) != self._key or self._clock() >= self._next)

    def _run(self, share, version):
        try:
            res = self._writer(share, version)
        except Exception:  # noqa: BLE001
            res = "error"
        with self._lock:
            self.last = res
            self._key = (share, version)
            # 沒有 roster 資料夾＝IT 沒有開：不用急著再試
            self._next = self._clock() + (EVERY if res in ("ok", "no_folder") else RETRY)
            self._busy = False

    def kick(self, share, version, wait=False):
        """該寫就開一條背景執行緒去寫；回傳有沒有開始。wait=True 只給測試用"""
        share = str(share or "").strip()
        with self._lock:
            if self._busy or not self.due(share, version):
                return False
            self._busy = True
        th = threading.Thread(target=self._run, args=(share, version), daemon=True)
        th.start()
        if wait:
            th.join(10)
        return True
