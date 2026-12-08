"""PCG 集團版 r38：辨識伺服器——一台有顯示卡的電腦幫其他同仁的電腦做語音辨識。

大家的電腦跑不動大模型。會議室字幕機（r19）解決的是「同一場會議大家看同一份字幕」；這裡解決的是
「每個人在座位上各開各的會」：同仁的電腦照常收音、切句，把每一句聲音送到這台，文字傳回去。
  - 同仁那一端不用改：就是語音辨識 API（r24，group/asr_api.py）——網址填這台的 http://IP:19781/v1、金鑰填 IT 產生的那一把。
    這台沒開機、太忙、網路斷了，那一句會自動改回同仁自己的電腦辨識，字幕不會斷
  - 這一端（本檔）：OpenAI 相容的 POST /v1/audio/transcriptions、GET /v1/models（路由在 group/simple_routes.py）
  - 聲音只在公司內網、只在記憶體裡處理：不存檔、不記內容，只記數量（幾次、幾秒、等多久）

用哪個模型：照這台電腦 IT 設定頁的「每種語言用哪個模型」（中文可以指定 Breeze ASR 25），沒有指定就用「即時字幕」的模型。
同仁那邊填的模型名稱只有一個：pcg-whisper（名稱裡有 whisper，同仁端才會要每一句的時間）。

一張顯示卡一次算一句：請求排隊，等超過 QUEUE_WAIT 秒或排隊的人太多就回 429（同仁端會暫停幾十秒、先用自己的電腦）。
顯示記憶體有限：同時最多留 MAX_MODELS 個模型，超過就把最久沒用的放掉。
"""
import hashlib
import hmac
import io
import secrets
import threading
import time
import wave

MODEL_ID = "pcg-whisper"
MAX_BYTES = 20 * 1024 * 1024        # 一次請求的聲音檔上限（同仁端一次最多送 25 秒，約 0.8 MB）
MAX_SECONDS = 90.0                  # 一次請求的聲音長度上限
MAX_MODELS = 3                      # 同時留在記憶體（顯示記憶體）裡的模型數
MAX_QUEUE = 8                       # 排隊等辨識的請求超過這麼多就直接回「忙碌」
QUEUE_WAIT = 10.0                   # 排隊最多等幾秒（同仁端 20 秒沒回應就自己辨識了）
BUSY_RETRY = 15                     # 回「忙碌」時請同仁端幾秒後再試
SR = 16000
LANGS = ("zh", "en", "ja", "ko", "id", "vi", "hi")
KEY_PREFIX = "pcg-"


class Busy(Exception):
    """排隊的人太多、或等太久：請同仁端先用自己的電腦"""


class BadAudio(Exception):
    """聲音檔讀不了、太長、是空的"""


# ─── 金鑰：只存雜湊，產生的那一次才看得到 ────────────────────────────

def new_key():
    return KEY_PREFIX + secrets.token_urlsafe(24)


def hash_key(key):
    return hashlib.sha256(str(key or "").encode("utf-8")).hexdigest()


def key_ok(given, stored_hash):
    """Authorization 標頭帶來的金鑰對不對（先雜湊再比，時間固定）"""
    if not given or not stored_hash:
        return False
    return hmac.compare_digest(hash_key(given), str(stored_hash))


def bearer(header):
    """「Authorization: Bearer xxx」→ xxx；格式不對回空字串"""
    parts = str(header or "").strip().split(None, 1)
    return parts[1].strip() if len(parts) == 2 and parts[0].lower() == "bearer" else ""


# ─── 聲音 ───────────────────────────────────────────────────

