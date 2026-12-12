"""集團版：拿一台大模型（OpenAI 相容的 API）實際跑一遍「翻譯」與「會議紀錄」，看它適不適合接在靈咕後面。

不是另外寫一套提示詞來測：用的就是產品自己的程式（translate_meeting.py 的翻譯器、會議分析，
group/livenotes.py 的即時紀要），所以測到的是「同仁實際會看到的結果」，包括產品原本就有的
重試與過濾（夾帶原文、評論、亂碼會被擋掉）。

測四件事
  1. 即時字幕的翻譯：12 句工廠會議的句子（數字、日期、人名、SAP 單號、一句有贅字的口語），
     10 個方向（印尼文／越南文／印地語／英文 ↔ 中文，越南文 ↔ 印尼文）。句子與各語言的版本是
     程式作者寫的，不是母語者寫的；結果要人看過才算數（報告裡原文和譯文並排）
  2. 即時紀要：開會中每隔一陣子整理一次重點，要回傳固定格式的 JSON
  3. 會後的會議紀錄：一段 40 句左右的會議逐字稿，裡面埋了決定、待辦、風險、還沒決定的事
  4. 思考模式：推理型的模型（例如 gpt-oss）預設會先「想」再回答，想的過程也算用量、也花時間；
     比較產品現在送的參數和 low／medium 各要多久、花多少 token

同時記錄每一次請求花的時間、用了多少 token、伺服器回的用量上限（x-ratelimit-*）、被擋了幾次（HTTP 429）。
被擋的時候這支程式會照伺服器說的時間等一下再送，讓測試跑得完。產品遇到被擋：即時字幕那一句改用這台電腦的
翻譯模型（group/llm_limit.py），所以「被擋幾次」代表有多少句不是大模型翻的，要另外看。

用法（金鑰放環境變數，不要寫在命令列）：
    JTLW_LLM_API_KEY=… python3 -m group.bench_llm --url https://api.groq.com/openai/v1 \
        --model openai/gpt-oss-120b --out bench-llm
  --only translate,live,notes,think   只跑其中幾項
  --dirs id2zh,zh2id                  只跑幾個翻譯方向
  --pace 5                            每一句之間停幾秒（模擬說話的速度；免費額度每分鐘有上限）
  --list                              只列出伺服器有哪些模型
  --sum-url … --sum-model …           會議紀錄另外用一台大模型（0.11.0）：翻譯送 --url，即時紀要與會議紀錄送這一台；
                                      那一台的金鑰放環境變數 JTLW_SUM_LLM_API_KEY。報表會列出兩台各收到幾次請求、
                                      帶的是不是自己的金鑰（帶錯就回傳 3）
會把句子送到 --url 那一台伺服器：測外部服務時不要放公司的資料（內建的句子都是編的）。
"""
import argparse
import io
import json
import os
import re
import sys
import time
import types
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 12 句，各語言對照（程式作者寫的）。keep＝不管翻成哪一種語言都應該原樣留著的字
SENTENCES = [
    {"zh": "這批貨下週三出貨，請先確認數量。",
     "en": "This batch ships next Wednesday. Please confirm the quantity first.",
     "id": "Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu.",
     "vi": "Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước.",
     "hi": "यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें।"},
    {"zh": "三號線昨天的良率是 92%，比上週低了三個百分點。",
     "en": "Line three's yield yesterday was 92 percent, three percentage points lower than last week.",
     "id": "Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu.",
     "vi": "Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm.",
     "hi": "लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है।",
     "keep": ["92"]},
    {"zh": "SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。",
     "en": "The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th.",
     "id": "Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember.",
     "vi": "Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12.",
     "hi": "SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है।",
     "keep": ["SAP", "4500123456", "20"]},
    {"zh": "模具明天下午兩點會送到，請安排人員試模。",
     "en": "The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial.",
     "id": "Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan.",
     "vi": "Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn.",
     "hi": "सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें।"},
    {"zh": "這個問題的原因是膠水溫度太高，我們已經調到 160 度。",
     "en": "The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees.",
     "id": "Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat.",
     "vi": "Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ.",
     "hi": "इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है।",
     "keep": ["160"]},
    {"zh": "Budi，請你今天下班前把檢驗報告寄給品管部。",
     "en": "Budi, please send the inspection report to the QC department before you leave work today.",
     "id": "Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini.",
     "vi": "Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé.",
     "hi": "Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें।",
     "keep": ["Budi"]},
    {"zh": "客戶要求把訂單數量從 5000 雙增加到 8000 雙。",
     "en": "The customer asked to increase the order quantity from 5000 pairs to 8000 pairs.",
     "id": "Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang.",
     "vi": "Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi.",
     "hi": "ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है।",
     "keep": ["5000", "8000"]},
    {"zh": "倉庫的系統今天早上當機了大約 30 分鐘。",
     "en": "The warehouse system was down for about 30 minutes this morning.",
     "id": "Sistem gudang tadi pagi mati sekitar 30 menit.",
     "vi": "Hệ thống kho sáng nay bị treo khoảng 30 phút.",
     "hi": "गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था।",
     "keep": ["30"]},
    {"zh": "我們需要再加兩個人到包裝站，不然趕不上出貨。",
     "en": "We need two more people at the packing station, otherwise we won't make the shipment.",
     "id": "Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar.",
     "vi": "Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng.",
     "hi": "हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा।"},
    {"zh": "請問這個顏色的材料還有多少庫存？",
     "en": "How much stock is left of the material in this color?",
     "id": "Material warna ini stoknya masih berapa?",
     "vi": "Vật liệu màu này còn tồn kho bao nhiêu?",
     "hi": "इस रंग की सामग्री का कितना स्टॉक बचा है?"},
    {"zh": "下個月開始，夜班改成晚上 10 點到早上 6 點。",
     "en": "Starting next month, the night shift changes to 10 p.m. to 6 a.m.",
     "id": "Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi.",
     "vi": "Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng.",
     "hi": "अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी।",
     "keep": ["10", "6"]},
    {"zh": "那個，嗯，就是上次說的那個機台，還是有異音。",
     "en": "That, um, the machine we talked about last time, it still has a strange noise.",
     "id": "Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh.",
     "vi": "Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ.",
     "hi": "वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है।"},
]
DIRECTIONS = ("id2zh", "vi2zh", "hi2zh", "en2zh", "zh2id", "zh2vi", "zh2hi", "zh2en", "vi2id", "id2vi")
LANG_NAME = {"zh": "中文", "en": "英文", "id": "印尼文", "vi": "越南文", "hi": "印地語"}

