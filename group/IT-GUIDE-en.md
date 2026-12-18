# PCG group edition: architecture and installation (for IT)

[中文](INSTALL.md) · [English](IT-GUIDE-en.md) · [Bahasa Indonesia](IT-GUIDE-id.md) · [Tiếng Việt](IT-GUIDE-vi.md)

<!-- When you change this guide, update all four languages (INSTALL.md, IT-GUIDE-en.md, IT-GUIDE-id.md, IT-GUIDE-vi.md). -->

## Architecture

```
                         ┌──────────────── Company network ─────────────┐
                         │                                              │
  Staff computers (browser) │  ① Application server (Linux, no GPU)      │
  ───────────────────    │   ─────────────────────────────              │
  http://app-server:19781/simple ─→  WebUI (incl. simple page /simple)  │
  upload recording → download minutes │ job queue: one at a time, rest wait │
                         │   storage: recordings/, outputs logs/        │
                         │        │ speech recognition  │ translation/summary │
                         │        ▼                     ▼              │
                         │   ② GPU host (Ubuntu + NVIDIA)               │
                         │   ─────────────────────────────              │
                         │   GPU speech recognition service (port 8978) │
                         │   Ollama LLM (port 11434)                    │
                         │     translation gemma4:26b, summary qwen3.8:27b │
                         │        ▲                     ▲              │
  ③ Staff computers that need live subtitles ──┘─────────┘              │
  (each installs on Windows/Mac)                                        │
  captures the sound played on that PC → http://localhost:19781/simple  │
                         └──────────────────────────────────────────────┘
```

| Role | What it does | Recommended hardware |
|---|---|---|
| ① Application server | Web pages, job queue, stores recordings and minutes | Linux (Ubuntu 22.04 / Debian 12 or newer), 2 vCPU, 4 GB RAM, disk according to recording volume (one hour of m4a is about 30–60 MB) |
| ② GPU host | Speech recognition, translation, summaries (the heavy part) | NVIDIA DGX Spark, or RTX 4090/5090 (24 GB VRAM or more) + 64 GB RAM; runs recognition and the LLM at the same time |
| ③ Staff computers | Only people who need **live subtitles** install it | Windows 10/11 or Mac; recognition and translation go to ②, so an ordinary office PC is enough |

- **Local mode and internal servers: audio and text never leave the company network.** With the group's Open WebUI, text goes to the models behind it (confirm luna/deepseek are inside the group); with "External AI service" it leaves the company (see "Server mode: three ways to connect an LLM" below)
- ① and ② can be the same machine, but the original author recommends separating them: while the GPU host runs the LLM, the web pages and file handling are more stable on another machine
- Live subtitles must run on ③ itself: they capture **the sound played on that computer** (Teams, Zoom), which a server cannot get

## Before you install

1. **Do not use the original author's one-line install commands** (`curl … jasoncheng7115 … | bash`, `irm … | iex`): they install the original version, without the new languages and the simple page
2. **Do not update with `./install.sh --upgrade`**: it downloads the original version and overwrites the group edition (the group edition blocks this and tells you to use git pull)
3. The repository may be private: downloading needs GitHub access (an account, or ask the administrator for a read-only deploy key)

## ② GPU host

1. Install the NVIDIA driver and CUDA (`nvidia-smi` shows the card)
2. Install Ollama and download the models:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull gemma4:26b       # translation
   ollama pull qwen3.8:27b      # summaries, transcript correction
   ```
   Make it reachable on the LAN: add `OLLAMA_HOST=0.0.0.0` to Ollama's systemd settings, and open the firewall only to ① and the staff computers' subnets
3. The GPU speech recognition service **does not need a manual install**: at the end of installing ①, you are asked about a GPU server; enter the host address and it is installed automatically over SSH

## ① Application server

```bash
# 1. Download the group edition (as a normal user, not root)
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper

# 2. Install as a server (the WebUI runs as the systemd service jt-live-whisper-webui)
bash install.sh --server
```

During installation:
- `sudo apt` adds system packages such as ffmpeg
- **The "admin password" and "read-only password" are printed once: write them down right away**
- At the end you are asked for a GPU server: enter ②'s address and the GPU speech recognition service is installed over SSH
- LLM server: set ②'s Ollama address in the WebUI (`http://app-server:19781`, with the admin password), or write it as `llm_host` in `config.json`

### IT settings page (no config file editing)

Open the IT settings page **on the computer you want to configure** ("IT settings" at the bottom of the simple page; switch between 繁體中文, English and Bahasa Indonesia at the top right):

- Staff computers (installed with the offline installer): `http://localhost:19781/simple/admin`
- Application server: `http://app-server:19781/simple/admin`

1. **First use**: open it on that computer and set an IT password (at least 6 characters). It is required every time after that, also locally
2. **Mode**: local mode (CPU, M2M100 translation, no AI minutes) / server mode (an LLM server translates and writes AI minutes; GPU server optional)
3. **Server addresses**: enter the LLM server URL (required) and the GPU server (optional) → click "Test connection" → the models on the server are listed for you to choose.
   Without a GPU server, speech recognition stays on this computer (using the "local recognition model"); only translation and minutes go to the LLM
4. **Staff password**: required when connecting from another computer (not locally)
5. Click "Save": it takes effect the next time subtitles or a recording start; no restart needed

Settings are stored in the same `config.json` (passwords are hashed), in the same format as the original program.

### One-click update

"Updates" on the IT settings page:

- **Check for new versions** (on by default): when a new small update exists, staff see "New version" and "Update now" at the top of their page
  - **Version numbers (from 0.9.0)**: now major.minor.patch (for example `0.9.0`); r39 (`2026.12.9.r39`) was the last "year.month.day.rN" version. **Computers on r38 or older do not understand the new numbers and are not offered 0.9.0 or later** (from GitHub or the shared folder): update them to [r39](https://github.com/fairy715/PCG-live-whisper/releases/tag/v2026.12.9.r39) first, or hand out the small update to be double-clicked (packages have not changed, so it installs on r38 and older too); for mass deployment use `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`. Computers on r39 update with one click as usual.
- **Who can update**: staff themselves (default) / IT only (IT password required)
- **Update sources**:
  1. **Company shared folder** (optional, e.g. `\\fileserver\PCG\update`): put `PCG-Update-<version>.exe` and the `.sha256` file with the same name from the release page there. Computers without internet that can reach the company network can also update with one click
  2. **GitHub release page**: used automatically by computers with internet (not usable once the repository is private; use the shared folder then)
- After clicking update: download (or copy from the shared folder) → check the file fingerprint, delete and do not install if it does not match → close the app → install → self-check → reopen automatically; the open page reloads by itself
  - **Installs in the background (from the next version)**: no installer window and no message boxes. Staff only see the app close briefly and the page say "Updating"; the page reloads by itself when done. If the update fails, the page shows the reason right away (the "[錯誤]" line written to `update.log` during this update) and asks staff to click "Report a problem" and give the file to IT. Computers on 0.11.1 or older also update in the background when they move to this version: the old version starts the update with a progress window, and the new update file restarts itself in the background and writes "改在背景安裝" (switched to background install) to `update.log`
  - **From 0.11.1, an update also removes an extra copy of the speech model**: full installers up to 0.11.0 contained the same Whisper model twice (`hf_cache\blobs` in the install folder is the extra copy, about 460 MB; the app reads the one under `hf_cache\models--…\snapshots`). The small update and the new full installer both delete the extra copy, then run the self-check. It is deleted only when it is certainly a duplicate (nothing in the folder links to it and the other copy has the same size); otherwise, or when it cannot be deleted, one line is written to `update.log` and the update continues. This also brings the full installer down from 2.0 GB to about 1.6 GB
- No update while live subtitles or a recording are running; versions that need the full installer only show "ask IT"
- Log: `group_data\update.log`; downloaded files: `group_data\updates\`
- **`.sha256` fingerprint file**: every small update has a `.sha256` file with the same name, containing the exe's SHA-256 fingerprint (one line, 64 characters)
  - Shared folder: put the `.exe` and `.sha256` together; the fingerprint is checked before installing and the update is refused if it does not match; without a `.sha256` it still installs, but unchecked
  - GitHub: this file is not needed; the app reads the fingerprint of the release asset directly, and does not install when there is none
  - Manual check (PowerShell): `Get-FileHash .\PCG-Update-<version>.exe -Algorithm SHA256`; the file is intact when the hash equals the content of the `.sha256` (case does not matter)
- **What's-new window** (updates after r19): when staff open the page, a "New version" window lists what this version adds, with "Update now" or "Later"; "Later" keeps the update notice at the top of the page as before and the window does not pop up again until the page is opened next time. In the shared folder you can also put `PCG-Update-<version>.whats-new.json` (the release page has `whats-new.json`; just rename it); without it only the version number is shown

### Server mode: three ways to connect an LLM

"Server type" on the IT settings page:

| Type | When to use | URL | API key |
|---|---|---|---|
| Group Open WebUI | Now (luna, deepseek) | The Open WebUI address you open in a browser | Required |
| Internal server | Once an RTX Spark / DGX Spark arrives, or your own Ollama, vLLM | `host:11434` | Usually not needed |
| Company AI gateway (r37) | An internal OpenAI-compatible gateway such as LiteLLM; for the group gateway use "One-click setup" at the top | The gateway address up to `/v1` | Required |
| External AI service | OpenAI, DeepSeek, Google Gemini, OpenRouter, Groq, etc. | Click a button to fill in the base URL | Required |

The GPU server (speech recognition) is separate from the LLM; any combination works, e.g. the LLM on the group's Open WebUI and recognition on your own RTX Spark.
If a GPU server is set but unreachable at the moment, recognition falls back to a small model on the staff computer, so nothing hangs.

#### Group Open WebUI (luna, deepseek)

1. Create an API key in Open WebUI: log in → avatar at top right → Settings → Account → API keys → Create
   (No such option: ask the group's AI administrator to allow API Keys under "Admin settings → User permissions")
2. IT settings page: mode "Server mode", type "Group Open WebUI", enter the URL (e.g. `https://ai.company-domain`), paste the key
3. Click "Test connection" and choose from the list: **translation: luna** (fast, no delay for live subtitles), **minutes: deepseek** (reasoning model, slow but thorough)
4. Without a GPU server, leave the GPU fields empty: recognition runs on the staff computer's CPU (small model)

Note: keys are **personal** and usage is billed to the owner; a dedicated account is recommended. Staff computers must be able to reach the Open WebUI address.

#### Internal server (RTX Spark, DGX Spark)

Once it arrives, one machine can serve as both "LLM" and "GPU speech recognition":

- **LLM**: install Ollama on the Spark, download the models and make it reachable on the LAN (`OLLAMA_HOST=0.0.0.0`). On the IT settings page choose type "Internal server" and enter `Spark-IP:11434`
- **GPU speech recognition**: the Spark runs the original author's GPU recognition service (`remote_whisper_server.py`, supports the aarch64 DGX Spark).
  Enter `Spark-IP` and port `8978` under "GPU server" on the IT settings page
  - DGX Spark (DGX OS / Ubuntu): run `bash install.sh` from a Linux machine or Mac; when asked for a GPU server, enter the Spark's address; it is installed over SSH and set to start at boot
  - RTX Spark laptop (Windows on Arm): the recognition service only exists for Linux and has to be installed in WSL2; **test it when it arrives**
- Staff computers reach the GPU service **by URL only**; they neither need nor use SSH (the service runs under systemd on the Spark)
- An LLM without GPU recognition also works: translation and minutes still work

#### External AI services (OpenAI, DeepSeek, Gemini…)

- **Meeting content leaves the company** and is billed by usage: first confirm this meets the company's data rules; use Open WebUI or an internal server for confidential meetings
- Apply for the key with a company account and set a monthly usage limit on the service's website
- Choose type "External AI service" → click OpenAI / DeepSeek / Google Gemini / OpenRouter / Groq to fill in the URL → paste the key → Test connection → choose models
- Other OpenAI-compatible services work too: enter the base URL from their documentation (usually ending in `/v1`). Azure OpenAI is not supported (different authentication); use OpenRouter or a LiteLLM proxy instead
- **Up to r39, choosing Groq as the LLM does not work (fixed in 0.9.0)**: the program called the LLM without a User-Agent, and Groq answers every such request with HTTP 403 (error code: 1010), including "Test connection". Groq as the speech recognition API is not affected

##### Usage limits and "Translate subtitles with" (0.9.0)

Outside services limit how much you can use per minute, and free plans are especially low. The LLM block on the IT settings page has a new option, "Translate subtitles with":

| Option | Subtitle and transcript translation | Minutes, live notes, AI explanations | When to choose |
|---|---|---|---|
| The LLM (default) | LLM | LLM | Internal servers, the group Open WebUI, paid outside services |
| This computer's translation model | This computer (M2M100, same as local mode) | LLM | Free plans of outside services: use them for minutes only |

- With "The LLM", when the usage limit is reached (HTTP 429): the blocked subtitle sentence, and the period the server asks you to wait (at least 2 seconds, at most 10 minutes, 20 seconds if it does not say), are translated on this computer automatically, then it goes back to the LLM. Minutes, live notes and AI explanations wait and resend instead (up to 6 times). If this computer has no translation model, blocked sentences still show "translation failed"
- With "This computer's translation model": live notes use the "Minutes model" (or the "Translation model" if that is blank); the "Translation model" field is then used only by AI explanations and misheard-word correction
- Text is still sent to the LLM (notes and minutes), so the "where data goes" display does not change
- Config field: `pcg_simple.translate_engine` (`local` = this computer; missing = the LLM)
- Tested on 2026-12-10 against a simulated server (including 429); the fallback to local translation has not yet been tried in a real meeting with a real key

**Using the free Groq GPT OSS 120B for minutes only**: mode "Server mode" → type "External AI service" → click Groq → paste the key → Test connection → "Translate subtitles with": "This computer's translation model" → "Minutes model": `openai/gpt-oss-120b` (set the "Translation model" to `openai/gpt-oss-120b` as well; **do not use `openai/gpt-oss-20b`**, see the measurements below) → Save.

**Measured (2026-12-10, Groq free plan, `group/bench_llm.py`, [full results in Chinese](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md))**: GPT OSS 120B translated all 12 sentences in each of 10 directions at 0.6–0.8 seconds per sentence; on review 6 sentences were clearly wrong (for example Chinese→Vietnamese turned "next Wednesday" into Tuesday). Live notes had the right format 4 times out of 4, and the minutes found all 9 items planted in the transcript. The free plan allows 8,000 tokens per minute and 1,000 requests per day, and one translated sentence uses about 820 tokens: about 9 sentences a minute, not enough for live subtitles, but fine for minutes (about 6 requests per meeting). The sentences were written by the program's author, not by native speakers.

**GPT OSS 20B is not recommended (same day, same test set, [full results in Chinese](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md))**: on the free plan its limit is the same as 120B (8,000 tokens per minute), so switching to it does not make rate limiting less likely. 9 translated sentences were clearly wrong (6 for 120B). The post-meeting minutes were run twice and both times found only 2 of the 9 planted items, with decisions and action items completely empty. The cause: the model spent its whole output allowance on thinking and wrote no answer (the server reported `finish_reason: length` with empty content); 2 of 8 live-notes requests failed as well. Up to r39 the product does not warn about this: you simply get very thin minutes. **From 0.9.0 it does**: the minutes start with "⚠ 這份會議紀錄可能不完整" (these minutes may be incomplete: the model did not finish N of its answers), and when live notes fail twice in a row the notes panel on the subtitle page says "Live notes have not updated for a few minutes" (a single failure is not reported, because the next round picks up those sentences). If you see either warning, switch to another model.

**The translation models on this computer are much worse than a large model (measured 2026-12-12, same sentences, [full result](docs/bench/mt-local-m2m100-madlad-2026-12-12.md))**: large models made about 6 clear errors in 120 sentences. The built-in M2M100 made clear errors in about 35 of the 48 sentences between Indonesian/Vietnamese and Chinese (yield became "interest rate", mold became "print"), at 0.8–1.4 s per sentence. The MADLAD-400 pack made fewer errors (about 26) but **added content that is not in the source** in about 10 of 48 sentences, and is three times slower (2.6–4.4 s). Use "this computer's translation model" only to get the gist; use a large model for important meetings. Error counts were judged by the developer, not by native speakers. To rerun: GitHub → Actions → "本機翻譯模型比較".

**Do not use Gemma 26B through Google's API for translation (measured 2026-12-12, free-tier key, [full result](docs/bench/llm-gemma-4-26b-google-2026-12-12.md))**: `gemma-4-26b-a4b-it` is the upstream author's default translation model (run on their own GPU server with thinking turned off). On Google's API none of 120 translations was usable (96 returned HTTP 503 or timed out; the rest returned the model's reasoning), and live notes failed 4 times out of 4; only post-meeting minutes worked (all 9 planted items found, 87 s). With Google, use `gemini-3.5-flash-lite` for translation.

