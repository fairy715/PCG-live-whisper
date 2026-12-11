"""集團版（0.10.0）：語音辨識 API 也能直接接 Google（Gemini API，用 Google AI Studio 的金鑰）。

IT 設定頁「語音辨識 API」的網址填 https://generativelanguage.googleapis.com/v1beta 時走這裡（group/asr_api.py 的 post 轉過來）。
Google 沒有 OpenAI 那種 /audio/transcriptions，所以依模型用兩種接法：

  · gemini-3.5-transcribe：專門做語音轉文字。一段聲音用一次 HTTPS 請求（Interactions API）送出去，拿回文字。
    請求帶 store=false：請 Google 不要把這一段保存成可以再取回的紀錄。
  · 名稱裡有 live 的模型（gemini-3.5-transcribe-live、gemini-3.5-live-translate-preview、gemini-4-live-translate）：
    Live API，要用 WebSocket。每一段聲音開一條連線、送完就關，只拿「聽到了什麼」（輸入的逐字稿）。
    **即時口譯模型（live-translate）會同時產生翻譯好的語音，那是它最貴的部分（輸出），我們用不到也照樣計費**；
    只是要辨識的話用 gemini-3.5-transcribe-live（預設）。

預設是 gemini-3.5-transcribe-live（使用者 2026-12-11 決定）：四個裡面只有它用真的金鑰量完（每種語言 40 句），
六種語言都比 Whisper large-v3-turbo 準；gemini-3.5-transcribe 在免費方案一天只有 25 次，量不完。

欄位名稱照 Google 官方 Python SDK（google-genai 3.9.0）的原始碼寫的。聲音會送到 Google（公司以外）。
"""
import base64
import io
import json
import re
import time
import wave
from urllib import error as _uerr
from urllib import request as _ureq
from urllib.parse import urlsplit

HOST = "generativelanguage.googleapis.com"
URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-3.5-transcribe-live"
API_VERSION = "v1beta"
WS_PATH = "/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
# 語言提示（BCP-47）。台語沒有對應的代碼，交給模型自己判斷
LANGS = {"zh": "zh", "en": "en", "ja": "ja", "ko": "ko", "id": "id", "vi": "vi", "hi": "hi"}
VOCAB_MAX, VOCAB_LEN = 60, 40
LIVE_QUIET = 4.0            # Live API：聲音送完後這麼多秒完全沒有回應＝這一段沒有人說話
LIVE_GAP = 2.5              # Live API：已經有文字之後，這麼多秒沒有新的訊息就當成說完了
LIVE_DONE = 0.8             # Live API：伺服器說「這一段辨識完了」之後，再等這麼多秒看有沒有下一段
LIVE_FINAL = 6.0            # Live API：已經有「暫時的字」之後，最多再等這麼多秒等定稿（實測：長句的定稿比較慢，4 秒等不到）
LIVE_TAIL = 2.0             # Live API：聲音後面補這麼多秒的安靜（實測：沒有補，最後幾個字有時候不會出來；
                            # 口譯模型會留著句尾等後面的話，0.8 秒不夠）
LIVE_PIECE = 16000          # Live API：一次送多少位元組的聲音（16 kHz、16 位元 → 0.5 秒）
_NAME_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def is_google(url):
    """是不是 Google 的 Gemini API（只認這一個主機名稱；經過公司閘道轉接的不算，那種走 OpenAI 相容的寫法）"""
    try:
        return (urlsplit(str(url or "").strip()).hostname or "").lower() == HOST
    except ValueError:
        return False


def _root(url):
    """使用者貼的網址可能帶 /v1beta、/v1beta/openai：只取「https://主機」"""
    u = urlsplit(str(url or "").strip())
    return f"{u.scheme or 'https'}://{u.netloc}"


def model_name(model):
    m = str(model or "").strip()
    if m.startswith("models/"):
        m = m[len("models/"):]
    return m if _NAME_OK.match(m) else DEFAULT_MODEL


