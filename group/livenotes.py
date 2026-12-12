"""PCG 集團版 r35：即時紀要——開會中每隔一兩分鐘，請大模型把新的字幕整理成「目前談到哪裡、決定了什麼、誰要做什麼」。

晚進會議的人、聽不懂那一段的人可以先看紀要，點其中一條就跳到那一句字幕；字幕結束後紀要跟逐字稿一起留著。
只有伺服器模式（有大模型）才有，IT 可以在設定頁關掉。它不是正式的會議紀錄：
  - 每次只把「新的幾句」交給大模型，請它回傳新的重點與改寫過的摘要，這裡把新的重點接在舊的後面（舊的不會被改掉）
  - 字幕結束前最後一小段可能還來不及整理；要完整的會議紀錄，用「整理成會議紀錄」（r33）

WebUI 這一端組提示（group/simple_routes.py 的 notes_tick），交給正在跑字幕的主程式去問大模型
（translate_meeting.py 的 _PcgReply.llm，走背景通道，不會擋到打字回覆）。

做法參考知了 Cicada（https://github.com/wquguru/cicada ，Apache-2.0，© wquguru）的即時紀要，程式與提示是依集團版自己寫的。
"""
import json
import re
import time

MIN_NEW = 4                 # 至少多這麼多句才整理一次
MIN_GAP = 45.0              # 兩次整理至少隔這麼久（秒）
MAX_GAP = 150.0             # 這麼久沒整理，而且有新的句子：不到 MIN_NEW 句也整理
MAX_LINES = 60              # 一次最多交給大模型幾句（落後太多就只看最近的）
STALL_AFTER = 2                 # 連續幾次整理不出來，字幕頁才說「紀要暫時沒有更新」
MAX_ITEMS = 40              # 每一類最多留幾條
MAX_TEXT = 200              # 一條最長
MAX_SUMMARY = 600
LANG_NAME = {"zh": "繁體中文", "en": "English", "id": "Bahasa Indonesia", "vi": "Tiếng Việt", "hi": "हिन्दी",
             "ja": "日本語", "ko": "한국어"}
HEADS = {
    "zh": ("即時紀要", "目前的重點", "談到的主題", "決定的事", "待辦事項"),
    "en": ("Live notes", "Summary so far", "Topics", "Decisions", "To-dos"),
    "id": ("Catatan langsung", "Ringkasan sejauh ini", "Topik", "Keputusan", "Tindak lanjut"),
    "vi": ("Ghi chú trực tiếp", "Tóm tắt đến lúc này", "Chủ đề", "Quyết định", "Việc cần làm"),
    "hi": ("लाइव नोट्स", "अब तक का सार", "विषय", "निर्णय", "करने योग्य काम"),
}
KINDS = ("topics", "decisions", "todos")
_THINK = re.compile(r"<think>[\s\S]*?</think>|<think>[\s\S]*", re.I)


def due(new_lines, since_last):
    """現在該不該整理：新的句子夠多而且離上一次夠久，或很久沒整理了"""
    if new_lines <= 0 or since_last < MIN_GAP:
        return False
    return new_lines >= MIN_NEW or since_last >= MAX_GAP


def _line_text(ln, lang):
    """這一句給大模型看的版本：有紀要語言的版本就用它，沒有就用原文"""
    from . import transcript
    want = transcript.LANG_TAG.get(lang)
    if ln.get("dst_tag") == want and ln.get("dst") and ln["dst"] != "（翻譯失敗）":
        return ln["dst"]
    return ln.get("src") or ln.get("dst") or ""


def prompt(prev, lines, lang="zh", background=""):
    """prev＝目前的紀要（沒有就是空的）；lines＝新的句子（逐字稿的格式，要有 id）"""
    name = LANG_NAME.get(lang, LANG_NAME["zh"])
    body = []
    for ln in list(lines)[-MAX_LINES:]:
        text = " ".join(str(_line_text(ln, lang)).split())[:300]
        if text and ln.get("id") is not None:
            body.append(f"#{ln['id']} [{ln.get('ts') or ''}] {text}")
    old = (prev or {}).get("summary") or "（會議剛開始，還沒有）"
    had = []
    for kind, label in (("decisions", "已經記下的決定"), ("todos", "已經記下的待辦")):
        items = [x.get("text") for x in (prev or {}).get(kind) or [] if x.get("text")]
        if items:
            had.append(label + "：" + "；".join(items[-8:]))
    return (
        "你在幫一場進行中的會議做即時紀要。下面是到目前為止的摘要，和剛剛新增的幾句字幕"
        "（字幕來自語音辨識與機器翻譯，可能有聽錯的字；每一句前面的 #數字 是那一句的編號）。\n"
        f"請用{name}寫，只根據字幕的內容，不要自己補充、不要評論辨識或翻譯的品質。回傳：\n"
        "1. summary：把新的內容併進去以後的摘要（整場到目前為止，三到五句話，最重要的放前面）。\n"
        "2. topics：這幾句新談到的主題（沒有新的主題就是空的），每一條一個短標題。\n"
        "3. decisions：這幾句裡明確決定的事（只是在討論、還沒決定的不算；已經記下的不要重複）。\n"
        "4. todos：這幾句裡有人答應要做、或被交辦的事；who 是負責的人（字幕沒說就留空）。\n"
        "每一條的 at 填最相關那一句的編號（只填數字）。沒有內容的類別回傳空的陣列。\n"
        "只輸出 JSON，不要其他文字，格式：\n"
        '{"summary":"…","topics":[{"title":"…","at":12}],"decisions":[{"text":"…","at":15}],'
        '"todos":[{"text":"…","who":"…","at":18}]}\n\n'
        + (f"會議的背景資料（只用來判斷人名與術語的寫法）：\n{str(background).strip()[:600]}\n\n" if background else "")
        + f"到目前為止的摘要：\n{old}\n"
        + ("\n".join(had) + "\n" if had else "")
        + "\n新增的字幕：\n" + "\n".join(body) + "\n"
    )