# 會議逐字稿（編的）。裡面埋的東西寫在 EXPECT：會議紀錄有沒有抓到，用關鍵字粗略對一下
MEETING = """\
[00:00:05-00:00:14] [Speaker 1] [中] 好，我們開始今天的生產會議，先看三號線的狀況。
[00:00:15-00:00:27] [Speaker 2] [中] 三號線昨天的良率是百分之九十二，比上週低了三個百分點，主要是鞋底脫膠。
[00:00:28-00:00:36] [Speaker 1] [中] 脫膠的原因找到了嗎？
[00:00:37-00:00:52] [Speaker 2] [中] 找到了，是膠水溫度太高，昨天量到一百七十五度，標準是一百六十度。
[00:00:53-00:01:04] [Speaker 1] [中] 好，那就決定膠水溫度固定在一百六十度，每兩個小時量一次，記錄在表單上。
[00:01:05-00:01:13] [Speaker 2] [中] 了解，我今天就請班長開始記錄。
[00:01:14-00:01:25] [Speaker 3] [中] 我這邊報告客戶的訂單，客戶要求把數量從五千雙增加到八千雙。
[00:01:26-00:01:33] [Speaker 1] [中] 交期呢？還是十二月十五日嗎？
[00:01:34-00:01:47] [Speaker 3] [中] 客戶同意延到十二月二十日，但是不能再晚了。
[00:01:48-00:01:58] [Speaker 1] [中] 好，交期就改到十二月二十日，小陳你明天聯絡客戶，用書面確認。
[00:01:59-00:02:04] [Speaker 3] [中] 好，我明天上午寄信給客戶。
[00:02:05-00:02:18] [Speaker 4] [中] 材料這邊有一個問題，黑色的大底材料庫存只夠用三天。
[00:02:19-00:02:26] [Speaker 1] [中] 供應商什麼時候可以再送？
[00:02:27-00:02:41] [Speaker 4] [中] 供應商說最快下週一，中間會有兩天沒有材料，這是風險。
[00:02:42-00:02:55] [Speaker 1] [中] 那先把三號線的黑色訂單往後排，先做白色的。阿明，你今天下班前把排程改好。
[00:02:56-00:03:01] [Speaker 4] [中] 好，我下班前改好排程發給大家。
[00:03:02-00:03:15] [Speaker 2] [中] 另外新的模具明天下午兩點會送到，需要安排人員試模。
[00:03:16-00:03:27] [Speaker 1] [中] 試模由阿明負責，星期五以前要把試模報告交出來。
[00:03:28-00:03:33] [Speaker 4] [中] 沒問題，星期五以前交。
[00:03:34-00:03:47] [Speaker 3] [中] 還有一件事，數量增加到八千雙，包裝站的人手不夠。
[00:03:48-00:03:59] [Speaker 1] [中] 需要加幾個人？
[00:04:00-00:04:10] [Speaker 3] [中] 至少要再加兩個人，不然趕不上十二月二十日出貨。
[00:04:11-00:04:22] [Speaker 1] [中] 好，決定從夜班調兩個人到包裝站，下週一開始。
[00:04:23-00:04:36] [Speaker 2] [中] 要不要加開星期六的班？這樣比較保險。
[00:04:37-00:04:50] [Speaker 1] [中] 加班的費用要先算，這個今天先不決定，下次會議再討論。
[00:04:51-00:05:03] [Speaker 4] [中] 倉庫的系統今天早上當機了大約三十分鐘，出貨單印不出來。
[00:05:04-00:05:12] [Speaker 1] [中] 資訊部知道了嗎？
[00:05:13-00:05:25] [Speaker 4] [中] 已經通知了，他們說是伺服器的硬碟滿了，已經清理，但是還沒找到根本原因。
[00:05:26-00:05:38] [Speaker 1] [中] Budi，請你今天下班前把檢驗報告寄給品管部，客戶稽核要用。
[00:05:39-00:05:44] [Speaker 5] [中] 好的，我下班前寄出。
[00:05:45-00:05:57] [Speaker 5] [中] 另外報告一下，印尼廠的新人訓練下週三開始，一共十二個人。
[00:05:58-00:06:08] [Speaker 1] [中] 訓練教材要有印尼文的版本，Budi 你確認一下。
[00:06:09-00:06:14] [Speaker 5] [中] 教材已經翻好了，我再檢查一次。
[00:06:15-00:06:27] [Speaker 3] [中] 客戶下個月十號要來稽核，重點是品質紀錄和員工訓練紀錄。
[00:06:28-00:06:40] [Speaker 1] [中] 稽核的準備由小陳統籌，下週的會議報告進度。
[00:06:41-00:06:46] [Speaker 3] [中] 收到。
[00:06:47-00:06:58] [Speaker 1] [中] 還有沒有其他事情？沒有的話今天就到這裡，謝謝大家。
"""
EXPECT = {
    "決定：膠水溫度固定 160 度": ["160", "一百六十"],
    "決定：交期改到 12 月 20 日": ["12 月 20", "12月20", "十二月二十", "12/20"],
    "決定：夜班調兩人到包裝站": ["包裝"],
    "待辦：小陳聯絡客戶書面確認": ["小陳"],
    "待辦：阿明改排程、交試模報告": ["阿明"],
    "待辦：Budi 寄檢驗報告": ["Budi"],
    "風險：黑色大底材料只夠三天": ["材料"],
    "風險：倉庫系統當機": ["當機", "倉庫"],
    "未決：要不要加開星期六的班": ["星期六", "週六", "加班"],
}

