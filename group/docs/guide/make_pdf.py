"""圖解版教學轉成 PDF（給同仁印出來或用 WhatsApp、email 傳）。

    pip install markdown
    python3 group/docs/guide/make_pdf.py group/PANDUAN-BERGAMBAR-id.md group/docs/guide/PANDUAN-BERGAMBAR-id.pdf

Markdown 先轉成網頁，再用 Playwright 的 Chromium 印成 A4 PDF（node 要裝得到 playwright）。
圖片路徑照 Markdown 裡寫的（相對於 .md 所在的資料夾）；頁內連結的錨點跟 GitHub 的寫法一樣。
"""
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

CSS = """
@page { size: A4; margin: 16mm 14mm 18mm 14mm; }
body { font-family: "Inter", "Segoe UI", "Noto Sans", "DejaVu Sans", "WenQuanYi Zen Hei", sans-serif;
       font-size: 10.5pt; line-height: 1.5; color: #1f2328; }
h1 { font-size: 20pt; margin: 0 0 6pt; color: #1a56db; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; padding-bottom: 3pt; border-bottom: 2px solid #1a56db; break-before: page; }
h2:first-of-type { break-before: auto; }
h3 { font-size: 12pt; margin: 14pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
img { display: block; max-width: 100%; max-height: 150mm; margin: 6pt auto 10pt; border: 1px solid #d0d7de;
      border-radius: 6px; break-inside: avoid; }
img[src*="/pasang-"] { max-width: 62%; }  /* 安裝精靈的小視窗：一頁放兩張 */
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; break-inside: avoid; font-size: 9.5pt; }
th, td { border: 1px solid #d0d7de; padding: 4pt 6pt; text-align: left; vertical-align: top; }
th { background: #f0f4fa; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 9pt; background: #f3f4f6; padding: 0 3px; border-radius: 3px; }
a { color: #1a56db; text-decoration: none; }
hr { display: none; }
"""


def slug(text, sep):
    """GitHub 的錨點：小寫、拿掉標點、空白換成 -（連續的 - 不合併）"""
    text = re.sub(r"<[^>]+>", "", html.unescape(text)).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def main(src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->\n?", "", text, flags=re.S)
    body = markdown.markdown(text, extensions=["tables", "toc"], extension_configs={"toc": {"slugify": slug}})
    title = re.search(r"^# (.+)$", text, re.M).group(1)
    page = (f'<!doctype html><html lang="id"><head><meta charset="utf-8"><base href="{src.parent.as_uri()}/">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>{body}</body></html>")
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / "guide.html"
        h.write_text(page, encoding="utf-8")
        js = """
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto(process.argv[1]);await p.waitForLoadState('networkidle');
const bad=await p.evaluate(()=>[...document.images].filter(i=>!i.naturalWidth).map(i=>i.getAttribute('src')));
if(bad.length){console.error('讀不到的圖片：'+bad.join(', '));process.exit(1)}
await p.pdf({path:process.argv[2],format:'A4',printBackground:true,preferCSSPageSize:true,displayHeaderFooter:true,
  headerTemplate:'<span></span>',
  footerTemplate:'<div style="font-size:8px;color:#888;width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>'});
await b.close()})().catch(e=>{console.error(e);process.exit(1)});
"""
        subprocess.run(["node", "-e", js, h.as_uri(), str(dst)], check=True)
    print(f"{dst}（{dst.stat().st_size // 1024} KB）")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("用法：python3 make_pdf.py <圖解版.md> <輸出.pdf>")
    main(sys.argv[1], sys.argv[2])
