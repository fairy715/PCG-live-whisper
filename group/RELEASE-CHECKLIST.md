# 發布檢查清單（每次打包都要做）

使用者 2026-11-16 交代：**每次打包，說明該改的就要改**。打包前照這份清單走一遍，沒做完不要觸發 release.yml。

**版本號**（使用者 2026-12-09 決定，0.9.0 起）：「主.次.修」，例如 `0.9.1`。有新功能加「次」（`0.10.0`）、只修問題加「修」（`0.9.1`）；`1.0.0` 由使用者決定什麼時候出（實機確認完、可以長期交給同仁用）。r39（`2026.12.9.r39`）是最後一個「年.月.日.rN」的版本。

## 1. 先確認要發布的內容
- `git log v<上一版>..origin/main`：列出這次包含的每一項變更（含原作者合併）
- 等推上 main 的那次「Windows 安裝程式」CI 通過再打包（推新 commit 會取消正在跑的 CI）

## 2. 說明文件（該改的都要改）
| 檔案 | 要做的事 |
|---|---|
| `group/whats-new.json` | `release` 改成這次的版本號（例如 `0.9.1`）；zh／en／id／vi／hi 各 1～5 點，一點一句、240 字以內（發布流程只在 release 相符時才附上） |
| `README.md` 版本紀錄 | 新增一列 `| **版本號** | 日期 | 主要更新 |` |
| `README.md` 功能表 | 「給同仁」「給 IT」裡跟這次變更有關的列要一起改（例如 CPU、安全、自動測試） |
| `README.md` 截圖 | 畫面有變（含頁面最下方的版本號）就用這一版重拍 `group/docs/images/` 的截圖 |
| IT 必讀（4 種語言） | `group/INSTALL.md`、`group/IT-GUIDE-en.md`、`-id.md`、`-vi.md`：設定、環境變數、行為改變 |
| 使用情境（4 種語言） | `group/使用情境.md`、`group/USE-CASES-en.md`、`-id.md`、`-vi.md`：同仁操作方式有變時 |
| 安裝說明（4 種語言） | `group/安裝說明.md`、`group/INSTALL-GUIDE-*.md`：安裝或更新步驟有變時 |
| `SECURITY.md` | 跟安全有關的變更、原作者新的安全公告 |
| 廣告影片 | `group/docs/promo/`（3D 立體版：`promo-3d.html`＋`render-webgl.js`，筆電螢幕上貼的是 `ui-*.png`；檔名 `Lingu-ad-*.mp4`）：同仁頁面的畫面有變時重拍 `ui-*.png` 並重新產生影片（先逐像素比對，沒變就不用）。這一版有同仁看得到的新功能、但不在廣告拍到的畫面裡時，問使用者要不要加一段（r24 的聲音測試就是這樣加的）；影片長度變了要一起改 README 的秒數與封面右下角的時間 |
| 宣傳圖片 | `group/docs/promo/lingu-promo-zh.jpg`（橫式）、`lingu-promo-zh-portrait.jpg`（直式），原始檔在 `group/docs/promo/image-src/`（`render-image.js` 開頭有做法）。圖上的 QR Code 指到「最新版發布頁」，出新版不用重做；產品名稱、標語、三個賣點、支援的語言或下載網址有變時才重做，重做後確認 README 最上面與「宣傳圖片」那一段顯示的是新圖 |

## 3. 檢查
- `python3 -m unittest discover -s group/tests`
- `node group/tests/check_i18n.js`
- 介面文字有改時：用最長的語言（印尼文、越南文）截圖看一次，按鈕和卡片不要被撐成很多行（r29 紅隊審查的建議）
- `python3 group/windows/whats_new_prep.py <版本> <輸出>`：確認新功能說明會被附上

## 4. 打包與驗證
- 觸發 `release.yml`（`version=<這次的版本號>`、`models=small`）。版本號要等於 whats-new.json 的 `release`；流程一開始會檢查寫法、有沒有發布過、有沒有比上一版新，不對就停
- 發布說明範本 `group/windows/release-notes.md` 裡「還在用 r38 或更舊版本的電腦」那一段要留著：那些電腦認不得新的版本號，看不到更新提示
- 發布後確認：發布頁有完整安裝檔、小更新包、`.sha256`、`whats-new.json`；記錄裡自我檢查全部通過、小更新包與共用資料夾一鍵更新「全部完成」
- 看記錄裡「離 2 GB 上限還有 N MB」（GitHub 單檔上限 2 GB，超過會發布失敗）：少於 25 MB 會出現警告，要告訴使用者並先減少安裝檔的內容。`group/docs`（宣傳影片、截圖）已經不放進安裝檔（`PCG-Setup.iss` 的 Excludes）；新增只給 GitHub 看的大檔案也要放在被排除的資料夾。同一段記錄裡資源包各資料夾的大小也看一下：`hf_cache`（語音辨識模型 small）應該是 460 MB 左右，變成 925 MB 就是模型又被放了兩份（2026-12-13 查到的原因與處理寫在 `group/windows/bundle_ci.py` 開頭）
- 告訴使用者：這版內容、CI 驗證到哪裡、哪些要在實機測
