"""PCG 集團版 r24：語音辨識 API（OpenAI 相容的 /audio/transcriptions）。

IT 設定頁填「網址、金鑰、模型」之後，語音辨識改交給這個 API：
  - OpenAI（https://api.openai.com/v1，付費，聲音會送出公司）
  - Groq（https://api.groq.com/openai/v1，Whisper large-v3；有免費額度、有用量上限，聲音會送出公司；r26）
  - 公司內部的辨識服務（RTX Spark、其他團隊架的 OpenAI 相容伺服器；聲音留在公司內）
  - Google（https://generativelanguage.googleapis.com/v1beta，付費或免費額度，聲音會送出公司；0.10.0）：
    Google 不是 OpenAI 相容的寫法，post／list_models 會轉給 group/asr_google.py
主程式（translate_meeting.py 的 _FwModel）把切好的每一段聲音送過來；API 連不上、金鑰不對時那一段改回這台電腦辨識，字幕不會斷。
這個檔只做 HTTP 與格式轉換，主程式與 IT 設定頁的「測試連線」共用。
"""
import io
import ipaddress
import json
import re
import uuid
import wave
from urllib import error as _uerr
from urllib import request as _ureq
from urllib.parse import urlsplit

try:
    from group import asr_google
except ImportError:                     # 有些地方把 group/ 直接放進搜尋路徑（import asr_api）
    import asr_google

DEFAULT_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-transcribe"
GROQ_URL = "https://api.groq.com/openai/v1"
GROQ_MODEL = "whisper-large-v3-turbo"
PCG_MODEL = "pcg-whisper"   # r38：公司的辨識伺服器（另一台裝了 靈咕會議翻譯、有顯示卡的電腦，group/asr_server.py）
PCG_PORT = 19781
LIMIT_WAIT = (15, 600)      # 用量達到上限（HTTP 429）時暫停幾秒：照伺服器說的 Retry-After，限制在這個範圍；沒說就 60 秒
SR = 16000
MAX_CHUNK_S = 25.0          # 一次送出去的聲音最長幾秒（長錄音在停頓的地方切開）
LANGS = {"zh": "zh", "en": "en", "ja": "ja", "ko": "ko", "id": "id", "vi": "vi", "hi": "hi", "nan": "zh"}


class ApiError(Exception):
    def __init__(self, status, message, retry_after=None):
        super().__init__(f"HTTP {status}：{message}" if status else message)
        self.status, self.message, self.retry_after = status, message, retry_after

    @property
    def limited(self):
        """用量達到上限（免費額度的每分鐘、每天上限）：過一陣子就能再用"""
        return self.status == 429

    @property
    def wait(self):
        """用量達到上限時，建議暫停幾秒"""
        lo, hi = LIMIT_WAIT
        try:
            return int(min(hi, max(lo, float(self.retry_after)))) if self.retry_after is not None else 60
        except (TypeError, ValueError):
            return 60

    @property
    def fatal(self):
        """金鑰不對、沒有權限、模型不存在：重試也沒用"""
        return self.status in (401, 403, 404)


asr_google.ApiError = ApiError          # Google 那邊出錯也丟同一種錯誤（主程式只認這一種）


def clean_url(url):
    url = str(url or "").strip().rstrip("/")
    for tail in ("/audio/transcriptions", "/audio"):
        if url.endswith(tail):
            url = url[:-len(tail)]
    return url


def default_model(url):
    """模型沒填時用哪一個：依網址（Groq 沒有 gpt-4o-transcribe）"""
    try:
        u = urlsplit(clean_url(url))
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        host, port = "", None
    if port == PCG_PORT and _private_host(host):
        return PCG_MODEL                    # 公司內網、靈咕會議翻譯的連接埠：另一台電腦開的辨識伺服器
    if host == asr_google.HOST:
        return asr_google.DEFAULT_MODEL     # 0.10.0：Google（Gemini API）
    return GROQ_MODEL if host == "groq.com" or host.endswith(".groq.com") else DEFAULT_MODEL


def _private_host(host):
    host = (host or "").strip("[]").lower()
    if not host:
        return False
    if host == "localhost" or host.endswith(".local") or "." not in host and ":" not in host:
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


def scope(url, internal=False):
    """聲音送到哪裡："internal"（公司內部：內部 IP、主機名稱，或 IT 勾了「這是公司內部的服務」）／"external" """
    if asr_google.is_google(url):
        return "external"                   # Google 一定是公司以外，就算勾了「這是公司內部的服務」
    try:
        host = urlsplit(clean_url(url)).hostname
    except ValueError:
        host = ""
    return "internal" if internal or _private_host(host) else "external"