STATS = {"calls": [], "429": 0, "400": 0, "errors": 0, "limits": {}, "waited": 0.0, "exhausted": "", "blocked": []}
_REAL_URLOPEN = urllib.request.urlopen
_OPTS = {"max_wait": 90.0, "tries": 8, "sleep": time.sleep}


class _Body(io.BytesIO):
    """讀過一次的回應再包起來交給產品的程式（它只用 read() 與 with）"""
    def __init__(self, data, headers, status):
        super().__init__(data)
        self.headers, self.status = headers, status


def _usage(obj):
    u = (obj or {}).get("usage") or {}
    det = u.get("completion_tokens_details") or {}
    msg = (((obj or {}).get("choices") or [{}])[0].get("message") or {})
    think = msg.get("reasoning") or msg.get("reasoning_content") or ""
    return {"in": u.get("prompt_tokens"), "out": u.get("completion_tokens"),
            "think_tokens": det.get("reasoning_tokens"), "think_chars": len(think)}


def _note_limits(headers):
    for k, v in (headers.items() if headers else []):
        if k.lower().startswith("x-ratelimit-"):
            STATS["limits"][k.lower()] = v


def _retry_after(headers):
    try:
        return float((headers or {}).get("retry-after") or 20)
    except (TypeError, ValueError):
        return 20.0


def spent(body):
    """429 的內容是不是「今天的額度用完了」或「這個模型不給這把金鑰用」（上限是 0）：這兩種等再久也沒用。
    Google 免費方案的寫法（2026-12-12 實測）：quotaId 是 …PerDay…；付費才能用的模型是 limit: 0"""
    low = (body or "").lower()
    return bool(re.search(r"per[\s_-]?day|limit:\s*0\b|daily", low))


def hide_ids(text):
    """拒絕訊息裡的帳號代號遮掉再記（Groq 會寫出 organization `org_…`；2026-12-12 有一輪就這樣印進了公開的執行記錄）。
    不是金鑰，但報表會放進公開的專案與執行記錄，不需要留著"""
    return re.sub(r"\b(org|proj|project|user|acct|key)[_-][A-Za-z0-9]{8,}", r"\1_…", text or "")


