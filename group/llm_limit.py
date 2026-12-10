"""集團版：大模型的用量上限（HTTP 429）。

外部的 AI 服務都有「每分鐘最多用多少」的上限，免費方案尤其低（2026-12-10 實測 Groq 免費方案的
GPT OSS 120B：每分鐘 8,000 token，一句翻譯約用 820，連續說話一分鐘就超過）。超過時伺服器回 HTTP 429，
並在 Retry-After 說要等幾秒。以前產品不管這個，那一句直接顯示「翻譯失敗」。

現在分兩種情況：
  - 即時字幕的翻譯（等不得）：記下要暫停到什麼時候，這段時間改用這台電腦的翻譯模型（translate_meeting.py
    的 _pcg_llm_translate），暫停結束再回去用大模型
  - 會議紀錄、即時紀要、AI 解釋（可以等）：照伺服器說的時間等一下再送，最多等 PATIENT_TRIES 次
語音辨識 API 的用量上限是另一套（group/asr_api.py）。
"""
import threading
import time

MIN_WAIT = 2.0          # 伺服器說的時間太短也至少停這麼久（不要一直撞上限）
MAX_WAIT = 600.0        # 最多停 10 分鐘（每天的上限用完時伺服器會說要等幾個小時：10 分鐘後再試一次）
DEFAULT_WAIT = 20.0     # 伺服器沒說要等多久
PATIENT_TRIES = 6       # 可以等的請求最多重送幾次
PATIENT_CAP = 90.0      # 每一次最多等這麼久（呼叫端自己也有逾時）


def retry_after(headers):
    """Retry-After（秒，可以有小數）→ 要停幾秒；沒有或看不懂用 DEFAULT_WAIT"""
    try:
        raw = (headers or {}).get("Retry-After") or (headers or {}).get("retry-after")
        wait = float(str(raw).strip())
    except (TypeError, ValueError, AttributeError):
        wait = DEFAULT_WAIT
    return max(MIN_WAIT, min(wait, MAX_WAIT))


def is_limit(exc):
    return getattr(exc, "code", None) == 429


class Gate:
    """記住大模型要暫停到什麼時候"""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.until = 0.0
        self.count = 0          # 被擋了幾次（給記錄用）
        self.lock = threading.Lock()

    def note(self, headers=None):
        """被擋了一次。回傳這一次要停幾秒"""
        wait = retry_after(headers)
        with self.lock:
            self.count += 1
            self.until = max(self.until, self.clock() + wait)
        return wait

    def paused(self):
        """還要暫停幾秒（0＝可以送）"""
        with self.lock:
            return max(0.0, self.until - self.clock())

    def clear(self):
        with self.lock:
            self.until, self.count = 0.0, 0


gate = Gate()


def patient_send(send, patient, sleep=time.sleep, gate=gate):
    """執行 send()。被擋（429）就記下暫停時間；patient＝可以等的請求，等一下再送，還是被擋就把錯誤丟回去"""
    tries = 0
    while True:
        try:
            return send()
        except Exception as e:  # noqa: BLE001
            if not is_limit(e):
                raise
            wait = gate.note(getattr(e, "headers", None))
            if not patient or tries >= PATIENT_TRIES:
                raise
            tries += 1
            sleep(min(wait + 0.5, PATIENT_CAP))