**Groq's `qwen/qwen3.8-27b` is a good choice for minutes (measured 2026-12-12 on the Groq free plan with the same transcript, [full results in Chinese](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md))**: the post-meeting minutes found all 9 planted items and were the most complete of any model tested so far (9 events, 7 action items); it is the same model the original author chose as the default minutes model (`qwen3.8:27b`). The free plan allows 7,000 input tokens and 1,000 output tokens a minute and 1,000 requests a day: a 7-minute transcript took 132 seconds (8 requests were rate limited; the program waits and retries), so a one-hour meeting would take an estimated ten-plus minutes (not measured). **Do not use it to translate subtitles**: 4 of 24 Indonesian↔Chinese sentences were clearly wrong (purchase order number became "sales order number", yield became "production rate", a stray `Keriterjemahan:` in front of a translation), and 1,000 output tokens a minute cannot keep up. **Up to 0.10.1, Chinese live notes come back partly in Simplified Chinese**: the program has always converted Simplified to Traditional in post-meeting minutes, and live notes get the same conversion from 0.11.0 (Chinese notes are always converted to Taiwan Traditional; other languages are left alone); when "Translate subtitles with" is set to this computer's translation model, live notes use the minutes model, so up to 0.10.1 choosing Qwen there shows this. Set it up as in the GPT OSS 120B paragraph above, with `qwen/qwen3.8-27b` as the minutes model.

**With Google Gemini, use `gemini-3.5-flash-lite`: from 0.10.1, clicking the "Google Gemini" button fills in both the translation model and the minutes model (up to 0.10.0 you type it yourself) (measured 2026-12-12 with a free-plan key and the same sentences, [full results in Chinese](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md))**: all 12 sentences in each of 10 directions were translated with no rate limiting, 0.5–0.6 seconds per sentence; on review 6 sentences were clearly wrong ("yield" became output, achievement rate or efficiency in 3 of them; one Vietnamese→Indonesian sentence came back with its words run together). Mold, dates and order numbers were all right. On the same day `gemini-3.1-flash-lite` timed out on 5 sentences; `gemini-3.5-flash`, `gemini-3.8-flash` and `gemini-4-hydrogen` took 7–17 seconds or more per sentence on the free plan and also timed out, which is too slow for live subtitles (the free plan allows about 20 requests a day for these, so only 12 sentences each were tested; speed on a paid plan was not measured). The free allowance for Flash-Lite is 15 requests a minute (on 2026-12-12 we kept sending until Google refused, and its refusal message says so; the daily limit was not measured, third parties report 500). `gemini-3.5-flash` and `gemini-3.8-flash` can be used for free, but Google's refusal message states **5 requests a minute and 20 a day** (usage of `gemini-3.5-flash` is counted under `gemini-3.6-flash`; for `gemini-3.8-flash`, 13 of that day's 16 requests were server errors and still counted towards the 20): not enough for a meeting, so use a paid plan for real meetings; content sent on the free plan may be used by Google to improve its products. **Minutes and live notes were tested too**: live notes came back in the right format 4 times out of 4 (1.0–1.4 seconds each); post-meeting minutes were run 5 times, found all 9 planted items every time, and took 5–6 seconds each. In the first two runs the JSON it returned for the summary was broken (once the closing `}` was missing, once a few stray characters followed the closing quote), and up to 0.10.0 the summary section then shows `{"summary":"…` as is; from 0.10.1 the program reads it back correctly, and 3 runs in a row after the fix were fine. `gemini-3.5-flash` writes slightly fuller minutes (about a minute per meeting), so on a paid plan you can set the minutes model to it. Google returns model names with a `models/` prefix; from 0.10.1 the list drops it (both `gemini-3.5-flash-lite` and `models/gemini-3.5-flash-lite` work).

Config fields (for troubleshooting): `llm_url`, `llm_api_key`, `llm_api_style` (`openwebui` / `openai` / missing = internal, auto-detected), `remote_whisper.host`.

We also recommend limiting source IPs (company subnets only) under "Security settings" in the full WebUI.

**Staff URL: `http://app-server:19781/simple`** (the full WebUI is at `/`, for IT)

### Getting external API keys (Google, Groq)

Setups such as "Everything on Google" and "Google + Groq" (next section) need keys. Keys should be requested by IT or a person the company appoints, with a **company account**, not a personal one (usage and billing are recorded under the account owner; if that person leaves, the key goes with them). Illustrated guide in Indonesian: [PANDUAN-IT-BERGAMBAR-id.md](PANDUAN-IT-BERGAMBAR-id.md).

**Check first**

- **What leaves the company**: with Google's speech recognition API, the meeting **audio** goes to Google; the LLM receives subtitle text, transcripts and the content of the minutes. "Where data goes" at the top of the IT settings page lists it, and the staff page shows an orange notice.
- **Whether the company's data rules allow it**. For confidential meetings use the group Open WebUI, the company's own GPU server, or turn the external API off.
- **Free vs paid**:
  - Free-plan limits are very low and cannot carry a meeting; they are for trials only. Measured in 2026-12: Google `gemini-3.5-flash-lite` 15 requests per minute; `gemini-3.5-transcribe` 3 per minute and 25 per day; Groq 1,000 requests per day and 1,000 output tokens per minute.
  - Content sent on Google's free plan may be used by Google to improve its products; use a paid key for real meetings.
  - How Groq handles the data sent to it: read Groq's terms of service and privacy policy before applying (this guide has not checked them).
- **Who pays and the monthly limit**: both services can have a monthly spending limit (steps below).

**Google (Gemini API)**

1. Sign in to Google AI Studio with the company Google account: <https://aistudio.google.com/apikey>
2. Click "**Create API key**", give it a name and choose a Google Cloud project. If there is no project, create one from the same drop-down. On first use, AI Studio may already have created a project and key automatically.
3. Copy the key (it starts with `AIza`).
4. **Switch to paid**: on the API keys or Projects page, click "**Set up billing**" next to the project, then link or create a Cloud Billing account and add a payment method. Once linked, the upgrade is automatic and usually takes effect immediately. If you are asked to add a prepaid balance, follow the on-screen steps.
5. **Monthly limit**: the "**Spend**" page in AI Studio → "**Monthly spend cap**" → "**Edit spend cap**". You need the editor, owner or admin role on the project. Google marks this feature as experimental, and billing lags by about 10 minutes, so the cap can be slightly exceeded; set it a little below the budget.
6. As the setup's hint says, paste the same key in two places: the LLM "API key" and the speech recognition API key.

**Groq**

1. Sign in to <https://console.groq.com> with a company account.
2. Choose "**API Keys**" → "**Create API Key**" → name it, and **copy it right away** (it starts with `gsk_`; the full key may not be shown again, and you would have to create a new one).
3. **Switch to paid (Developer)**: Settings → **Billing**, add a payment method.
4. **Monthly limit**: Settings → Billing → **Limits**, enter an amount per month (paid accounts only). Usage is recorded with a delay of about 10–15 minutes, so the limit can be slightly exceeded. Once it is reached Groq rejects further requests: minutes are not produced, and speech recognition falls back to this computer.
5. Current limits: <https://console.groq.com/settings/limits>
6. "Google + Groq": paste the Groq key under "Use a separate LLM for minutes"; "Minutes only: Groq": paste it in the LLM "API key".

The button names above were written on 2026-12-15 from Google's billing documentation ([Billing](https://aistudio.google.com/docs/billing)) and third-party summaries for Groq; the steps have not been tried end to end. Both services change their screens often; the official documentation takes precedence.

**Keeping keys safe**

- Do not send keys by email, chat apps or Teams, and do not write them in shared documents or GitHub. IT pastes them directly into each computer's settings page.
- The key is stored in that computer's `config.json`. The settings page only shows "API key: set", staff cannot see it, and the "Report a problem" diagnostic file masks it.
- Keys cannot be built into the installer (the installer is public), so IT pastes them once on each computer.
- If one key is used on many computers, usage and limits are counted together for the whole account. To keep them separate, get one key per factory.
- **Key leaked or the owner leaves**: delete that key in AI Studio or Groq, create a new one, and paste it again on every computer.
- When you switch to another service (a different host), the settings page ticks "Delete the saved API key" automatically, so the old key is not sent to the new service.

### Setups: how to combine speech recognition, translation and minutes (0.11.0)