def kind(model):
    """這個模型怎麼接："translate"（Live API 的即時口譯）、"live"（Live API 的即時轉錄）、"rest"（一次一段的轉錄）"""
    m = model_name(model).lower()
    if "live-translate" in m or ("live" in m and "translat" in m):
        return "translate"
    return "live" if "live" in m else "rest"


def vocabulary(prompt):
    """提示詞（詞庫裡的專有名詞串成的一句話）→ 一個一個的詞，給 Google 當自訂詞彙"""
    out, seen = [], set()
    for w in re.split(r"[、，,；;。\n\r\t]+", str(prompt or "")):
        w = w.strip()
        if w and len(w) <= VOCAB_LEN and w not in seen:
            seen.add(w)
            out.append(w)
            if len(out) >= VOCAB_MAX:
                break
    return out


class _Error(Exception):
    """單獨使用這個檔時的錯誤型別；平常由 asr_api 換成它的 ApiError（主程式只認那一種）"""

    def __init__(self, status, message, retry_after=None):
        super().__init__(f"HTTP {status}：{message}" if status else message)
        self.status, self.message, self.retry_after = status, message, retry_after


ApiError = _Error


def _err(status, message, retry_after=None):
    return ApiError(status, str(message or "")[:300], retry_after)


def _retry_delay(err):
    """Google 的 429 把「幾秒後再試」放在 error.details[].retryDelay（例如 "23s"）"""
    for d in (err.get("details") or []) if isinstance(err, dict) else []:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)s", str((d or {}).get("retryDelay") or "")) if isinstance(d, dict) else None
        if m:
            return float(m.group(1))
    return None


def _http(req, timeout, opener=None):
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "meeting-translator")
    try:
        with (opener or _ureq.urlopen)(req, timeout=timeout) as resp:
            raw = resp.read(8 * 1024 * 1024)
    except _uerr.HTTPError as e:
        detail, after, status = "", None, e.code
        try:
            j = json.loads(e.read(16000).decode("utf-8", "replace"))
            if isinstance(j, list) and j:              # Interactions API 的錯誤外面多包一層陣列（實際打過 Google 看到的）
                j = j[0]
            err = j.get("error") if isinstance(j, dict) else None
            detail = (err.get("message") if isinstance(err, dict) else err) or ""
            after = _retry_delay(err)
            # 金鑰不對時 Google 回的是 400（不是 401）：改成 401，主程式才知道「重試也沒用、請 IT 看金鑰」
            reasons = [str((d or {}).get("reason") or "") for d in (err.get("details") or []) if isinstance(d, dict)] \
                if isinstance(err, dict) else []
            if status == 400 and ("API_KEY_INVALID" in reasons or "api key not valid" in str(detail).lower()):
                status = 401
        except Exception:  # noqa: BLE001
            detail = getattr(e, "reason", "") or ""
        if after is None:
            try:
                after = float((e.headers.get("Retry-After") or "").strip())
            except (AttributeError, TypeError, ValueError):
                after = None
        raise _err(status, detail, after) from None
    except Exception as e:  # noqa: BLE001  逾時、連不上、憑證問題
        raise _err(0, f"{type(e).__name__}: {str(e)[:200]}") from None
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError:
        raise _err(0, "回應不是 JSON（網址可能不是 Google 的 Gemini API）") from None
    if not isinstance(data, dict):
        raise _err(0, "回應格式不對")
    return data


