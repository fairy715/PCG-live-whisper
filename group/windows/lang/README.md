# 安裝畫面的語言檔

安裝程式（`../PCG-Setup.iss`）的精靈畫面用這四個檔案顯示繁體中文、印尼文、越南文、印地語；英文用 Inno Setup 內建的。

r34 以前是打包時才從網路下載，其中兩個檔案在來源那邊換了位置（繁體中文改放正式語言的資料夾、印地語的副檔名是 `.islu`），
下載不到就被略過，安裝畫面少了繁體中文和印地語。r35 起直接放在這裡，打包不再靠網路；少一個檔案打包就會失敗。

| 檔案 | 來源（jrsoftware/issrc，main 分支，2026-11-29 取得） |
|---|---|
| `ChineseTraditional.isl` | `Files/Languages/ChineseTraditional.isl` |
| `Indonesian.isl` | `Files/Languages/Unofficial/Indonesian.isl` |
| `Vietnamese.isl` | `Files/Languages/Unofficial/Vietnamese.isl` |
| `Hindi.isl` | `Files/Languages/Unofficial/Hindi.islu`（改了檔名） |

和來源不同的地方只有兩個：每個檔案開頭加了 UTF-8 的 BOM（不管 Inno Setup 哪一版都會當成 UTF-8 讀，不會變亂碼）、
印地語的檔名從 `.islu` 改成 `.isl`。翻譯的內容沒有改。印地語那一份比較舊：用 Inno Setup 6.7.1 編譯時有 66 句沒有翻譯、會顯示英文（主要是下載、解壓縮、權限這類少見的訊息），常見的「下一步、安裝、完成」是印地語。

這些檔案是 Inno Setup 的一部分，Copyright (C) 1997-2026 Jordan Russell、Portions Copyright (C) 2000-2026 Martijn Laan，
各語言的譯者列在檔案開頭；依 Inno Setup License 散布：https://jrsoftware.org/files/is/license.txt

要更新：從上面的位置重新下載、照樣加上 BOM，再跑 `python3 -m unittest group/tests/test_bundle_ci.py`。
