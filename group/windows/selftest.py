"""PCG 集團版：安裝後的自我檢查（安裝程式會自動執行；IT 也可以手動執行看結果）。

    python group/windows/selftest.py           # 完整：套件、模型、翻譯 7 個方向（含外語對外語）
    python group/windows/selftest.py --quick   # 安裝時用：套件、模型、翻譯一句

需要的環境變數由 launch.ps1／pcg-install.ps1 設定（HF_HUB_CACHE、HF_HUB_OFFLINE、PATH 裡的 ffmpeg）。
"""
import argparse
import os
import shutil
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
ok = True


def check(name, fn):
    global ok
    t0 = time.time()
    try:
        detail = fn()
        print(f"[OK]   {name}  {detail or ''}  ({time.time() - t0:.1f}s)", flush=True)
    except Exception as e:
        ok = False
        print(f"[FAIL] {name}：{type(e).__name__}: {e}", flush=True)


def imports():
    import importlib
    mods = {m: importlib.import_module(m) for m in
            ("ctranslate2", "faster_whisper", "sentencepiece", "fastapi", "uvicorn", "websockets", "opencc",
             "sounddevice", "pyaudiowpatch", "PyQt6.QtWidgets", "resemblyzer")}
    return f"ctranslate2 {mods['ctranslate2'].__version__}, faster-whisper {mods['faster_whisper'].__version__}"


def ffmpeg():
    p = shutil.which("ffmpeg")
    if not p:
        raise RuntimeError("PATH 裡找不到 ffmpeg")
    return p


def whisper_model():
    from faster_whisper import WhisperModel
    WhisperModel("small", device="cpu", compute_type="int8")
    return "small（離線快取）"


def moonshine():
    """英文即時字幕（Moonshine medium）：離線載得起來、辨識一段聲音不出錯（不連網路：模型在 models/moonshine）"""
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    if not os.path.isdir(t._PCG_MOONSHINE_DIR):
        raise RuntimeError(f"找不到模型資料夾 {t._PCG_MOONSHINE_DIR}")
    if not t._MOONSHINE_AVAILABLE:
        raise RuntimeError("moonshine_voice 沒有裝好")
    os.environ["HTTPS_PROXY"] = os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"     # 確認真的不需要網路
    try:
        from moonshine_voice import get_model_for_language, ModelArch
        from moonshine_voice.transcriber import Transcriber
        path, arch = get_model_for_language("en", ModelArch.MEDIUM_STREAMING)
        tr = Transcriber(model_path=path, model_arch=arch)
        import math
        audio = [0.05 * math.sin(i * 2 * math.pi * 220 / 16000) for i in range(16000 * 2)]
        tr.transcribe_without_streaming(audio, sample_rate=16000)
        tr.close()
    finally:
        os.environ.pop("HTTPS_PROXY", None)
        os.environ.pop("HTTP_PROXY", None)
    return "medium（離線）"


def cpu_budget():
    """CPU 用量限制：實體核心數讀得到、執行緒數合理、語音辨識模型吃得下 cpu_threads、低優先順序有生效"""
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    logical, phys = os.cpu_count() or 0, t._pcg_physical_cores()
    if phys is not None and not 1 <= phys <= max(logical, 1):
        raise RuntimeError(f"實體核心數不合理：{phys}（邏輯 {logical}）")
    asr, mt = t._pcg_cpu_threads()
    if asr < 1 or mt < 1 or asr + mt > max(logical, 2):
        raise RuntimeError(f"執行緒數不合理：辨識 {asr}、翻譯 {mt}（邏輯 {logical}）")
    from faster_whisper import WhisperModel
    kw = {"device": "cpu", "compute_type": "int8", "cpu_threads": asr}
    WhisperModel("small", **kw)
    pri = ""
    if sys.platform == "win32":
        k32, me = t._win_k32_process()
        before = k32.GetPriorityClass(me)
        t._pcg_lower_priority()
        after = k32.GetPriorityClass(me)
        if after != 0x00004000:
            raise RuntimeError(f"優先順序沒有改成低於標準（0x{before:x} → 0x{after:x}）")
        # r20：字幕跟不上時暫時調回標準、追上再讓回去（真的呼叫 Windows，不是假的）
        if not t._pcg_set_priority(t._PRIORITY_NORMAL) or k32.GetPriorityClass(me) != t._PRIORITY_NORMAL:
            raise RuntimeError(f"字幕跟不上時沒有辦法調回標準優先順序（0x{k32.GetPriorityClass(me):x}）")
        if not t._pcg_set_priority(t._PRIORITY_BELOW_NORMAL) or k32.GetPriorityClass(me) != 0x00004000:
            raise RuntimeError("追上後沒有辦法讓回低於標準")
        k32.SetPriorityClass(me, before)
        pri = "，低於標準優先順序 OK、跟不上時調回標準 OK"
    return f"邏輯 {logical}、實體 {phys}：辨識 {asr}、翻譯 {mt} 執行緒{pri}"


