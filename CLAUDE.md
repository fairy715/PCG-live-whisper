# 給 Claude 的固定規則（靈咕會議翻譯）

- 一律用繁體中文回覆使用者。
- **打包（發布 rN）前一定照 [group/RELEASE-CHECKLIST.md](group/RELEASE-CHECKLIST.md) 走一遍：說明該改的就要改**（使用者 2026-11-16 交代）。
- 沒有使用者明確說要打包，不要觸發 release.yml。
- 不要修改 `group/windows/build_bundle.py` 與 `group/windows/requirements-cpu.txt`（改了已安裝的電腦就不能用小更新包）。
- 產品名稱是「靈咕會議翻譯」（Lingu Meeting Translator；吉祥物是靈咕 Lingu，戴耳機的貓頭鷹小精靈，圖在 `group/lingu/`）。使用者 2026-12-09 決定改名，只改畫面上看到的名稱：**安裝檔與更新檔的檔名（`PCG-…`）、AppId、安裝資料夾、GitHub 專案名稱都不改**（改了已安裝的電腦收不到更新）。
- 版本號：r39（`2026.12.9.r39`）是最後一個「年.月.日.rN」的版本；使用者 2026-12-09 決定**下一版叫 `0.9.0`**，之後用「主.次.修」（次＝有新功能、修＝只修問題；實機確認完、可以長期交給同仁用了才出 `1.0.0`，由使用者決定）。r39 的更新檢查已經認得兩種寫法（`group/updater.py`），打包流程 2026-12-10 已經改好：觸發 `release.yml` 時在 `version` 填版本號，`group/whats-new.json` 的 `release` 寫同一個版本號（做法在 `group/RELEASE-CHECKLIST.md`）。r38 以前的電腦認不得新的版本號、看不到更新提示：發布說明範本（`group/windows/release-notes.md`）有提醒，要留著。
- 原作者 jt-live-whisper 的程式盡量不動；集團版的修改集中在 `group/`，必要時在原檔加最小的掛鉤並註明「集團版」。