def _hp(host, port):
    """主機＋連接埠（標準的 443、80 不寫）：兩台大模型用這個分"""
    host = str(host).strip("[]").lower()
    return host if int(port) in (443, 80) else f"{host}:{port}"


def _seen(req):
    """這個請求送到哪一台、帶的是不是那一台自己的金鑰（只記對不對，不記金鑰）。
    兩台大模型一起測的時候用：主要那一台的金鑰不可以出現在會議紀錄那一台，反過來也一樣"""
    try:
        u = urllib.parse.urlsplit(req.full_url)
        host = _hp(u.hostname or "", u.port or (443 if u.scheme == "https" else 80))
        auth = req.get_header("Authorization") or ""
    except Exception:  # noqa: BLE001
        return None
    row = STATS.setdefault("hosts", {}).setdefault(host, {"calls": 0, "denied": 0, "own_key": 0, "other_key": 0, "no_key": 0})
    row["calls"] += 1
    own = _OPTS.get("keys", {}).get(host)
    if not auth:
        row["no_key"] += 1
    elif own and auth == "Bearer " + own:
        row["own_key"] += 1
    elif any(auth == "Bearer " + k for h, k in _OPTS.get("keys", {}).items() if h != host and k):
        row["other_key"] += 1
    return row


def urlopen(req, timeout=None, **kw):
    """記下每一次請求的時間與用量；被擋（429）就等伺服器說的時間再送（次數另外記）。
    一天的額度用完了就不等：記在 STATS["exhausted"]，後面的句子不再送"""
    tries = 0
    who = _seen(req)
    while True:
        t0 = time.time()
        try:
            r = _REAL_URLOPEN(req, timeout=timeout, **kw)
        except urllib.error.HTTPError as e:
            _note_limits(e.headers)
            if who and e.code in (401, 403):
                who["denied"] += 1
            if e.code == 429:
                body = e.read()
                text = body.decode("utf-8", "replace")
                flat = hide_ids(" ".join(text.split()))[:1200]
                if flat not in STATS["blocked"] and len(STATS["blocked"]) < 4:
                    STATS["blocked"].append(flat)        # 伺服器擋下來時說的原文：上限是多少寫在裡面（Google 沒有公布）
                if spent(text):
                    STATS["429"] += 1
                    STATS["exhausted"] = flat[:300]
                    raise urllib.error.HTTPError(e.url, e.code, e.msg, e.headers, io.BytesIO(body)) from None
                e = urllib.error.HTTPError(e.url, e.code, e.msg, e.headers, io.BytesIO(body))
            if e.code == 429 and tries < _OPTS["tries"]:
                tries += 1
                STATS["429"] += 1
                wait = min(_retry_after(e.headers) + 1, _OPTS["max_wait"])
                STATS["waited"] += wait
                _OPTS["sleep"](wait)
                continue
            STATS["400" if e.code == 400 else "errors"] += 1
            raise e
        data = r.read()
        ms = int((time.time() - t0) * 1000)
        _note_limits(r.headers)
        try:
            obj = json.loads(data)
            use = _usage(obj)
        except ValueError:
            obj, use = {}, {}
        STATS["calls"].append({"ms": ms, **use, **_reply(obj)})
        return _Body(data, r.headers, getattr(r, "status", 200))


def _reply(obj):
    """模型這一次回了什麼（原文）、為什麼停（finish_reason）：結果怪的時候才知道是哪裡壞了"""
    try:
        ch = obj["choices"][0]
        return {"reply": str(ch["message"].get("content") or "")[:6000], "finish": str(ch.get("finish_reason") or "")}
    except (KeyError, IndexError, TypeError, AttributeError):
        return {}


def load_product():
    """匯入產品的主程式（不需要語音模型：ctranslate2、sentencepiece 沒裝就用空的模組代替）"""
    sys.path.insert(0, str(ROOT))
    for name in ("ctranslate2", "sentencepiece"):
        try:
            __import__(name)
        except ImportError:
            sys.modules.setdefault(name, types.ModuleType(name))
    argv, sys.argv = sys.argv, [sys.argv[0]]
    try:
        import translate_meeting as t
    finally:
        sys.argv = argv
    t.urllib.request.urlopen = urlopen
    return t


def _mark():
    return len(STATS["calls"]), STATS["429"]


def _since(mark):
    calls = STATS["calls"][mark[0]:]
    return {"ms": sum(c["ms"] for c in calls), "calls": len(calls), "blocked": STATS["429"] - mark[1],
            "tok_in": sum(c.get("in") or 0 for c in calls), "tok_out": sum(c.get("out") or 0 for c in calls),
            "think_tokens": sum(c.get("think_tokens") or 0 for c in calls)}


def _replies(mark):
    """這段時間模型每一次的原始回答"""
    return [{"finish": c.get("finish", ""), "reply": c.get("reply", "")} for c in STATS["calls"][mark[0]:]]