def report():
    """「回報問題」的診斷檔：讀得到電腦規格（記憶體、處理器）、金鑰會遮掉；做完就刪掉，不留在電腦上"""
    import json
    import zipfile
    from pathlib import Path
    from group import diagnostics
    secret = "sk-selftest-0123456789"
    p = diagnostics.build(Path(ROOT), description="selftest", config={"llm_api_key": secret, "pcg_simple": {}},
                          live={"running": True, "args": ["--llm-api-key", secret]}, with_logs=True)
    try:
        with zipfile.ZipFile(p) as z:
            names = z.namelist()
            text = "".join(z.read(n).decode("utf-8", "replace") for n in names)
            info = json.loads(z.read("report.json"))
    finally:
        p.unlink()
    if secret in text:
        raise RuntimeError("診斷檔裡有沒遮掉的金鑰")
    sysinfo = info["system"]
    if not sysinfo.get("ram_gb") or not sysinfo.get("cpu"):
        raise RuntimeError(f"讀不到電腦規格：{sysinfo}")
    return f"{sysinfo['cpu']}，記憶體 {sysinfo['ram_gb']} GB，{len(names)} 個檔案"


def multilang():
    """多語字幕（r19）：同一句翻成四種語言（字幕機有人選了不同語言時），量時間：
    一種、四種一起送（舊做法，CPU 上其實輪流算）、四種批次一次算（新做法）。翻譯模型只能載入一份"""
    import time as _t
    from concurrent.futures import ThreadPoolExecutor
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    if not t.LOCAL_MT_IS_M2M:
        raise RuntimeError("找不到 M2M100 模型")
    t._pcg_tr_note["tr"] = None
    x = t._PcgExtraSubs()
    langs = ("id", "vi", "hi", "en")
    trs = [x.translator(f"zh2{L}") for L in langs]
    if len(t.M2M100Translator._SHARED) != 1:
        raise RuntimeError(f"翻譯模型載入了 {len(t.M2M100Translator._SHARED)} 份（應該共用一份）")
    text = "新設備下週一開始試產，請大家先完成安全檢查。"
    trs[0].translate("暖機")
    t0 = _t.monotonic()
    trs[0].translate(text)
    t_one = _t.monotonic() - t0
    t0 = _t.monotonic()
    with ThreadPoolExecutor(max_workers=x.WORKERS) as pool:
        list(pool.map(lambda tr: tr.translate(text), trs))
    t_par = _t.monotonic() - t0
    t0 = _t.monotonic()
    outs = trs[0].translate_multi(text, list(langs))
    t_batch = _t.monotonic() - t0
    for L in langs:
        o = outs.get(L) or ""
        if not o.strip():
            raise RuntimeError(f"zh2{L} 沒有譯文")
        if any("\u4e00" <= c <= "\u9fff" for c in o):
            raise RuntimeError(f"zh2{L} 譯文還有中文：{o}")
    if not any("\u0900" <= c <= "\u097f" for c in outs["hi"]):
        raise RuntimeError(f"zh2hi 譯文沒有天城文：{outs['hi']}")
    dev = getattr(trs[0].ct2, "device", "?")
    return (f"翻 1 種 {t_one:.2f}s；4 種一起送 {t_par:.2f}s；4 種批次 {t_batch:.2f}s（{dev}）\n       "
            + "\n       ".join(f"zh2{L}: {outs[L]}" for L in langs))