def read_audio(raw, decode=None):
    """上傳的聲音 → 16 kHz 單聲道 float32。WAV（16 位元）自己讀；其他格式交給 decode（faster-whisper 的 decode_audio）"""
    import numpy as np
    if not raw:
        raise BadAudio("沒有收到聲音檔")
    if len(raw) > MAX_BYTES:
        raise BadAudio("聲音檔太大")
    audio = None
    if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(raw), "rb") as w:
                sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                if width == 2 and sr > 0 and ch > 0:
                    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
                    if ch > 1:
                        a = a[:len(a) - len(a) % ch].reshape(-1, ch).mean(axis=1)
                    if sr != SR and len(a):
                        a = np.interp(np.arange(0, len(a), sr / float(SR)), np.arange(len(a)), a).astype(np.float32)
                    audio = a
        except (wave.Error, EOFError, ValueError):
            audio = None
    if audio is None:
        if decode is None:
            raise BadAudio("只收 16 位元的 WAV")
        try:
            audio = np.asarray(decode(io.BytesIO(raw)), dtype=np.float32)
        except Exception as e:  # noqa: BLE001
            raise BadAudio(f"聲音檔讀不了（{type(e).__name__}）") from None
    if len(audio) < SR // 20:
        raise BadAudio("聲音太短")
    if len(audio) > MAX_SECONDS * SR:
        raise BadAudio(f"聲音太長（一次最多 {int(MAX_SECONDS)} 秒）")
    return audio


# ─── 這台電腦的模型（用主程式同一段載入） ──────────────────────────────

def engine_model(name):
    """用主程式同一段載入模型（有顯示卡用顯示卡，顯示卡出錯自動改用 CPU）。不走主程式 transcribe 外面那一層：
    那一層會帶這台電腦自己的會議資料當提示詞、還會轉送語音辨識 API，都不該用在別人的聲音上"""
    import translate_meeting as tm
    m = tm._FwModel(tm._resolve_fw_model(name), **tm._fw_device_kwargs())
    m.transcribe = m._transcribe
    return m


def engine_gpu_ok():
    """這台現在能不能用顯示卡辨識（有 NVIDIA 顯示卡、裝了 GPU 加速包、沒有因為出錯被停用）"""
    try:
        import translate_meeting as tm
        return bool(tm._fw_local_cuda_ok())
    except Exception:  # noqa: BLE001
        return False


def engine_decode(f):
    from faster_whisper import decode_audio
    return decode_audio(f, sampling_rate=SR)


# ─── 統計（只記數量，不記內容） ────────────────────────────────────

class Stats:
    KEEP = 300                      # 最近幾次請求的時間（算中位數、第 95 百分位）
    ACTIVE_SEC = 600                # 這段時間內送過請求的算「正在用的電腦」

    def __init__(self, now=time.time):
        self.now = now
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.day = ""
        self.requests = self.busy = self.errors = 0
        self.audio = self.proc = self.wait = 0.0
        self.recent = []            # [(等候秒, 辨識秒, 聲音秒)]
        self.clients = {}           # 來源 → 最後一次的時間
        self.last_error = ""

    def _roll(self):
        day = time.strftime("%Y-%m-%d", time.localtime(self.now()))
        if day != self.day:
            keep = (self.recent, self.clients)
            self.reset()
            self.day, (self.recent, self.clients) = day, keep

    def ok(self, client, audio_s, wait_s, proc_s):
        with self.lock:
            self._roll()
            self.requests += 1
            self.audio += audio_s
            self.proc += proc_s
            self.wait += wait_s
            self.recent = (self.recent + [(wait_s, proc_s, audio_s)])[-self.KEEP:]
            self.clients[str(client or "?")] = self.now()

    def note_busy(self, client):
        with self.lock:
            self._roll()
            self.busy += 1
            self.clients[str(client or "?")] = self.now()

    def note_error(self, msg):
        with self.lock:
            self._roll()
            self.errors += 1
            self.last_error = str(msg)[:200]

    def snapshot(self):
        with self.lock:
            self._roll()
            now = self.now()
            self.clients = {k: v for k, v in self.clients.items() if now - v <= self.ACTIVE_SEC}
            total = sorted(w + p for w, p, _a in self.recent)

            def pct(q):
                return round(total[min(len(total) - 1, int(len(total) * q))], 2) if total else None
            return {"day": self.day, "requests": self.requests, "busy": self.busy, "errors": self.errors,
                    "audio_seconds": round(self.audio, 1), "proc_seconds": round(self.proc, 1),
                    "speed": round(self.audio / self.proc, 1) if self.proc > 0 else None,      # 比講話快幾倍
                    "p50": pct(0.5), "p95": pct(0.95), "clients": len(self.clients), "last_error": self.last_error}


# ─── 伺服器 ─────────────────────────────────────────────────