def _translator(t, model, host, port, direction):
    """建一個產品的翻譯器。產品會把「主程式正在用的翻譯器」記在全域（多語字幕要用）：這裡建的不是，記的東西要還原"""
    note = getattr(t, "_pcg_tr_note", None)
    old = note.get("tr") if note is not None else None
    try:
        return t.OllamaTranslator(model, host, port, direction=direction, skip_check=True, server_type="openai")
    finally:
        if note is not None:
            note["tr"] = old


def kept(text, words):
    """該原樣留著的字（單號、人名、數字）有沒有都在；數字容許千分位（5.000、5,000）"""
    flat = re.sub(r"(?<=\d)[.,\s](?=\d{3}\b)", "", text or "")
    return [w for w in words if w not in (text or "") and w not in flat]


def run_translate(t, model, host, port, dirs, pace=0.0, log=print):
    out = []
    for d in dirs:
        src, tgt = d.split("2")
        tr = _translator(t, model, host, port, d)
        rows = []
        for s in SENTENCES:
            if STATS["exhausted"]:
                break
            m = _mark()
            got = tr.translate(s[src])
            use = _since(m)
            row = {"src": s[src], "out": str(got), "ref": s[tgt], **use}
            if STATS["exhausted"]:
                break                      # 這一句是被每日上限擋掉的，不算在這個模型的成績裡
            if not got:
                row["fail"] = getattr(got, "reason", "") or "被產品的檢查擋掉（夾帶原文、評論或亂碼）"
            else:
                miss = kept(str(got), s.get("keep") or [])
                # 翻成中文時數字可能寫成國字（九十二），只檢查英文字母的專有名詞
                if tgt == "zh":
                    miss = [w for w in miss if not w.isdigit()]
                if miss:
                    row["missing"] = miss
            rows.append(row)
            if pace:
                time.sleep(pace)
        ok = [r for r in rows if "fail" not in r]
        log(f"  {d}：{len(ok)}/{len(rows)} 句有譯文，平均 {sum(r['ms'] for r in rows) // max(len(rows), 1)} 毫秒，"
            f"被擋 {sum(r['blocked'] for r in rows)} 次")
        if rows:
            out.append({"direction": d, "rows": rows})
        if STATS["exhausted"]:
            log(f"  [今天的額度用完，後面的句子不再送] {STATS['exhausted'][:200]}")
            break
    return out


def _lines():
    rows = []
    for i, raw in enumerate(MEETING.splitlines(), 1):
        m = re.match(r"^\[(\d\d:\d\d:\d\d)-[^\]]+\]\s*\[(Speaker \d+)\]\s*\[中\]\s*(.+)$", raw)
        if m:
            rows.append({"id": i, "ts": m.group(1), "src": m.group(3), "src_tag": "中"})
    return rows


def run_live(t, model, host, port, log=print):
    """即時紀要：分兩次整理（第二次要把新的內容併進去），中文一次、印尼文一次"""
    from group import livenotes
    lines, out = _lines(), []
    for lang in ("zh", "id"):
        notes, rounds = None, []
        for part in (lines[:18], lines[18:]):
            m = _mark()
            try:
                text = t._llm_generate(livenotes.prompt(notes, part, lang), model, host, port, "openai",
                                       stream=False, timeout=110, think=False)
                err = ""
            except Exception as e:  # noqa: BLE001
                text, err = "", f"{type(e).__name__}: {e}"
            got = livenotes.parse(text) if text else None
            fixed = False
            if got is not None and lang == "zh":
                was = got
                got = livenotes.to_traditional(got)        # 和產品一樣：中文的紀要簡體轉繁體
                fixed = got != was                         # 這一次模型有沒有寫簡體（有的話報表要說，才知道轉換有沒有派上用場）
            use = _since(m)
            rounds.append({"ok": got is not None, "error": err, "raw": text[:2000], "s2t": fixed,
                           "finish": "、".join(r["finish"] for r in _replies(m) if r["finish"]), **use})
            if got is not None:
                notes = livenotes.merge(notes, got, part[-1]["id"], lang, valid={ln["id"] for ln in part})
        log(f"  即時紀要（{LANG_NAME[lang]}）：{sum(r['ok'] for r in rounds)}/{len(rounds)} 次格式正確，"
            f"共 {sum(r['ms'] for r in rounds) / 1000:.1f} 秒")
        out.append({"lang": lang, "rounds": rounds, "notes": notes,
                    "text": livenotes.to_text(notes, lang) if notes else ""})
    return out