def translations(quick):
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    if not t.LOCAL_MT_IS_M2M:
        raise RuntimeError(f"找不到 M2M100 模型（{t.M2M_MODEL_DIR}）")
    cases = [("id2zh", "Kita akan rapat besok pagi."),
             ("vi2zh", "Chúng ta sẽ họp vào sáng mai."),
             ("hi2zh", "हम कल सुबह बैठक करेंगे।"),
             ("zh2id", "我們明天早上開會。"),
             ("zh2hi", "我們明天早上開會。"),
             # 外語對外語（r17）：不經過中文
             ("vi2id", "Chúng ta sẽ họp vào sáng mai."),
             ("id2vi", "Kita akan rapat besok pagi.")]
    if quick:
        cases = cases[:1]
    out = []
    for d, text in cases:
        tr = t.NllbTranslator(direction=d)
        r = tr.translate(text)
        if not r.strip():
            raise RuntimeError(f"{d} 沒有譯文")
        if d.endswith("2zh") and not any("\u4e00" <= c <= "\u9fff" for c in r):
            raise RuntimeError(f"{d} 譯文沒有中文：{r}")
        if d == "zh2hi" and not any("\u0900" <= c <= "\u097f" for c in r):
            raise RuntimeError(f"{d} 譯文沒有天城文：{r}")
        if d in ("vi2id", "id2vi") and any("\u4e00" <= c <= "\u9fff" for c in r):
            raise RuntimeError(f"{d} 譯文跑出中文：{r}")
        if d == "vi2id" and t._VI_DIACRITIC_RE.search(r):
            raise RuntimeError(f"{d} 譯文還是越南文：{r}")
        if d == "id2vi" and not t._VI_DIACRITIC_RE.search(r):
            raise RuntimeError(f"{d} 譯文不像越南文：{r}")
        out.append(f"{d}: {r}")
    return "\n       " + "\n       ".join(out)


def live_segment():
    """r21 依停頓切句：Windows 語音合成念兩句（中間停 1.5 秒）→ 真的 Silero VAD 切段 → small 辨識 → 句子合併。
    切成兩段以上、而且辨識得出內容，才算過（這是即時字幕預設的做法，壞掉時字幕會整個出不來）"""
    import subprocess
    import tempfile
    import wave
    import numpy as np
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    from faster_whisper import WhisperModel
    wav = os.path.join(tempfile.gettempdir(), "pcg_selftest_seg.wav")
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{wav}'); "
          "$b = New-Object System.Speech.Synthesis.PromptBuilder; "
          "$b.AppendText('We will check the inventory tomorrow morning.'); "
          "$b.AppendBreak([TimeSpan]::FromMilliseconds(1500)); "
          "$b.AppendText('Please send the report to the factory before Friday.'); "
          "$b.AppendBreak([TimeSpan]::FromMilliseconds(1500)); $s.Speak($b); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=120,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with wave.open(wav, "rb") as w:
        sr, ch, raw = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    os.unlink(wav)
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    audio = t._pcg_to_16k(audio, sr)
    seg, merger = t._PcgSegmenter(), t._PcgSentenceMerger()
    model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=t._pcg_cpu_threads()[0])
    texts, n = [], 0
    for i in range(0, len(audio), 1600):                  # 跟即時一樣每 0.1 秒送一小塊
        seg.push(audio[i:i + 1600])
        for a, forced, pause in seg.poll():
            n += 1
            segs, _ = model.transcribe(a, language="en", beam_size=5, vad_filter=False)
            texts += [u[0] for u in merger.add(" ".join(x.text.strip() for x in segs), "en", i / 16000, forced, pause)]
    texts += [u[0] for u in merger.flush()]
    joined = " ".join(texts).lower()
    if n < 2 or "inventory" not in joined or "report" not in joined:
        raise RuntimeError(f"切了 {n} 段，辨識結果：{texts}")
    return f"{n} 段 → {texts}"


def _speak_16k(text):
    """Windows 語音合成念一句英文 → 16 kHz 單聲道 float32"""
    import subprocess
    import tempfile
    import wave
    import numpy as np
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    wav = os.path.join(tempfile.gettempdir(), "pcg_selftest_say.wav")
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{wav}'); $s.Speak('{text}'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=120,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with wave.open(wav, "rb") as w:
        sr, ch, raw = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    os.unlink(wav)
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    return t._pcg_to_16k(audio, sr)