Speech recognition, subtitle translation and minutes are three separate jobs and can each use a different service. The IT settings page has a new “**Setups**” card (below the group AI gateway “One-click setup”) listing the five measured combinations below; “**Fill in**” puts the URLs and model names into the page.

- **Keys are never filled in**; paste them yourself. If you switch to another service (a different host) while a key is stored, “Delete the saved API key” is ticked automatically: the old key is not sent to the new service.
- “Fill in” only fills the fields: run each test once, then press “Save” at the bottom. Reload the page to discard.
- The group AI gateway is not on this card (use “One-click setup” above it): its models have not been measured with the same sentences yet.
- The free plans of Google and Groq have per-minute and per-day limits and cannot carry a real meeting; use paid keys for real use (on the free plan Google may use the content to improve its products).

| Setup | Speech recognition | Subtitle translation | Minutes, transcript correction, live notes | Where data goes | Keys | When to choose |
|---|---|---|---|---|---|---|
| **Everything on Google** | Google `gemini-3.5-transcribe-live` | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Audio and text to Google | 1 | No special restriction: best recognition, simplest |
| **Google + Groq** | same | same | Groq `qwen/qwen3.8-27b` | Audio to Google; text to Google and Groq | 2 | You want the most complete minutes |
| **Audio stays in the company** | This computer, or the company GPU server / recognition server | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Only text to Google | 1 | Audio must not leave the company |
| **Everything on the company's own GPU server** (the upstream author's setup) | Company GPU server | Ollama `gemma4:26b` | Ollama `qwen3.8:27b` | Nothing leaves | none | You have a DGX Spark class server |
| **Minutes only: Groq + translation on this computer** | This computer | This computer (M2M100) | Groq `qwen/qwen3.8-27b` | Only text to Groq | 1 (a free key works) | Trial, no budget; subtitles give only the gist |

The second setup uses “**Use a separate LLM for minutes**”, new in this version (described below).

#### Measured numbers for each part

All measured with public datasets or made-up sentences, never company recordings; clean recordings and made-up sentences are easier than real meetings, so use the numbers only to compare.

**Speech recognition** (error rate, lower is better)

| Model | Chinese | Indonesian | Vietnamese | Hindi | English | Chinese-English mixed | Sentences |
|---|---|---|---|---|---|---|---|
| Google `gemini-3.5-transcribe-live` | **4.6%** | **2.2%** | **4.0%** | **9.9%** | **3.1%** | **15.8%** | 40 each |
| Whisper large-v3-turbo (same 40 sentences) | 5.6% | 6.6% | 9.3% | 30.7% | 4.5% | 22.7% | 40 each |
| Whisper large-v3-turbo (needs a graphics card) | 5.9% | 6.0% | 9.0% | 31.5% | 4.8% | 18.2% | 200 each |
| Breeze ASR 25 (MediaTek, needs a graphics card) | 5.6% | — | — | — | — | 15.2% | 200 each |
| Whisper small (built in, no graphics card) | 9.8% | 14.9% | 20.9% | 57.1% | 6.2% | 25.7% | 200 each |

Source: the sections “Measured: error rate of each model” and “Connecting Google” further down. The upstream author also recommends large-v3-turbo.