def rest_body(model, wav, language=None, prompt=None, bare=False):
    """Interactions API 的請求內容。bare=True：不帶語言提示與自訂詞彙（伺服器不接受那些欄位時退回這個）"""
    body = {"model": model_name(model), "store": False,
            "input": [{"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}]}
    if not bare:
        tc = {}
        if LANGS.get(language or ""):
            tc["language_codes"] = [LANGS[language]]
        vocab = vocabulary(prompt)
        if vocab:
            tc["custom_vocabulary"] = vocab
        if tc:
            body["generation_config"] = {"transcription_config": tc}
    return body


def rest_text(data):
    """Interactions API 的回應 → 文字。有 output_text 用它；沒有就把模型輸出的文字接起來"""
    if isinstance(data.get("output_text"), str):
        return data["output_text"].strip()
    parts = []
    for key in ("steps", "outputs"):
        for step in data.get(key) or []:
            if not isinstance(step, dict):
                continue
            items = step.get("content") if isinstance(step.get("content"), list) else [step]
            for c in items:
                if isinstance(c, dict) and c.get("type", "text") == "text" and isinstance(c.get("text"), str):
                    parts.append(c["text"])
        if parts:
            break
    return "".join(parts).strip()


_no_hints = set()          # 哪些模型不接受語言提示／自訂詞彙（試過一次被拒絕就記住，之後不再帶）


def _rest(cfg, wav, language, prompt, timeout, opener):
    model = model_name(cfg.get("model"))

    def once(bare):
        body = rest_body(model, wav, language, prompt, bare)
        req = _ureq.Request(_root(cfg["url"]) + f"/{API_VERSION}/interactions",
                            data=json.dumps(body).encode("utf-8"), method="POST")
        req.add_header("Content-Type", "application/json")
        if cfg.get("key"):
            req.add_header("x-goog-api-key", str(cfg["key"]))
        return body, _http(req, timeout, opener)

    bare = model in _no_hints
    try:
        body, data = once(bare)
    except Exception as e:  # noqa: BLE001
        # 400＝請求內容不被接受：如果帶了語言提示或自訂詞彙，拿掉再試一次（辨識還是能做，只是少了提示）
        if getattr(e, "status", None) != 400 or bare or "generation_config" not in rest_body(model, b"", language, prompt):
            raise
        _no_hints.add(model)
        body, data = once(True)
    status = str(data.get("status") or "").lower()
    if status in ("failed", "cancelled", "incomplete"):
        errs = data.get("errors") or []
        msg = (errs[0].get("message") if errs and isinstance(errs[0], dict) else "") or status
        raise _err(0, f"Google 沒有完成這一段：{msg}")
    return {"text": rest_text(data)}


def pcm_of(wav):
    """WAV（16 kHz、單聲道、16 位元）→ 裡面的原始聲音資料；格式不對丟錯"""
    try:
        with wave.open(io.BytesIO(wav), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
                raise _err(0, "聲音格式不對（要 16 kHz、單聲道、16 位元）")
            return w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        raise _err(0, "聲音格式不對（不是 WAV）") from None


def live_setup(model, language=None, bare=False):
    """Live API 連上之後送的第一則訊息"""
    m, k = model_name(model), kind(model)
    setup = {"model": "models/" + m}
    if k == "translate":
        # 目標語言只是必填欄位：我們只拿「聽到了什麼」。講的是英文就翻成中文，其餘翻成英文
        setup["generationConfig"] = {"responseModalities": ["AUDIO"],
                                     "translationConfig": {"targetLanguageCode": "zh" if language == "en" else "en",
                                                           "echoTargetLanguage": False}}
        setup["inputAudioTranscription"] = {}
        setup["outputAudioTranscription"] = {}
    else:
        setup["generationConfig"] = {"responseModalities": ["TEXT"]}
        setup["inputAudioTranscription"] = ({"languageCodes": [LANGS[language]]}
                                            if not bare and LANGS.get(language or "") else {})
    return {"setup": setup}


def _ws_connect(url, headers, timeout):
    from websockets.sync.client import connect
    return connect(url, additional_headers=headers, open_timeout=timeout, close_timeout=2, max_size=16 * 1024 * 1024)


def _ws_error(e):
    """WebSocket 的錯誤 → ApiError（盡量對回 HTTP 的狀態碼，主程式靠它分辨「用量到上限」「金鑰不對」）"""
    status = getattr(getattr(e, "response", None), "status_code", None)
    if status:
        return _err(int(status), "Google 拒絕連線")
    rcvd = getattr(e, "rcvd", None)
    reason = str(getattr(rcvd, "reason", "") or "") or str(e)
    low = reason.lower()
    if "quota" in low or "resource_exhausted" in low or "rate" in low:
        return _err(429, reason)
    if "api key" in low or "api_key" in low or "unauthenticated" in low or "permission" in low:
        return _err(401, reason)
    if "not found" in low or "not supported" in low or "invalid" in low:
        return _err(400, reason)
    return _err(0, f"{type(e).__name__}: {reason[:200]}")


def _brief(msg):
    """一則 Live API 的訊息 → 一行摘要（查問題用；聲音只記長度，不記內容）"""
    bits = [k for k in msg if k != "serverContent"]
    for k, v in (msg.get("serverContent") or {}).items():
        if k.endswith("Transcription") and isinstance(v, dict):
            bits.append(f"{k}={str(v.get('text') or '')[:30]!r}" + ("(finished)" if v.get("finished") else ""))
        elif k == "modelTurn" and isinstance(v, dict):
            parts = v.get("parts") or []
            n = sum(len((p.get("inlineData") or {}).get("data") or "") for p in parts if isinstance(p, dict))
            text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict))
            bits.append(f"modelTurn(聲音 {n} 字元" + (f"，文字 {text[:30]!r}" if text else "") + "）")
        else:
            bits.append(f"{k}={json.dumps(v, ensure_ascii=False)[:40]}")
    return " ".join(bits)


def _live(cfg, wav, language, timeout, connect=None, clock=time.monotonic):
    pcm = pcm_of(wav)
    u = urlsplit(_root(cfg["url"]))
    ws_url = f"{'ws' if u.scheme == 'http' else 'wss'}://{u.netloc}{WS_PATH}"
    headers = {"x-goog-api-key": str(cfg.get("key") or "")}
    deadline = clock() + timeout

    def left():
        return max(0.05, deadline - clock())

    trace = cfg.get("trace") if isinstance(cfg.get("trace"), list) else None

    def run(bare):
        heard, said, ready, usage, interim = [], [], False, None, ""
        try:
            # 新版的 websockets 要用 with 的寫法才會真的連線；舊版回傳的連線本身也能這樣用
            cm = (connect or _ws_connect)(ws_url, headers, min(10.0, timeout))
            ws = cm.__enter__()
        except Exception as e:  # noqa: BLE001
            raise _ws_error(e) from None
        try:
            ws.send(json.dumps(live_setup(cfg.get("model"), language, bare)))
            while not ready:
                msg = _decode(ws.recv(timeout=left()))
                ready = "setupComplete" in msg
            pcm_all = pcm + b"\x00" * (int(LIVE_TAIL * 16000) * 2)
            for i in range(0, len(pcm_all), LIVE_PIECE):
                ws.send(json.dumps({"realtimeInput": {"audio": {
                    "mimeType": "audio/pcm;rate=16000",
                    "data": base64.b64encode(pcm_all[i:i + LIVE_PIECE]).decode("ascii")}}}))
            ws.send(json.dumps({"realtimeInput": {"audioStreamEnd": True}}))
            sent, last, gap = clock(), None, LIVE_GAP  # last＝最後一次收到文字的時間
            while True:
                # 口譯模型會一直送翻好的聲音（沒有文字的訊息）：安靜多久要看「多久沒有新的文字」，不是多久沒有訊息
                quiet = clock() - (sent if last is None else last)
                wait = min(left(), (LIVE_QUIET if last is None else gap) - quiet)
                if wait <= 0:
                    break                              # 沒有新的文字：說完了（或這一段沒有人說話）
                try:
                    msg = _decode(ws.recv(timeout=wait))
                except TimeoutError:
                    break
                if trace is not None and len(trace) < 400:
                    trace.append((round(clock() - sent, 2), _brief(msg)))
                usage = msg.get("usageMetadata") or usage
                sc = msg.get("serverContent") or {}
                tin, tout = sc.get("inputTranscription") or {}, sc.get("outputTranscription") or {}
                if tin.get("text"):
                    heard.append(str(tin["text"]))
                if tout.get("text"):
                    said.append(str(tout["text"]))
                tint = sc.get("interimInputTranscription") or {}
                if tint.get("text"):                   # 暫時的字：還在聽，定稿在後面（長句要等比較久）
                    interim, last, gap = str(tint["text"]), clock(), LIVE_FINAL
                if tin.get("text") or tout.get("text"):
                    last, gap = clock(), LIVE_GAP
                    if tin.get("text"):
                        interim = ""                   # 定稿來了，暫時的字不用了
                if sc.get("generationComplete") and last is not None and kind(cfg.get("model")) != "translate":
                    gap = min(gap, LIVE_DONE)          # 這一段辨識完了：不用再等那麼久（口譯模型的翻譯還在後面，不算）
                if sc.get("turnComplete") or (tin.get("finished") and kind(cfg.get("model")) != "translate"):
                    break
                if clock() >= deadline:
                    break
        except TimeoutError:
            raise _err(0, "Google 沒有回應（逾時）") from None
        except Exception as e:  # noqa: BLE001
            if isinstance(e, ApiError):
                raise
            err = _ws_error(e)
            err.before_ready = not ready
            raise err from None
        finally:
            try:
                cm.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
        # 等不到定稿：用最後一次「暫時的字」（總比整句空白好；實測短的對話句常常這樣）
        out = {"text": ("".join(heard) + interim).strip()}
        if said:
            out["translation"] = "".join(said).strip()
        if usage:
            out["usage"] = usage
        return out

    model = model_name(cfg.get("model"))
    bare = model in _no_hints
    try:
        return run(bare)
    except Exception as e:  # noqa: BLE001
        # 設定訊息就被拒絕、而且帶了語言提示：拿掉提示再試一次
        hinted = "languageCodes" in live_setup(model, language)["setup"].get("inputAudioTranscription", {})
        if bare or not hinted or not getattr(e, "before_ready", False) or getattr(e, "status", 0) in (401, 403, 429):
            raise
        _no_hints.add(model)
        return run(True)


def _decode(frame):
    """伺服器的訊息是 JSON；有時用二進位的框送"""
    if isinstance(frame, (bytes, bytearray)):
        frame = bytes(frame).decode("utf-8", "replace")
    try:
        msg = json.loads(frame)
    except ValueError:
        return {}
    return msg if isinstance(msg, dict) else {}


def post(cfg, wav, language=None, prompt=None, timeout=20, opener=None, connect=None):
    """送一段 WAV 給 Google，回傳 {"text": …}（和 asr_api.post 一樣的用法）。
    Live 模型多回 "translation"（即時口譯模型順便翻好的文字，主程式不用）、"usage"（用了多少）"""
    if kind(cfg.get("model")) == "rest":
        return _rest(cfg, wav, language, prompt, timeout, opener)
    return _live(cfg, wav, language, max(float(timeout), LIVE_QUIET + 4), connect)


_SPEECH = re.compile(r"transcri|live", re.I)
_NOT_SPEECH = re.compile(r"tts|image|video|music|lyria|embed", re.I)


def list_models(cfg, timeout=10, opener=None):
    """這把金鑰能用的模型裡，和語音辨識有關的（名稱有 transcribe 或 live）；建議的排最前面。查不到回 []"""
    req = _ureq.Request(_root(cfg.get("url") or URL) + f"/{API_VERSION}/models?pageSize=1000", method="GET")
    if cfg.get("key"):
        req.add_header("x-goog-api-key", str(cfg["key"]))
    try:
        data = _http(req, timeout, opener)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for row in data.get("models") or []:
        name = str((row or {}).get("name") or "") if isinstance(row, dict) else ""
        name = name[len("models/"):] if name.startswith("models/") else name
        if _NAME_OK.match(name) and _SPEECH.search(name) and not _NOT_SPEECH.search(name) and name not in out:
            out.append(name)
    rank = {"live": 0, "rest": 1, "translate": 2}              # 預設的（transcribe-live）排最前面
    return sorted(out, key=lambda n: (rank[kind(n)], n))[:100]