def glossary_check():
    """r23 詞庫：真的用 small 模型辨識一句有專有名詞的話，比較有沒有帶提示詞；一般的句子不可以被塞進詞庫的詞；
    聽錯的寫法會換回來；本機翻譯（M2M100）翻譯前換成指定譯法。詞是測試用的假詞，不是公司的詞庫"""
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    from group import glossary as g
    terms = ["Sukabumi", "Serang", "IPQC", "MES", "Kanban"]
    gl = g.Glossary(g.parse("\n".join(terms) + "\n寶成 | 寶城 = Pou Chen\n"))
    saved = t._PCG_GLOSS[0]
    model = t._FwModel("small", device="cpu", compute_type="int8", cpu_threads=t._pcg_cpu_threads()[0])

    def run(audio):
        segs, _ = model.transcribe(audio, language="en", beam_size=5)
        return " ".join(x.text.strip() for x in segs)

    def hits(text):
        return sum(1 for w in terms if w.lower() in text.lower())
    try:
        a = _speak_16k("The I P Q C and M E S reports from Sukabumi and Serang are on the Kanban board.")
        b = _speak_16k("We will check the inventory tomorrow morning.")
        t._PCG_GLOSS[0] = ()
        plain = run(a)
        t._PCG_GLOSS[0] = gl
        hinted, other = run(a), run(b)
        if not t._PCG_GLOSS_HOTWORDS_OK[0]:
            raise RuntimeError("這一版 faster-whisper 不認得 hotwords，提示詞沒有用到")
        if hits(hinted) < hits(plain):
            raise RuntimeError(f"帶了提示詞反而比較差：沒帶「{plain}」，有帶「{hinted}」")
        if hits(other) or "inventory" not in other.lower():
            raise RuntimeError(f"一般的句子被提示詞影響：「{other}」")
        if t._pcg_gloss_fix("我們在寶城開會") != "我們在寶成開會":
            raise RuntimeError("聽錯的寫法沒有換回來")
        m2m = t.M2M100Translator("zh2id").translate("寶成的 MES 系統明天上線。")
        note = "" if ("Pou Chen" in m2m and "MES" in m2m) else "（[注意] 本機翻譯沒有照詞庫）"
        return (f"提示詞 {hits(plain)}→{hits(hinted)}/{len(terms)} 個詞｜沒帶：{plain}｜有帶：{hinted}｜"
                f"本機翻譯：{m2m}{note}")
    finally:
        t._PCG_GLOSS[0] = saved


def notes_reply_check():
    """r32：這場會議的資料——真的用 small 模型辨識，帶了這場的詞不可以比沒帶差、一般的句子不可以被塞進這些詞；
    打字回覆——真的用 M2M100 把打的句子翻成對方的語言（中文 → 印尼文、印尼文 → 中文）。詞是測試用的假資料"""
    sys.argv = [sys.argv[0]]
    import translate_meeting as t
    from group import meeting_notes as mn
    terms = ["Sukabumi", "Serang", "IPQC", "Kanban"]
    notes = mn.clean("與會者：Budi Santoso\n" + ", ".join(terms) + "\n這一行是很長的句子，不應該被當成提示詞。")
    saved = (t._PCG_NOTES[0], t._PCG_GLOSS[0])
    model = t._FwModel("small", device="cpu", compute_type="int8", cpu_threads=t._pcg_cpu_threads()[0])

    def run(audio):
        segs, _ = model.transcribe(audio, language="en", beam_size=5)
        return " ".join(x.text.strip() for x in segs)

    def hits(text):
        return sum(1 for w in terms if w.lower() in text.lower())
    try:
        a = _speak_16k("The I P Q C reports from Sukabumi and Serang are on the Kanban board.")
        b = _speak_16k("We will check the inventory tomorrow morning.")
        t._PCG_GLOSS[0], t._PCG_NOTES[0] = (), ""
        plain = run(a)
        t._PCG_NOTES[0] = notes
        hot = t._pcg_hotwords()
        if "Sukabumi" not in hot or "很長的句子" in hot:
            raise RuntimeError(f"提示詞不對：{hot}")
        hinted, other = run(a), run(b)
        if hits(hinted) < hits(plain):
            raise RuntimeError(f"帶了這場會議的詞反而比較差：沒帶「{plain}」，有帶「{hinted}」")
        if hits(other) or "inventory" not in other.lower():
            raise RuntimeError(f"一般的句子被這場會議的詞影響：「{other}」")
        t._PCG_NOTES[0] = ""
        r = t._PcgReply()
        to_id = r.answer(1, "請再說一次，我沒有聽清楚。", "zh", "id")
        to_zh = r.answer(2, "Tolong kirim laporan besok pagi.", "id", "zh")
        for ev in (to_id, to_zh):
            if not ev.get("ok") or not str(ev.get("text") or "").strip():
                raise RuntimeError(f"打字回覆沒有譯文：{ev}")
        if any("\u4e00" <= c <= "\u9fff" for c in to_id["text"]):
            raise RuntimeError(f"中文 → 印尼文的譯文還有中文：{to_id['text']}")
        if not any("\u4e00" <= c <= "\u9fff" for c in to_zh["text"]):
            raise RuntimeError(f"印尼文 → 中文的譯文沒有中文：{to_zh['text']}")
        return (f"這場會議的詞 {hits(plain)}→{hits(hinted)}/{len(terms)}｜沒帶：{plain}｜有帶：{hinted}｜"
                f"打字回覆：{to_id['text']}（{to_id['took']} 秒）／{to_zh['text']}（{to_zh['took']} 秒）")
    finally:
        t._PCG_NOTES[0], t._PCG_GLOSS[0] = saved