**Subtitle translation** (the same 12 sentences × 10 directions = 120; “clear errors” were counted by the program's author reading the output, not by native speakers)

| Model | Translated | Clear errors | Per sentence | Full result |
|---|---|---|---|---|
| Google `gemini-3.5-flash-lite` | 120/120 | 6 | 0.5–0.6 s | [report](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 120/120 | 6 | 0.6–0.8 s (often throttled on the free plan) | [report](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| Groq `qwen/qwen3.8-27b` | 24/24 (Indonesian↔Chinese only) | 4 | 0.3–0.4 s | [report](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| `gemma4:26b` on your own server (upstream author) | not measured by us (no such machine) | not measured | median 0.8 s (measured by the author on a DGX Spark) | upstream `CHANGELOG.md` |
| `gemma-4-26b-a4b-it` through Google's API | **0/120 usable** | — | mostly HTTP 503 or timeouts | [report](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| M2M100 on this computer (built in) | 117/120 | about 35 of the 48 Indonesian/Vietnamese↔Chinese sentences | 0.8–1.4 s (no graphics card) | [report](docs/bench/mt-local-m2m100-madlad-2026-12-12.md) |
| MADLAD-400 3B on this computer (model pack) | 113/120 | about 26 of the same 48, of which about 10 add content that is not in the original | 2.6–4.4 s | same |

**Post-meeting minutes** (the same 7-minute, 36-segment transcript with 9 planted items)

| Model | Items found | How much it listed | Time | Full result |
|---|---|---|---|---|
| Groq `qwen/qwen3.8-27b` | 9/9 | 9 events, 7 to-dos (most complete) | 132 s (throttled 8 times on the free plan) | [report](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| Google `gemini-3.5-flash-lite` | 9/9 (in all 5 runs) | 2–5 events, 5–6 to-dos | 5–6 s | [report](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 9/9 | — | 135 s (throttled 7 times on the free plan) | [report](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| `gemma-4-26b-a4b-it` through Google's API | 9/9 | 7 events, 6 to-dos | 87 s | [report](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| Groq `openai/gpt-oss-20b` | **2/9** | decisions and to-dos empty | — | [report](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md) |
| `qwen3.8:27b` on your own server (upstream author) | not measured by us | the author's default: after correcting a 342-segment transcript the English character error rate went from 9.67% to 9.48% | — | upstream `BENCHMARKS.md` |

**Live notes** (Chinese and Indonesian, 2 rounds each): `gemini-3.5-flash-lite` 4/4 correct format, 1.0–1.4 s each; Groq `qwen/qwen3.8-27b` 4/4, 1.6–4.4 s (it sometimes writes Simplified Chinese; the program converts it to Traditional); Groq `openai/gpt-oss-120b` 4/4, 3.4–4.1 s; Gemma 26B through Google's API failed all 4.

**What the numbers say**

- **Recognition**: Google's `gemini-3.5-transcribe-live` beats Whisper large-v3-turbo in all six languages, most of all for Indonesian, Vietnamese and Hindi. If audio must stay inside: on computers with a graphics card use Breeze ASR 25 for Chinese and large-v3-turbo for the rest; without one only the built-in small model is available, which makes many errors outside Chinese and English.
- **Translation**: use an LLM. `gemini-3.5-flash-lite` is fast and was never throttled; the translation models on this computer only give the gist (MADLAD-400 also invents content).
- **Minutes**: Qwen 27B lists the most; Flash-Lite is much faster but shorter. To get both, use “Google + Groq”.
- **Not recommended**: Gemma 26B through Google's API for translation (not one usable sentence); GPT OSS 20B for minutes (2 of 9 items).
- **Keeping everything inside** needs a server: `gemma4:26b` takes about 17 GB and `qwen3.8:27b` about 18 GB of memory; laptop graphics cards (mostly 4–8 GB) cannot run them. We do not have such a machine, so the numbers in that row are the upstream author's.

#### Use a separate LLM for minutes

In the “Servers” block of the IT settings page, below “Minutes (summary) model”, there is a new checkbox “**Use a separate LLM for minutes**”. Tick it, fill in that server's type, URL and key, press “Test this server” (the drop-down list of “Minutes (summary) model” then shows that server's models) and press “Save”.

| Job | Goes to | Model |
|---|---|---|
| Translation of subtitles and transcripts | the main server | Translation model |
| AI re-translate and explain, fixing misheard words | the main server | Translation model |
| Live notes | the second server | Minutes (summary) model |
| Post-meeting minutes, transcript correction for recordings | the second server | Minutes (summary) model |

- **Each server uses its own key**: the main server's key is never sent to the second server, or the other way round. If you change the second server's URL (a different host) you must paste its key again; the stored one is not reused.
- **If the second server cannot be reached**: minutes and transcript correction are skipped that time (they are not sent to the main server, which most likely does not have that model); live notes go back to the main server with the translation model.
- **It has no effect** in local mode, or when the second server has the same host and port as the main one (saving is refused; untick the box and just put another model in “Minutes (summary) model”).
- “Where data goes” lists both servers; if either is outside the company it is shown as leaving the company.
- The group AI gateway “One-click setup” unticks this box (one gateway is enough).
- Config fields (for debugging): `sum_llm_url`, `sum_llm_api_style`, `sum_llm_api_key`, `pcg_simple.sum_llm_gateway`.
- **How far it is verified** (2026-12-12): tested with two simulated servers for which request goes where and with which key; the IT settings page was clicked through in a browser (Chinese, English, Indonesian, including phone width); run with real keys as “Google translation + Groq minutes”: all 36 requests carried the key of their own server, 24 of 24 sentences translated, live notes correct 4 of 4 times, all 9 planted items found in the minutes ([full result](docs/bench/llm-two-servers-google-groq-2026-12-12.md)). **Not yet tried on a real Windows computer in a real meeting.**

## Offline installation on staff computers (works without internet or a GPU server)

**See [windows/README.md](windows/README.md)**: the single installer, local mode (CPU) by default;
when a GPU server becomes available, IT switches it on `/simple/admin`. "③" below is the alternative installation with internet.

### CPU usage (when staff computers recognize locally)

When live subtitles and recordings run on the staff computer's CPU (local mode, or server mode with only an LLM server):

- Speech recognition + local translation use about **3/4 of the cores** together, never more than the physical cores (4-core laptop: recognition 2–3, translation 1), leaving room for Teams and other programs
- On Windows the worker runs at **below-normal** priority: when the CPU is busy, foreground programs come first, so Teams and the mouse do not stutter
  - **Back to normal automatically when subtitles fall behind** (r20): if a piece of audio waits more than 6 seconds for recognition (for example a Teams video call using the whole CPU), the priority goes back to normal for a while; subtitles are a bit slower but keep coming. After 30 seconds in a row of keeping up, it goes back down. Before, on a 2-core laptop with Teams open, subtitles stopped completely and only came out all at once after Teams was closed
  - **2-core, 4-thread power-saving laptops** (for example i3-10110U): recognition uses 2 threads (was 1)
- **Cutting speech at pauses** (r21, default for local live subtitles): before, the latest 5 seconds of audio were recognized again every 3 seconds (each piece of audio 1.7 times); now a piece is cut when the speaker pauses and recognized once, and translation waits for the end of the sentence. In a test with the same 38 seconds of English (Whisper base, 2 threads) recognition CPU went from 20.9 to 13.3 seconds (37% less), and subtitles come as whole sentences instead of repeated half sentences. When Whisper gets stuck repeating the same sentence, it is recognized once more with a different temperature and leftover repeats are kept only once. To go back to the old way: Windows system environment variable `PCG_LIVE_SEGMENT=window` (restart the program afterwards)
- **Local live subtitle model "Automatic"** (default from r21): 2-core computers use the **Whisper base** pack if installed (otherwise the built-in small, and the IT settings page suggests installing it); computers with the GPU pack that passed its check use the large-v3-turbo or medium pack if installed; others use the built-in small. The IT settings page shows which one this computer uses. Computers where small was saved before keep small; choose "Automatic (recommended)" and save to switch
- Old computers still struggling, subtitles lagging: install the **Whisper base (multilingual)** pack under "Models" first, then choose it as the "Local live subtitle model" (faster, more mistakes). **The app never downloads models by itself** (offline installs do not download), so the settings page only lists models that are on this computer
- Adjust (Windows system environment variables, restart the app afterwards):
  - `PCG_CPU_THREADS=8`: total number of threads (e.g. a powerful desktop that should run at full speed)
  - `PCG_NORMAL_PRIORITY=1`: back to normal priority

### Speech recognition API (r24, optional)

"**Speech recognition API**" on the IT settings page sends speech recognition to an OpenAI-compatible API (`/audio/transcriptions`). It is usually more accurate than the small model on staff computers, and the laptop no longer runs recognition.

| Target | Address | Where audio goes | Cost |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1`, models such as `gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `whisper-1` | **Leaves the company** | Billed by audio length at OpenAI's published price; each computer showing subtitles counts separately |
| Groq (r26) | `https://api.groq.com/openai/v1`, model `whisper-large-v3-turbo` (default) or `whisper-large-v3` | **Leaves the company** | Has a free tier with usage limits (see below); get a key at [console.groq.com/keys](https://console.groq.com/keys) |
| A recognition service inside the company (RTX Spark, or an OpenAI-compatible server run by another team) | For example `http://10.x.x.x:8000/v1` | Stays in the company | No extra cost |

- Fill in the address, model and key (an internal service may need no key) and press "**Test connection**": one second of silence is sent to check the address, key and model
- **An external service must use https and a key**; an address with an internal IP or a plain host name counts as internal, and for an internal service with a domain name tick "This is a service inside the company"
- When on: each live sentence (a piece cut at a pause) is sent once; recordings are cut at pauses into pieces of at most 25 seconds. It **takes priority over the GPU server**, and English also goes to the API (Moonshine is not used)
- **If the API cannot be reached, times out, or the key is wrong**: that piece is recognized on this computer instead, so subtitles do not stop; after 3 failures in a row the API is paused for 2 minutes, and for 10 minutes when the key or model is wrong
- Glossary terms are sent as hints (`prompt`), and misheard spellings are still changed back
- When audio leaves the company, an orange notice is shown on the IT settings page and at the top of the staff page. Turn it off for confidential meetings or use an internal service
- The key is stored in this computer's `config.json` (`pcg_simple.asr_api_key`) and is masked in diagnostic files; the Windows system environment variable `PCG_ASR_API=off` turns the API off temporarily
- "I will speak too" (two-way) mode still sends overlapping audio every 3 seconds, about 1.7 times the usage of one-way
- **Groq (r26)**: press "Groq (free tier)" on the settings page to fill in the address and model, paste the key and press "Test connection". Recognition uses Whisper large-v3, more accurate than the built-in small model; the program still sends to the API first and falls back to this computer when the API cannot be used
  - **The free tier has limits, shared by the whole account.** Figures collected by third-party sites (Groq may change them at any time; check the [limits page in the Groq console](https://console.groq.com/settings/limits)): about 20 requests per minute, about 2,000 requests per day, about 7,200 seconds of audio per hour and about 28,800 seconds (8 hours) per day
  - In practice: one computer in "Only read subtitles" (one request per sentence) makes about 8–15 requests per minute, so roughly 2–4 hours per day; several computers sharing one key at the same time, or "I will speak too" (one request every 3 seconds, exactly 20 per minute), reach the limit quickly
  - **When the limit is reached (HTTP 429)**: that piece is recognized on this computer at once, and the API is paused for the time Groq asks for (at least 15 seconds, at most 10 minutes, 60 seconds if not stated), then used again automatically; subtitles do not stop, accuracy just returns to the local model for that time. "Test connection" shows "Connected, but the usage limit is reached"
  - A key cannot be shipped inside the installer (the installer is public), so IT enters it once per computer; for heavy use, pay for the service or use a recognition service inside the company
  - Tested on 2026-11-18 against a simulated server (including 429); not yet tested with a real Groq key
- Tested on 2026-11-18 against a simulated API server; not yet tested with a real OpenAI key, so press "Test connection" when you first set it up

#### Connecting Google (Gemini API, 0.10.0)

IT settings page → "Speech recognition API" → press "**Google**": the address becomes `https://generativelanguage.googleapis.com/v1beta`; paste a key from [Google AI Studio](https://aistudio.google.com/apikey) and press "Test connection". Google's API is not OpenAI-compatible, so the program talks to it separately (`group/asr_google.py`); everything else (splitting, falling back to this computer, pausing at the usage limit) works as above.

| Model | What it is | Good to know |
|---|---|---|
| `gemini-3.5-transcribe` | Built for speech recognition | One request per piece of audio. The free tier allows only 25 requests a day, so it has not been measured in full |
| `gemini-3.5-live-translate-preview`, `gemini-4-live-translate` | Live interpreter (speech in, translated speech out) | Can be used for recognition: the program keeps only "what it heard". **But for every piece it also generates translated speech and bills for it** (its most expensive part, which we do not use), and each piece opens its own connection, so it is slower. Google now lists the 3.5 version as legacy; its successor is `gemini-4-live-translate` |
| `gemini-3.5-transcribe-live` (default, recommended) | Live transcription | One connection per piece. The only one of the four measured in full; more accurate than Whisper large-v3-turbo (table below); the model filled in when you press "Google" since 2026-12-11 |

- **Audio is sent to Google**: always shown as "leaves the company" (even if "This is a service inside the company" is ticked). On the free tier Google may use what you send to improve its products; use a paid key for real meetings and do not use it for confidential ones.
- Requests carry `store=false` (asking Google not to keep the piece as a retrievable record); the key goes in a header, never in the address.
- The language hint and glossary terms are sent too; if Google rejects those fields the program drops them and sends again (and stops sending them).
- Subtitles are still translated by the usual translation engine; the interpreter's own translation is not used.
- **How far this was verified** (2026-12-10): all four models were run with a real Google key (free tier) on GitHub's machines and returned text; `gemini-3.5-transcribe` only got a handful of sentences (the free tier allows 25 requests a day), the other three ran 240 sentences each (table below). **No meeting has been run on a real Windows PC with a real key yet**; the "Test connection" button was only tried against Google with a fake key (to confirm the error message is right). Press "Test connection" the first time.
- **A free-tier key cannot be used for meetings**: the limit Google reported for `gemini-3.5-transcribe` is 3 requests a minute and 25 a day (message seen on 2026-12-10); a meeting sends a segment every few seconds. Upgrade the key to a paid tier in Google AI Studio.
- **Comparing with Whisper**: GitHub → Actions → "語音辨識模型比較" (speech model comparison), set `models` to `whisper-large-v3-turbo,google-transcribe,google-transcribe-live,google-live-translate-4`. First add the secret `LLM_BENCH_KEY_GEMINI` (the Google key) under Settings → Secrets and variables → Actions; only sentences from public datasets are sent.

**Measured: Google vs Whisper large-v3-turbo** (2026-12-10, 40 sentences per language, the same sentences for every model; lower error rate is better)

| Model | Chinese | Indonesian | Vietnamese | Hindi | English | Chinese-English mix | Time for a 10-second segment |
|---|---|---|---|---|---|---|---|
| Whisper large-v3-turbo (local model pack) | 5.6% | 6.6% | 9.3% | 30.7% | 4.5% | 22.7% | about 10 s without a GPU |
| `gemini-3.5-transcribe-live` | **4.6%** | **2.2%** | **4.0%** | **9.9%** | **3.1%** | **15.8%** | about 3–4 s |
| `gemini-4-live-translate` | 11.0% | 4.9% | 7.1% | 16.7% | 10.8% | 40.1% | about 7 s |
| `gemini-3.5-live-translate-preview` | 16.2% | 13.4% | 23.8% | 32.4% | 15.8% | 28.9% | about 7 s |
| `gemini-3.5-transcribe` | not finished | | | | | | about 1 s |

- **Google's transcription model (`gemini-3.5-transcribe-live`) beat Whisper large-v3-turbo in all six**, most of all in Hindi (9.9% vs 30.7%).
- **The interpreter models are a poor deal for recognition**: `gemini-4-live-translate` beat Whisper in Indonesian, Vietnamese and Hindi but was worse in Chinese, English and mixed speech; the 3.5 version was worse almost everywhere. There is no way to tell an interpreter model which language is being spoken, so it sometimes picks the wrong one (Vietnamese words inside a Chinese sentence); it also holds back the last few words waiting for more speech, so the program adds 2 seconds of silence after each segment.
- `gemini-3.5-transcribe` only returned the first few sentences: 1 wrong character in 3 Chinese sentences, 3 wrong words in 3 English sentences — too few to call an error rate.
- The `gemini-3.5-transcribe-live` row was re-measured on 2026-12-11 with the current program (2 seconds of silence added after each segment). With 0.8 seconds, the final text for short conversational sentences often never arrived (the program waited 6 seconds and then used the interim text, about 8 seconds per segment); with 2 seconds the mixed-speech error rate went from 18.5% to 15.8% and a segment takes about 2–3 seconds; other languages are about the same.
- For 2 of the 240 sentences Google did not answer (it replied "experiencing high demand, try again later" and "service unavailable"); those 2 are not counted in the error rate. In a meeting, such a segment is recognised by the local model instead.
- The data are read sentences (FLEURS) and recorded conversations (ASCEND), not company meetings; with 40 sentences the figures can be off by a few points.

### Glossary (names and terms, r23)

Company names, sites, system names and people are often misheard or mistranslated by general models. After you fill in "**Glossary**" on the IT settings page:

| Stage | What happens | Where it works |
|---|---|---|
| Recognition | Glossary terms are given to Whisper as hints, so similar sounds prefer these terms | Chinese, Indonesian, Vietnamese etc. recognized on the staff computer (Whisper). English subtitles (Moonshine) and GPU-server recognition do not take hints |
| After recognition | Spellings listed as "often misheard" are changed back to the correct term | Everywhere (including English subtitles and the GPU server) |
| Translation | Server mode: the large model is told to use the required translation and to keep terms without one unchanged. Local mode (M2M100): terms are replaced with the required translation before translating | Most reliable in server mode; usually works in local mode, not guaranteed |

Format: one term per line. After "`=`" the required translation (optional), after "`|`" spellings it is often misheard as; pasting from Excel also works (three columns: term, translation, misheard spellings).

```
寶成 | 寶城 | 保成 = Pou Chen
MES
Sukabumi | Suka Bumi
# lines starting with # are comments
```

- Applies from the **next** subtitles or recording after saving; at most 500 terms and 20000 characters. Only the first 60 terms are given to Whisper as hints (more makes it worse), so **put important terms first**
- **Shared by all computers**: put a `glossary.txt` (UTF-8) in the same format in the company shared folder set under "Updates"; each computer reads it when subtitles or a recording start, and uses the last copy if the folder cannot be reached. For the same term, the entry on this computer wins
- English terms of 3 letters or fewer (for example ME) must match upper/lower case exactly, so an ordinary "me" is not treated as a term
- Hints raise the chance, they do not guarantee: for a term that is still misheard, adding the misheard spelling after "`|`" is the surest fix
- The glossary is stored in this computer's `config.json` (`pcg_simple.glossary`) and is included in the "Report a problem" diagnostic file

### Model management (model packs, from r15)

The main installer only contains the basics (Whisper small, M2M100, Moonshine for English); other models come as **model packs**, installed under "Models" on the IT settings page:

| Model pack | Use | Size | Licence |
|---|---|---|---|
| PhoWhisper small / medium | Vietnamese speech recognition | about 240 / 740 MB | BSD-3-Clause |
| Whisper small Indonesian (maleo-ai) | Indonesian speech recognition | about 240 MB | Apache-2.0 |
| Whisper medium Indonesian (cahya) | Indonesian speech recognition | about 740 MB | Apache-2.0 |
| Whisper small / medium Hindi (vasista22) | Hindi speech recognition | about 240 / 740 MB | Apache-2.0 |
| Breeze ASR 25 (MediaTek Research, r25) | Taiwanese Mandarin and mixed Chinese-English speech recognition; large-v2 size, needs an NVIDIA card for live subtitles | about 1.5 GB | Apache-2.0 |
| Whisper base / medium / large-v3-turbo (multilingual, OpenAI) | The "local recognition model" for all languages (including Chinese), also used for two-way and classroom mode | about 80 / 740 / 800 MB | Apache-2.0 (base, medium) / MIT (large-v3-turbo) |
| MADLAD-400 3B | Local translation (slower; added content in test translations, compare before switching) | about 2.8 GB | Apache-2.0 |

**Automatic recommendation when the page opens** (r25): based on this computer and the "other side's language" the staff member chose last time, the program recommends one model pack that is not installed yet, one at a time: GPU acceleration + Chinese → Breeze ASR 25; Vietnamese / Indonesian / Hindi → the pack for that language (medium with GPU acceleration, small without; from r39 the Indonesian packs are no longer recommended, see the measurement below: without a graphics card the small pack is no more accurate than the built-in model, and with one large-v3-turbo is more accurate); GPU acceleration and no large multilingual model → large-v3-turbo; 2-core computers → base. Staff can press "Install" (the pack is then assigned to that language automatically), "Later" (reminds about this pack again after 7 days) or "Do not remind me again". When "who can update" is IT only, the window only asks staff to contact IT. Hardware-related recommendations are not shown when IT has chosen a fixed "local live subtitle model". Nothing is recommended when the catalog cannot be read (no internet and no `catalog.json` in the shared folder) or disk space is short.

Indonesian small uses maleo-ai/whisper-small-id (Apache-2.0); cahya/whisper-small-id is tagged only "cc", so commercial use cannot be confirmed and the build skips it automatically.

#### Which packs to install (recommended)

**Only on the computers that need them**: e.g. a Taiwanese staff computer that often meets Indonesian colleagues gets the Indonesian packs. Foreign staff's own computers (choosing "Chinese → my language") listen to Chinese and **do not need** language packs.

| Language | Live subtitles (ordinary laptop, CPU) | Live subtitles (NVIDIA card + GPU pack) | Recordings |
|---|---|---|---|
| Vietnamese | PhoWhisper small | PhoWhisper medium | PhoWhisper medium |
| Indonesian | Keep the built-in model (the small pack measured no better than it, r39) | Whisper large-v3-turbo (measured more accurate than the Indonesian medium pack, r39) | Whisper large-v3-turbo; without a graphics card Whisper medium Indonesian (cahya, faster) |
| Hindi | Whisper small Hindi | Whisper medium Hindi | Whisper medium Hindi |
| Local translation | Keep the built-in M2M100 | Keep the built-in M2M100 | Keep M2M100 for now; decide on MADLAD-400 after comparing |

- small is about 240 MB, medium about 740 MB; both for one language about 1 GB
- medium is 2–4 times slower than small on the CPU: use small for live subtitles on ordinary laptops (the built-in model for Indonesian) and keep medium for recordings
- Test recognition during packaging (synthetic speech): PhoWhisper medium and Indonesian small were fully correct; PhoWhisper small and Indonesian medium had one wrong word each. Test with real recordings
- In server mode with a GPU server, recognition happens on the server and the packs on staff computers are not used

#### Measured: error rate of each model (public datasets, 2026-12-09)

The recommendations above are backed by a measurement: every model was run once on public speech datasets and compared with the reference text. 200 sentences per language (the table up to r38 was measured on 2026-11-19 with 50 sentences; everything was measured again for this version); error rate = wrong characters (Chinese) or words (other languages) ÷ characters/words in the reference, **lower is better**.

| Model | Chinese | Indonesian | Vietnamese | Hindi | English | Mixed Chinese-English | Processing time ÷ audio length |
|---|---|---|---|---|---|---|---|
| Whisper base (pack) | 17.0% | 31.7% | 41.4% | 106.5% | 9.7% | 36.8% | 0.1 |
| **Whisper small (built into the installer)** | 9.8% | 14.9% | 20.9% | 57.1% | 6.2% | 25.7% | 0.3 |
| The language's own small pack | — | 14.3% | 12.5% | 16.9% | — | — | 0.2 (Hindi 0.4) |
| Whisper medium (pack) | 5.9% | 8.6% | 12.6% | 39.4% | 4.7% | 23.9% | 1.1 |
| The language's own medium pack | — | 8.0% | 10.2% | 13.2% | — | — | 0.5–0.8 (Hindi 1.5) |
| Whisper large-v3-turbo (pack) | 5.9% | 6.0% | 9.0% | 31.5% | 4.8% | 18.2% | 1.2 |
| Breeze ASR 25 (pack) | 5.6% | — | — | — | — | 15.2% | 1.4 |

- "The language's own pack": PhoWhisper for Vietnamese, maleo-ai (small) / cahya (medium) for Indonesian, vasista22 for Hindi.
- The last column was measured on a 4-core machine **without a graphics card**: 0.2 means 10 seconds of audio take 2 seconds; close to or above 1 cannot keep up with live subtitles and needs an NVIDIA card with the GPU pack. Read this column as a rough guide: GitHub's machines differ in speed from run to run, and the same model can differ by 0.1–0.3 between two runs.

**What the numbers show**

- **The built-in small model is the bottleneck**: except for English, replacing it removes 40% to more than half of the errors; Hindi shows it most (57.1% → 13.2%).
- **Vietnamese and Hindi improve even without a graphics card**: their small packs run at about the same speed as the built-in model and lower the error rate from 20.9% / 57.1% to 12.5% / 16.9%. On computers that often listen to these two languages this is the cheapest step.
- **The Indonesian packs are not worth installing**: the small pack is no more accurate than the built-in model (14.3% vs 14.9%, a difference of 23 words out of 3902; with 50 sentences it looked much better, at 9.2%), and the medium pack (8.0%) is behind the general large-v3-turbo (6.0%). So from r39 the program no longer recommends the Indonesian packs: keep the built-in model on computers without a graphics card, and use large-v3-turbo on computers with one. For Indonesian recordings on a computer without a graphics card the medium pack is still far more accurate than the built-in model, and faster than large-v3-turbo (processing time is about half the audio length).
- **Chinese has no cheap option**: the built-in model is at 9.8%; clearly better are medium (5.9%), large-v3-turbo (5.9%) and Breeze ASR 25 (5.6%), and all three are at or beyond the live limit on an ordinary computer, so a graphics card is needed.
- **Computers with a graphics card**: Breeze ASR 25 for Chinese and mixed Chinese-English; Hindi must use its own medium pack (13.2%; large-v3-turbo is at 31.5%); large-v3-turbo for Indonesian (6.0%); for Vietnamese large-v3-turbo (9.0%) and PhoWhisper medium (10.2%) are about the same, so either is fine. If you want one general model, use large-v3-turbo: except for Hindi it is the most accurate or close to it.
- **Breeze and large-v3-turbo cannot be told apart on plain Chinese** (5.6% vs 5.9%, a difference of 21 characters out of 7055); the gap on mixed Chinese-English is clearer (15.2% vs 18.2%).

**Limits (the numbers do not transfer directly to real meetings)**

- The data is clean read speech; real meetings have distant microphones, people talking over each other and accents, so error rates will be higher than in the table. The ranking between models is still a useful guide.
- The Chinese set is Mandarin from mainland China, not a Taiwanese accent; the advantage of Breeze ASR 25 on Taiwanese Mandarin may be understated.
- 200 sentences per language: a difference of about one percentage point does not mean a real difference. With fewer sentences even less can be concluded: the Indonesian small pack measured 9.2% with 50 sentences and 14.3% with 200.
- Hindi with base is above 100%, which means it output many extra wrong words; the cause was not checked sentence by sentence.
- If real meetings are much worse than this table, the cause is usually the audio (microphone too far away, room echo); a different model or a graphics card does not help with that.

**Data and re-running**: Chinese, Indonesian, Vietnamese, Hindi and English use [FLEURS](https://huggingface.co/datasets/google/fleurs) (Google, CC-BY 4.0), mixed Chinese-English uses [ASCEND](https://huggingface.co/datasets/CAiRE/ASCEND) (CAiRE, CC-BY-SA 4.0); no company recordings were used. The script is `group/bench_asr.py`; re-run it on GitHub under Actions → "語音辨識模型比較" → Run workflow (languages, number of sentences and models can be chosen). With 200 sentences all models do not fit into one run (the limit is 350 minutes per run), so this time it was split into 5 runs; the longest took about 3 h 53 min. These results: run logs [1](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279144568), [2](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279173077), [3](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279185833), [4](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279200559), [5](https://github.com/fairy715/PCG-live-whisper/actions/runs/48282054796).

#### By computer (new laptops)

First check for an NVIDIA graphics card (Task Manager → "Performance" → GPU):

| Computer | Local recognition model (Chinese, two-way, classroom) | Foreign-language live subtitles | Recordings |
|---|---|---|---|
| **With an NVIDIA card** (RTX 4050/4060/5050/5060 etc.) | Install the GPU pack, then Whisper medium or large-v3-turbo (multilingual) and choose it | medium for each language | medium for each language; large-v3-turbo for Chinese |
| **New 2025–2026 laptops** (Core Ultra, Ryzen AI; 16 GB RAM, 8+ cores) | Built-in small; try Whisper medium (multilingual) and go back to small if subtitles lag | small for each language (try medium) | medium for each language |
| **Ordinary or older laptops** (8 GB RAM, 4 cores) | Built-in small; if it lags, Whisper base (multilingual) | small for each language | medium for each language (takes longer) |

- The "AI chip (NPU)" advertised on new laptops is not used: speech recognition only uses the CPU or an NVIDIA card
- 16 GB RAM or more is recommended: with Teams, a browser and a medium model open, 8 GB is tight

#### Installation steps (once on each computer that needs them)

1. Update that computer to **r15 or newer** (version at the bottom of the page; if older, click "Check for updates")
2. On that computer open `http://localhost:19781/simple/admin` and enter the IT password (packs can only be installed on the computer itself)
3. Scroll to "**Models (model packs)**" → "Available", click "Install" for the packs you want and wait for the progress bar (a small pack takes about 1–3 minutes, depending on the network)
4. Under "**Model for each language**", choose "Live subtitles" and "Recordings" as in the table above, then click "**Apply model settings**"
5. Start one "the others speak …" live subtitle session to check: if text appears normally, you are done
6. No longer needed: click "Remove" under "Installed on this computer"; languages that used it go back to the built-in model

Many computers: IT first puts `catalog.json` and the `*.zip` files you need from the [release page](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs) in the company shared folder (the folder entered under "Updates"); each computer copies from the company network, which is faster than downloading from GitHub every time.

#### Details

- **Source**: the GitHub [model-packs release page](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs); computers without internet: IT puts that page's `catalog.json` and the pack files in the shared folder set under "Updates" (or its `models` subfolder)
- **Install**: only on that computer (IT password required); every file's SHA-256 is checked and nothing is installed on a mismatch; packs go to `models\packs\<id>`
- **Assignment**: under "Model for each language", choose the model for live subtitles and for recordings, click "Apply model settings"; it takes effect the next time subtitles or a recording start
  - Used only for **one-way** live subtitles and recordings in that language ("the others speak …"); two-way (the microphone side is Chinese) and classroom mode keep the built-in multilingual model
  - When MADLAD-400 is chosen for local translation, all translation in local mode uses it (a few seconds per sentence; live subtitles on old computers fall behind, so try it on recordings first)
- **Remove**: languages that used it go back to the built-in model automatically
- How packs are built: `.github/workflows/model-packs.yml` (download from Hugging Face, convert to CTranslate2 int8, accept only licences that allow commercial use, test recognition/translation, install once before publishing)

### English live subtitles (Moonshine)

- When "the others speak English" is recognized on the staff computer, **Moonshine medium** is used (English only, MIT licence, about 250 MB, included in the offline installer): about 0.3 s latency and much lighter on the CPU than Whisper
- Two-way ("I will speak too"), classroom mode and other languages keep Whisper (Moonshine only understands English)
- With a GPU server (recognition on the server), the server's Whisper is used as before
- Switch back to Whisper: add `"english_asr": "whisper"` under `pcg_simple` in `config.json`
- Moonshine's non-English models have a non-commercial licence and are not used by the group edition

### NVIDIA GPU pack (staff computers with an NVIDIA card)

- The "NVIDIA GPU pack" is released separately and is not among the files of the latest app release: [direct download](https://github.com/fairy715/PCG-live-whisper/releases/download/gpu-cuda12-v1/PCG-GPU-Pack-cuda12-v1.exe) (about 670 MB) · [details](https://github.com/fairy715/PCG-live-whisper/releases/tag/gpu-cuda12-v1) (tag `gpu-cuda12-v…`). Contents: CUDA 12 cuBLAS, cuDNN 9, NVRTC
- Only for NVIDIA cards (GeForce, RTX, MX); Intel and AMD graphics are not supported
- Needs Lingu Meeting Translator r13 or newer and an NVIDIA driver that supports CUDA 12 (roughly 2023 or later)
- Installed into `gpu\cuda12` in the Lingu Meeting Translator folder; reinstalling the app or small updates never remove it; install once
- After installing it checks automatically and shows the result (a silent install shows nothing; see `group_data\gpu_check.log`); if the card cannot be used, the app keeps using the CPU
- Manual check: run `python\python.exe gpu\gpu_check.py` in the install folder
- Compute type is chosen automatically: GTX 10 / MX series (compute capability 6.x) use int8, RTX 20 series and newer use float16
- The cloud build has no graphics card to test with: try it on a computer with an NVIDIA card before rolling it out

### Room subtitle computer (one computer with a graphics card, everyone connects to it)

The main installer only has the small model: it runs on ordinary laptops, but Indonesian and Vietnamese have more recognition mistakes. For better subtitles, let **one computer with an NVIDIA graphics card be the "subtitle computer"**: it listens, recognizes and translates, and everyone else reads the subtitles in the browser on their phone or laptop. Staff computers need no changes.

**Recommended**: NVIDIA graphics card with at least 4 GB of video memory (e.g. RTX 3050 or better). A 2 GB card such as the MX330 may be too slow; test it first.

**Automatic suggestion** (r25): when staff open the page, the program asks `nvidia-smi` whether this computer has an NVIDIA graphics card. If it does, has at least 4 GB of video memory, and the pack is not installed yet, a window suggests installing it: "Download the pack" (the installer on the GitHub release page, about 706 MB), "Later" (reminds again after 7 days) or "Do not remind me again". When "who can update" is set to IT only, the window only asks staff to contact IT and shows no download. Discrete AMD and Intel cards cannot use the pack (it supports NVIDIA CUDA only), so there is no reminder; computers without the NVIDIA driver (no `nvidia-smi`) are not detected either. For computers without internet, IT should bring the pack installer to them.

**Setup (IT, once, on the subtitle computer)**

1. Install the full installer, then the NVIDIA GPU pack (it checks the graphics card automatically when installed).
2. IT settings page → "Models (model packs)" → install "Whisper large-v3-turbo (multilingual)".
3. Under "Local recognition models", choose large-v3-turbo for "Live subtitles" and click "Save".
4. (Optional) Language packs (medium) for Indonesian, Vietnamese and Hindi: choose them in "Model for each language" and click "Apply model settings". They are used only for "Only read subtitles".
5. Tick "Allow other computers and phones to view subtitles", set a "Staff password", save, then press "**Restart the program now**" that appears on the page (about 10 seconds, from r20; no need to end python.exe in Task Manager). If staff start the "meeting room subtitle computer" scene before the program has restarted, it restarts by itself first
   - The original author added "Allow other computers to connect" under "Security settings" in the advanced WebUI (`/`) in 2.34.1: when the group edition is opened from the desktop shortcut, **the IT settings page option above decides**; ignore the advanced WebUI checkbox (r22)
6. Allow incoming connections in Windows Firewall (needs an administrator: open PowerShell as administrator):
   ```powershell
   New-NetFirewallRule -DisplayName "Lingu Meeting Translator" -Direction Inbound -Protocol TCP -LocalPort 19781 -RemoteAddress LocalSubnet -Action Allow -Profile Domain,Private
   ```
   This only allows the local subnet. If the company network has several subnets, replace `LocalSubnet` with the real range (e.g. `10.10.0.0/16`).
7. Give the subtitle computer a fixed IP address (or a DHCP reservation) so the QR code address does not change.

**During the meeting**

1. The subtitle computer joins the Teams meeting (online), or uses the room microphone (in the room: choose "**Room subtitle computer**", from r19).
2. Choose the languages and click Start: in the room scene the QR code is shown right away (otherwise click "Share" on the subtitle screen); project the QR code.
3. Everyone scans the QR code (or opens `http://<subtitle computer IP>:19781/simple/live`), enters the staff password and picks the language to show in large text with the language menu at the top right. Phones can only view; they cannot stop the subtitles.

**Limits**

- **Multi-language subtitles (from r19)**: viewers choose their own language at the top right (Chinese, Indonesian, Vietnamese, Hindi, English). When a sentence is not in that language, the subtitle computer translates one more copy; e.g. in a "Chinese ⇄ Indonesian" session, viewers who chose Vietnamese see Vietnamese. Speech recognition does not increase, only translation: on the subtitle computer's CPU in local mode (the graphics card with the GPU pack), or on the LLM server in server mode; languages nobody chose are not translated. On slow computers, untick "Multi-language subtitles" on the IT page. Japanese and Korean speech can only be added in Chinese.
- Only computers and phones on the same company network can connect.
- Security: from r18 only connections by IP address or computer name are accepted; use a long staff password (there is no lockout after wrong attempts yet).

### Teaching in Chinese from Taiwan, overseas sites read subtitles: Breeze for Chinese, audio stays inside the company

The staff steps are in scenario 9 of the use cases. One subtitle computer joins the Teams class and recognizes the teacher's Chinese on its graphics card with **Breeze ASR 25** (MediaTek Research, trained for Taiwanese Mandarin and mixed Chinese-English); overseas staff connect with a browser and choose their own language. Speech is recognized once, and audio is processed only on the subtitle computer.

**IT does this once on the subtitle computer**

1. Follow the "meeting room subtitle computer" steps above: full installer, GPU pack, "Allow other computers and phones to view subtitles", staff password. Breeze is a large-v2 size model: 6 GB of video memory or more is recommended, and a 4 GB card needs testing.
2. Under "Models (model packs)", install "**Breeze ASR 25（台灣華語、中英夾雜）**" (about 1.5 GB).
3. Assign Breeze to Chinese:
   - **From r28**: under "Model for each language", row "Chinese", choose Breeze ASR 25 for "Live subtitles" and press "Apply model settings".
   - **r25 and r26**: the settings page has no "Chinese" row. The only way is the staff page on the subtitle computer: choose "Everyone speaks Chinese", reload, and press "Install" in the "A more accurate speech model is recommended" window (it assigns the model to Chinese when installed). Afterwards **do not press "Apply model settings"**, which clears the Chinese assignment. Updating to r28 is recommended.
4. Firewall: the rule above only opens the same subnet. For overseas sites, replace `-RemoteAddress` with their subnets (for example `10.10.0.0/16,10.20.0.0/16`) and ask the network team to confirm TCP 19781 from each site to the subtitle computer.
5. Put course terms (company, plants, systems, names) into the glossary.
6. Translation quality: local mode uses M2M100, which is average for Indonesian and Vietnamese; for better results switch the subtitle computer to server mode and translate with the group AI platform or an internal large model (recognition still runs on the subtitle computer).

**How the program actually behaves**

- A Chinese model pack is used for one-way subtitles that listen to Chinese: Chinese-speaking staff choosing "Everyone speaks Chinese", and foreign-language staff choosing "Chinese → your language". Classroom mode (one microphone, two languages) and "I will speak too" use the multilingual model, not Breeze.
- What "Everyone speaks Chinese" listens to depends on the scene (**from r28**):
  - "Only read subtitles": **what the computer plays** (a subtitle computer that joined Teams and hears the teacher). Do not mute its speakers or headset.
  - "Same classroom" and "Room subtitle computer": the **microphone** (the teacher speaks into this computer or the room microphone). It uses the microphone chosen under "Sound and microphone", or the Windows default if none was chosen; with no microphone at all the session does not start and the page says no microphone was found.
  - Both use the Chinese model pack (Breeze). One session listens to one source; starting "Everyone speaks Chinese" again in another scene replaces the running session.
  - Up to r26 the scene made no difference: it always listened to what the computer plays (so "Room subtitle computer" with "Everyone speaks Chinese" did not hear the room microphone).
- A language is translated only when a viewer chooses it. Only subtitle text is sent out, so traffic is small.
- With "Speech recognition API" on, audio goes to the API first and Breeze is only the fallback. To keep audio inside the company, do not turn on an external API.

**Not yet tested on real machines**: Breeze's delay in live subtitles (depends on the graphics card), microphone capture for "Everyone speaks Chinese" (the cloud has no audio devices, so only passing the microphone number to the main program was tested), cross-site access, and many viewers at once. On 2026-11-18 only model loading with one Chinese sentence and the behaviour above (automated tests) were confirmed in the cloud. Try it with one class first.

### Changes to the IT settings page (r29)

- **“Where data goes” at the top**: from the values currently on the page, it always shows where “Audio” and “Text” go (this computer only, the company GPU server, an internal service, the group AI platform, or outside the company). If either leaves the company the whole bar turns orange. It follows unsaved changes too, so you can check before saving.
- **The LLM data destination now follows the address**: if the server type is “Internal server” but the address is a domain or public IP outside the company, the staff page shows “AI service outside the company” (up to r28 only the type was used, so an external address still showed as internal). When an internal server uses a domain name (not a 10.x or 192.168.x address and not a host name without a dot), a box “This is a server inside the company” appears under the address; tick it after confirming. **After upgrading, open the settings page once and read the top bar**: an internal server addressed by domain name counts as external until the box is ticked.
- **Rarely changed sections start collapsed**: glossary, updates, problem reports, models. The current value is shown at the right of the title (number of terms, automatic check on or off, contact, number of model packs); click the title to open.
- **The save bar stays at the bottom of the window**: it shows “Unsaved changes” and the save result. “Apply model settings” is still a separate button inside Models.
- **Local mode hides the server settings.**
- **Remote viewing on without a staff password**: an orange warning appears under the checkbox.
- The header used to say changes take effect immediately; in fact they apply from the next subtitles or recording. The text has been corrected.
- **Two test buttons** (r30): “Test the LLM connection” and “Test the GPU server”, each showing its result below itself. After the LLM test succeeds, the page checks whether the names in “Translation model” and “Minutes (summary) model” are in the server’s list and warns if not (a mistyped model name is the most common reason subtitles are not translated).
- **Change IT password** (r30): a window on the page, hidden input, entered twice; at least 6 characters.
- **Computers without internet** (r30): Models shows “This computer cannot reach GitHub right now, so only model packs in the company shared folder are listed”. This is normal, not an error.
- **Warnings that data leaves the company** (r30) have a thick orange bar on the left, to set them apart from ordinary notices.

### Icons used in the interface (r29)

- Scene icons are single-colour SVG drawn in the page, no longer emoji (emoji look different on Windows 10 and 11).
- The states “listening, preparing, processing, reconnecting, testing” use moving icons from [Ultra Lab Motion Icons](https://github.com/ppcvote/ultralab-anim-icons) v0.3.1 (MIT License). Only the 8 icons in use are embedded in the pages; nothing is loaded from the internet. They do not move when Windows has animation effects turned off (Settings → Accessibility → Visual effects → Animation effects).

### This meeting's information, misheard words, typed replies (r32)

**This meeting's information**: the agenda, participants and part numbers staff paste before starting subtitles (or before submitting a recording).

| | Glossary (r23) | This meeting's information (r32) |
|---|---|---|
| Maintained by | IT, shared by the whole company | The staff member, for this meeting only |
| Contents | Company name, plants, system names | Participants, products, part numbers, agenda of this meeting |
| Fixed translations, misheard spellings | Yes | No |

- **Storage**: the staff member's browser (still there next time); when subtitles start it is written to `group_data\meeting-notes.txt` (plain text, deleted when the next session has none). Up to 4,000 characters. The diagnostic file does not include it, and the job list does not show it.
- **Recognition**: short words (up to 40 characters each, at most 40 of them, 200 characters in total) become prompt words, placed before the glossary's words (the prompt is limited to about 220 tokens). A line with a full stop or longer than 80 characters counts as a sentence and is not used as a prompt word.
- **Translation (server mode)**: the first 1,200 characters go at the very start of every translation prompt, marked as reference only. Every sentence carries this extra text: a local LLM (Ollama, vLLM) gets slightly slower, and an external AI service bills more input. M2M100 in local mode cannot use it.
- **Where the data goes**: wherever translation and speech recognition go. With the speech recognition API on, the prompt words are sent to that API with every piece of audio; with an LLM outside the company, the background is sent outside the company. In both cases the staff page shows an orange notice under the box.
- When nobody is speaking Whisper sometimes copies its prompt: a result that lies entirely inside the prompt words and spans two or more of them is dropped.

**Misheard words** (server mode): the subtitle text comes from speech recognition and contains homophones and misheard words. The translation prompt used to tell the LLM to "translate literally even when the meaning is unclear", so an error was translated as an error. From r32 it says: "when a word looks misheard, translate the most plausible meaning from the context; keep an unknown name as heard; do not comment". The original-language subtitle is not changed, only the translation. If the LLM guesses too much, set the Windows system environment variable `PCG_TRANSLATE_GUESS=off` to go back to the old behaviour (restart the program afterwards).

**Typed replies**: at the bottom of the subtitle screen staff type in their own language and get the other side's language in large type.

- The program that is running the subtitles translates: the same M2M100 in local mode (no extra memory), the same LLM in server mode. The data goes where subtitle translation goes.
- Only on the computer that captures the sound (`/api/simple/say` refuses other computers); the result is returned only to the page that typed it and is not sent to people watching on phones.
- One sentence at a time, up to 300 characters; no result within 30 seconds is shown as a failure. In local mode the first use of a direction takes a few seconds longer.
- "Everyone speaks Chinese" only recognizes and does not translate, so it has no typed reply.

**What has been verified** (2026-11-22): unit tests; the real WebUI with a stand-in engine operated in a browser (Chinese, Indonesian and Vietnamese interface, including phone width); the Windows self-check before every release really recognizes with the small model and the prompt words and really translates typed sentences with M2M100, and nothing is published if it fails. **Not yet verified in real meetings**: how much the prompt words help with real voices, and how the "misheard words" rule behaves on each LLM. Please try it in your own meetings.

The approach follows the script context, caption prompt and reply window of [OwnVoice Meet](https://github.com/Zaious/ownvoice-meet) (Apache-2.0); the code was rewritten for the group edition and no source code was copied.

### Transcripts, automatic end, today's usage, measured numbers next to models (r33)

**Transcript of live subtitles**

- The WebUI records every sentence it sends to the subtitle screen in `group_data\live\<start time>.jsonl` (written during the meeting, so it survives a crash) and keeps the 10 most recent sessions. The content is meeting text and stays on this computer, like the log files already kept in `logs\`; the diagnostic file does not include it.
- Only the computer that captures the sound can download it (`/simple/live/transcript/…` refuses other computers); people watching on phones cannot.
- **Turn into meeting minutes** (server mode): the transcript is passed to the main program's `--summarize` with the minutes model IT configured, in the same queue as "My recordings" (one job at a time). The text is sent to the LLM, the same destination as minutes from recordings. With very few sentences (fewer than 2 segments after merging) or no Chinese text, the older summary method is used, without the decisions / actions / risks sections.

**Automatic end after a long time without subtitles**

- IT settings page, "End automatically after this long without subtitles (minutes)": 20 by default, 0 = never (1–600). Checked every 30 seconds.
- It counts "no new subtitle", not volume: time with only music or noise that produces no text counts too. Time while staff have pressed "Pause" does not count; processing recordings is not affected.
- When it ends, the subtitle screen (including phone viewers) shows "No new subtitles for more than N minutes, so the session ended automatically". For all-day classes with long breaks, raise the value or tell staff to press Pause first.

**How much the speech recognition API was used today**: the "Speech recognition API" card shows this computer's requests, minutes of audio and usage-limit hits for today (stored in `group_data\asr-usage.json`, reset daily). The quota is shared by the whole account, other computers are not counted here; see the provider's console for what is actually left.

**Measured error rate next to each model**: under "Models", every recognition pack shows its measured error rate on public datasets, the built-in small model for comparison, and the speed without a graphics card. Numbers and limits are those in "Measured: error rate of each model" above; after re-running the comparison, put the new numbers into `group/model_bench.py`.

**What has been verified** (2026-11-22): unit tests; the real WebUI with a stand-in engine walked through in a browser (automatic end, download, minutes, IT settings page; Chinese and Indonesian interface); "turn into meeting minutes" was also run through the main program's real `--summarize` against a fake LLM server (the original mode opens a window and waits for ESC when it finishes, which would hang a background job; it no longer waits). **Not yet verified with a real LLM and real meetings**: the quality of the minutes.

### New subtitle layout, AI re-translate and explain, transcript language (r34)

**"Didn't follow? AI re-translates and explains"** (server mode only; M2M100 in local mode cannot take instructions, so the button does not appear)

- What is sent: the **original text** of up to 6 most recent sentences of the running session, within 120 seconds of the last one and 1,500 characters in total, plus this meeting's information and the glossary. It goes to the same LLM that IT configured, the same destination as subtitle translation.
- Who can use it: everyone watching the subtitles, including people connected from phones (staff password required, as for watching). One request every 6 seconds per person.
- Every click is one LLM request: an external AI service bills it, and a local LLM handles one at a time (same queue as typed replies). It waits up to 80 seconds.
- The answer is shown only on the screen that asked; it is not written to the transcript and not saved.
- A Chinese answer detected as Simplified is converted to Taiwanese Traditional.

**Subtitle layout**

- Chat view: the newest heard sentence stays in the large area at the top; earlier sentences are below, newest first, and the page no longer scrolls down by itself. The black subtitle view (last two sentences) is unchanged.
- Level bar: the main program already sent the sound level every 0.2 seconds; it is now drawn next to "Subtitles running". It is hidden until level data has been received, so it cannot be mistaken for "no sound".

**Transcript language**: when downloading, choose "Original and translation" or only one language (the URL takes a parameter such as `?lang=zh`). A sentence with no version in that language (for example a failed translation) is skipped. Meeting minutes always use the two-language version.

**What has been verified** (2026-11-28): unit tests; the real WebUI with a stand-in engine and a fake LLM server operated in a browser (Chinese and Indonesian interface, and phone width). **Not yet verified with a real LLM**: the quality of the answers and how long they take. Please try it in your own meetings.

The layout idea and the "AI translate and explain" idea follow [SubKun Live Transcribe](https://subkun.com/zh-tw/live-transcribe/); the code, styles and prompt were written for the group edition. Its recognition model (IBM Granite Speech 5.0 TurboCTC, Apache-2.0) supports only English, French, German, Spanish, Portuguese, Italian and Japanese, without Chinese, Indonesian, Vietnamese or Hindi, so it was not adopted in this version.

### Live notes, correcting misheard words, replaying audio from the transcript (r35)

The "Other" section of the settings page has three new switches. They apply to the next subtitle session after saving:

| Switch | Default | Needs | Extra load |
|---|---|---|---|
| Live notes | On | Server mode (LLM) | About one extra LLM request every 1–2 minutes |
| Correct misheard words during the meeting | **Off** | Server mode (LLM) | **One extra request per subtitle**, plus one more translation when a correction is applied |
| Record audio during live subtitles | **Off** | Any mode (local mode too) | Disk space (MP3, tens of MB per hour) |

**Live notes**

- When they are updated: at least 4 new subtitles and 45 seconds since the last update; or any new subtitle when 150 seconds have passed. Nothing is updated while paused.
- What is sent: the new sentences (at most 60), the current summary with the decisions and to-dos already recorded, and the first 600 characters of the "meeting materials". It goes to the same LLM server IT configured, using **the translation model** (switching to another model may make the server unload the translation model, and subtitles would stall).
- A separate background channel (`.pcg_bg`) is used, so the ten seconds or so of summarizing do not block typed replies or "AI re-translates and explains".
- Language of the notes: "my side" of the session (the other side speaks Indonesian and I read Chinese → Chinese).
- Meetings where everyone speaks Chinese (recognition only, no translation) get them too: the engine connects to the same LLM from the settings file. The r34 "AI re-translates and explains" button used to fail in such meetings; that is fixed as well.
- Everyone watching can see them (including phones, with the staff password as usual). They are stored in the session's transcript file, and appended to the "Original and translation" transcript download.
- Limits: new items are appended and old ones are never rewritten; the last short part before the session ends may not be included. For complete minutes use "Turn into meeting minutes".

**Correcting misheard words** (off by default; try it in one meeting first)

- After each subtitle, the sentence, the three before it, and the terms from the glossary and the "meeting materials" are sent to the LLM, which lists misheard words. The LLM only proposes; rules in the program decide:

  | Case | What happens |
  |---|---|
  | The proposed word is in the glossary or the meeting materials and sounds or is spelled alike | Applied |
  | Both are Chinese, same length, same pronunciation (homophones) | Applied |
  | The proposed word looks like a proper noun (capital letter or digit) and sounds alike, but is not in the glossary | Asked once on the subtitle computer: "Is it …?" |
  | Anything else (different meaning, added words, polishing, translation, ordinary English words) | Left alone |

- A corrected sentence is translated again and marked "Corrected: A → B". On the subtitle computer "Undo" restores it, and that correction is not used again in this session. A correction staff confirmed also lasts only for this session — add frequent ones to the glossary so recognition writes them correctly from the start.
- Chinese pronunciation is compared with the bundled pinyin table (`group/data/pinyin.tsv`, over 20,000 characters), so "蘇卡布米" and Sukabumi count as sounding alike.
- Subtitles themselves are never delayed: checks run in the background one sentence at a time, and when more than 4 are waiting the oldest are dropped (those are not checked). One check waits at most 25 seconds.
- The data goes where subtitle translation goes (the same LLM). The number of LLM requests roughly doubles, and so does the cost with an external AI service.

**Recording during live subtitles, and the transcript page**

- When on, every live session is also recorded (the upstream recording feature) into the `recordings\` folder of the program and converted to MP3 at the end. **Nothing is uploaded and nothing is deleted automatically**: transcripts keep only the last 10 sessions, but audio files stay, so clean them up regularly. Recording stops automatically when the disk is nearly full; subtitles are not affected.
- After the session, "Open transcript" on the subtitle screen or the home page opens the new transcript page (`/simple/live/view/<session>`, **only on the subtitle computer**): every sentence, the live notes, corrected words, and — when there is audio — a ▶ next to each sentence that plays from that part.
- The position is an estimate: the time the subtitle arrived, minus the time spent on recognition and translation and the approximate length of the sentence, minus another 1.5 seconds. It usually starts a few seconds early rather than exactly on the sentence.
- In two-way and classroom modes the microphone and the computer audio are recorded to separate files; the page switches file according to who said the sentence.
- Tell participants before recording, as company rules require.

**Installer languages**: the setup wizard now offers 繁體中文, English, Bahasa Indonesia, Tiếng Việt and हिन्दी. Up to r34 the Traditional Chinese and Hindi language files were downloaded at build time, could not be found and were skipped, so the wizard had only English, Indonesian and Vietnamese. The files are now in the repository (`group/windows/lang/`), and the build fails if one is missing.

**How far this was verified** (2026-11-29): unit tests; real WebUI, a stand-in engine (real event channel and recording class) and a fake LLM server driven in a browser (automatic correction, ask once, undo, notes updates and jumping to a sentence, replaying audio afterwards; Chinese and English UI, phone width, black subtitle view). **Not verified yet**: how good a real LLM's proposals and notes are, whether the server copes with one extra request per subtitle, how many seconds off the replay position is in a real meeting, and how the Traditional Chinese and Hindi wizard looks on a real PC.

"Ask once for a new name, only correct words that sound alike" and the live notes follow [Cicada](https://github.com/wquguru/cicada) (Apache-2.0, © wquguru); the pinyin table comes from that project (see `group/data/README.md`). The code and prompts were written for this edition.

### Connecting a company AI gateway: one-click setup, and picking the speech model from a list (r36, r37)

**Group AI gateway: one-click setup** (r37)

The top of the settings page has a new box, "Group AI gateway: one-click setup". Paste the key and click "Apply and test"; the page is set to:

| Item | Set to |
|---|---|
| Mode | Server mode |
| LLM type and address | Company AI gateway; `https://llm-gateway.pouchen.com/v1` |
| Translation model, minutes model | `transcribe-text-pcbit` |
| Speech recognition API | On, the same address, model `transcribe-live-pcbit`, "This is a service inside the company" ticked |
| Key | The pasted key goes into both the LLM and speech recognition (empty = use the saved key) |

Both connections are then tested. When both pass, click "Save" at the bottom and you are done; if one fails, its section shows the reason.

- The address and the two model names are in the program (as published by the group AI platform). **The key is not**: ask the group AI platform administrator for one; it is stored only on that computer.
- If a model is renamed on the gateway, the test says the model was not found: choose the translation model from the drop-down and the speech model under "Models on the server", then save.
- Staff see "inside the company", with no notice about data leaving the company.

**New LLM type "Company AI gateway (OpenAI-compatible, e.g. LiteLLM)"** (r37)

- For internal services behind a gateway such as LiteLLM: the paths are OpenAI-compatible (`/v1/chat/completions`, `/v1/models`) but it counts as inside the company. Enter the address up to `/v1`; a key is required.
- How it differs: "External AI service" always counts as outside the company whatever address is entered; "Internal server" is for Ollama and vLLM and detects the server kind automatically.
- **Correction to the r36 guide**: r36 said to choose "External AI service" and then tick "This is a server inside the company". That type has no such tick box, and following it makes the staff page show "external AI service". On computers set up that way under r36, change the type to "Company AI gateway" and save again (or use one-click setup).

**Pick the speech model from a list** (r36)

- "Test connection" under "Speech recognition API" also asks the server for its models (`GET /models`) and lists them under "Models on the server". Names that look like speech recognition (transcribe, whisper, asr, stt…) come first, the rest under "Other models"; choosing one fills the "Model" field.
- Testing with "Model" left empty: if the built-in default name (`gpt-4o-transcribe`) is not on this server, the program does not try it; it asks you to pick one from the list and test again.
- If the server has no `/models` API or the key is wrong, no list appears and you type the name as before. Changing the address hides the list.
- On the speech recognition side, tick "This is a service inside the company": a gateway uses a domain name, and without the tick it is treated as an external service.

**What does not work**: a speech model that is realtime streaming (the WebSocket Realtime API rather than `/audio/transcriptions`) is not supported. For a reasoning-type text model the program does not send a "reasoning effort", so translation may be slow; report it if subtitles cannot keep up.

**How far this was verified** (2026-12-01): unit tests; a fake gateway driven in a browser (no key, with key and both tests passing, save, reload, wrong key; Chinese, English and Indonesian UI); the saved settings file checked against the addresses the engine calls (`…/v1/chat/completions`, `…/v1/audio/transcriptions`). One site reported the speech recognition API "Test connection" succeeding against the group gateway. **Not verified yet**: we cannot reach the group gateway, so the LLM-side test and recognition quality and translation speed in real meetings have not been reported.

### Recognition server: one computer with a graphics card recognizes speech for everyone (r38)

Most staff computers cannot run the large models. The "meeting-room subtitle computer" covers one meeting that everyone watches together; the **recognition server** covers everyone holding their own meeting at their desk: the staff computer captures audio and cuts it into sentences as usual, sends each sentence to a computer with an NVIDIA graphics card, and gets the text back.

| | Meeting-room subtitle computer | Recognition server |
|---|---|---|
| For | One room, one meeting | Everyone's own meetings |
| What staff do | Scan a QR code and watch a page | Nothing; use the app as usual |
| Meetings at once | One | Several (measure it, see below) |
| Where translation runs | Subtitle computer | The staff computer, or the LLM |

**On the server computer (IT, once)**

1. Install the full installer and the NVIDIA GPU pack, install the models you want under "Model management" (Breeze ASR 25 for Chinese is recommended; large-v3-turbo or the per-language medium packs for the others) and assign a model per language.
2. IT settings → "Recognition server" → "Create a key". The key is **shown only once**; copy it right away. The settings file keeps only a hash, so nobody can read it later (replace it if it is lost).
3. Tick "Let other computers send audio to this computer for recognition" → "Save" → click "Restart the program now" when prompted.
4. Allow inbound 19781 in Windows Firewall (the same rule as for the subtitle computer); a fixed IP is recommended.
5. Click "Test how many meetings this computer can serve at once": synthesized speech simulates 1, 2, 4, 6, 8, 12 and 16 computers sending sentences at meeting pace, measures how long each sentence waits, and tells you roughly how many meetings it can carry (a sentence back within 3 seconds counts as fine). It takes a few minutes and cannot run while this computer is running subtitles.

**On staff computers**: IT settings → tick "Speech recognition API" → click "Company recognition server" → replace the IP in the address with the server's IP (its settings page shows the full address) → paste the key → "Test connection" → "Save". The model is always `pcg-whisper`; which real model is used is decided on the server.

**What to know**

- **Where audio goes**: only to that computer, processed in memory, never saved and never logged; the server only counts (sentences today, minutes, computers using it, wait per sentence). A private IP counts as inside the company automatically, so staff see no "sent outside" notice.
- **Server off, too busy, or network down**: that sentence is recognized on the staff computer instead and subtitles keep going, just with the small model for those sentences.
- **One sentence at a time per graphics card**; the rest queue. With more than 8 waiting or more than 10 seconds of waiting the server answers "busy" and the sender pauses for some seconds before trying again.
- **Graphics memory**: at most 3 models stay loaded; beyond that the least recently used is dropped (reloading takes a few seconds). Breeze ASR 25 takes about 3 GB and the others about 1.5 GB each (estimates). With many languages on an 8 GB card, using large-v3-turbo for all other languages saves memory.
- **Also used as the subtitle computer**: possible, but both share the same card, so sentences get a little slower when many people use it.
- **The connection is not encrypted**: plain http on the company network, so audio and the key are in clear text there. Do not use it across sites or untrusted networks.
- **Recognition only**: translation and minutes still run on the staff computer or the LLM.
- It serves the same purpose as the speech model on the group AI gateway: if the gateway is reachable and accurate enough, just use it. This feature is for sites that want models such as Breeze ASR 25 or cannot reach the gateway.

**How far this was verified** (2026-12-08): unit tests (key, audio, queue, model eviction, statistics, capacity test, routes); the settings page driven in a browser with a fake model; the pre-release automated test on a clean Windows machine sends audio over HTTP to the real small model and runs a short capacity test (**the cloud test machine has no graphics card, so it measures CPU speed**). **Not verified yet**: speed and capacity on a real graphics card, whether RTX 50-series cards work, and two computers talking over a real company network. Please click "Test how many meetings this computer can serve at once" on that computer and tell us the result.

### Renamed to “Lingu Meeting Translator”, with the helper Lingu (r39)

**Name**: screens, the desktop shortcut, the Start menu and the Windows “Installed apps” entry now say “Lingu Meeting Translator” (Chinese 靈咕會議翻譯, Indonesian Penerjemah Rapat Lingu, Vietnamese Phiên dịch cuộc họp Lingu, Hindi Lingu मीटिंग अनुवादक). The purpose is to tell it apart from the group's own tools. Features and how you use them have not changed.

**What did not change** (so computers on r38 or earlier update the usual way: small update, one-click update and the shared folder all work)

- Installer and update file names: `PCG-Meeting-Translator-Setup-….exe`, `PCG-Update-….exe`, `PCG-GPU-Pack-….exe`
- The install folder (`D:\PCG-live-whisper`), the settings file, where recordings and transcripts are kept
- The GitHub project address and the file names in the company shared folder

**After updating**

- Desktop and Start menu shortcuts with the old name are removed and replaced by ones with the new name (the old names in all five languages are removed).
- A shortcut a staff member copied elsewhere or pinned to the taskbar is not removed. It still works (it points to the same launcher) but keeps the old name and icon; ask them to pin it again.
- Windows caches icons: the new icon sometimes appears only after signing out and in again.

**Where Lingu appears**: next to the title on the staff page; on the subtitle page while nobody has spoken yet (it is replaced by subtitles as soon as they arrive, and is not shown in the black subtitle mode); in the tour and the “new version” dialog; the browser tab icon, the shortcuts and the installer. The IT settings page and the transcript page only have a small picture next to the title.

**Image files**: in `group/lingu/` (PNG, about 0.5 MB in total), served at `/simple/lingu/lingu-*.png`. These pictures **need no password** (they are public, like the tab icon); the source IP restriction still applies. Only PNG files in that folder whose names start with `lingu-` are served; any other name returns 404.

**Version numbers (preparing for a later change of format)**: r39 keeps the usual version number (`2026.12.9.r39`). From r39 the update check also understands three-part numbers such as `1.0.0`, in addition to the current "year.month.day.r+run", and always treats them as newer. If a later version switches to the new format, **computers on r38 or earlier will not understand it and will not show "new version"**: update them to r39 first, or reinstall with the full installer. The release notes of the version that switches will say so again.

**How far this was verified** (2026-12-09): unit tests (the image route, every picture used by the pages exists, the installer script removes the old shortcuts and keeps the file names and AppId); the real pages with a stand-in engine driven in a browser (light and dark, Chinese, Indonesian, Vietnamese, phone width); on GitHub, a clean Windows machine compiles the installer, installs silently, runs the self-check and opens the pages. **Not yet seen on a real computer**: whether the old shortcuts are fully removed after updating from r38, and whether the new icon appears right away. Please check on the first computer you update.

### Install roster and download statistics (0.10.0)

Two tools answer "how many computers have it, which version is each on, and who has not updated yet". Neither needs an extra server.

**1. Install roster (shows every computer)**

1. Inside the **company shared folder** set under "Updates" on the IT settings page, create a sub-folder named `roster`.
2. Permissions: **let staff write to the `roster` sub-folder only**; keep the level that holds the update files read-only (if staff could change the update files, other computers might install a tampered program).
3. From then on each computer writes one small file `<computer name>.json` into `roster` when the staff page is opened (at most about once every 6 hours).
4. IT settings page → "Updates" → "Install roster" → "Show roster": lists each computer's name, version and when it was last opened; computers that have not updated come first.

- **What is recorded**: computer name, version number and the time it was last opened. No account, no meeting content; written only to the company's own shared folder, never sent outside the company.
- **How to turn it off**: without the `roster` sub-folder nothing is recorded (the program never creates it). To stop, delete or rename the folder.
- **Who appears**: computers on 0.10.0 or later whose IT settings point to the same shared folder. Computers on r39 / 0.9.0 or older do not register; neither do computers with no shared folder set.
- **How "latest version" is decided**: the newest version found by the computer you press "Show roster" on (shared folder or GitHub); with "Check for new versions" off it only compares against that computer's own version.
- Computers **not opened for more than 30 days** are pointed out (possibly no longer in use); delete their file from `roster` to remove them.
- **Files in the folder are written by other computers**: the program only reads `.json` files with normal names up to 2 KB and shows the content as plain text; the computer name is whatever each computer reports and is not proof of identity.
- If the shared folder cannot be reached or written, nothing else is affected: writing happens in the background and is retried after 10 minutes.
- When a computer name contains non-ASCII characters or symbols, the file name uses underscores plus a short code (to avoid clashes); the roster still shows the original name.

**2. Download statistics (counts only)**

GitHub project page → Actions → "下載統計" (Download statistics) → Run workflow; after about half a minute the run summary shows how many times each version's full installer and small update were downloaded. You can also run `python -m group.download_stats` on any computer with Python. The report is in Chinese.

- These are file download counts, **not installed computers**: one person downloading twice counts twice, one installer can be used on many computers, and computers installed or updated from the shared folder are not visible at all.
- It only reads GitHub's public numbers and changes nothing.

**How far this was verified** (2026-12-10): unit tests (writing, reading, hostile files, no hang when the folder is unreachable); pressing "Show roster" on the real page in a browser in Chinese, English and Indonesian, also at phone width. **Not yet tried on a real Windows share (UNC path, domain permissions).**

## ③ Staff computers that need live subtitles

### Windows

1. Download the group edition into `C:\jt-live-whisper`:
   - With Git: `git clone https://github.com/fairy715/PCG-live-whisper.git C:\jt-live-whisper`
   - Without Git: on the GitHub page click Code → Download ZIP, unzip, and put **the files inside** into `C:\jt-live-whisper`
2. Open PowerShell as administrator:
   ```powershell
   cd C:\jt-live-whisper
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   When asked for a GPU server at the end, enter ②'s address (recognition goes to the GPU host, so personal computers do not need a good graphics card)
3. Set the LLM server: enter ②'s Ollama address the first time you open the WebUI (it is remembered)
4. The desktop shortcut created this way opens the full WebUI; create a bookmark for staff: **`http://localhost:19781/simple`** (the offline installer does not have this issue: its "Lingu Meeting Translator" shortcut opens the simple page)

### Mac

```bash
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper
bash install.sh
```

On first use, allow "Screen & System Audio Recording" for Terminal (you are prompted), then quit Terminal completely and open it again.

## Updating

```bash
cd ~/Apps/jt-live-whisper        # Windows: cd C:\jt-live-whisper
git pull
./install.sh                     # Windows: .\install.ps1 (adds packages the new version needs)
sudo systemctl restart jt-live-whisper-webui    # only on ①
```

When the original author releases a new version (the app shows "new version" at start), merge it into the group edition first, then update; do not use `--upgrade` directly. A weekly GitHub check opens an issue when the original project has news.

## Operations

| Item | Location / command |
|---|---|
| Service status, error log | `systemctl status jt-live-whisper-webui`, `journalctl -u jt-live-whisper-webui` |
| Job list of the simple page | `group_data/jobs.json` |
| Full log of one job | `group_data/job_<job id>.log` (staff see the job id on screen) |
| Recordings uploaded by staff | `recordings/simple/` |
| Minutes and transcripts | `logs/` |
| Health check | `./install.sh --doctor` |

**Recordings and outputs are never deleted automatically**: meeting recordings are sensitive data; clean them up regularly according to the company's data retention rules (e.g. keep 90 days).

### Problem reports (from r16)

* **Staff**: “Report a problem” at the bottom of the page → describe what happened → “Create report”. The browser downloads `PCG-report-<computer>-<date-time>.zip`, which staff send to IT. It can only be created on that computer (the logs are that computer's).
* **IT**: on the settings page, “Problem reports” lets you enter where staff send reports (email or Teams group); it is shown to staff. An email address also adds an “Email IT” button (subject and description filled in; staff attach the zip themselves). “Create a diagnostic file for this computer” on the same card creates one for IT; with “Allow other computers and phones to view subtitles” on, IT can also fetch it from their own computer with the IT password.
* **In the zip**: `summary.txt` (version, computer specs, memory, disk, GPU pack, model packs, browser, the staff description), `report.json` (the same plus the status and errors of the last 20 recording jobs and the live subtitle parameters), `config.json` (settings, **keys, passwords and hashes replaced with `***`**), `logs/` (last 400 lines of `webui.log`, `webui-error.log`, `update.log`, `install.log`, `gpu_check.log`, and the logs of the last 3 jobs, failed ones first).
* **Not in the zip**: recordings, transcripts, minutes, recording file names and meeting topics. Program logs may contain some subtitle text; staff can untick “Include recent program logs”.
* Each computer keeps only the last 10 diagnostic files (`group_data\reports\`).
* Diagnostic files may contain parts of meetings: **do not post them in a public GitHub issue**. The GitHub “Problem report” template only asks for the version, what happened and the steps.