def check_url(url, internal=False):
    """回傳 (整理過的網址, 錯誤代碼或 "")。外部服務一定要 https（金鑰與聲音不可以明碼傳）"""
    url = clean_url(url)
    try:
        u = urlsplit(url)
    except ValueError:
        return url, "bad_asr_url"
    if u.scheme not in ("http", "https") or not u.hostname or len(url) > 300 or any(c in url for c in " \r\n\t\"<>"):
        return url, "bad_asr_url"
    if u.scheme == "http" and scope(url, internal) == "external":
        return url, "asr_url_https"
    return url, ""


def wav_bytes(audio16k):
    """16 kHz 單聲道 float32（-1～1）→ 16-bit PCM 的 WAV"""
    import numpy as np
    pcm = (np.clip(np.asarray(audio16k, dtype=np.float32), -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def _multipart(fields, wav):
    boundary = "----pcg" + uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        if v is None or v == "":
            continue
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\n'
               f'Content-Type: audio/wav\r\n\r\n'.encode("utf-8") + wav + b"\r\n")
    out.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def post(cfg, wav, language=None, prompt=None, timeout=20, fmt="json", opener=None):
    """送一段 WAV，回傳 API 的 JSON（dict）。cfg：{"url", "model", "key"}。出錯丟 ApiError"""
    if asr_google.is_google(cfg.get("url")):        # 0.10.0：Google 沒有 /audio/transcriptions，另外接（group/asr_google.py）
        return asr_google.post(cfg, wav, language, prompt, timeout, opener=opener)
    body, ctype = _multipart({"model": cfg.get("model") or default_model(cfg.get("url")), "response_format": fmt,
                              "language": LANGS.get(language or "", ""), "prompt": (prompt or "")[:800]}, wav)
    req = _ureq.Request(clean_url(cfg["url"]) + "/audio/transcriptions", data=body, method="POST")
    req.add_header("Content-Type", ctype)
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "pcg-meeting-translator")
    if cfg.get("key"):
        req.add_header("Authorization", "Bearer " + str(cfg["key"]))
    try:
        with (opener or _ureq.urlopen)(req, timeout=timeout) as resp:
            raw = resp.read(8 * 1024 * 1024)
    except _uerr.HTTPError as e:
        try:
            detail = e.read(4000).decode("utf-8", "replace")
            j = json.loads(detail)
            detail = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else (j.get("error") or j.get("message") or detail)
        except Exception:  # noqa: BLE001
            detail = getattr(e, "reason", "") or ""
        try:
            after = float((e.headers.get("Retry-After") or "").strip())
        except (AttributeError, TypeError, ValueError):
            after = None
        raise ApiError(e.code, str(detail or "")[:300], after) from None
    except Exception as e:  # noqa: BLE001  逾時、連不上、憑證問題
        raise ApiError(0, f"{type(e).__name__}: {str(e)[:200]}") from None
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        text = raw.decode("utf-8", "replace").strip()
        if not text or text.startswith("<"):
            raise ApiError(0, "回應不是 JSON（網址可能不是語音辨識 API）") from None
        data = {"text": text}                       # 有些伺服器固定回純文字
    if not isinstance(data, dict):
        raise ApiError(0, "回應格式不對")
    return data


def wants_segments(model):
    """哪些模型可以要每一句的時間（verbose_json）：whisper 系列；gpt-4o-transcribe 這類只回整段文字"""
    return "whisper" in str(model or "").lower()


def pieces(data, offset, end):
    """API 回應 → [(開始秒, 結束秒, 文字)]；offset／end 是這一塊聲音在整段裡的位置（秒）"""
    out = []
    segs = data.get("segments")
    if isinstance(segs, list) and segs:
        for s in segs:
            if isinstance(s, dict) and str(s.get("text") or "").strip():
                try:
                    a, b = float(s.get("start") or 0.0), float(s.get("end") or 0.0)
                except (TypeError, ValueError):
                    a, b = 0.0, end - offset
                out.append((offset + a, min(end, offset + max(b, a)), str(s["text"]).strip()))
        if out:
            return out
    text = str(data.get("text") or "").strip()
    return [(offset, end, text)] if text else []