def live_fix_check():
    """r35：開會中改正聽錯的詞、即時紀要、逐字稿回放——大模型用假的（安裝檔裡沒有），其餘是真的：
    拼音表有跟著安裝、改正的規則、改過的句子真的用 M2M100 重新翻譯、紀要的整理、錄音位置的換算"""
    sys.argv = [sys.argv[0]]
    import queue as _q
    import translate_meeting as t
    from group import glossary, livefix, livenotes, transcript
    if len(livefix._table()) < 20000:
        raise RuntimeError(f"拼音表沒有跟著安裝（{len(livefix._table())} 個字）")
    if livefix.sound("蘇卡布米") != "sukabumi" or livefix.decide("明天", "後天", 0.99) != "drop":
        raise RuntimeError("改正的規則不對")
    saved = (t._PCG_GLOSS[0], t._PCG_NOTES[0], t._pcg_tr_note["tr"], t.call_ollama_raw, t._webui_queue,
             t._pcg_extra.enabled)
    try:
        t._PCG_GLOSS[0], t._PCG_NOTES[0] = glossary.Glossary(glossary.parse("寶成\nSukabumi\n")), ""
        t._pcg_extra.enabled = False
        t._webui_queue = _q.Queue()
        t._pcg_tr_note["tr"] = t.OllamaTranslator("selftest", host="127.0.0.1", port=9, direction="zh2id",
                                                  skip_check=True, server_type="openai")
        t.call_ollama_raw = lambda *a, **k: '{"edits":[{"from":"寶城","to":"寶成","confidence":0.9},' \
                                            '{"from":"星期五","to":"星期六","confidence":0.99}]}'
        fx = t._PcgLiveFix()
        fx.on = True
        fx.worker = type("W", (), {"is_alive": staticmethod(lambda: True)})()      # 不開背景工作，下面直接檢查
        fx.feed({"id": 1, "source": "main", "src_lang": "中", "src_text": "訂單星期五送到寶城的倉庫", "dst_lang": "ID",
                 "dst_text": "x"})
        t._pcg_tr_note["building"] = True            # 重新翻譯用本機的 M2M100（安裝檔裡有；不要蓋掉「正在用的翻譯器」）
        try:
            t._pcg_extra.trs["zh2id"] = t.M2M100Translator(direction="zh2id")
        finally:
            t._pcg_tr_note["building"] = False
        fx.check(1)
        got = []                                     # 佇列裡還有載入模型的進度事件：只看改正的那一個
        while not t._webui_queue.empty():
            got.append(t._webui_queue.get_nowait())
        ev = next((e for e in got if e.get("type") == "transcription_fix"), None)
        if ev is None or ev.get("src_text") != "訂單星期五送到寶成的倉庫":
            raise RuntimeError(f"沒有照規則改正：{ev or got}")
        if not str(ev.get("dst_text") or "").strip() or ev["dst_text"] == "x":
            raise RuntimeError(f"改正後沒有重新翻譯：{ev}")
    finally:
        t._pcg_extra.trs.pop("zh2id", None)
        (t._PCG_GLOSS[0], t._PCG_NOTES[0], t._pcg_tr_note["tr"], t.call_ollama_raw, t._webui_queue,
         t._pcg_extra.enabled) = saved
    lines = [{"k": "s", "id": 1, "ts": "10:00:00", "src_tag": "中", "src": "訂單星期五出貨"}]
    got = livenotes.parse('{"summary":"訂單星期五出貨。","decisions":[{"text":"星期五出貨","at":1}],"todos":[],"topics":[]}')
    notes = livenotes.merge({}, got, 1, "zh", valid={1})
    if "#1 [10:00:00] 訂單星期五出貨" not in livenotes.prompt({}, lines, "zh") or "- 星期五出貨" not in livenotes.to_text(notes):
        raise RuntimeError("即時紀要的整理不對")
    trad = livenotes.to_traditional({"summary": "仓库系统当机，会干擾出货。", "topics": [], "decisions": [], "todos": []})["summary"]
    if trad != "倉庫系統當機，會干擾出貨。":           # 0.10.2：中文的即時紀要簡體轉繁體（安裝包裡要有 opencc）
        raise RuntimeError(f"即時紀要的簡體沒有轉成繁體：{trad}")
    off = transcript.offset({"t": 1100.0, "lag": 2.0, "src": "訂單星期五出貨"}, 1000.0)
    if not 90 < off < 100:
        raise RuntimeError(f"錄音位置換算不對：{off}")
    return f"拼音表 {len(livefix._table()) - 1} 字｜改正：{ev['src_text']} → {ev['dst_text']}｜錄音位置 {off} 秒"


