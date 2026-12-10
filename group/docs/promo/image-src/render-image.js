// 靈咕會議翻譯宣傳圖：把這個資料夾的兩個 HTML 拍成圖片，並確認圖上的 QR Code 掃得出正確網址。
//
// 怎麼重做（在這個資料夾裡）：
//   npm install                 ← 抓字型（Noto Sans TC、Inter、Noto Sans Devanagari）與 QR Code 工具
//   node render-image.js        ← 需要 Playwright 與 Chromium；輸出到 out/
//   再把 out/ 的 PNG 轉成 JPG（品質 90）放到上一層：lingu-promo-zh.jpg、lingu-promo-zh-portrait.jpg
//
// 要改什麼就改哪裡：
//   文字、版面        promo-image.html（橫式 1920×1080）、promo-image-portrait.html（直式 1240×1754，A4 比例）
//   QR Code 的網址    改下面的 URL，再跑一次（qr.svg 會重新產生）。現在指到「最新版發布頁」，出新版不用改
//   靈咕的圖          lingu-hi.png（2048 像素的大圖；程式裡用的小圖在 group/lingu/）
//
// 圖上的印尼文、越南文例句是程式作者寫的，還沒請母語同仁看過。
const fs = require('fs');
const path = require('path');
const QRCode = require('qrcode');
const jsQR = require('jsqr');
const { PNG } = require('pngjs');
const { chromium } = require('playwright');

const URL = 'https://github.com/fairy715/PCG-live-whisper/releases/latest';
const JOBS = [
  ['promo-image.html', 'lingu-promo-zh.png', 1920, 1080],
  ['promo-image-portrait.html', 'lingu-promo-zh-portrait.png', 1240, 1754],
];

(async () => {
  const svg = await QRCode.toString(URL, { type: 'svg', errorCorrectionLevel: 'M', margin: 0, color: { dark: '#0a1330', light: '#ffffff' } });
  fs.writeFileSync(path.join(__dirname, 'qr.svg'), svg);
  const out = path.join(__dirname, 'out');
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  let bad = 0;
  for (const [html, name, w, h] of JOBS) {
    // deviceScaleFactor 2：橫式 3840×2160、直式 2480×3508（A4 300 dpi）
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
    page.on('pageerror', (e) => { bad++; console.log('[頁面錯誤]', e.message); });
    page.on('requestfailed', (r) => { bad++; console.log('[載入失敗]', r.url()); });
    await page.goto('file://' + path.join(__dirname, html));
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(800);
    const file = path.join(out, name);
    await page.screenshot({ path: file });
    await page.close();
    const png = PNG.sync.read(fs.readFileSync(file));
    const hit = jsQR(new Uint8ClampedArray(png.data), png.width, png.height);
    const ok = hit && hit.data === URL;
    if (!ok) bad++;
    console.log(name, png.width + '×' + png.height, ok ? 'QR Code 正常：' + hit.data : 'QR Code 掃不出來或網址不對');
  }
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