def chunks(spans, total, max_s=MAX_CHUNK_S, pad=0.2):
    """VAD 找到的語音區段（取樣點）→ 一塊一塊要送出去的範圍（取樣點），每塊不超過 max_s 秒，盡量切在停頓的地方"""
    limit, padn, out = int(max_s * SR), int(pad * SR), []      # out：(開始, 結束, 是不是硬切的)
    cur_s = cur_e = None
    for s, e in spans:
        while e - s > limit:                        # 一口氣講超過上限：硬切（硬切的邊不多留，免得同一個字出現兩次）
            if cur_s is not None:
                out.append((cur_s, cur_e, False))
                cur_s = cur_e = None
            out.append((s, s + limit, True))
            s += limit
        if cur_s is None:
            cur_s, cur_e = s, e
        elif e - cur_s <= limit:
            cur_e = e
        else:
            out.append((cur_s, cur_e, False))
            cur_s, cur_e = s, e
    if cur_s is not None:
        out.append((cur_s, cur_e, False))
    return [((s, e) if hard else (max(0, s - padn), min(total, e + padn))) for s, e, hard in out if e > s]


# 名稱看起來是語音辨識用的模型（閘道通常把文字模型和語音模型列在一起）：選單裡排前面
_SPEECH_NAME = re.compile(r"transcri|whisper|speech|asr|stt|audio|voice", re.I)
_TEXT_NAME = re.compile(r"text|chat|translat|embed|llm", re.I)     # 例如 transcribe-text-xxx 是整理文字用的，不是辨識聲音
MODELS_MAX = 300


def speech_like(name):
    """只看名稱猜的，用來排順序；猜錯也只是排在後面那一組，一樣選得到"""
    s = str(name or "")
    return bool(_SPEECH_NAME.search(s)) and not _TEXT_NAME.search(s)


def list_models(cfg, timeout=10, opener=None):
    """伺服器上有哪些模型（OpenAI 相容的 GET /models；r36）：IT 設定頁用選的，不用自己打模型名稱。
    名稱像語音辨識的排前面，其餘照伺服器給的順序。查不到（沒有這支 API、金鑰不對、連不上）回 []"""
    if asr_google.is_google(cfg.get("url")):
        return asr_google.list_models(cfg, timeout, opener)
    req = _ureq.Request(clean_url(cfg.get("url")) + "/models", method="GET")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "pcg-meeting-translator")
    if cfg.get("key"):
        req.add_header("Authorization", "Bearer " + str(cfg["key"]))
    try:
        with (opener or _ureq.urlopen)(req, timeout=timeout) as resp:
            data = json.loads(resp.read(4 * 1024 * 1024).decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return []
    rows = data.get("data") if isinstance(data, dict) else data
    out, seen = [], set()
    for row in rows if isinstance(rows, list) else []:
        name = row.get("id") or row.get("name") if isinstance(row, dict) else row
        name = str(name or "").strip()
        if not name or len(name) > 80 or name in seen or any(c in name for c in "\r\n\t\"<>"):
            continue
        seen.add(name)
        out.append(name)
        if len(out) >= MODELS_MAX:
            break
    return [m for m in out if speech_like(m)] + [m for m in out if not speech_like(m)]


def test(cfg, opener=None):
    """IT 設定頁的「測試連線」：送 1 秒的靜音，看網址、金鑰、模型對不對。回傳 {"ok", "status", "message"}"""
    import numpy as np
    try:
        post(cfg, wav_bytes(np.zeros(SR, np.float32)), timeout=20, opener=opener)
        return {"ok": True, "status": 200, "message": ""}
    except ApiError as e:
        return {"ok": False, "status": e.status, "message": e.message}


# ── 今天送了多少（r33）：主程式每送一段就記一筆，IT 設定頁顯示。只算這台電腦；額度是整個帳號共用的 ──
USAGE_FILE = "asr-usage.json"


def _usage_path(base_dir):
    import os
    return os.path.join(str(base_dir), "group_data", USAGE_FILE)


def usage_today(base_dir, now=None):
    """今天（這台電腦的日期）送出的次數、聲音秒數、碰到用量上限的次數"""
    import json
    import time
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    try:
        with open(_usage_path(base_dir), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict) or d.get("day") != day:
        d = {}
    return {"day": day, "requests": int(d.get("requests") or 0), "seconds": round(float(d.get("seconds") or 0), 1),
            "limited": int(d.get("limited") or 0)}


def usage_note(base_dir, seconds=0.0, limited=False, now=None):
    """記一筆：成功送出一段（seconds 秒），或碰到用量上限一次。寫不進去就算了，不影響辨識"""
    import json
    import os
    d = usage_today(base_dir, now)
    if limited:
        d["limited"] += 1
    else:
        d["requests"] += 1
        d["seconds"] = round(d["seconds"] + max(0.0, float(seconds or 0)), 1)
    path = _usage_path(base_dir)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, path)
    except OSError:
        pass
    return d