def asr_server_check():
    """r38：辨識伺服器——真的用 small 模型辨識一句合成語音（和別台電腦送來時同一段程式），
    再模擬 1、2 台電腦同時送，確認排隊與容量實測跑得起來。雲端測試機沒有顯示卡，量到的是 CPU 的速度"""
    from group import asr_api, asr_server
    audio = _speak_16k("We will check the inventory tomorrow morning.")
    wav = asr_api.wav_bytes(audio)
    srv = asr_server.Server(lambda lang: "small", asr_server.engine_model, asr_server.engine_decode)
    out = srv.transcribe(wav, "en", "inventory", "selftest", segments=True)
    if "inventory" not in out["text"].lower() or not out.get("segments"):
        raise RuntimeError(f"辨識結果不對：{out}")
    secs = out["duration"]

    def send():
        t0 = time.time()
        try:
            srv.transcribe(wav, "en", "", "selftest", count=False)
            return "ok", time.time() - t0
        except asr_server.Busy:
            return "busy", time.time() - t0
    rows = asr_server.load_test(send, secs, levels=(1, 2), level_seconds=8.0)
    if not rows or not rows[0]["ok"]:
        raise RuntimeError(f"容量實測沒有跑起來：{rows}")
    st = srv.stats.snapshot()
    return (f"{out['text'].strip()}｜顯示卡：{'可用' if asr_server.engine_gpu_ok() else '沒有（CPU）'}｜辨識比講話快 {st['speed']} 倍｜"
            + "；".join(f"同時 {r['n']} 台每句等 {r['p50']}／{r['p95']} 秒" for r in rows))


def roster_check():
    """0.10.0：安裝名冊——在這台 Windows 上真的寫兩次（第二次要蓋掉第一次）、再讀回來；沒有 roster 資料夾時不能自己建"""
    import tempfile
    from pathlib import Path
    from group import roster
    share = Path(tempfile.mkdtemp())
    if roster.write(str(share), "0.10.0") != "no_folder" or list(share.iterdir()):
        raise RuntimeError("沒有 roster 資料夾時不該寫任何東西")
    (share / "roster").mkdir()
    for ver in ("0.9.0", "0.10.0"):
        res = roster.write(str(share), ver)
        if res != "ok":
            raise RuntimeError(f"寫不進去：{res}")
    names = sorted(p.name for p in (share / "roster").iterdir())
    if names != [roster.file_name()]:
        raise RuntimeError(f"資料夾裡應該只有這台的一個檔：{names}")
    got = roster.read_with_timeout(str(share), "0.10.0")
    row = (got.get("rows") or [{}])[0]
    if got.get("state") != "ok" or got.get("count") != 1 or row.get("version") != "0.10.0" or row.get("behind") is not False \
            or row.get("days") != 0:
        raise RuntimeError(f"讀回來不對：{got}")
    return f"{names[0]}｜{row['computer']}｜{row['version']}｜{row['seen']}"