def run_notes(t, model, host, port, log=print):
    """會後的會議紀錄：產品的會議分析（決議、待辦、風險、未決、議題）"""
    segs, measured = t.meeting_segments_from_log(MEETING)
    m, t0 = _mark(), time.time()
    try:
        pub = t.meeting_analysis(segs, model, host, port, "openai", context=t.meeting_context(None))
    except Exception as e:  # noqa: BLE001
        log(f"  會議紀錄：失敗（{type(e).__name__}: {e}）")
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "segments": len(segs), **_since(m)}
    md = t.meeting_summary_markdown(pub, segs, measured)
    found = {k: any(w in md for w in words) for k, words in EXPECT.items()}
    items = {k: len(v) for k, v in (pub.get("items") or {}).items()}
    use = _since(m)
    log(f"  會議紀錄：{len(segs)} 段、{use['calls']} 次請求、{time.time() - t0:.0f} 秒；"
        f"埋的 {len(found)} 件事抓到 {sum(found.values())} 件；{items}")
    return {"ok": True, "segments": len(segs), "items": items, "chapters": len(pub.get("chapters") or []),
            "found": found, "markdown": md, "wall_s": round(time.time() - t0, 1),
            "replies": _replies(m), **use}


def run_think(t, model, host, port, log=print):
    """同一句翻譯，換幾種思考參數各送一次（直接送，不經過產品的重試）"""
    tr = _translator(t, model, host, port, "id2zh")
    prompt = tr._build_prompt(SENTENCES[2]["id"], [])
    url = t._llm_url(host, port, "/v1/chat/completions")
    out = []
    for label, extra in (("產品現在送的（關閉思考）", {"chat_template_kwargs": {"enable_thinking": False},
                                             "reasoning_effort": "none"}),
                         ("什麼都不指定", {}),
                         ("reasoning_effort=low", {"reasoning_effort": "low"}),
                         ("reasoning_effort=medium", {"reasoning_effort": "medium"})):
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, **extra}
        req = t._llm_request(url, data=json.dumps(payload).encode("utf-8"),
                             headers={"Content-Type": "application/json"})
        m = _mark()
        row = {"label": label}
        try:
            with urlopen(req, timeout=60) as r:
                obj = json.loads(r.read())
            row.update(ok=True, text=obj["choices"][0]["message"]["content"].strip()[:300], **_since(m))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            row.update(ok=False, error=f"HTTP {e.code}：{hide_ids(body)}")
        except Exception as e:  # noqa: BLE001
            row.update(ok=False, error=f"{type(e).__name__}: {e}")
        log(f"  {label}：" + (f"{row['ms']} 毫秒、輸出 {row['tok_out']} token（其中思考 {row['think_tokens']}）"
                             if row.get("ok") else row["error"][:120]))
        out.append(row)
    return out


def _cell(s):
    return " ".join(str(s or "").split()).replace("|", "｜")