class Server:
    def __init__(self, pick, load, decode=None, now=time.time):
        """pick(lang) → 這種語言要用的模型名稱（給 load 的）；load(name) → 有 transcribe(audio, **kw) 的模型物件；
        decode(file) → float32 的聲音（WAV 以外的格式用）。三個都由呼叫的地方給，這個檔不碰顯示卡，測試可以用假的"""
        self.pick, self.load, self.decode = pick, load, decode
        self.models = {}            # 名稱 → [模型, 最後使用的時間]
        self.models_lock = threading.Lock()
        self.gpu = threading.Semaphore(1)
        self.waiting = 0
        self.wait_lock = threading.Lock()
        self.stats = Stats(now)
        self.hotwords_ok = True

    # ── 模型 ──
    def model(self, name):
        with self.models_lock:
            hit = self.models.get(name)
            if hit is None:
                while len(self.models) >= MAX_MODELS:           # 顯示記憶體有限：放掉最久沒用的
                    old = min(self.models, key=lambda k: self.models[k][1])
                    self.models.pop(old)
                hit = self.models[name] = [self.load(name), 0.0]
            hit[1] = time.time()
            return hit[0]

    def loaded(self):
        with self.models_lock:
            return sorted(self.models)

    def unload(self):
        """IT 關掉辨識伺服器、或這台要自己跑字幕時把顯示記憶體讓出來"""
        with self.models_lock:
            self.models.clear()

    # ── 辨識（會擋住：路由用執行緒呼叫） ──
    def transcribe(self, raw, language="", prompt="", client="", segments=False, count=True):
        """→ {"text", "language", "duration", "segments"?}。Busy／BadAudio 由路由轉成 429／400。
        count=False：容量實測自己送的，不算進今天的用量"""
        audio = read_audio(raw, self.decode)
        lang = language if language in LANGS else ""
        seconds = len(audio) / float(SR)
        t0 = time.time()
        with self.wait_lock:
            if self.waiting >= MAX_QUEUE:
                if count:
                    self.stats.note_busy(client)
                raise Busy("排隊的請求太多")
            self.waiting += 1
        try:
            got = self.gpu.acquire(timeout=QUEUE_WAIT)
        finally:
            with self.wait_lock:
                self.waiting -= 1
        if not got:
            if count:
                self.stats.note_busy(client)
            raise Busy("等太久")
        waited = time.time() - t0
        try:
            t1 = time.time()
            out = self._run(audio, lang, prompt, segments)
            if count:
                self.stats.ok(client, seconds, waited, time.time() - t1)
        except Exception as e:  # noqa: BLE001
            self.stats.note_error(f"{type(e).__name__}: {e}")
            raise
        finally:
            self.gpu.release()
        out["duration"] = round(seconds, 2)
        return out

    def _run(self, audio, lang, prompt, segments):
        model = self.model(self.pick(lang or "zh"))
        kw = {"language": lang or None, "beam_size": 5, "condition_on_previous_text": False, "vad_filter": False}
        hot = " ".join(str(prompt or "").split())[:800]
        if hot and self.hotwords_ok:
            try:
                segs, info = model.transcribe(audio, **dict(kw, hotwords=hot))
            except TypeError as e:
                if "hotwords" not in str(e):
                    raise
                self.hotwords_ok = False                         # 舊版 faster-whisper：不帶提示詞
                segs, info = model.transcribe(audio, **kw)
        else:
            segs, info = model.transcribe(audio, **kw)
        rows = [{"start": round(float(s.start), 2), "end": round(float(s.end), 2), "text": s.text} for s in segs]
        out = {"text": "".join(r["text"] for r in rows).strip(),
               "language": lang or getattr(info, "language", "") or ""}
        if segments:
            out["segments"] = rows
        return out


# ─── 容量實測：模擬幾台同仁的電腦同時送聲音，量每一句要等多久 ─────────────────
# 用法（在當伺服器的那台電腦上）：IT 設定頁「辨識伺服器」按「測試這台能同時服務幾場」，或
#   python\python.exe group\asr_server.py --url http://127.0.0.1:19781/v1 --wav 一段話.wav
LEVELS = (1, 2, 4, 6, 8, 12, 16)
LEVEL_SECONDS = 24.0                # 每一級跑多久
SLOW_AT = 3.0                       # 第 95 百分位超過這麼多秒算「太慢」