def google_live_check():
    """0.10.0：語音辨識 API 接 Google 時預設的模型（gemini-3.5-transcribe-live）走 WebSocket。
    用安裝檔裡的 Python 與 websockets 連一台本機的假伺服器跑一次：設定、送聲音、等定稿、收工。不連 Google、不用金鑰"""
    import base64
    import json
    import threading
    import numpy as np
    import websockets
    from websockets.sync.server import serve
    from group import asr_api, asr_google
    seen = {}

    def handle(ws):
        seen["key"] = ws.request.headers.get("x-goog-api-key")
        seen["path"] = ws.request.path
        seen["setup"] = json.loads(ws.recv())
        ws.send(json.dumps({"setupComplete": {}}).encode())
        got = 0
        while True:
            ri = json.loads(ws.recv()).get("realtimeInput") or {}
            if "audio" in ri:
                got += len(base64.b64decode(ri["audio"]["data"]))
            if ri.get("audioStreamEnd"):
                break
        seen["bytes"] = got
        ws.send(json.dumps({"serverContent": {"interimInputTranscription": {"text": "訂單 星期五"}}}))
        ws.send(json.dumps({"serverContent": {"inputTranscription": {"text": "訂單星期五出貨"}}}))
        ws.send(json.dumps({"serverContent": {"generationComplete": True}}))
        try:
            ws.recv(timeout=5)
        except Exception:  # noqa: BLE001
            pass

    srv = serve(handle, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cfg = {"url": f"http://127.0.0.1:{srv.socket.getsockname()[1]}/v1beta", "model": "", "key": "SELFTEST"}
        t0 = time.time()
        out = asr_google.post(cfg, asr_api.wav_bytes(np.zeros(16000, np.float32)), "zh", None, timeout=20)
        spent = time.time() - t0
    finally:
        srv.shutdown()
    model = (seen.get("setup") or {}).get("setup", {}).get("model")
    tail = int(asr_google.LIVE_TAIL * 16000) * 2
    if out.get("text") != "訂單星期五出貨" or seen.get("key") != "SELFTEST" or seen.get("path") != asr_google.WS_PATH \
            or model != "models/" + asr_google.DEFAULT_MODEL or seen.get("bytes") != 32000 + tail:
        raise RuntimeError(f"不對：{out}｜{seen}")
    if spent > 10:
        raise RuntimeError(f"太慢：{spent:.1f} 秒")
    return f"websockets {websockets.__version__}｜{asr_google.DEFAULT_MODEL}｜{out['text']}｜{spent:.1f} 秒"


def main():
    for stream in (sys.stdout, sys.stderr):          # 非中文版 Windows 的命令列印中文會當掉
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    print(f"Python {sys.version.split()[0]}  {sys.executable}")
    check("套件", imports)
    check("ffmpeg", ffmpeg)
    check("語音辨識模型", whisper_model)
    check("本機翻譯 M2M100", lambda: translations(a.quick))
    if not a.quick:                       # 安裝時不檢查：查不到也只是用預設值，不該讓安裝失敗
        check("英文即時字幕 Moonshine", moonshine)
        check("CPU 用量限制", cpu_budget)
        check("回報問題的診斷檔", report)
        check("多語字幕（同時翻成四種語言）", multilang)
        check("即時字幕依停頓切句（VAD）", live_segment)
        check("詞庫（提示詞、聽錯修正、指定譯法）", glossary_check)
        check("這場會議的資料與打字回覆（r32）", notes_reply_check)
        check("改正聽錯的詞、即時紀要、錄音回放（r35）", live_fix_check)
        check("辨識伺服器（r38）", asr_server_check)
        check("安裝名冊（0.10.0）", roster_check)
        check("語音辨識 API 接 Google（0.10.0，本機假伺服器）", google_live_check)
    print("結果：" + ("全部通過" if ok else "有項目沒通過"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