def report(res):
    """結果 → 給人看的 Markdown"""
    L = [f"# 大模型實測：{res['model']}", "",
         f"伺服器：{res['url']}　日期：{res['date']}", ""]
    st = res["stats"]
    L += ["## 用量與速度", "",
          f"- 請求 {st['calls']} 次，被擋（HTTP 429，超過每分鐘或每天的上限）{st['429']} 次，"
          f"等了 {st['waited']:.0f} 秒；其他錯誤 {st['errors']} 次",
          f"- 一共用了輸入 {st['in']} token、輸出 {st['out']} token（其中思考 {st['think_tokens']}）"]
    if st.get("400"):
        L.append(f"- HTTP 400 有 {st['400']} 次（伺服器不認得產品送的參數；產品會拿掉參數再送一次，所以那一次會慢一點）")
    if st.get("exhausted"):
        L.append(f"- **今天的額度用完了，後面的句子沒有送**（下面只有送出去的那幾句）：{_cell(st['exhausted'])}")
    for i, msg in enumerate(st.get("blocked") or [], 1):
        L.append(f"- 被擋時伺服器說的原文（第 {i} 種）：`{_cell(msg)}`")
    if st.get("limits"):
        L.append("- 伺服器回報的用量上限：" + "、".join(f"`{k}`={v}" for k, v in sorted(st["limits"].items())))
    L.append("")
    if res.get("sum"):
        x = res["sum"]
        L += ["## 兩台大模型：翻譯一台、會議紀錄另一台", "",
              f"字幕翻譯送到 {res['url']}（模型 `{res['model']}`）；會議紀錄與即時紀要送到 {x['url']}（模型 `{x['model']}`）。"
              "和產品一樣由主程式決定每個請求送到哪一台、帶哪一把金鑰。", "",
              "| 伺服器 | 請求 | 帶自己的金鑰 | 帶到另一台的金鑰 | 沒帶金鑰 | 被拒絕（401／403） |", "|---|---|---|---|---|---|"]
        for h, r in sorted((st.get("hosts") or {}).items()):
            L.append(f"| {h} | {r['calls']} | {r['own_key']} | {'**' + str(r['other_key']) + '**' if r['other_key'] else 0} | "
                     f"{r['no_key']} | {r['denied']} |")
        bad = sum(r["other_key"] for r in (st.get("hosts") or {}).values())
        L += ["", ("**有請求帶了另一台的金鑰：這是錯的，不可以發布。**" if bad else
                   "每個請求帶的都是那一台自己的金鑰，沒有送錯。"), ""]
    if res.get("think"):
        L += ["## 思考模式（同一句翻譯）", "", "| 參數 | 結果 | 時間 | 輸出 token | 其中思考 |", "|---|---|---|---|---|"]
        for r in res["think"]:
            L.append(f"| {r['label']} | {_cell(r.get('text') or r.get('error'))} | "
                     + (f"{r['ms']} 毫秒 | {r['tok_out']} | {r['think_tokens']} |" if r.get("ok") else "－ | － | － |"))
        L.append("")
    if res.get("translate"):
        L += ["## 即時字幕的翻譯", "", "| 方向 | 有譯文 | 少了該留的字 | 平均時間 | 最慢 | 平均輸入／輸出 token |",
              "|---|---|---|---|---|---|"]
        for d in res["translate"]:
            rows = d["rows"]
            n = max(len(rows), 1)
            L.append(f"| {d['direction']} | {sum('fail' not in r for r in rows)}/{len(rows)} | "
                     f"{sum('missing' in r for r in rows)} | {sum(r['ms'] for r in rows) // n} 毫秒 | "
                     f"{max(r['ms'] for r in rows)} 毫秒 | {sum(r['tok_in'] for r in rows) // n}／{sum(r['tok_out'] for r in rows) // n} |")
        L.append("")
        for d in res["translate"]:
            L += [f"### {d['direction']}", "", "| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |", "|---|---|---|---|"]
            for r in d["rows"]:
                note = ("失敗：" + r["fail"]) if "fail" in r else ("少了 " + "、".join(r["missing"]) if "missing" in r else "")
                L.append(f"| {_cell(r['src'])} | {_cell(r['out'])} | {_cell(r['ref'])} | {_cell(note)} |")
            L.append("")
    if res.get("live"):
        L += ["## 即時紀要", ""]
        for x in res["live"]:
            L += [f"### {LANG_NAME[x['lang']]}：{sum(r['ok'] for r in x['rounds'])}/{len(x['rounds'])} 次格式正確，"
                  f"每次 {'、'.join(str(round(r['ms'] / 1000, 1)) for r in x['rounds'])} 秒", "", "```",
                  x["text"] or "（沒有結果）", "```", ""]
            if x["lang"] == "zh":
                n = sum(bool(r.get("s2t")) for r in x["rounds"])
                L += [(f"模型有 {n} 次寫了簡體字，上面是轉成繁體以後的樣子（產品也會轉）。" if n else
                       "這幾次模型自己就寫繁體，簡體轉繁體沒有改到任何字。"), ""]
            for r in x["rounds"]:
                if not r["ok"]:
                    L += ["格式不對或失敗的那一次"
                          + (f"（模型停下來的原因：{r['finish']}）" if r.get("finish") else "") + "：", "",
                          "```", r["error"] or r["raw"], "```", ""]
    if res.get("notes"):
        n = res["notes"]
        L += ["## 會後的會議紀錄", ""]
        if not n.get("ok"):
            L += [f"失敗：{n.get('error')}", ""]
        else:
            L += [f"{n['segments']} 段逐字稿、{n['calls']} 次請求、{n['wall_s']} 秒，"
                  f"輸入 {n['tok_in']} token、輸出 {n['tok_out']} token；被擋 {n['blocked']} 次", "",
                  "| 逐字稿裡埋的事 | 會議紀錄有沒有提到 |", "|---|---|"]
            L += [f"| {k} | {'有' if v else '**沒有**'} |" for k, v in n["found"].items()]
            L += ["", "（用關鍵字粗略比對，寫對寫錯要看下面的全文）", "", "---", "", n["markdown"], ""]
            if n.get("replies"):
                L += ["---", "", "### 模型每一次的原始回答", ""]
                for i, r in enumerate(n["replies"], 1):
                    L += [f"第 {i} 次" + (f"（停下來的原因：{r['finish']}）" if r["finish"] else "") + "：", "",
                          "```", r["reply"] or "（空的）", "```", ""]
    return "\n".join(L)


