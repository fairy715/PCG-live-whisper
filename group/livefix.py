"""PCG 集團版 r35：開會中改正聽錯的詞——每一句字幕出來後，請大模型參考前後文、會議資料與詞庫檢查有沒有聽錯的詞。

即時字幕是語音辨識出來的：人名、廠區、料號、同音字常常聽錯，而且同一個詞會一路錯下去。
伺服器模式（有大模型）而且 IT 開了這個功能時，主程式（translate_meeting.py 的 _PcgLiveFix）每一句多問大模型一次，
大模型只「提議」要改哪幾個詞，改不改由這裡的規則決定，寧可少改、不要亂改：

  直接改   ① 已經答應過的改法（這一場同仁按過「對」）
           ② 改成的詞是詞庫或這場會議資料裡的詞，而且讀音或拼法相近
           ③ 兩邊都是中文、字數一樣、讀音一樣或幾乎一樣（同音字），大模型有把握
  先問一次  改成的詞像專有名詞（有大寫字母或數字）、讀音或拼法相近、大模型很有把握，但不在詞庫裡：字幕畫面問「是不是 ○○？」，
           答「對」以後這一場都照改，答「不是」就不再問
  不改     其他全部；按過「改回去」或答過「不是」的改法

讀音：中文用 group/data/pinyin.tsv（漢字 → 不含聲調的拼音，來源見 group/data/README.md）；其他語言比拼法。

規則與「新名字先問一次」的做法參考知了 Cicada（https://github.com/wquguru/cicada ，Apache-2.0，© wquguru）的 Correction，
程式與提示是依集團版自己寫的。
"""
import json
import re
import threading
from pathlib import Path

APPLY_AT = 0.6              # 大模型的把握低於這個就不理
ASK_AT = 0.8                # 新的專有名詞：要這麼有把握才問同仁
SOUND_AT = 0.75             # 讀音（拼音字串）相似到這個程度算「相近」
MAX_EDITS = 3               # 一句最多改幾個地方
MAX_TERM = 40
_HAN = re.compile(r"[㐀-鿿豈-﫿]")
_LATIN = re.compile(r"[A-Za-z]")
_THINK = re.compile(r"<think>[\s\S]*?</think>|<think>[\s\S]*", re.I)
_PINYIN = {}
_PINYIN_LOCK = threading.Lock()


def _table():
    with _PINYIN_LOCK:
        if not _PINYIN:
            try:
                p = Path(__file__).with_name("data") / "pinyin.tsv"
                for row in p.read_text(encoding="utf-8").splitlines():
                    ch, _, py = row.partition("\t")
                    if ch and py:
                        _PINYIN[ch] = py.strip().lower()
            except OSError:
                pass
            _PINYIN.setdefault("\0", "")           # 讀不到檔也只試一次
    return _PINYIN


def sound(text):
    """這個詞念起來的樣子：漢字換成拼音、英數字轉小寫、其他丟掉。「蘇卡布米」→ sukabumi，「Sukabumi」→ sukabumi"""
    tb, out = _table(), []
    for ch in str(text or ""):
        if _HAN.match(ch):
            out.append(tb.get(ch, "?"))
        elif ch.isalnum():
            out.append(ch.lower())
    return "".join(out)


def distance(a, b):
    """編輯距離"""
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def similar(a, b):
    """兩個字串有多像（0～1）"""
    if not a or not b:
        return 0.0
    return 1.0 - distance(a, b) / max(len(a), len(b))


def sounds_alike(a, b, at=SOUND_AT):
    sa, sb = sound(a), sound(b)
    return bool(sa) and bool(sb) and "?" not in sa + sb and similar(sa, sb) >= at


def name_shaped(s):
    """像專有名詞：有大寫字母或數字（Sukabumi、PO-12345、IPQC）"""
    return any(c.isupper() or c.isdigit() for c in str(s or "") if c.isascii())


def _han(s):
    return bool(s) and all(_HAN.match(c) for c in s if not c.isspace())