def _short(s, n=MAX_TEXT):
    return " ".join(str(s or "").split())[:n]


def _at(v):
    try:
        return int(str(v).lstrip("#"))
    except (TypeError, ValueError):
        return None


def parse(text):
    """大模型的回答 → {"summary", "topics", "decisions", "todos"}；看不懂回 None"""
    s = _THINK.sub("", str(text or ""))
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        data = json.loads(s[a:b + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    out = {"summary": _short(data.get("summary"), MAX_SUMMARY), "topics": [], "decisions": [], "todos": []}
    for kind in KINDS:
        rows = data.get(kind)
        for e in rows if isinstance(rows, list) else []:
            if isinstance(e, str):
                e = {"text": e}
            if not isinstance(e, dict):
                continue
            item = {"text": _short(e.get("text") or e.get("title")), "at": _at(e.get("at"))}
            if kind == "todos" and _short(e.get("who"), 40):
                item["who"] = _short(e.get("who"), 40)
            if item["text"]:
                out[kind].append(item)
    if not out["summary"] and not any(out[k] for k in KINDS):
        return None
    return out


# s2twp 會把本來就是繁體的這幾個詞轉錯（「干擾」→「幹擾」）：原文裡有的話轉完再換回來（和主程式的 _s2twp_safe 同一份）
_S2TWP_PROTECT = ("干擾", "干涉", "干預", "干戈", "干支", "干係", "干犯", "若干", "相干", "干政", "干練", "干雲")
_CC = []                    # [轉換器]；沒有 opencc 時是 [None]


def _s2twp(text):
    """一段文字：簡體 → 台灣繁體（含用語：内存→記憶體）。沒有 opencc、或本來就沒有要轉的字，原樣回傳"""
    if not _CC:
        try:
            from opencc import OpenCC
            _CC.append(OpenCC("s2twp"))
        except Exception:  # noqa: BLE001
            _CC.append(None)
    if _CC[0] is None or not text:
        return text
    out = _CC[0].convert(text)
    for w in _S2TWP_PROTECT:
        if w in text:
            wrong = _CC[0].convert(w)
            if wrong != w:
                out = out.replace(wrong, w)
    return out


def to_traditional(notes):
    """中文的即時紀要：大模型寫的簡體字轉成台灣繁體（parse() 的結果進、同樣的格式出）。
    2026-12-12 用真的金鑰實測 Groq 的 Qwen 3.8 27B：提示寫了「請用繁體中文寫」，回來的摘要後半段還是簡體
    （「以应对八千双订单产能需求」）。會後的會議紀錄主程式本來就會轉，即時紀要以前沒有。
    只在紀要的語言是中文時呼叫（simple_routes 的 notes_tick）；別的語言不動"""
    if not notes:
        return notes
    out = dict(notes)
    out["summary"] = _s2twp(notes.get("summary") or "")
    for kind in KINDS:
        rows = []
        for x in notes.get(kind) or []:
            x = dict(x)
            for k in ("text", "who"):
                if isinstance(x.get(k), str) and x[k]:
                    x[k] = _s2twp(x[k])
            rows.append(x)
        out[kind] = rows
    return out


def merge(prev, new, upto, lang="zh", now=None, valid=None):
    """新的重點接在舊的後面（同樣的文字不重複），摘要換成新的。
    valid＝這次交給大模型的句子編號：at 不在裡面的（大模型亂填）拿掉編號，那一條還是留著"""
    prev = prev or {}
    out = {"summary": new.get("summary") or prev.get("summary") or "", "lang": lang, "upto": upto,
           "t": time.time() if now is None else now}
    for kind in KINDS:
        items = [dict(x) for x in prev.get(kind) or []]
        seen = {x.get("text") for x in items}
        for x in new.get(kind) or []:
            if x["text"] in seen:
                continue
            x = dict(x)
            if valid is not None and x.get("at") not in valid:
                x["at"] = None
            items.append(x)
            seen.add(x["text"])
        out[kind] = items[-MAX_ITEMS:]
    return out


def empty(notes):
    return not notes or (not notes.get("summary") and not any(notes.get(k) for k in KINDS))


def to_text(notes, lang=None):
    """放在逐字稿文字檔最後面的紀要"""
    if empty(notes):
        return ""
    h = HEADS.get(lang or notes.get("lang") or "zh", HEADS["zh"])
    out = ["", "══ " + h[0] + " ══"]
    if notes.get("summary"):
        out += ["", "【" + h[1] + "】", notes["summary"]]
    for kind, head in zip(KINDS, h[2:]):
        rows = notes.get(kind) or []
        if rows:
            out += ["", "【" + head + "】"]
            for x in rows:
                who = f"（{x['who']}）" if x.get("who") else ""
                out.append(f"- {x['text']}{who}")
    return "\n".join(out) + "\n"