def load_test(send, clip_seconds, levels=LEVELS, level_seconds=LEVEL_SECONDS, pause=1.5, sleep=time.sleep,
              clock=time.time, on_level=None):
    """send() → (結果, 花的秒數)，結果是 "ok"／"busy"／"error"。每一台模擬的電腦：送一句、等回來、停 pause 秒、
    再等「這一句講完」的時間（一場會議不會比講話還快地送句子），重複到這一級的時間到。
    回傳每一級：{"n", "sent", "ok", "busy", "error", "p50", "p95", "fine"}；某一級太慢或有人被拒絕就停"""
    out = []
    for n in levels:
        rows, lock, stop = [], threading.Lock(), clock() + level_seconds

        def one(k):
            sleep((clip_seconds + pause) * k / n)                # 錯開，不要同時送
            while clock() < stop:
                t0 = clock()
                try:
                    kind, _took = send()
                except Exception:  # noqa: BLE001
                    kind = "error"
                took = clock() - t0
                with lock:
                    rows.append((kind, took))
                sleep(max(0.0, clip_seconds - took) + pause)
        ts = [threading.Thread(target=one, args=(k,), daemon=True) for k in range(n)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(level_seconds + clip_seconds + pause + 60)
        ok = sorted(t for k, t in rows if k == "ok")
        busy = sum(1 for k, _t in rows if k == "busy")
        err = sum(1 for k, _t in rows if k == "error")

        def pct(q):
            return round(ok[min(len(ok) - 1, int(len(ok) * q))], 2) if ok else None
        row = {"n": n, "sent": len(rows), "ok": len(ok), "busy": busy, "error": err, "p50": pct(0.5), "p95": pct(0.95)}
        row["fine"] = bool(ok) and not busy and not err and row["p95"] <= SLOW_AT
        out.append(row)
        if on_level:
            on_level(row)
        if not row["fine"]:
            break
    return out


def capacity(rows):
    """實測結果 → 這台大約能同時服務幾場（最後一個「每一句都在 3 秒內回來、沒有人被拒絕」的級數）；一場都撐不住回 0"""
    best = 0
    for r in rows:
        if not r.get("fine"):
            break
        best = r["n"]
    return best


def http_sender(url, key, wav, language="zh", timeout=30, opener=None):
    """實測用：真的走 HTTP 送到伺服器（和同仁的電腦同一段程式 group/asr_api.py）"""
    try:
        from group import asr_api
    except ImportError:
        import asr_api
    cfg = {"url": url, "key": key, "model": MODEL_ID}

    def send():
        t0 = time.time()
        try:
            asr_api.post(cfg, wav, language=language, timeout=timeout, fmt="json", opener=opener)
            return "ok", time.time() - t0
        except asr_api.ApiError as e:
            return ("busy" if e.status == 429 else "error"), time.time() - t0
    return send


def main(argv=None):
    import argparse
    import json
    ap = argparse.ArgumentParser(description="辨識伺服器容量實測")
    ap.add_argument("--url", default="http://127.0.0.1:19781/v1")
    ap.add_argument("--key", default="")
    ap.add_argument("--wav", required=True, help="一段 5～10 秒的講話（WAV）")
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--levels", default=",".join(str(x) for x in LEVELS))
    ap.add_argument("--seconds", type=float, default=LEVEL_SECONDS)
    a = ap.parse_args(argv)
    raw = open(a.wav, "rb").read()
    secs = len(read_audio(raw)) / float(SR)
    print(f"測試用的聲音 {secs:.1f} 秒；每一級跑 {a.seconds:.0f} 秒", flush=True)
    rows = load_test(http_sender(a.url, a.key, raw, a.lang), secs, [int(x) for x in a.levels.split(",") if x.strip()],
                     a.seconds, on_level=lambda r: print(json.dumps(r, ensure_ascii=False), flush=True))
    print(f"結論：大約可以同時服務 {capacity(rows)} 場（每一句 {SLOW_AT:.0f} 秒內回來、沒有人被拒絕）")
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
