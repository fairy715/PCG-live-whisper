"""PCG 集團版 r33：各個辨識模型的實測錯誤率（給 IT 設定頁的「模型管理」顯示在每個模型旁邊）。

數字來自 group/bench_asr.py 在 GitHub 上跑的結果（2026-12-09，公開資料集 FLEURS 與 ASCEND，每種語言 200 句；r38 以前是 2026-11-19 的 50 句，
錯的字或詞 ÷ 標準答案的字／詞數，越低越好）。完整的表與限制在 IT 必讀的「實測：各模型的錯誤率」。
重跑之後請把新的數字填回這裡，並改 DATE。

cpu＝在沒有顯示卡的 4 核心機器上，處理時間 ÷ 聲音長度（接近或超過 1 就跟不上即時字幕）。
"""
DATE = "2026-12-09"
SENTENCES = 200
BUILTIN = "small"                    # 安裝檔內建的模型（不是模型包）
LANGS = ("zh", "id", "vi", "hi", "en", "zh-en")

RESULTS = {
    "small": {"cpu": 0.3, "zh": 9.8, "id": 14.9, "vi": 20.9, "hi": 57.1, "en": 6.2, "zh-en": 25.7},
    "whisper-base": {"cpu": 0.1, "zh": 17.0, "id": 31.7, "vi": 41.4, "hi": 106.5, "en": 9.7, "zh-en": 36.8},
    "whisper-medium": {"cpu": 1.1, "zh": 5.9, "id": 8.6, "vi": 12.6, "hi": 39.4, "en": 4.7, "zh-en": 23.9},
    "whisper-large-v3-turbo": {"cpu": 1.2, "zh": 5.9, "id": 6.0, "vi": 9.0, "hi": 31.5, "en": 4.8, "zh-en": 18.2},
    "breeze-asr-25": {"cpu": 1.4, "zh": 5.6, "zh-en": 15.2},
    "phowhisper-small": {"cpu": 0.2, "vi": 12.5},
    "phowhisper-medium": {"cpu": 0.8, "vi": 10.2},
    "whisper-id-small": {"cpu": 0.2, "id": 14.3},
    "whisper-id-medium": {"cpu": 0.5, "id": 8.0},
    "whisper-hi-small": {"cpu": 0.4, "hi": 16.9},
    "whisper-hi-medium": {"cpu": 1.5, "hi": 13.2},
}


def for_pack(pack_id):
    """某個模型包的實測結果：{"cpu": …, "rates": [[語言, 錯誤率, 內建 small 在同一種語言的錯誤率], …]}；沒測過回 None"""
    r = RESULTS.get(str(pack_id or ""))
    if not r:
        return None
    base = RESULTS[BUILTIN]
    return {"cpu": r.get("cpu"), "rates": [[l, r[l], base.get(l)] for l in LANGS if l in r]}


def summary():
    """給畫面的整包資料"""
    return {"date": DATE, "sentences": SENTENCES, "builtin": for_pack(BUILTIN),
            "packs": {k: for_pack(k) for k in RESULTS if k != BUILTIN}}