def decide(frm, to, confidence, known=(), accepted=(), refused=()):
    """這個改法要怎麼處理："apply"（直接改）／"ask"（先問同仁）／"drop"（不改）。
    known＝詞庫與這場會議資料裡的詞（小寫）；accepted、refused＝這一場答應過、拒絕過的改法 {(原本, 改成)}（小寫）"""
    frm, to = " ".join(str(frm or "").split()), " ".join(str(to or "").split())
    if not frm or not to or len(frm) > MAX_TERM or len(to) > MAX_TERM or frm.lower() == to.lower():
        return "drop"
    key = (frm.lower(), to.lower())
    if key in refused:
        return "drop"
    if key in accepted:
        return "apply"
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        c = 0.0
    if c < APPLY_AT:
        return "drop"
    if to.lower() in known and (sounds_alike(frm, to) or similar(frm.lower(), to.lower()) >= SOUND_AT):
        return "apply"
    if _han(frm) and _han(to) and len(frm) == len(to) and sounds_alike(frm, to, 0.9):
        return "apply"                              # 同音字
    if _LATIN.search(to) and c >= ASK_AT and name_shaped(to) and sounds_alike(frm, to, SOUND_AT):
        # 不在詞庫裡的專有名詞（布迪 → Budi、Sukabumy → Sukabumi）：很像，但差一個字母也可能是另一個地方、另一個人，先問。
        # 讀音不像的多半是「翻譯」不是聽錯（馬來西亞 → Malaysia）；一般的英文單字（the → then）不是專有名詞：都不問
        return "ask"
    return "drop"


def apply_edits(text, edits):
    """把決定要改的地方換掉（每個改法只換整句裡出現的那幾處；找不到原本的寫法就略過）。
    回傳 (新的句子, 真的換掉的改法)"""
    out, done = str(text or ""), []
    for frm, to in edits:
        if frm and frm in out:
            out = out.replace(frm, to)
            done.append((frm, to))
    return out, done


def prompt(line, before=(), terms=(), topic="", lang=""):
    """給大模型的提示：只要它列出「這一句」裡聽錯的詞，不要改寫句子"""
    ctx = "\n".join(f"- {x}" for x in list(before)[-3:]) or "（沒有）"
    words = "、".join(list(terms)[:60]) or "（沒有）"
    return (
        "你在檢查會議的即時字幕。字幕來自語音辨識，人名、地名、產品名、料號、縮寫和同音字常常聽錯。\n"
        "請只看「這一句」，找出明顯聽錯的詞，回傳要改的地方。規則：\n"
        "1. 只改聽錯的詞（讀音或拼法相近的錯誤），不要潤飾、不要改語氣、不要補字、不要翻譯。\n"
        "2. 「正確的詞」優先用下面「這場會議會出現的詞」裡的寫法；前面幾句只用來判斷意思。\n"
        "3. 沒有把握就不要改。整句沒問題就回傳空的陣列。\n"
        f"4. 一句最多 {MAX_EDITS} 處。from 要和這一句裡的寫法一模一樣。\n"
        "只輸出 JSON，不要其他文字，格式：\n"
        '{"edits":[{"from":"聽到的寫法","to":"正確的詞","confidence":0.0到1.0}]}\n\n'
        + (f"會議主題：{topic}\n" if topic else "")
        + f"這場會議會出現的詞：{words}\n"
        f"前面幾句：\n{ctx}\n\n"
        + (f"這一句（{lang}）：\n" if lang else "這一句：\n") + f"{line}\n"
    )


def parse(text):
    """大模型的回答 → [(原本, 改成, 把握)]；看不懂就是空的"""
    s = _THINK.sub("", str(text or ""))
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        return []
    try:
        data = json.loads(s[a:b + 1])
    except ValueError:
        return []
    out = []
    for e in (data.get("edits") if isinstance(data, dict) else None) or []:
        if not isinstance(e, dict):
            continue
        frm, to = str(e.get("from") or "").strip(), str(e.get("to") or "").strip()
        try:
            c = float(e.get("confidence", 0))
        except (TypeError, ValueError):
            c = 0.0
        if frm and to:
            out.append((frm, to, max(0.0, min(1.0, c))))
        if len(out) >= MAX_EDITS:
            break
    return out