def list_models(t, url):
    """列出伺服器的模型清單（OpenAI 相容的 /models）"""
    req = t._llm_request(url.rstrip("/") + "/models", headers={"Accept": "application/json"})
    try:
        with _REAL_URLOPEN(req, timeout=30) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"[錯誤] HTTP {e.code}：{e.read().decode('utf-8', 'replace')[:300]}", file=sys.stderr)
        return 1
    ids = sorted(str(m.get("id")) for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id"))
    print(f"{url} 有 {len(ids)} 個模型：")
    for i in ids:
        print("  " + i)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="用產品自己的翻譯與會議紀錄流程實測一台大模型")
    ap.add_argument("--url", required=True, help="OpenAI 相容的網址，例如 https://api.groq.com/openai/v1")
    ap.add_argument("--model", action="append", help="模型名稱，可以給好幾個")
    ap.add_argument("--list", action="store_true", help="只列出這台伺服器有哪些模型（不知道模型名稱時先跑這個）")
    ap.add_argument("--out", default="bench-llm", help="結果放哪個資料夾")
    ap.add_argument("--only", default="think,translate,live,notes")
    ap.add_argument("--dirs", default=",".join(DIRECTIONS))
    ap.add_argument("--pace", type=float, default=0.0, help="每一句翻譯之間停幾秒")
    ap.add_argument("--sum-url", default="", help="會議紀錄另外用一台大模型（0.11.0）：那一台的網址；"
                                                   "金鑰放環境變數 JTLW_SUM_LLM_API_KEY")
    ap.add_argument("--sum-model", default="", help="會議紀錄那一台用的模型（給了 --sum-url 就要給）")
    a = ap.parse_args(argv)
    if bool(a.sum_url) != bool(a.sum_model):
        print("[錯誤] --sum-url 和 --sum-model 要一起給", file=sys.stderr)
        return 2
    if not os.environ.get("JTLW_LLM_API_KEY"):
        print("[提示] 沒有設定 JTLW_LLM_API_KEY：不帶金鑰送出（伺服器要金鑰的話會回 401）")
    os.environ["JTLW_LLM_API_STYLE"] = "openai"      # 照網址原樣接 /chat/completions（Groq 的網址是 …/openai/v1）
    t = load_product()
    host, port, err = t._parse_llm_host(a.url)
    if err:
        print(f"[錯誤] {err}", file=sys.stderr)
        return 2
    if a.list or not a.model:
        return list_models(t, a.url)
    s_host, s_port = host, port
    if a.sum_url:
        # 和產品一樣：第二台的網址、類型、金鑰交給主程式（環境變數優先於設定檔），送到哪一台由主程式的掛鉤決定
        os.environ["JTLW_SUM_LLM_URL"], os.environ["JTLW_SUM_LLM_API_STYLE"] = a.sum_url, "openai"
        s_host, s_port, s_srv, alt = t._pcg_sum_target(host, port, "openai")
        if not alt or not s_srv:
            print("[錯誤] 會議紀錄用的大模型連不上，或和主要那一台是同一個位址", file=sys.stderr)
            return 2
        _OPTS["keys"] = {_hp(host, port): os.environ.get("JTLW_LLM_API_KEY", ""),
                         _hp(s_host, s_port): os.environ.get("JTLW_SUM_LLM_API_KEY", "")}
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    dirs = [d for d in (x.strip() for x in a.dirs.split(",")) if d in DIRECTIONS]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for model in a.model:
        for k in ("429", "400", "errors"):
            STATS[k] = 0
        STATS["calls"], STATS["limits"], STATS["waited"], STATS["exhausted"], STATS["blocked"] = [], {}, 0.0, "", []
        STATS["hosts"] = {}
        print(f"== {model} ==")
        res = {"model": model, "url": a.url, "date": time.strftime("%Y-%m-%d")}
        if "think" in only:
            res["think"] = run_think(t, model, host, port)
        if "translate" in only:
            res["translate"] = run_translate(t, model, host, port, dirs, a.pace)
        s_model = a.sum_model or model
        if a.sum_url:
            res["sum"] = {"url": a.sum_url, "model": s_model}
        if "live" in only:
            res["live"] = run_live(t, s_model, s_host, s_port)
        if "notes" in only:
            res["notes"] = run_notes(t, s_model, s_host, s_port)
        calls = STATS["calls"]
        res["stats"] = {"calls": len(calls), "429": STATS["429"], "400": STATS["400"], "errors": STATS["errors"],
                        "waited": STATS["waited"], "limits": dict(STATS["limits"]), "exhausted": STATS["exhausted"],
                        "blocked": list(STATS["blocked"]), "hosts": dict(STATS.get("hosts") or {}),
                        "in": sum(c.get("in") or 0 for c in calls), "out": sum(c.get("out") or 0 for c in calls),
                        "think_tokens": sum(c.get("think_tokens") or 0 for c in calls)}
        name = re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-")
        (out / f"{name}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / f"{name}.md").write_text(report(res), encoding="utf-8")
        print(f"結果：{out / (name + '.md')}")
        if any(r["other_key"] for r in res["stats"]["hosts"].values()):
            print("[錯誤] 有請求帶了另一台的金鑰", file=sys.stderr)
            return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
