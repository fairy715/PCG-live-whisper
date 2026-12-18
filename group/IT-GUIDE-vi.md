# Phiên bản tập đoàn PCG: kiến trúc và cài đặt (dành cho IT)

[中文](INSTALL.md) · [English](IT-GUIDE-en.md) · [Bahasa Indonesia](IT-GUIDE-id.md) · [Tiếng Việt](IT-GUIDE-vi.md)

<!-- Khi sửa hướng dẫn này, cập nhật cả bốn ngôn ngữ (INSTALL.md, IT-GUIDE-en.md, IT-GUIDE-id.md, IT-GUIDE-vi.md). -->

Trang cài đặt IT hiện có tiếng Trung, tiếng Anh và tiếng Indonesia: hãy chọn **English** ở góc trên bên phải. Tên nút trong hướng dẫn này ghi theo giao diện tiếng Anh.

## Kiến trúc

```
                         ┌──────────────── Mạng nội bộ công ty ─────────┐
                         │                                              │
  Máy nhân viên (trình duyệt) │ ① Máy chủ ứng dụng (Linux, không cần GPU) │
  ───────────────────    │   ─────────────────────────────              │
  http://may-chu-ung-dung:19781/simple ─→ WebUI (gồm trang đơn giản /simple) │
  tải bản ghi âm lên → tải biên bản về │ hàng đợi: xử lý từng việc, còn lại chờ │
                         │   lưu trữ: recordings/, kết quả logs/        │
                         │        │ nhận dạng giọng nói │ dịch/tóm tắt  │
                         │        ▼                     ▼              │
                         │   ② Máy GPU (Ubuntu + NVIDIA)                │
                         │   ─────────────────────────────              │
                         │   Dịch vụ nhận dạng giọng nói GPU (cổng 8978) │
                         │   LLM Ollama (cổng 11434)                    │
                         │     dịch gemma4:26b, tóm tắt qwen3.8:27b     │
                         │        ▲                     ▲              │
  ③ Máy nhân viên cần phụ đề trực tiếp ─┘───────────────┘              │
  (cài trên từng máy Windows/Mac)                                       │
  thu âm thanh phát trên máy đó → http://localhost:19781/simple         │
                         └──────────────────────────────────────────────┘
```

| Vai trò | Chức năng | Phần cứng đề xuất |
|---|---|---|
| ① Máy chủ ứng dụng | Trang web, hàng đợi công việc, lưu bản ghi âm và biên bản | Linux (Ubuntu 22.04 / Debian 12 trở lên), 2 vCPU, RAM 4 GB, ổ đĩa tùy lượng ghi âm (một giờ m4a khoảng 30–60 MB) |
| ② Máy GPU | Nhận dạng giọng nói, dịch, tóm tắt (phần nặng nhất) | NVIDIA DGX Spark, hoặc RTX 4090/5090 (VRAM từ 24 GB) + RAM 64 GB; chạy nhận dạng và LLM cùng lúc |
| ③ Máy nhân viên | Chỉ người cần **phụ đề trực tiếp** mới cài | Windows 10/11 hoặc Mac; nhận dạng và dịch do ② đảm nhận nên máy văn phòng thông thường là đủ |

- **Chế độ cục bộ và máy chủ nội bộ: âm thanh và văn bản không ra khỏi mạng công ty.** Với Open WebUI của tập đoàn, văn bản được gửi đến các mô hình phía sau nó (hãy xác nhận luna/deepseek nằm trong tập đoàn); với "Dịch vụ AI bên ngoài", dữ liệu ra khỏi công ty (xem "Chế độ máy chủ: ba cách kết nối LLM" bên dưới)
- ① và ② có thể là một máy, nhưng tác giả gốc khuyên nên tách riêng: khi máy GPU chạy LLM, trang web và xử lý tệp ổn định hơn trên máy khác
- Phụ đề trực tiếp phải chạy trên chính ③: nó thu **âm thanh phát ra trên máy đó** (Teams, Zoom), máy chủ không lấy được

## Trước khi cài đặt

1. **Không dùng lệnh cài đặt một dòng của tác giả gốc** (`curl … jasoncheng7115 … | bash`, `irm … | iex`): lệnh này cài phiên bản gốc, không có các ngôn ngữ mới và trang đơn giản
2. **Không cập nhật bằng `./install.sh --upgrade`**: lệnh này tải phiên bản gốc và ghi đè phiên bản tập đoàn (phiên bản tập đoàn đã chặn và nhắc dùng git pull)
3. Kho mã có thể là riêng tư: tải về cần quyền GitHub (tài khoản, hoặc nhờ quản trị viên tạo deploy key chỉ đọc)

## ② Máy GPU

1. Cài driver NVIDIA và CUDA (`nvidia-smi` hiện được card đồ họa)
2. Cài Ollama và tải mô hình:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull gemma4:26b       # dịch
   ollama pull qwen3.8:27b      # tóm tắt, sửa bản chép lời
   ```
   Cho phép truy cập trong mạng LAN: thêm `OLLAMA_HOST=0.0.0.0` vào cấu hình systemd của Ollama, và chỉ mở tường lửa cho ① và dải mạng của máy nhân viên
3. Dịch vụ nhận dạng giọng nói GPU **không cần cài thủ công**: cuối quá trình cài ① sẽ hỏi về máy chủ GPU; nhập địa chỉ máy và dịch vụ được cài tự động qua SSH

## ① Máy chủ ứng dụng

```bash
# 1. Tải phiên bản tập đoàn (dùng tài khoản thường, không dùng root)
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper

# 2. Cài dạng máy chủ (WebUI chạy thường trực bằng dịch vụ systemd jt-live-whisper-webui)
bash install.sh --server
```

Trong quá trình cài:
- `sudo apt` bổ sung các gói hệ thống như ffmpeg
- **"Mật khẩu quản trị" và "mật khẩu chỉ đọc" chỉ in ra một lần: ghi lại ngay**
- Cuối cùng sẽ hỏi máy chủ GPU: nhập địa chỉ ②, dịch vụ nhận dạng giọng nói GPU được cài qua SSH
- Máy chủ LLM: đặt địa chỉ Ollama của ② trong WebUI (`http://may-chu-ung-dung:19781`, bằng mật khẩu quản trị), hoặc ghi vào `llm_host` trong `config.json`

### Trang cài đặt IT (không cần sửa tệp cấu hình)

Mở trang cài đặt IT **trên chính máy cần cài đặt** ("IT settings" ở cuối trang đơn giản):

- Máy nhân viên (cài bằng bộ cài ngoại tuyến): `http://localhost:19781/simple/admin`
- Máy chủ ứng dụng: `http://may-chu-ung-dung:19781/simple/admin`

1. **Lần đầu**: mở trên máy đó và đặt mật khẩu IT (ít nhất 6 ký tự). Sau đó lần nào cũng phải nhập, kể cả trên máy
2. **Chế độ** (Mode): chế độ cục bộ (CPU, dịch bằng M2M100, không có biên bản AI) / chế độ máy chủ (máy chủ LLM dịch và tạo biên bản AI; máy chủ GPU tùy chọn)
3. **Địa chỉ máy chủ**: nhập URL máy chủ LLM (bắt buộc) và máy chủ GPU (tùy chọn) → bấm "Test connection" → danh sách mô hình trên máy chủ hiện ra để chọn.
   Không có máy chủ GPU thì nhận dạng giọng nói ở lại máy này (dùng "mô hình nhận dạng cục bộ"); chỉ dịch và biên bản được gửi đến LLM
4. **Mật khẩu nhân viên**: cần nhập khi kết nối từ máy khác (trên máy thì không cần)
5. Bấm "Save": có hiệu lực khi phụ đề hoặc bản ghi âm tiếp theo bắt đầu; không cần khởi động lại

Cài đặt lưu trong cùng `config.json` (mật khẩu ở dạng băm), cùng định dạng với chương trình gốc.

### Cập nhật một lần bấm

Phần "Updates" trên trang cài đặt IT:

- **Kiểm tra phiên bản mới** (bật sẵn): khi có gói cập nhật nhỏ mới, nhân viên thấy "Có phiên bản mới" và "Cập nhật ngay" phía trên trang
  - **Số phiên bản (từ 0.9.0)**: nay là chính.phụ.sửa (ví dụ `0.9.0`); r39 (`2026.12.9.r39`) là phiên bản cuối cùng theo kiểu "năm.tháng.ngày.rN". **Máy đang dùng r38 hoặc cũ hơn không hiểu số mới và không được báo có 0.9.0 trở lên** (từ GitHub lẫn thư mục dùng chung): hãy cập nhật lên [r39](https://github.com/fairy715/PCG-live-whisper/releases/tag/v2026.12.9.r39) trước, hoặc phát gói cập nhật nhỏ để bấm đúp (các gói thư viện không đổi nên cài được trên r38 và cũ hơn); triển khai hàng loạt dùng `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`. Máy đang dùng r39 vẫn cập nhật một lần bấm như thường.
- **Ai được cập nhật**: nhân viên tự bấm (mặc định) / chỉ IT (cần mật khẩu IT)
- **Nguồn cập nhật**:
  1. **Thư mục dùng chung của công ty** (tùy chọn, ví dụ `\\fileserver\PCG\update`): đặt `PCG-Update-<phiên bản>.exe` và tệp `.sha256` cùng tên từ trang phát hành vào đó. Máy không có internet nhưng vào được mạng công ty cũng cập nhật một lần bấm được
  2. **Trang phát hành GitHub**: máy có internet tự động dùng (không dùng được khi kho mã chuyển sang riêng tư; khi đó dùng thư mục dùng chung)
- Sau khi bấm cập nhật: tải về (hoặc sao chép từ thư mục dùng chung) → so dấu vân tay tệp, không khớp thì xóa và không cài → đóng ứng dụng → cài → tự kiểm tra → tự mở lại; trang đang mở tự tải lại
  - **Cài trong nền (từ phiên bản tiếp theo)**: không có cửa sổ cài đặt và không có hộp thông báo. Nhân viên chỉ thấy ứng dụng tạm đóng và trang hiện "Đang cập nhật"; xong thì trang tự tải lại. Nếu cập nhật lỗi, trang hiện ngay lý do (dòng "[錯誤]" được ghi vào `update.log` trong lần cập nhật này) và nhắc nhân viên bấm "Báo lỗi" rồi gửi tệp cho IT. Máy đang dùng 0.11.1 hoặc cũ hơn cũng được cập nhật trong nền khi lên phiên bản này: bản cũ chạy tệp cập nhật có cửa sổ tiến trình, tệp cập nhật mới tự chạy lại trong nền và ghi "改在背景安裝" (chuyển sang cài trong nền) vào `update.log`
  - **Từ 0.11.1, khi cập nhật sẽ xóa luôn bản sao thừa của mô hình giọng nói**: các bộ cài đầy đủ đến 0.11.0 chứa cùng một mô hình Whisper hai lần (`hf_cache\blobs` trong thư mục cài đặt là bản thừa, khoảng 460 MB; chương trình đọc bản ở `hf_cache\models--…\snapshots`). Gói cập nhật nhỏ và bộ cài đầy đủ mới đều xóa bản thừa rồi mới tự kiểm tra. Chỉ xóa khi chắc chắn là bản trùng (không có lối tắt nào trong thư mục trỏ tới nó và bản còn lại có cùng kích thước); nếu không, hoặc không xóa được, chỉ ghi một dòng vào `update.log` và việc cập nhật vẫn tiếp tục. Bộ cài đầy đủ cũng giảm từ 2,0 GB xuống khoảng 1,6 GB
- Không cập nhật được khi đang chạy phụ đề trực tiếp hoặc xử lý bản ghi âm; phiên bản cần bộ cài đầy đủ chỉ hiện "liên hệ IT"
- Nhật ký: `group_data\update.log`; tệp đã tải: `group_data\updates\`
- **Tệp dấu vân tay `.sha256`**: mỗi gói cập nhật nhỏ có một tệp `.sha256` cùng tên, chứa dấu vân tay SHA-256 của tệp exe (một dòng, 64 ký tự)
  - Thư mục dùng chung: đặt `.exe` và `.sha256` cùng nhau; dấu vân tay được so trước khi cài, không khớp thì từ chối; không có `.sha256` vẫn cài, nhưng không kiểm tra
  - GitHub: không cần tệp này; ứng dụng đọc trực tiếp dấu vân tay của tệp đính kèm trên trang phát hành, không có thì không cài
  - Kiểm tra thủ công (PowerShell): `Get-FileHash .\PCG-Update-<phiên bản>.exe -Algorithm SHA256`; tệp nguyên vẹn khi mã băm trùng với nội dung `.sha256` (không phân biệt hoa thường)
- **Cửa sổ tính năng mới** (các bản cập nhật sau r19): khi nhân viên mở trang, cửa sổ "Có phiên bản mới" liệt kê tính năng mới của phiên bản này, có thể chọn "Cập nhật ngay" hoặc "Để sau"; chọn "Để sau" thì thông báo cập nhật vẫn nằm ở đầu trang như trước và cửa sổ không bật lại cho đến lần mở trang sau. Trong thư mục dùng chung có thể đặt thêm `PCG-Update-<phiên bản>.whats-new.json` (trang phát hành có kèm `whats-new.json`, chỉ cần đổi tên); không có tệp này thì chỉ hiện số phiên bản

### Chế độ máy chủ: ba cách kết nối LLM

"Server type" trên trang cài đặt IT:

| Loại | Khi nào dùng | URL | Khóa API |
|---|---|---|---|
| Open WebUI của tập đoàn | Hiện tại (luna, deepseek) | Địa chỉ mở Open WebUI trên trình duyệt | Bắt buộc |
| Máy chủ nội bộ | Khi có RTX Spark / DGX Spark, hoặc Ollama, vLLM tự dựng | `máy:11434` | Thường không cần |
| Cổng AI nội bộ của công ty (r37) | Cổng nội bộ tương thích OpenAI như LiteLLM; với cổng của tập đoàn hãy dùng "One-click setup" ở đầu trang | Địa chỉ cổng đến `/v1` | Bắt buộc |
| Dịch vụ AI bên ngoài | OpenAI, DeepSeek, Google Gemini, OpenRouter, Groq, v.v. | Bấm nút để điền base URL | Bắt buộc |

Máy chủ GPU (nhận dạng giọng nói) tách riêng với LLM; kết hợp tùy ý, ví dụ LLM dùng Open WebUI của tập đoàn, nhận dạng dùng RTX Spark riêng.
Nếu đã nhập máy chủ GPU nhưng lúc đó không kết nối được, nhận dạng tự chuyển sang mô hình nhỏ trên máy nhân viên, không bị treo.

#### Open WebUI của tập đoàn (luna, deepseek)

1. Tạo khóa API trong Open WebUI: đăng nhập → ảnh đại diện góc trên bên phải → Settings → Account → API keys → Create
   (Không thấy mục này: nhờ quản trị viên AI của tập đoàn bật API Keys trong "Admin settings → User permissions")
2. Trang cài đặt IT: chế độ "Server mode", loại "Group Open WebUI", nhập URL (ví dụ `https://ai.ten-mien-cong-ty`), dán khóa
3. Bấm "Test connection" và chọn trong danh sách: **dịch: luna** (nhanh, phụ đề trực tiếp không trễ), **biên bản: deepseek** (mô hình suy luận, chậm nhưng đầy đủ)
4. Không có máy chủ GPU thì để trống các ô GPU: nhận dạng chạy trên CPU của máy nhân viên (mô hình small)

Lưu ý: khóa là **cá nhân**, lượng dùng tính cho người tạo; nên tạo tài khoản riêng. Máy nhân viên phải truy cập được địa chỉ Open WebUI.

#### Máy chủ nội bộ (RTX Spark, DGX Spark)

Khi có máy, một máy có thể vừa làm "LLM" vừa làm "nhận dạng giọng nói GPU":

- **LLM**: cài Ollama trên Spark, tải mô hình và cho phép truy cập trong LAN (`OLLAMA_HOST=0.0.0.0`). Trên trang cài đặt IT chọn loại "Internal server" và nhập `IP-Spark:11434`
- **Nhận dạng giọng nói GPU**: Spark chạy dịch vụ nhận dạng GPU của tác giả gốc (`remote_whisper_server.py`, hỗ trợ DGX Spark aarch64).
  Nhập `IP-Spark` và cổng `8978` ở "GPU server" trên trang cài đặt IT
  - DGX Spark (DGX OS / Ubuntu): chạy `bash install.sh` từ một máy Linux hoặc Mac; khi được hỏi máy chủ GPU, nhập địa chỉ Spark; dịch vụ được cài qua SSH và tự chạy khi khởi động
  - Laptop RTX Spark (Windows on Arm): dịch vụ nhận dạng chỉ có bản Linux, phải cài trong WSL2; **cần kiểm tra thực tế khi máy về**
- Máy nhân viên kết nối dịch vụ GPU **chỉ qua URL**; không cần và không dùng SSH (dịch vụ chạy bằng systemd trên Spark)
- Chỉ có LLM mà không có nhận dạng GPU cũng được: vẫn dịch và tạo biên bản bình thường

#### Dịch vụ AI bên ngoài (OpenAI, DeepSeek, Gemini…)

- **Nội dung cuộc họp ra khỏi công ty** và tính phí theo lượng dùng: trước hết xác nhận phù hợp quy định dữ liệu của công ty; cuộc họp bảo mật hãy dùng Open WebUI hoặc máy chủ nội bộ
- Đăng ký khóa bằng tài khoản công ty và đặt hạn mức dùng hằng tháng trên trang của dịch vụ
- Chọn loại "External AI service" → bấm OpenAI / DeepSeek / Google Gemini / OpenRouter / Groq để điền URL → dán khóa → Test connection → chọn mô hình
- Các dịch vụ tương thích OpenAI khác cũng dùng được: nhập base URL theo tài liệu của họ (thường kết thúc bằng `/v1`). Không hỗ trợ Azure OpenAI (cách xác thực khác); hãy dùng OpenRouter hoặc proxy LiteLLM
- **Đến r39, chọn Groq làm LLM không dùng được (sửa ở 0.9.0)**: chương trình gọi LLM mà không gửi User-Agent, và Groq trả về HTTP 403 (error code: 1010) cho mọi yêu cầu như vậy, kể cả "Test connection". Dùng Groq làm API nhận dạng giọng nói thì không bị ảnh hưởng

##### Giới hạn sử dụng và "Translate subtitles with" (0.9.0)

Dịch vụ bên ngoài giới hạn lượng dùng mỗi phút, gói miễn phí càng thấp. Khối LLM trong trang cài đặt IT có thêm lựa chọn "Translate subtitles with" (dịch phụ đề bằng gì):

| Lựa chọn | Dịch phụ đề và bản ghi | Biên bản, ghi chú trực tiếp, giải thích AI | Khi nào chọn |
|---|---|---|---|
| The LLM (mặc định) | LLM | LLM | Máy chủ nội bộ, Open WebUI của tập đoàn, dịch vụ bên ngoài có trả phí |
| This computer's translation model | Máy tính này (M2M100, giống chế độ cục bộ) | LLM | Gói miễn phí của dịch vụ bên ngoài: chỉ dùng cho biên bản |

- Với "The LLM", khi chạm giới hạn (HTTP 429): câu phụ đề bị chặn, và trong khoảng thời gian máy chủ yêu cầu chờ (ít nhất 2 giây, nhiều nhất 10 phút, 20 giây nếu không nói rõ), sẽ tự động được dịch trên máy tính này, sau đó quay lại dùng LLM. Biên bản, ghi chú trực tiếp và giải thích AI thì chờ rồi gửi lại (tối đa 6 lần). Nếu máy tính này không có mô hình dịch, câu bị chặn vẫn hiện "dịch thất bại"
- Với "This computer's translation model": ghi chú trực tiếp dùng "Minutes model" (hoặc "Translation model" nếu để trống); trường "Translation model" chỉ còn dùng cho giải thích AI và sửa từ nghe nhầm
- Văn bản vẫn được gửi đến LLM (ghi chú và biên bản), nên phần hiển thị "dữ liệu gửi đi đâu" không đổi
- Trường cấu hình: `pcg_simple.translate_engine` (`local` = máy tính này; không có = LLM)
- Đã thử ngày 2026-12-10 với máy chủ mô phỏng (gồm cả 429); việc chuyển sang dịch cục bộ chưa được thử trong cuộc họp thật với khóa thật

**Chỉ dùng Groq GPT OSS 120B miễn phí cho biên bản**: chế độ "Server mode" → loại "External AI service" → bấm Groq → dán khóa → Test connection → "Translate subtitles with": "This computer's translation model" → "Minutes model": `openai/gpt-oss-120b` ("Translation model" cũng điền `openai/gpt-oss-120b`; **không dùng `openai/gpt-oss-20b`**, xem kết quả đo bên dưới) → Save.

**Kết quả đo (2026-12-10, gói miễn phí Groq, `group/bench_llm.py`, [kết quả đầy đủ bằng tiếng Trung](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md))**: GPT OSS 120B dịch đủ 12 câu ở mỗi hướng trong 10 hướng, 0,6–0,8 giây mỗi câu; khi xem lại có 6 câu sai rõ ràng (ví dụ tiếng Trung→tiếng Việt đổi "thứ Tư tuần sau" thành thứ Ba). Ghi chú trực tiếp đúng định dạng 4/4 lần, và biên bản tìm thấy cả 9 việc cài sẵn trong bản ghi. Gói miễn phí cho phép 8.000 token mỗi phút và 1.000 yêu cầu mỗi ngày, mỗi câu dịch dùng khoảng 820 token: khoảng 9 câu mỗi phút, không đủ cho phụ đề trực tiếp, nhưng đủ cho biên bản (khoảng 6 yêu cầu mỗi cuộc họp). Các câu thử do tác giả chương trình viết, không phải người bản ngữ.

**Không nên dùng GPT OSS 20B (cùng ngày, cùng bộ thử, [kết quả đầy đủ bằng tiếng Trung](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md))**: ở gói miễn phí hạn mức của nó bằng 120B (8.000 token mỗi phút), nên đổi sang nó không giúp ít bị chặn hơn. Có 9 câu dịch sai rõ ràng (120B: 6 câu). Biên bản sau cuộc họp được chạy hai lần, cả hai lần chỉ tìm được 2 trong 9 việc đã cài sẵn; phần quyết định và việc cần làm hoàn toàn trống. Nguyên nhân: mô hình dùng hết hạn mức đầu ra để suy nghĩ và không viết câu trả lời (máy chủ báo `finish_reason: length`, nội dung trống); 2 trong 8 yêu cầu ghi chú trực tiếp cũng thất bại. Đến r39 chương trình không cảnh báo trường hợp này: bạn chỉ nhận được một biên bản rất ít nội dung. **Từ 0.9.0 có cảnh báo**: biên bản bắt đầu bằng "⚠ 這份會議紀錄可能不完整" (biên bản này có thể chưa đầy đủ: mô hình không viết xong N câu trả lời), và khi ghi chú trực tiếp thất bại hai lần liên tiếp, bảng ghi chú trên trang phụ đề ghi "Ghi chú trực tiếp đã vài phút chưa được cập nhật" (thất bại một lần thì không báo, vì lượt sau sẽ tổng hợp luôn các câu đó). Nếu thấy một trong hai cảnh báo này, hãy đổi mô hình.

**Mô hình dịch trên máy tính này kém hơn mô hình lớn rất nhiều (đo ngày 2026-12-12, cùng bộ câu, [kết quả đầy đủ](docs/bench/mt-local-m2m100-madlad-2026-12-12.md))**: mô hình lớn sai rõ khoảng 6 câu trong 120 câu. M2M100 có sẵn sai rõ ở khoảng 35 trong 48 câu giữa tiếng Indonesia/tiếng Việt và tiếng Trung (tỷ lệ đạt thành "lãi suất", khuôn thành "in"), 0,8–1,4 giây mỗi câu. Gói MADLAD-400 sai ít hơn (khoảng 26 câu) nhưng **tự thêm nội dung không có trong câu gốc** ở khoảng 10 trong 48 câu, và chậm gấp ba (2,6–4,4 giây). Chỉ dùng "mô hình dịch của máy tính này" để nắm ý chính; cuộc họp quan trọng hãy dùng mô hình lớn. Số câu sai do người phát triển tự đánh giá, không phải người bản ngữ. Chạy lại: GitHub → Actions → "本機翻譯模型比較".

**Không dùng Gemma 26B qua API của Google để dịch (đo ngày 2026-12-12, khóa gói miễn phí, [kết quả đầy đủ](docs/bench/llm-gemma-4-26b-google-2026-12-12.md))**: `gemma-4-26b-a4b-it` là mô hình dịch mặc định của tác giả gốc (chạy trên máy chủ GPU riêng, tắt chế độ suy nghĩ). Trên API của Google, 120 câu dịch không có câu nào dùng được (96 câu nhận HTTP 503 hoặc hết thời gian chờ; còn lại là phần suy nghĩ của mô hình), ghi chú trực tiếp thất bại 4/4 lần; chỉ biên bản sau cuộc họp làm được (tìm đủ 9 việc cài sẵn, 87 giây). Khi dùng Google, hãy dùng `gemini-3.5-flash-lite` để dịch.

**`qwen/qwen3.8-27b` trên Groq phù hợp để làm biên bản (đo ngày 2026-12-12 ở gói miễn phí của Groq với cùng bản ghi lời, [kết quả đầy đủ bằng tiếng Trung](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md))**: biên bản sau cuộc họp tìm đủ 9 việc được cài sẵn và đầy đủ nhất trong các mô hình đã thử (9 sự việc, 7 việc cần làm); đây là cùng mô hình mà tác giả gốc chọn làm mô hình biên bản mặc định (`qwen3.8:27b`). Gói miễn phí cho 7.000 token đầu vào và 1.000 token đầu ra mỗi phút, 1.000 yêu cầu mỗi ngày: bản ghi lời 7 phút mất 132 giây (8 yêu cầu bị giới hạn; chương trình chờ rồi gửi lại), nên một cuộc họp một giờ ước tính mất hơn mười phút (chưa đo). **Không dùng nó để dịch phụ đề**: 4 trong 24 câu Indonesia↔Trung sai rõ (số đơn mua hàng thành "số đơn bán hàng", yield thành "tỷ lệ sản xuất", có `Keriterjemahan:` thừa ở đầu bản dịch), và 1.000 token đầu ra mỗi phút không đủ. **Đến 0.10.1, ghi chú trực tiếp bằng tiếng Trung có lẫn chữ Giản thể**: chương trình vốn đã chuyển Giản thể sang Phồn thể ở biên bản sau cuộc họp, còn ghi chú trực tiếp được bổ sung từ 0.11.0 (ghi chú tiếng Trung luôn được chuyển sang Phồn thể Đài Loan; ngôn ngữ khác giữ nguyên); khi "Dịch phụ đề bằng" đặt là mô hình dịch trên máy này thì ghi chú trực tiếp dùng mô hình biên bản, nên đến 0.10.1 chọn Qwen ở đó sẽ gặp hiện tượng này. Cài đặt giống đoạn GPT OSS 120B ở trên, với `qwen/qwen3.8-27b` là mô hình biên bản.

**Với Google Gemini, dùng `gemini-3.5-flash-lite`: từ 0.10.1, bấm nút "Google Gemini" sẽ tự điền cả mô hình dịch và mô hình biên bản (đến 0.10.0 phải tự gõ) (đo ngày 2026-12-12 bằng khóa gói miễn phí và cùng bộ câu, [kết quả đầy đủ bằng tiếng Trung](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md))**: cả 12 câu ở mỗi hướng trong 10 hướng đều được dịch, không bị chặn, 0,5–0,6 giây mỗi câu; xem lại thì 6 câu sai rõ ("yield" bị dịch thành sản lượng, tỷ lệ hoàn thành hoặc hiệu suất ở 3 câu; một câu Việt→Indonesia bị dính chữ không có dấu cách). Khuôn, ngày tháng và số đơn hàng đều đúng. Cùng ngày, `gemini-3.1-flash-lite` hết thời gian chờ ở 5 câu; `gemini-3.5-flash`, `gemini-3.8-flash` và `gemini-4-hydrogen` mất 7–17 giây trở lên mỗi câu ở gói miễn phí và cũng hết thời gian chờ, quá chậm cho phụ đề trực tiếp (gói miễn phí chỉ khoảng 20 yêu cầu mỗi ngày cho các mô hình này nên mỗi mô hình chỉ thử 12 câu; chưa đo tốc độ ở gói trả phí). Hạn mức miễn phí của Flash-Lite là 15 yêu cầu mỗi phút (ngày 2026-12-12 chúng tôi gửi liên tục cho đến khi Google từ chối, và thông báo từ chối ghi con số đó; chưa đo giới hạn theo ngày, bên thứ ba báo là 500). `gemini-3.5-flash` và `gemini-3.8-flash` dùng miễn phí được, nhưng thông báo từ chối của Google ghi rõ **5 yêu cầu mỗi phút và 20 mỗi ngày** (lượng dùng của `gemini-3.5-flash` được tính dưới tên `gemini-3.6-flash`; với `gemini-3.8-flash`, 13 trong 16 yêu cầu hôm đó là lỗi máy chủ và vẫn bị tính vào 20 lần): không đủ cho một cuộc họp, nên dùng gói trả phí cho cuộc họp thật; nội dung gửi qua gói miễn phí có thể được Google dùng để cải thiện sản phẩm. **Biên bản và ghi chú trực tiếp cũng đã được thử**: ghi chú trực tiếp đúng định dạng 4 trên 4 lần (1,0–1,4 giây mỗi lần); biên bản sau cuộc họp chạy 5 lần, lần nào cũng tìm đủ 9 việc được cài sẵn, mỗi biên bản 5–6 giây. Ở hai lần đầu, JSON của phần tóm tắt bị hỏng (một lần thiếu dấu `}` ở cuối, một lần có vài ký tự lạ sau dấu ngoặc kép đóng), và đến 0.10.0 phần tóm tắt sẽ hiện nguyên `{"summary":"…`; từ 0.10.1 chương trình đọc lại được đúng, và 3 lần liên tiếp sau khi sửa đều bình thường. `gemini-3.5-flash` viết biên bản đầy đủ hơn một chút (khoảng một phút mỗi cuộc họp), nên ở gói trả phí có thể đổi mô hình biên bản sang nó. Google trả về tên mô hình có tiền tố `models/`; từ 0.10.1 danh sách sẽ bỏ tiền tố này (`gemini-3.5-flash-lite` hay `models/gemini-3.5-flash-lite` đều dùng được).

Các trường cấu hình (để xử lý sự cố): `llm_url`, `llm_api_key`, `llm_api_style` (`openwebui` / `openai` / không có = nội bộ, tự nhận diện), `remote_whisper.host`.

Nên giới hạn thêm IP nguồn (chỉ dải mạng công ty) trong "Cài đặt bảo mật" của WebUI đầy đủ.

**URL cho nhân viên: `http://may-chu-ung-dung:19781/simple`** (WebUI đầy đủ ở `/`, dành cho IT)

### Đăng ký khóa API bên ngoài (Google, Groq)

Các phương án như "Everything on Google" và "Google + Groq" (mục tiếp theo) cần có khóa. Khóa nên do IT hoặc người được công ty chỉ định đăng ký bằng **tài khoản công ty**, không dùng tài khoản cá nhân (lượng dùng và hóa đơn ghi dưới tên chủ tài khoản; người đó nghỉ việc thì khóa cũng mất theo). Hướng dẫn có hình bằng tiếng Indonesia: [PANDUAN-IT-BERGAMBAR-id.md](PANDUAN-IT-BERGAMBAR-id.md).

**Kiểm tra trước khi đăng ký**

- **Dữ liệu nào ra khỏi công ty**: khi dùng API nhận dạng giọng nói của Google, **âm thanh** cuộc họp được gửi tới Google; LLM nhận văn bản phụ đề, bản ghi và nội dung biên bản. Ô "Where data goes" ở đầu trang cài đặt IT liệt kê điều này, và trang nhân viên hiện thông báo màu cam.
- **Quy định dữ liệu của công ty có cho phép không**. Cuộc họp bảo mật hãy dùng Open WebUI của tập đoàn, máy chủ GPU của công ty, hoặc tắt API bên ngoài.
- **Miễn phí và trả phí**:
  - Giới hạn gói miễn phí rất thấp, không đủ cho một cuộc họp, chỉ để dùng thử. Đo vào 2026-12: Google `gemini-3.5-flash-lite` 15 yêu cầu mỗi phút; `gemini-3.5-transcribe` 3 mỗi phút và 25 mỗi ngày; Groq 1.000 yêu cầu mỗi ngày và 1.000 token đầu ra mỗi phút.
  - Nội dung gửi qua gói miễn phí của Google có thể được Google dùng để cải thiện sản phẩm; họp thật hãy dùng khóa trả phí.
  - Groq xử lý dữ liệu được gửi tới như thế nào: hãy đọc điều khoản dịch vụ và chính sách quyền riêng tư của Groq trước khi đăng ký (tài liệu này chưa kiểm tra).
- **Ai trả tiền và hạn mức hằng tháng**: cả hai dịch vụ đều đặt được hạn mức chi tiêu hằng tháng (cách làm ở dưới).

**Google (Gemini API)**

1. Đăng nhập Google AI Studio bằng tài khoản Google của công ty: <https://aistudio.google.com/apikey>
2. Bấm "**Create API key**", đặt tên và chọn một dự án Google Cloud. Nếu chưa có dự án, tạo ngay trong danh sách chọn đó. Lần đầu dùng, AI Studio có thể đã tự tạo sẵn một dự án và khóa.
3. Sao chép khóa (bắt đầu bằng `AIza`).
4. **Chuyển sang trả phí**: ở trang API keys hoặc Projects, bấm "**Set up billing**" cạnh dự án, rồi liên kết hoặc tạo tài khoản Cloud Billing và thêm phương thức thanh toán. Sau khi liên kết, việc nâng cấp diễn ra tự động và thường có hiệu lực ngay. Nếu được yêu cầu nạp tiền trước, làm theo hướng dẫn trên màn hình.
5. **Hạn mức hằng tháng**: trang "**Spend**" trong AI Studio → "**Monthly spend cap**" → "**Edit spend cap**". Cần vai trò editor, owner hoặc admin của dự án. Google ghi đây là tính năng thử nghiệm, và hóa đơn trễ khoảng 10 phút nên có thể vượt hạn mức một chút; hãy đặt thấp hơn ngân sách một ít.
6. Theo gợi ý của phương án, dán cùng một khóa vào hai chỗ: "API key" của LLM và khóa API nhận dạng giọng nói.

**Groq**

1. Đăng nhập <https://console.groq.com> bằng tài khoản công ty.
2. Chọn "**API Keys**" → "**Create API Key**" → đặt tên, và **sao chép ngay** (bắt đầu bằng `gsk_`; có thể không xem lại được khóa đầy đủ, phải tạo khóa mới).
3. **Chuyển sang trả phí (Developer)**: Settings → **Billing**, thêm phương thức thanh toán.
4. **Hạn mức hằng tháng**: Settings → Billing → **Limits**, nhập số tiền mỗi tháng (chỉ tài khoản trả phí). Lượng dùng được ghi trễ khoảng 10–15 phút nên có thể vượt một chút. Khi chạm hạn mức Groq từ chối các yêu cầu tiếp theo: không tạo được biên bản, và nhận dạng giọng nói quay về máy này.
5. Giới hạn hiện tại: <https://console.groq.com/settings/limits>
6. "Google + Groq": dán khóa Groq ở "Use a separate LLM for minutes"; "Minutes only: Groq": dán vào "API key" của LLM.

Tên các nút ở trên được viết vào 2026-12-15 theo tài liệu hóa đơn của Google ([Billing](https://aistudio.google.com/docs/billing)) và bản tóm tắt của bên thứ ba cho Groq; chưa làm thử từ đầu đến cuối. Cả hai dịch vụ thường đổi giao diện; tài liệu chính thức là chuẩn.

**Giữ khóa an toàn**

- Đừng gửi khóa qua email, ứng dụng chat hay Teams, cũng đừng ghi vào tài liệu dùng chung hoặc GitHub. IT dán trực tiếp vào trang cài đặt của từng máy.
- Khóa được lưu trong `config.json` của máy đó. Trang cài đặt chỉ hiện "API key: set", nhân viên không xem được, và tệp chẩn đoán "Report a problem" che khóa đi.
- Không thể đưa khóa vào bộ cài (bộ cài là công khai), nên IT dán một lần trên mỗi máy.
- Nếu một khóa dùng cho nhiều máy, lượng dùng và giới hạn được tính chung cho cả tài khoản. Muốn tách riêng, đăng ký mỗi nhà máy một khóa.
- **Khóa bị lộ hoặc người phụ trách nghỉ việc**: xóa khóa đó trong AI Studio hoặc Groq, tạo khóa mới và dán lại trên từng máy.
- Khi chuyển sang dịch vụ khác (host khác), trang cài đặt tự đánh dấu "Delete the saved API key", nên khóa cũ không bị gửi tới dịch vụ mới.

### Các phương án kết hợp: nhận dạng giọng nói, dịch và biên bản (0.11.0)

Nhận dạng giọng nói, dịch phụ đề và biên bản là ba việc riêng, mỗi việc có thể dùng một dịch vụ khác nhau. Trang cài đặt IT có thêm thẻ “**Setups**” (bên dưới “One-click setup” của cổng AI tập đoàn) liệt kê năm cách kết hợp đã đo dưới đây; nút “**Fill in**” điền URL và tên mô hình vào trang.

- **Khóa không bao giờ được điền sẵn**; hãy tự dán. Nếu chuyển sang dịch vụ khác (máy chủ khác) trong khi đang lưu một khóa, ô “Delete the saved API key” sẽ tự được đánh dấu: khóa cũ không bị gửi sang dịch vụ mới.
- “Fill in” chỉ điền các ô: bấm từng nút kiểm tra một lần rồi bấm “Save” ở cuối trang. Tải lại trang để bỏ.
- Cổng AI của tập đoàn không nằm trong thẻ này (dùng “One-click setup” ở phía trên): các mô hình của cổng chưa được đo bằng cùng bộ câu.
- Gói miễn phí của Google và Groq có giới hạn theo phút và theo ngày, không đủ cho một cuộc họp thật; hãy dùng khóa trả phí (với gói miễn phí, Google có thể dùng nội dung để cải thiện sản phẩm).

| Phương án | Nhận dạng giọng nói | Dịch phụ đề | Biên bản, sửa bản ghi lời, ghi chú trực tiếp | Dữ liệu đi đâu | Khóa | Khi nào chọn |
|---|---|---|---|---|---|---|
| **Tất cả dùng Google** | Google `gemini-3.5-transcribe-live` | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Âm thanh và văn bản đến Google | 1 | Không có hạn chế đặc biệt: nhận dạng chính xác nhất, đơn giản nhất |
| **Google + Groq** | như trên | như trên | Groq `qwen/qwen3.8-27b` | Âm thanh đến Google; văn bản đến Google và Groq | 2 | Muốn biên bản đầy đủ nhất |
| **Âm thanh không ra khỏi công ty** | Máy này, hoặc máy chủ GPU / máy chủ nhận dạng của công ty | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Chỉ văn bản đến Google | 1 | Âm thanh không được ra khỏi công ty |
| **Tất cả trên máy chủ GPU của công ty** (cách của tác giả gốc) | Máy chủ GPU của công ty | Ollama `gemma4:26b` | Ollama `qwen3.8:27b` | Không có gì ra ngoài | không cần | Có máy chủ cỡ DGX Spark |
| **Chỉ cần biên bản: Groq + dịch trên máy này** | Máy này | Máy này (M2M100) | Groq `qwen/qwen3.8-27b` | Chỉ văn bản đến Groq | 1 (khóa miễn phí dùng được) | Dùng thử, không có ngân sách; phụ đề chỉ hiểu đại ý |

Phương án thứ hai dùng “**Use a separate LLM for minutes**”, mới có ở phiên bản này (mô tả bên dưới).

#### Số liệu đo của từng phần

Tất cả được đo bằng bộ dữ liệu công khai hoặc câu tự đặt, không dùng bản ghi âm của công ty; bản ghi sạch và câu tự đặt dễ hơn cuộc họp thật, nên chỉ dùng các con số để so sánh.

**Nhận dạng giọng nói** (tỷ lệ lỗi, càng thấp càng tốt)

| Mô hình | Tiếng Trung | Tiếng Indonesia | Tiếng Việt | Tiếng Hindi | Tiếng Anh | Trung-Anh xen kẽ | Số câu |
|---|---|---|---|---|---|---|---|
| Google `gemini-3.5-transcribe-live` | **4,6%** | **2,2%** | **4,0%** | **9,9%** | **3,1%** | **15,8%** | 40 câu mỗi loại |
| Whisper large-v3-turbo (cùng 40 câu) | 5,6% | 6,6% | 9,3% | 30,7% | 4,5% | 22,7% | 40 câu mỗi loại |
| Whisper large-v3-turbo (cần card đồ họa) | 5,9% | 6,0% | 9,0% | 31,5% | 4,8% | 18,2% | 200 câu mỗi loại |
| Breeze ASR 25 (MediaTek, cần card đồ họa) | 5,6% | — | — | — | — | 15,2% | 200 câu mỗi loại |
| Whisper small (có sẵn, không cần card đồ họa) | 9,8% | 14,9% | 20,9% | 57,1% | 6,2% | 25,7% | 200 câu mỗi loại |

Nguồn: các mục “Kết quả đo: tỷ lệ lỗi của từng mô hình” và “Kết nối Google” ở phía dưới. Tác giả gốc cũng khuyên dùng large-v3-turbo.

**Dịch phụ đề** (cùng 12 câu × 10 chiều = 120 câu; “lỗi rõ ràng” do tác giả chương trình tự đọc và đếm, không phải người bản ngữ)

| Mô hình | Có bản dịch | Lỗi rõ ràng | Mỗi câu | Kết quả đầy đủ |
|---|---|---|---|---|
| Google `gemini-3.5-flash-lite` | 120/120 | 6 | 0,5–0,6 giây | [báo cáo](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 120/120 | 6 | 0,6–0,8 giây (gói miễn phí hay bị chặn) | [báo cáo](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| Groq `qwen/qwen3.8-27b` | 24/24 (chỉ đo Indonesia↔Trung) | 4 | 0,3–0,4 giây | [báo cáo](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| `gemma4:26b` trên máy chủ riêng (tác giả gốc) | chúng tôi chưa đo (không có máy) | chưa đo | trung vị 0,8 giây (tác giả gốc đo trên DGX Spark) | `CHANGELOG.md` của tác giả gốc |
| `gemma-4-26b-a4b-it` qua API của Google | **0/120 dùng được** | — | phần lớn HTTP 503 hoặc hết thời gian chờ | [báo cáo](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| M2M100 trên máy này (có sẵn) | 117/120 | khoảng 35 trong 48 câu Indonesia/Việt↔Trung | 0,8–1,4 giây (không có card đồ họa) | [báo cáo](docs/bench/mt-local-m2m100-madlad-2026-12-12.md) |
| MADLAD-400 3B trên máy này (gói mô hình) | 113/120 | khoảng 26 trong 48 câu đó, trong đó khoảng 10 câu tự thêm nội dung không có trong bản gốc | 2,6–4,4 giây | như trên |

**Biên bản sau cuộc họp** (cùng một bản ghi lời 7 phút, 36 đoạn, cài sẵn 9 việc cần bắt được)

| Mô hình | Bắt được | Liệt kê được bao nhiêu | Thời gian | Kết quả đầy đủ |
|---|---|---|---|---|
| Groq `qwen/qwen3.8-27b` | 9/9 | 9 sự việc, 7 việc cần làm (đầy đủ nhất) | 132 giây (gói miễn phí bị chặn 8 lần) | [báo cáo](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| Google `gemini-3.5-flash-lite` | 9/9 (cả 5 lần chạy) | 2–5 sự việc, 5–6 việc cần làm | 5–6 giây | [báo cáo](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 9/9 | — | 135 giây (gói miễn phí bị chặn 7 lần) | [báo cáo](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| `gemma-4-26b-a4b-it` qua API của Google | 9/9 | 7 sự việc, 6 việc cần làm | 87 giây | [báo cáo](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| Groq `openai/gpt-oss-20b` | **2/9** | quyết định và việc cần làm để trống | — | [báo cáo](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md) |
| `qwen3.8:27b` trên máy chủ riêng (tác giả gốc) | chúng tôi chưa đo | mặc định của tác giả gốc: sau khi sửa bản ghi lời 342 đoạn, tỷ lệ lỗi ký tự tiếng Anh giảm từ 9,67% xuống 9,48% | — | `BENCHMARKS.md` của tác giả gốc |

**Ghi chú trực tiếp** (tiếng Trung và tiếng Indonesia, mỗi thứ 2 lượt): `gemini-3.5-flash-lite` 4/4 đúng định dạng, mỗi lượt 1,0–1,4 giây; Groq `qwen/qwen3.8-27b` 4/4, 1,6–4,4 giây (đôi khi viết chữ Hán giản thể; chương trình chuyển sang phồn thể); Groq `openai/gpt-oss-120b` 4/4, 3,4–4,1 giây; Gemma 26B qua API của Google thất bại cả 4 lượt.

**Nhìn vào số liệu thấy gì**

- **Nhận dạng**: `gemini-3.5-transcribe-live` của Google chính xác hơn Whisper large-v3-turbo ở cả sáu ngôn ngữ, rõ nhất là tiếng Indonesia, tiếng Việt và tiếng Hindi. Nếu âm thanh phải ở lại trong công ty: máy có card đồ họa dùng Breeze ASR 25 cho tiếng Trung và large-v3-turbo cho các ngôn ngữ khác; máy không có card chỉ có mô hình small có sẵn, sai nhiều ngoài tiếng Trung và tiếng Anh.
- **Dịch**: hãy dùng LLM. `gemini-3.5-flash-lite` nhanh và không lần nào bị chặn; các mô hình dịch trên máy này chỉ cho biết đại ý (MADLAD-400 còn tự bịa nội dung).
- **Biên bản**: Qwen 27B liệt kê đầy đủ nhất; Flash-Lite nhanh hơn nhiều nhưng ngắn gọn hơn. Muốn cả hai thì dùng “Google + Groq”.
- **Không nên dùng**: Gemma 26B qua API của Google để dịch (không câu nào dùng được); GPT OSS 20B để làm biên bản (chỉ bắt được 2 trong 9 việc).
- **Giữ tất cả trong công ty** thì cần một máy chủ: `gemma4:26b` cần khoảng 17 GB và `qwen3.8:27b` khoảng 18 GB bộ nhớ; card đồ họa của laptop (thường 4–8 GB) không chạy nổi. Chúng tôi không có máy như vậy nên số liệu ở hàng đó là của tác giả gốc.

#### Use a separate LLM for minutes (dùng một LLM khác cho biên bản)

Trong khối “Servers” của trang cài đặt IT, bên dưới “Minutes (summary) model”, có thêm ô đánh dấu “**Use a separate LLM for minutes**”. Đánh dấu, điền loại, URL và khóa của máy chủ đó, bấm “Test this server” (danh sách chọn của “Minutes (summary) model” sẽ hiện các mô hình của máy chủ đó) rồi bấm “Save”.

| Việc | Gửi đến | Mô hình |
|---|---|---|
| Dịch phụ đề và bản ghi lời | máy chủ chính | Translation model |
| AI dịch lại và giải thích, sửa từ nghe nhầm | máy chủ chính | Translation model |
| Ghi chú trực tiếp | máy chủ thứ hai | Minutes (summary) model |
| Biên bản sau cuộc họp, sửa bản ghi lời của tệp ghi âm | máy chủ thứ hai | Minutes (summary) model |

- **Mỗi máy chủ dùng khóa riêng**: khóa của máy chủ chính không bao giờ bị gửi sang máy chủ thứ hai và ngược lại. Nếu đổi URL của máy chủ thứ hai (máy chủ khác) thì phải dán lại khóa; khóa đã lưu không được dùng lại.
- **Khi không kết nối được máy chủ thứ hai**: biên bản và việc sửa bản ghi lời lần đó bị bỏ qua (không gửi sang máy chủ chính, vì máy đó nhiều khả năng không có mô hình này); ghi chú trực tiếp quay về máy chủ chính với mô hình dịch.
- **Không có tác dụng** ở chế độ cục bộ, hoặc khi máy chủ thứ hai trùng máy chủ và cổng với máy chủ chính (không cho lưu; hãy bỏ đánh dấu và chỉ cần điền mô hình khác vào “Minutes (summary) model”).
- Mục “Where data goes” liệt kê cả hai máy chủ; chỉ cần một máy ở ngoài công ty là được ghi là gửi ra ngoài.
- “One-click setup” của cổng AI tập đoàn sẽ bỏ đánh dấu ô này (một cổng là đủ).
- Trường cấu hình (để gỡ lỗi): `sum_llm_url`, `sum_llm_api_style`, `sum_llm_api_key`, `pcg_simple.sum_llm_gateway`.
- **Đã kiểm chứng đến đâu** (2026-12-12): thử với hai máy chủ giả lập để xem từng yêu cầu được gửi đến máy nào, kèm khóa nào; trang cài đặt IT được bấm thử trực tiếp trên trình duyệt (tiếng Trung, tiếng Anh, tiếng Indonesia, cả chiều rộng điện thoại); đã chạy với khóa thật theo kiểu “Google dịch + Groq làm biên bản”: cả 36 yêu cầu đều mang khóa của đúng máy chủ đó, 24/24 câu có bản dịch, ghi chú trực tiếp đúng 4/4 lượt, biên bản bắt được cả 9 việc cài sẵn ([kết quả đầy đủ](docs/bench/llm-two-servers-google-groq-2026-12-12.md)). **Chưa thử trên máy Windows thật trong một cuộc họp thật.**

## Cài đặt ngoại tuyến trên máy nhân viên (không cần internet hay máy chủ GPU)

**Xem [windows/README.md](windows/README.md)**: bộ cài đơn, mặc định chế độ cục bộ (CPU);
khi có máy chủ GPU, IT chỉ cần chuyển trên `/simple/admin`. Mục "③" bên dưới là cách cài khác khi có internet.

### Mức dùng CPU (khi máy nhân viên tự nhận dạng)

Khi phụ đề trực tiếp và bản ghi âm chạy trên CPU của máy nhân viên (chế độ cục bộ, hoặc chế độ máy chủ chỉ kết nối máy chủ LLM):

- Nhận dạng giọng nói + dịch cục bộ cộng lại chỉ dùng khoảng **3/4 số nhân**, không bao giờ vượt quá số nhân vật lý (laptop 4 nhân: nhận dạng 2–3, dịch 1), chừa chỗ cho Teams và chương trình khác
- Trên Windows tiến trình chạy ở mức ưu tiên **thấp hơn bình thường**: khi CPU bận, chương trình đang dùng được ưu tiên, Teams và chuột không bị giật
  - **Tự trở lại mức bình thường khi phụ đề bị chậm** (r20): nếu một đoạn âm thanh chờ nhận dạng quá 6 giây (ví dụ video Teams dùng hết CPU), mức ưu tiên tạm trở lại bình thường; phụ đề chậm hơn một chút nhưng vẫn hiện. Sau 30 giây liên tục theo kịp thì hạ lại. Trước đây, trên laptop 2 nhân khi mở Teams phụ đề dừng hẳn, đóng Teams mới hiện ra một lúc
  - **Laptop tiết kiệm điện 2 nhân 4 luồng** (ví dụ i3-10110U): nhận dạng dùng 2 luồng (trước đây 1)
- **Cắt câu theo lúc ngừng nói** (r21, mặc định cho phụ đề trực tiếp cục bộ): trước đây cứ 3 giây lại nhận dạng lại 5 giây âm thanh gần nhất (mỗi đoạn âm thanh bị tính 1,7 lần); nay chỉ cắt khi người nói ngừng và mỗi đoạn nhận dạng một lần, bản dịch cũng chờ hết câu mới gửi. Khi thử cùng 38 giây tiếng Anh (Whisper base, 2 luồng), CPU nhận dạng giảm từ 20,9 xuống 13,3 giây (ít hơn 37%), phụ đề hiện thành câu trọn vẹn thay vì nửa câu lặp lại. Khi Whisper bị kẹt lặp đi lặp lại cùng một câu, đoạn đó được nhận dạng lại một lần với nhiệt độ khác và phần lặp còn lại chỉ giữ một lần. Muốn quay lại cách cũ: biến môi trường hệ thống Windows `PCG_LIVE_SEGMENT=window` (khởi động lại chương trình sau đó)
- **Mô hình phụ đề trực tiếp cục bộ "Automatic"** (mặc định từ r21): máy 2 nhân dùng gói **Whisper base** nếu đã cài (nếu chưa thì dùng small có sẵn, và trang cài đặt IT sẽ gợi ý cài); máy có gói GPU đã qua kiểm tra dùng gói large-v3-turbo hoặc medium nếu đã cài; còn lại dùng small có sẵn. Trang cài đặt IT cho biết máy này dùng mô hình nào. Máy trước đây đã lưu small thì vẫn dùng small; chọn "Automatic (recommended)" rồi lưu để chuyển
- Máy cũ vẫn nặng, phụ đề bị chậm: trước hết cài gói **Whisper base (đa ngôn ngữ)** ở "Models", rồi chọn nó làm "Local live subtitle model" (nhanh hơn nhưng sai nhiều hơn). **Ứng dụng không bao giờ tự tải mô hình** (bản cài ngoại tuyến không tải), nên trang cài đặt chỉ liệt kê các mô hình có trên máy này
- Điều chỉnh (biến môi trường hệ thống Windows, sau đó mở lại ứng dụng):
  - `PCG_CPU_THREADS=8`: tổng số luồng (ví dụ máy bàn mạnh muốn chạy hết tốc độ)
  - `PCG_NORMAL_PRIORITY=1`: trở về mức ưu tiên bình thường

### API nhận dạng giọng nói (r24, tùy chọn)

Mục "**Speech recognition API**" trong trang cài đặt IT chuyển việc nhận dạng giọng nói cho một API tương thích OpenAI (`/audio/transcriptions`). Thường chính xác hơn mô hình nhỏ trên máy nhân viên, và laptop không phải chạy nhận dạng nữa.

| Nơi kết nối | Địa chỉ | Âm thanh đi đâu | Chi phí |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1`, mô hình ví dụ `gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `whisper-1` | **Ra khỏi công ty** | Tính theo thời lượng âm thanh theo giá OpenAI công bố; mỗi máy đang hiện phụ đề được tính riêng |
| Groq (r26) | `https://api.groq.com/openai/v1`, mô hình `whisper-large-v3-turbo` (mặc định) hoặc `whisper-large-v3` | **Ra khỏi công ty** | Có hạn mức miễn phí kèm giới hạn sử dụng (xem bên dưới); lấy khóa tại [console.groq.com/keys](https://console.groq.com/keys) |
| Dịch vụ nhận dạng trong công ty (RTX Spark, hoặc máy chủ tương thích OpenAI của nhóm khác) | Ví dụ `http://10.x.x.x:8000/v1` | Ở lại trong công ty | Không tốn thêm |

- Điền địa chỉ, mô hình và khóa (dịch vụ nội bộ có thể không cần khóa) rồi bấm "**Test connection**": gửi 1 giây im lặng để kiểm tra địa chỉ, khóa và mô hình
- **Dịch vụ bên ngoài phải dùng https và có khóa**; địa chỉ là IP nội bộ hoặc tên máy đơn giản được coi là nội bộ, còn dịch vụ nội bộ có tên miền thì đánh dấu "This is a service inside the company"
- Khi bật: mỗi câu phụ đề trực tiếp (đoạn cắt ở chỗ ngừng nói) gửi một lần; bản ghi được cắt ở chỗ ngừng thành các đoạn tối đa 25 giây. **Được ưu tiên hơn máy chủ GPU**, và tiếng Anh cũng gửi qua API (không dùng Moonshine)
- **Khi API không kết nối được, quá chậm hoặc sai khóa**: đoạn đó được nhận dạng trên máy này, phụ đề không bị ngắt; sau 3 lần lỗi liên tiếp API tạm dừng 2 phút, và 10 phút nếu sai khóa hoặc sai mô hình
- Các thuật ngữ trong bảng thuật ngữ được gửi làm gợi ý (`prompt`), các cách viết nghe sai vẫn được đổi lại
- Khi âm thanh ra khỏi công ty, thông báo màu cam hiện ở trang cài đặt IT và đầu trang của nhân viên. Hãy tắt khi họp mật hoặc dùng dịch vụ nội bộ
- Khóa được lưu trong `config.json` của máy này (`pcg_simple.asr_api_key`) và được che trong tệp chẩn đoán; biến môi trường hệ thống Windows `PCG_ASR_API=off` tạm tắt API
- Chế độ "Tôi cũng nói" (hai chiều) vẫn gửi âm thanh chồng lấn mỗi 3 giây, lượng dùng khoảng 1,7 lần so với một chiều
- **Groq (r26)**: bấm "Groq (free tier)" trong trang cài đặt để điền sẵn địa chỉ và mô hình, dán khóa rồi bấm "Test connection". Nhận dạng dùng Whisper large-v3, chính xác hơn mô hình small có sẵn; chương trình vẫn gửi cho API trước và quay về máy này khi API không dùng được
  - **Hạn mức miễn phí có giới hạn, dùng chung cho cả tài khoản.** Số liệu do các trang bên thứ ba tổng hợp (Groq có thể thay đổi bất cứ lúc nào; hãy xem [trang giới hạn trong bảng điều khiển Groq](https://console.groq.com/settings/limits)): khoảng 20 yêu cầu mỗi phút, khoảng 2.000 yêu cầu mỗi ngày, khoảng 7.200 giây âm thanh mỗi giờ và khoảng 28.800 giây (8 giờ) mỗi ngày
  - Thực tế: một máy ở chế độ "Chỉ đọc phụ đề" (mỗi câu một yêu cầu) gửi khoảng 8–15 yêu cầu mỗi phút, tức khoảng 2–4 giờ mỗi ngày; nhiều máy dùng chung một khóa cùng lúc, hoặc "Tôi cũng nói" (3 giây một yêu cầu, đúng 20 yêu cầu mỗi phút), sẽ nhanh chạm giới hạn
  - **Khi chạm giới hạn (HTTP 429)**: đoạn đó được nhận dạng ngay trên máy này, và API tạm dừng theo thời gian Groq yêu cầu (ít nhất 15 giây, nhiều nhất 10 phút, 60 giây nếu không nêu), sau đó tự động dùng lại; phụ đề không bị ngắt, chỉ là độ chính xác trở về mô hình cục bộ trong thời gian đó. "Test connection" sẽ báo đã kết nối nhưng chạm giới hạn sử dụng
  - Không thể đặt sẵn khóa trong bộ cài (bộ cài là công khai), nên IT nhập một lần trên mỗi máy; nếu dùng nhiều, hãy trả phí hoặc dùng dịch vụ nhận dạng trong công ty
  - Đã thử ngày 2026-11-18 với máy chủ mô phỏng (gồm cả 429); chưa thử với khóa Groq thật
- Đã thử ngày 2026-11-18 với máy chủ API giả lập; chưa thử với khóa OpenAI thật, nên hãy bấm "Test connection" khi cài lần đầu

#### Kết nối Google (Gemini API, 0.10.0)

Trang cài đặt IT → "Speech recognition API" → bấm "**Google**": địa chỉ thành `https://generativelanguage.googleapis.com/v1beta`; dán khóa từ [Google AI Studio](https://aistudio.google.com/apikey) rồi bấm "Test connection". API của Google không tương thích OpenAI nên chương trình kết nối riêng (`group/asr_google.py`); các phần khác (cắt đoạn, lỗi thì quay về nhận dạng trên máy này, tạm dừng khi hết hạn mức) giống như trên.

| Mô hình | Là gì | Cần biết |
|---|---|---|
| `gemini-3.5-transcribe` | Chuyên nhận dạng giọng nói | Mỗi đoạn âm thanh một yêu cầu. Gói miễn phí chỉ cho 25 yêu cầu mỗi ngày nên chưa đo xong |
| `gemini-3.5-live-translate-preview`, `gemini-4-live-translate` | Phiên dịch trực tiếp (tiếng nói vào, tiếng nói đã dịch ra) | Dùng để nhận dạng được: chương trình chỉ lấy "nó nghe được gì". **Nhưng với mỗi đoạn nó cũng tạo tiếng nói đã dịch và vẫn tính tiền** (phần đắt nhất, ta không dùng), và mỗi đoạn mở một kết nối riêng nên chậm hơn. Bản 3.5 nay bị Google xếp vào mô hình cũ; bản thay thế là `gemini-4-live-translate` |
| `gemini-3.5-transcribe-live` (mặc định, khuyên dùng) | Chép lời trực tiếp | Mỗi đoạn một kết nối. Mô hình duy nhất trong bốn mô hình đã đo xong; chính xác hơn Whisper large-v3-turbo (bảng bên dưới); là mô hình được điền khi bấm "Google" từ 2026-12-11 |

- **Âm thanh được gửi tới Google**: luôn hiển thị là "ra ngoài công ty" (kể cả khi đánh dấu "This is a service inside the company"). Với hạn mức miễn phí, Google có thể dùng nội dung bạn gửi để cải thiện sản phẩm; hãy dùng khóa trả phí cho cuộc họp thật và đừng dùng cho cuộc họp mật.
- Yêu cầu mang `store=false` (đề nghị Google không lưu đoạn đó thành bản ghi có thể lấy lại); khóa nằm trong header, không nằm trong địa chỉ.
- Gợi ý ngôn ngữ và các thuật ngữ trong từ điển cũng được gửi; nếu Google từ chối các trường đó, chương trình bỏ chúng rồi gửi lại (và không gửi nữa).
- Phụ đề vẫn do bộ dịch thông thường dịch; bản dịch của mô hình phiên dịch không được dùng.
- **Đã kiểm chứng đến đâu** (2026-12-10): cả bốn mô hình đã chạy với khóa Google thật (gói miễn phí) trên máy của GitHub và đều trả về văn bản; `gemini-3.5-transcribe` chỉ chạy được vài câu (gói miễn phí chỉ cho 25 yêu cầu mỗi ngày), ba mô hình còn lại mỗi mô hình chạy 240 câu (bảng bên dưới). **Chưa họp thật trên máy Windows với khóa thật**; nút "Test connection" mới chỉ được thử với Google bằng khóa giả (để xác nhận thông báo lỗi đúng). Lần đầu cài đặt hãy bấm "Test connection".
- **Khóa gói miễn phí không dùng để họp được**: giới hạn Google báo cho `gemini-3.5-transcribe` là 3 yêu cầu mỗi phút và 25 yêu cầu mỗi ngày (thông báo thấy ngày 2026-12-10); một cuộc họp cứ vài giây lại gửi một đoạn âm thanh. Hãy nâng khóa lên gói trả phí trong Google AI Studio.
- **So với Whisper**: GitHub → Actions → "語音辨識模型比較" (so sánh mô hình nhận dạng), điền `models` là `whisper-large-v3-turbo,google-transcribe,google-transcribe-live,google-live-translate-4`. Trước đó thêm secret `LLM_BENCH_KEY_GEMINI` (khóa Google) tại Settings → Secrets and variables → Actions; chỉ gửi các câu từ bộ dữ liệu công khai.

**Kết quả đo: Google so với Whisper large-v3-turbo** (2026-12-10, 40 câu mỗi ngôn ngữ, cùng một bộ câu cho mọi mô hình; tỷ lệ lỗi càng thấp càng tốt)

| Mô hình | Tiếng Trung | Tiếng Indonesia | Tiếng Việt | Tiếng Hindi | Tiếng Anh | Trung-Anh lẫn lộn | Thời gian cho một đoạn 10 giây |
|---|---|---|---|---|---|---|---|
| Whisper large-v3-turbo (gói mô hình trên máy) | 5.6% | 6.6% | 9.3% | 30.7% | 4.5% | 22.7% | khoảng 10 giây khi không có GPU |
| `gemini-3.5-transcribe-live` | **4.6%** | **2.2%** | **4.0%** | **9.9%** | **3.1%** | **15.8%** | khoảng 3–4 giây |
| `gemini-4-live-translate` | 11.0% | 4.9% | 7.1% | 16.7% | 10.8% | 40.1% | khoảng 7 giây |
| `gemini-3.5-live-translate-preview` | 16.2% | 13.4% | 23.8% | 32.4% | 15.8% | 28.9% | khoảng 7 giây |
| `gemini-3.5-transcribe` | chưa đo xong | | | | | | khoảng 1 giây |

- **Mô hình chép lời của Google (`gemini-3.5-transcribe-live`) chính xác hơn Whisper large-v3-turbo ở cả sáu cột**, cách xa nhất là tiếng Hindi (9,9% so với 30,7%).
- **Dùng mô hình phiên dịch để nhận dạng thì không đáng**: `gemini-4-live-translate` chính xác hơn Whisper với tiếng Indonesia, tiếng Việt và tiếng Hindi nhưng kém hơn với tiếng Trung, tiếng Anh và câu lẫn lộn; bản 3.5 gần như cột nào cũng kém hơn. Không có cách nào báo cho mô hình phiên dịch biết người nói đang dùng ngôn ngữ nào, nên đôi khi nó nhận nhầm ngôn ngữ (từ tiếng Việt xuất hiện trong câu tiếng Trung); nó cũng giữ lại vài từ cuối để chờ lời nói tiếp theo, vì vậy chương trình thêm 2 giây im lặng sau mỗi đoạn.
- `gemini-3.5-transcribe` chỉ trả về vài câu đầu: sai 1 chữ trong 3 câu tiếng Trung, sai 3 từ trong 3 câu tiếng Anh — quá ít để gọi là tỷ lệ lỗi.
- Dòng `gemini-3.5-transcribe-live` được đo lại ngày 2026-12-11 với chương trình hiện tại (thêm 2 giây im lặng sau mỗi đoạn). Khi chỉ thêm 0,8 giây, văn bản cuối cùng của câu hội thoại ngắn thường không đến (chương trình chờ 6 giây rồi dùng văn bản tạm thời, khoảng 8 giây mỗi đoạn); khi thêm 2 giây, tỷ lệ lỗi của câu Trung-Anh lẫn lộn giảm từ 18,5% xuống 15,8% và mỗi đoạn mất khoảng 2–3 giây; các ngôn ngữ khác gần như không đổi.
- Có 2 trong 240 câu Google không trả lời (nó báo "đang có nhu cầu cao, hãy thử lại sau" và "dịch vụ tạm thời không dùng được"); 2 câu đó không tính vào tỷ lệ lỗi. Khi họp, đoạn như vậy sẽ do mô hình trên máy nhận dạng.
- Dữ liệu là câu đọc (FLEURS) và bản ghi hội thoại (ASCEND), không phải bản ghi cuộc họp của công ty; với 40 câu, con số có thể lệch vài điểm.

### Bảng thuật ngữ (tên riêng và thuật ngữ, r23)

Tên công ty, nhà máy, tên hệ thống và tên người thường bị các mô hình chung nghe sai hoặc dịch sai. Sau khi điền "**Glossary**" trong trang cài đặt IT:

| Giai đoạn | Việc được làm | Có hiệu lực ở đâu |
|---|---|---|
| Nhận dạng | Các thuật ngữ được đưa cho Whisper làm gợi ý, âm gần giống sẽ ưu tiên chọn các từ này | Tiếng Trung, Indonesia, Việt… nhận dạng trên máy nhân viên (Whisper). Phụ đề tiếng Anh (Moonshine) và nhận dạng trên máy chủ GPU không dùng gợi ý |
| Sau nhận dạng | Các cách viết ghi là "hay bị nghe sai" được đổi lại thành từ đúng | Tất cả (kể cả phụ đề tiếng Anh và máy chủ GPU) |
| Dịch | Chế độ máy chủ: yêu cầu mô hình lớn dùng bản dịch đã chỉ định và giữ nguyên các từ không có bản dịch. Chế độ cục bộ (M2M100): thay thuật ngữ bằng bản dịch đã chỉ định trước khi dịch | Đáng tin cậy nhất ở chế độ máy chủ; ở chế độ cục bộ thường có hiệu lực, không bảo đảm |

Định dạng: mỗi dòng một thuật ngữ. Sau "`=`" là bản dịch bắt buộc (tùy chọn), sau "`|`" là các cách viết hay bị nghe sai; dán từ Excel cũng được (ba cột: thuật ngữ, bản dịch, cách viết nghe sai).

```
寶成 | 寶城 | 保成 = Pou Chen
MES
Sukabumi | Suka Bumi
# dòng bắt đầu bằng # là ghi chú
```

- Có hiệu lực từ phụ đề hoặc bản ghi **kế tiếp** sau khi lưu; tối đa 500 thuật ngữ và 20000 ký tự. Chỉ 60 thuật ngữ đầu được đưa cho Whisper làm gợi ý (nhiều hơn sẽ kém đi), nên **đặt thuật ngữ quan trọng lên trước**
- **Dùng chung cho mọi máy**: đặt tệp `glossary.txt` (UTF-8) cùng định dạng vào thư mục dùng chung của công ty đã cài ở phần "Updates"; mỗi máy đọc khi bắt đầu phụ đề hoặc xử lý bản ghi, không kết nối được thì dùng bản đọc lần trước. Cùng một thuật ngữ thì mục điền trên máy này được ưu tiên
- Thuật ngữ tiếng Anh từ 3 chữ cái trở xuống (ví dụ ME) phải khớp đúng chữ hoa/thường, để chữ "me" thông thường không bị coi là thuật ngữ
- Gợi ý chỉ tăng khả năng, không bảo đảm: với từ vẫn bị nghe sai, thêm cách viết sai sau "`|`" là cách chắc chắn nhất
- Bảng thuật ngữ được lưu trong `config.json` của máy này (`pcg_simple.glossary`) và có trong tệp chẩn đoán "Report a problem"

### Quản lý mô hình (gói mô hình, từ r15)

Bộ cài chính chỉ có phần cơ bản (Whisper small, M2M100, Moonshine cho tiếng Anh); các mô hình khác là **gói mô hình**, cài ở "Models" trên trang cài đặt IT:

| Gói mô hình | Công dụng | Dung lượng | Giấy phép |
|---|---|---|---|
| PhoWhisper small / medium | Nhận dạng giọng nói tiếng Việt | khoảng 240 / 740 MB | BSD-3-Clause |
| Whisper small tiếng Indonesia (maleo-ai) | Nhận dạng giọng nói tiếng Indonesia | khoảng 240 MB | Apache-2.0 |
| Whisper medium tiếng Indonesia (cahya) | Nhận dạng giọng nói tiếng Indonesia | khoảng 740 MB | Apache-2.0 |
| Whisper small / medium tiếng Hindi (vasista22) | Nhận dạng giọng nói tiếng Hindi | khoảng 240 / 740 MB | Apache-2.0 |
| Breeze ASR 25 (MediaTek Research, r25) | Nhận dạng tiếng Trung Đài Loan và tiếng Trung pha tiếng Anh; cỡ large-v2, cần card NVIDIA để chạy phụ đề trực tiếp | khoảng 1,5 GB | Apache-2.0 |
| Whisper base / medium / large-v3-turbo (đa ngôn ngữ, OpenAI) | "Mô hình nhận dạng cục bộ" cho mọi ngôn ngữ (kể cả tiếng Trung), cũng dùng cho hai chiều và chế độ lớp học | khoảng 80 / 740 / 800 MB | Apache-2.0 (base, medium) / MIT (large-v3-turbo) |
| MADLAD-400 3B | Dịch cục bộ (chậm hơn; khi dịch thử có thêm nội dung không có trong câu gốc, hãy so sánh trước khi đổi) | khoảng 2,8 GB | Apache-2.0 |

**Tự động gợi ý khi mở trang** (r25): dựa trên máy này và "ngôn ngữ của người kia" mà nhân viên chọn lần trước, chương trình gợi ý một gói mô hình chưa cài, mỗi lần một gói: có tăng tốc GPU + tiếng Trung → Breeze ASR 25; tiếng Việt / Indonesia / Hindi → gói của ngôn ngữ đó (medium nếu có tăng tốc GPU, small nếu không; từ r39 không còn gợi ý các gói tiếng Indonesia, xem kết quả đo bên dưới: không có card đồ họa thì gói small không chính xác hơn mô hình có sẵn, còn có card đồ họa thì large-v3-turbo chính xác hơn); có tăng tốc GPU và chưa có mô hình đa ngôn ngữ lớn → large-v3-turbo; máy 2 nhân → base. Nhân viên có thể bấm "Cài đặt" (gói được tự gán cho ngôn ngữ đó), "Để sau" (nhắc lại gói này sau 7 ngày) hoặc "Không nhắc lại". Khi mục "ai được cập nhật" là chỉ IT, cửa sổ chỉ đề nghị nhân viên liên hệ IT. Không gợi ý theo phần cứng khi IT đã chọn cố định "mô hình phụ đề trực tiếp cục bộ". Không gợi ý khi không đọc được danh sách (không có internet và thư mục dùng chung không có `catalog.json`) hoặc thiếu dung lượng đĩa.

Tiếng Indonesia small dùng maleo-ai/whisper-small-id (Apache-2.0); cahya/whisper-small-id chỉ ghi "cc" nên không xác nhận được việc dùng thương mại, khi đóng gói tự động bỏ qua.

#### Nên cài gói nào (đề xuất)

**Chỉ cài trên máy cần dùng**: ví dụ máy của nhân viên Đài Loan thường họp với đồng nghiệp Việt Nam thì cài gói tiếng Việt. Máy của nhân viên nước ngoài (chọn "Tiếng Trung → ngôn ngữ của tôi") nghe tiếng Trung nên **không cần** gói ngôn ngữ.

| Ngôn ngữ | Phụ đề trực tiếp (laptop thường, CPU) | Phụ đề trực tiếp (card NVIDIA + gói GPU) | Bản ghi âm |
|---|---|---|---|
| Tiếng Việt | PhoWhisper small | PhoWhisper medium | PhoWhisper medium |
| Tiếng Indonesia | Giữ mô hình có sẵn (gói small đo được không chính xác hơn, r39) | Whisper large-v3-turbo (đo được chính xác hơn gói medium tiếng Indonesia, r39) | Whisper large-v3-turbo; không có card đồ họa thì dùng Whisper medium tiếng Indonesia (cahya, nhanh hơn) |
| Tiếng Hindi | Whisper small tiếng Hindi | Whisper medium tiếng Hindi | Whisper medium tiếng Hindi |
| Dịch cục bộ | Giữ M2M100 có sẵn | Giữ M2M100 có sẵn | Tạm giữ M2M100; quyết định MADLAD-400 sau khi so sánh |

- small khoảng 240 MB, medium khoảng 740 MB; cả hai cho một ngôn ngữ khoảng 1 GB
- Trên CPU, medium chậm hơn small 2–4 lần: laptop thường dùng small cho phụ đề trực tiếp (tiếng Indonesia dùng mô hình có sẵn), medium để cho bản ghi âm
- Nhận dạng thử khi đóng gói (giọng tổng hợp): PhoWhisper medium và tiếng Indonesia small đúng hoàn toàn; PhoWhisper small và tiếng Indonesia medium mỗi gói sai một từ. Hãy thử với bản ghi âm thật
- Ở chế độ máy chủ có máy chủ GPU, nhận dạng chạy trên máy chủ và các gói trên máy nhân viên không được dùng

#### Kết quả đo: tỷ lệ lỗi của từng mô hình (bộ dữ liệu công khai, 2026-12-09)

Các đề xuất ở trên có số liệu đo: mỗi mô hình được chạy một lần trên các bộ dữ liệu giọng nói công khai rồi so với văn bản chuẩn. Mỗi ngôn ngữ 200 câu (bảng đến r38 được đo ngày 2026-11-19 với 50 câu; phiên bản này đo lại toàn bộ); tỷ lệ lỗi = số chữ (tiếng Trung) hoặc số từ (ngôn ngữ khác) bị sai ÷ số chữ/từ trong văn bản chuẩn, **càng thấp càng tốt**.

| Mô hình | Tiếng Trung | Tiếng Indonesia | Tiếng Việt | Tiếng Hindi | Tiếng Anh | Trung-Anh xen kẽ | Thời gian xử lý ÷ độ dài âm thanh |
|---|---|---|---|---|---|---|---|
| Whisper base (gói) | 17,0% | 31,7% | 41,4% | 106,5% | 9,7% | 36,8% | 0,1 |
| **Whisper small (có sẵn trong bộ cài)** | 9,8% | 14,9% | 20,9% | 57,1% | 6,2% | 25,7% | 0,3 |
| Gói small riêng cho ngôn ngữ đó | — | 14,3% | 12,5% | 16,9% | — | — | 0,2 (tiếng Hindi 0,4) |
| Whisper medium (gói) | 5,9% | 8,6% | 12,6% | 39,4% | 4,7% | 23,9% | 1,1 |
| Gói medium riêng cho ngôn ngữ đó | — | 8,0% | 10,2% | 13,2% | — | — | 0,5–0,8 (tiếng Hindi 1,5) |
| Whisper large-v3-turbo (gói) | 5,9% | 6,0% | 9,0% | 31,5% | 4,8% | 18,2% | 1,2 |
| Breeze ASR 25 (gói) | 5,6% | — | — | — | — | 15,2% | 1,4 |

- "Riêng cho ngôn ngữ đó": PhoWhisper cho tiếng Việt, maleo-ai (small) / cahya (medium) cho tiếng Indonesia, vasista22 cho tiếng Hindi.
- Cột cuối được đo trên máy 4 nhân **không có card đồ họa**: 0,2 nghĩa là 10 giây âm thanh mất 2 giây xử lý; gần bằng hoặc lớn hơn 1 thì không theo kịp phụ đề trực tiếp, cần card NVIDIA và gói GPU. Chỉ nên xem cột này là ước lượng: máy của GitHub mỗi lần chạy nhanh chậm khác nhau, cùng một mô hình có thể chênh 0,1–0,3 giữa hai lần đo.

**Những điều thấy được từ số liệu**

- **Mô hình small có sẵn là điểm nghẽn**: trừ tiếng Anh, thay nó giúp giảm từ 40% đến hơn một nửa số lỗi; rõ nhất là tiếng Hindi (57,1% → 13,2%).
- **Tiếng Việt và tiếng Hindi vẫn cải thiện được khi không có card đồ họa**: gói small của hai ngôn ngữ này chạy nhanh gần bằng mô hình có sẵn và giảm tỷ lệ lỗi từ 20,9% / 57,1% xuống 12,5% / 16,9%. Với máy thường nghe hai ngôn ngữ này, đây là bước ít tốn kém nhất.
- **Các gói tiếng Indonesia không đáng cài**: gói small không chính xác hơn mô hình có sẵn (14,3% so với 14,9%, chỉ chênh 23 từ trên 3902 từ; với 50 câu thì trông tốt hơn nhiều, là 9,2%), còn gói medium (8,0%) thua mô hình chung large-v3-turbo (6,0%). Vì vậy từ r39 chương trình không còn gợi ý các gói tiếng Indonesia: máy không có card đồ họa giữ mô hình có sẵn, máy có card đồ họa dùng large-v3-turbo. Với bản ghi âm tiếng Indonesia trên máy không có card đồ họa, gói medium vẫn chính xác hơn mô hình có sẵn rất nhiều và nhanh hơn large-v3-turbo (thời gian xử lý bằng khoảng một nửa độ dài âm thanh).
- **Tiếng Trung không có lựa chọn ít tốn kém**: mô hình có sẵn là 9,8%; chính xác hơn rõ rệt là medium (5,9%), large-v3-turbo (5,9%) và Breeze ASR 25 (5,6%), và cả ba đều ở mức sát hoặc vượt giới hạn phụ đề trực tiếp trên máy thường, nên cần card đồ họa.
- **Máy có card đồ họa**: Breeze ASR 25 cho tiếng Trung và Trung-Anh xen kẽ; tiếng Hindi bắt buộc dùng gói medium riêng (13,2%; large-v3-turbo là 31,5%); tiếng Indonesia dùng large-v3-turbo (6,0%); với tiếng Việt, large-v3-turbo (9,0%) và PhoWhisper medium (10,2%) gần như nhau, cài gói nào cũng được. Nếu chỉ muốn cài một mô hình chung thì dùng large-v3-turbo: trừ tiếng Hindi, nó chính xác nhất hoặc gần nhất.
- **Breeze và large-v3-turbo không phân biệt được trên tiếng Trung thuần** (5,6% so với 5,9%, chênh 21 chữ trên 7055 chữ); khoảng cách ở Trung-Anh xen kẽ rõ hơn (15,2% so với 18,2%).

**Giới hạn (không áp dụng trực tiếp các con số này cho cuộc họp thực tế)**

- Dữ liệu là bản ghi đọc sạch; cuộc họp thực tế có micro đặt xa, nhiều người nói chen nhau và giọng địa phương, nên tỷ lệ lỗi sẽ cao hơn trong bảng. Thứ hạng giữa các mô hình vẫn dùng để tham khảo được.
- Bộ tiếng Trung là tiếng phổ thông của Trung Quốc đại lục, không phải giọng Đài Loan; ưu thế của Breeze ASR 25 với tiếng Trung Đài Loan có thể bị đánh giá thấp.
- Mỗi ngôn ngữ 200 câu: chênh khoảng một điểm phần trăm chưa chắc là khác biệt thật. Ít câu hơn thì càng khó kết luận: gói small tiếng Indonesia đo được 9,2% với 50 câu và 14,3% với 200 câu.
- Tiếng Hindi với base vượt 100%, nghĩa là mô hình xuất ra thêm nhiều từ sai; chưa kiểm tra nguyên nhân từng câu.
- Nếu cuộc họp thực tế tệ hơn bảng này nhiều thì nguyên nhân thường là âm thanh (micro quá xa, phòng bị vang); đổi mô hình hay card đồ họa không giúp được phần đó.

**Dữ liệu và chạy lại**: tiếng Trung, tiếng Indonesia, tiếng Việt, tiếng Hindi và tiếng Anh dùng [FLEURS](https://huggingface.co/datasets/google/fleurs) (Google, CC-BY 4.0), Trung-Anh xen kẽ dùng [ASCEND](https://huggingface.co/datasets/CAiRE/ASCEND) (CAiRE, CC-BY-SA 4.0); không dùng bản ghi âm nào của công ty. Mã nguồn là `group/bench_asr.py`; chạy lại trên GitHub tại Actions → "語音辨識模型比較" → Run workflow (chọn được ngôn ngữ, số câu và mô hình). Với 200 câu, không thể chạy hết mọi mô hình trong một lần (giới hạn 350 phút mỗi lần), nên lần này chia thành 5 lần chạy; lần lâu nhất mất khoảng 3 giờ 53 phút. Kết quả lần này: nhật ký chạy [1](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279144568), [2](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279173077), [3](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279185833), [4](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279200559), [5](https://github.com/fairy715/PCG-live-whisper/actions/runs/48282054796).

#### Theo cấu hình máy (laptop mới)

Trước hết xem máy có card NVIDIA không (Task Manager → "Performance" → GPU):

| Máy | Mô hình nhận dạng cục bộ (tiếng Trung, hai chiều, lớp học) | Phụ đề trực tiếp tiếng nước ngoài | Bản ghi âm |
|---|---|---|---|
| **Có card NVIDIA** (RTX 4050/4060/5050/5060, v.v.) | Cài gói GPU, rồi cài và chọn Whisper medium hoặc large-v3-turbo (đa ngôn ngữ) | medium cho từng ngôn ngữ | medium cho từng ngôn ngữ; tiếng Trung dùng large-v3-turbo |
| **Laptop mới 2025–2026** (Core Ultra, Ryzen AI; RAM 16 GB, từ 8 nhân) | small có sẵn; thử Whisper medium (đa ngôn ngữ), phụ đề chậm thì quay lại small | small cho từng ngôn ngữ (thử medium) | medium cho từng ngôn ngữ |
| **Laptop thường hoặc cũ** (RAM 8 GB, 4 nhân) | small có sẵn; nếu chậm, dùng Whisper base (đa ngôn ngữ) | small cho từng ngôn ngữ | medium cho từng ngôn ngữ (lâu hơn) |

- "Chip AI (NPU)" quảng cáo trên laptop mới hiện không được dùng: nhận dạng giọng nói chỉ dùng CPU hoặc card NVIDIA
- Nên có RAM từ 16 GB: mở Teams, trình duyệt và mô hình medium cùng lúc thì 8 GB sẽ chật

#### Các bước cài đặt (một lần trên mỗi máy cần dùng)

1. Cập nhật máy đó lên **r15 trở lên** (phiên bản ở cuối trang; nếu cũ hơn, bấm "Kiểm tra cập nhật")
2. Trên máy đó mở `http://localhost:19781/simple/admin`, chọn **English** ở góc trên bên phải và nhập mật khẩu IT (chỉ cài được trên chính máy đó)
3. Kéo xuống "**Models (model packs)**" → "Available", bấm "Install" cho các gói cần dùng và chờ thanh tiến trình chạy xong (một gói small khoảng 1–3 phút, tùy mạng)
4. Ở "**Model for each language**", chọn "Live subtitles" và "Recordings" theo bảng trên, rồi bấm "**Apply model settings**"
5. Mở thử một phiên phụ đề trực tiếp "người kia nói …": chữ hiện bình thường là xong
6. Không cần nữa: bấm "Remove" ở "Installed on this computer"; ngôn ngữ đang dùng gói đó tự trở về mô hình có sẵn

Nhiều máy: IT đặt trước `catalog.json` và các tệp `*.zip` cần dùng từ [trang phát hành](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs) vào thư mục dùng chung của công ty (thư mục đã nhập ở "Updates"); từng máy sao chép qua mạng nội bộ, nhanh hơn tải từ GitHub mỗi lần.

#### Chi tiết

- **Nguồn**: [trang phát hành model-packs](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs) trên GitHub; máy không có internet: IT đặt `catalog.json` và các tệp gói từ trang đó vào thư mục dùng chung đã nhập ở "Updates" (hoặc thư mục con `models` của nó)
- **Cài đặt**: chỉ trên chính máy đó (cần mật khẩu IT); SHA-256 của từng tệp được so, không khớp thì không cài; gói được đặt vào `models\packs\<mã>`
- **Chỉ định**: ở "Model for each language", chọn mô hình cho phụ đề trực tiếp và bản ghi âm, bấm "Apply model settings"; có hiệu lực khi phụ đề hoặc bản ghi âm tiếp theo bắt đầu
  - Chỉ dùng cho phụ đề trực tiếp và bản ghi âm **một chiều** bằng ngôn ngữ đó ("người kia nói …"); hai chiều (phía micro là tiếng Trung) và chế độ lớp học vẫn dùng mô hình đa ngôn ngữ có sẵn
  - Khi chọn MADLAD-400 cho dịch cục bộ, mọi bản dịch ở chế độ cục bộ đều dùng nó (vài giây mỗi câu; phụ đề trực tiếp trên máy cũ sẽ bị chậm, nên thử với bản ghi âm trước)
- **Gỡ bỏ**: ngôn ngữ đang dùng gói đó tự trở về mô hình có sẵn
- Cách đóng gói: `.github/workflows/model-packs.yml` (tải từ Hugging Face, chuyển sang CTranslate2 int8, chỉ nhận giấy phép cho phép dùng thương mại, nhận dạng/dịch thử, cài thử một lần rồi mới phát hành)

### Phụ đề trực tiếp tiếng Anh (Moonshine)

- Khi "người kia nói tiếng Anh" được nhận dạng trên máy nhân viên, dùng **Moonshine medium** (chỉ tiếng Anh, giấy phép MIT, khoảng 250 MB, có sẵn trong bộ cài ngoại tuyến): độ trễ khoảng 0,3 giây, nhẹ CPU hơn Whisper nhiều
- Hai chiều ("Tôi cũng nói"), chế độ lớp học và các ngôn ngữ khác vẫn dùng Whisper (Moonshine chỉ hiểu tiếng Anh)
- Khi có máy chủ GPU (nhận dạng trên máy chủ) thì vẫn dùng Whisper trên máy chủ
- Quay lại Whisper: thêm `"english_asr": "whisper"` dưới `pcg_simple` trong `config.json`
- Các mô hình Moonshine cho ngôn ngữ khác tiếng Anh có giấy phép phi thương mại và phiên bản tập đoàn không dùng

### Gói tăng tốc GPU NVIDIA (máy nhân viên có card NVIDIA)

- "Gói tăng tốc GPU NVIDIA" được phát hành riêng và không nằm trong các tệp của bản phát hành mới nhất: [tải trực tiếp](https://github.com/fairy715/PCG-live-whisper/releases/download/gpu-cuda12-v1/PCG-GPU-Pack-cuda12-v1.exe) (khoảng 670 MB) · [chi tiết](https://github.com/fairy715/PCG-live-whisper/releases/tag/gpu-cuda12-v1) (tag `gpu-cuda12-v…`). Nội dung: CUDA 12 cuBLAS, cuDNN 9, NVRTC
- Chỉ dùng cho card NVIDIA (GeForce, RTX, MX); không hỗ trợ đồ họa Intel và AMD
- Cần Lingu Meeting Translator r13 trở lên và driver NVIDIA hỗ trợ CUDA 12 (khoảng năm 2023 trở về sau)
- Cài vào `gpu\cuda12` trong thư mục Lingu Meeting Translator; cài lại ứng dụng hay gói cập nhật nhỏ đều không xóa; chỉ cần cài một lần
- Cài xong tự kiểm tra và hiện kết quả (cài im lặng thì không hiện; xem `group_data\gpu_check.log`); nếu không dùng được card, ứng dụng vẫn dùng CPU
- Kiểm tra thủ công: chạy `python\python.exe gpu\gpu_check.py` trong thư mục cài đặt
- Định dạng tính toán chọn tự động: dòng GTX 10 / MX (compute capability 6.x) dùng int8, từ dòng RTX 20 trở lên dùng float16
- Bản dựng trên đám mây không có card đồ họa để thử: hãy thử trên máy có card NVIDIA trước khi triển khai rộng

### Máy phụ đề phòng họp (một máy có card đồ họa, mọi người kết nối vào)

Bộ cài chính chỉ có mô hình small: chạy được trên laptop thường, nhưng tiếng Indonesia và tiếng Việt nhận dạng sai nhiều hơn. Muốn phụ đề chính xác hơn, hãy dùng **một máy có card đồ họa NVIDIA làm "máy phụ đề"**: máy này thu âm, nhận dạng và dịch, mọi người khác xem phụ đề trên trình duyệt của điện thoại hoặc laptop. Máy của nhân viên không cần thay đổi. (Trang cài đặt IT hiển thị bằng tiếng Anh; tên nút được ghi bằng tiếng Anh.)

**Khuyến nghị**: card đồ họa NVIDIA có ít nhất 4 GB bộ nhớ video (ví dụ RTX 3050 trở lên). Card 2 GB như MX330 có thể quá chậm; hãy thử trước.

**Tự động gợi ý** (r25): khi nhân viên mở trang, chương trình hỏi `nvidia-smi` xem máy này có card đồ họa NVIDIA không. Nếu có, bộ nhớ video từ 4 GB trở lên và chưa cài gói, một cửa sổ sẽ gợi ý cài đặt: "Tải gói" (bộ cài trên trang phát hành GitHub, khoảng 706 MB), "Để sau" (nhắc lại sau 7 ngày) hoặc "Không nhắc lại". Khi mục "ai được cập nhật" đặt là chỉ IT, cửa sổ chỉ đề nghị nhân viên liên hệ IT và không hiện nút tải. Card rời của AMD và Intel không dùng được gói này (chỉ hỗ trợ NVIDIA CUDA) nên không nhắc; máy chưa cài driver NVIDIA (không có `nvidia-smi`) cũng không phát hiện được. Với máy không có internet, IT cần mang bộ cài gói đến.

**Cài đặt (IT, một lần, trên máy phụ đề)**

1. Cài bộ cài đầy đủ, rồi cài gói tăng tốc GPU NVIDIA (sau khi cài sẽ tự kiểm tra card đồ họa).
2. Trang cài đặt IT → "**Models (model packs)**" → cài "Whisper large-v3-turbo (multilingual)".
3. Ở "**Local recognition models**", chọn large-v3-turbo cho "**Live subtitles**", rồi bấm "**Save**".
4. (Tùy chọn) Gói ngôn ngữ (medium) cho tiếng Indonesia, Việt, Hindi: chọn ở "**Model for each language**", rồi bấm "**Apply model settings**". Chỉ dùng cho "Chỉ đọc phụ đề".
5. Đánh dấu "**Allow other computers and phones to view subtitles**", đặt "**Staff password**", lưu, rồi bấm "**Restart the program now**" xuất hiện trên trang (khoảng 10 giây, từ r20; không cần kết thúc python.exe trong Task Manager). Nếu nhân viên bấm bắt đầu cảnh "máy phụ đề phòng họp" khi chương trình chưa khởi động lại, chương trình sẽ tự khởi động lại trước
   - Tác giả gốc đã thêm "Allow other computers to connect" trong "Security settings" của WebUI nâng cao (`/`) ở bản 2.34.1: khi mở bản dùng cho tập đoàn từ lối tắt trên màn hình, **tùy chọn ở trang cài đặt IT phía trên là tùy chọn quyết định**; không cần để ý ô đánh dấu trong WebUI nâng cao (r22)
6. Cho phép kết nối đến trong Windows Firewall (cần quyền quản trị: mở PowerShell bằng quyền quản trị):
   ```powershell
   New-NetFirewallRule -DisplayName "Lingu Meeting Translator" -Direction Inbound -Protocol TCP -LocalPort 19781 -RemoteAddress LocalSubnet -Action Allow -Profile Domain,Private
   ```
   Lệnh này chỉ cho phép mạng con nội bộ. Nếu mạng công ty có nhiều mạng con, thay `LocalSubnet` bằng dải thật (ví dụ `10.10.0.0/16`).
7. Đặt IP cố định cho máy phụ đề (hoặc giữ chỗ DHCP) để địa chỉ trong mã QR không đổi.

**Khi họp**

1. Máy phụ đề tham gia cuộc họp Teams (trực tuyến), hoặc dùng micro của phòng họp (họp tại chỗ: chọn "**Máy phụ đề phòng họp**", từ r19).
2. Chọn ngôn ngữ rồi bấm Bắt đầu: với lựa chọn phòng họp, mã QR hiện ngay (các lựa chọn khác thì bấm "Chia sẻ" trên màn hình phụ đề); chiếu mã QR lên.
3. Mọi người quét mã QR (hoặc mở `http://<IP máy phụ đề>:19781/simple/live`), nhập mật khẩu nhân viên và chọn ngôn ngữ hiển thị chữ lớn bằng menu ngôn ngữ ở góc trên bên phải. Điện thoại chỉ xem được, không dừng được phụ đề.

**Giới hạn**

- **Phụ đề đa ngôn ngữ (từ r19)**: người xem tự chọn ngôn ngữ ở góc trên bên phải (tiếng Trung, Indonesia, Việt, Hindi, Anh). Khi một câu không có ngôn ngữ đó, máy phụ đề dịch thêm một bản; ví dụ phiên "Tiếng Trung ⇄ Tiếng Indonesia", người chọn tiếng Việt sẽ thấy tiếng Việt. Nhận dạng giọng nói không tăng, chỉ thêm phần dịch: trên CPU của máy phụ đề ở chế độ cục bộ (card đồ họa nếu có gói GPU), hoặc trên máy chủ LLM ở chế độ máy chủ; ngôn ngữ không ai chọn thì không dịch. Máy yếu có thể bỏ chọn "**Multi-language subtitles**" trên trang IT. Lời nói tiếng Nhật, tiếng Hàn chỉ thêm được bản tiếng Trung.
- Chỉ máy tính và điện thoại trong cùng mạng nội bộ công ty mới kết nối được.
- Bảo mật: từ r18 chỉ chấp nhận kết nối bằng địa chỉ IP hoặc tên máy; hãy đặt mật khẩu nhân viên dài (hiện chưa khóa sau nhiều lần nhập sai).

### Giảng viên ở Đài Loan dạy bằng tiếng Trung, nhà máy nước ngoài xem phụ đề: Breeze cho tiếng Trung, âm thanh ở lại trong công ty

Các bước cho nhân viên nằm ở tình huống 8 trong tài liệu tình huống sử dụng. Một máy phụ đề tham gia lớp Teams và nhận dạng tiếng Trung của giảng viên bằng card đồ họa với **Breeze ASR 25** (MediaTek Research, huấn luyện cho tiếng Trung Đài Loan và tiếng Trung pha tiếng Anh); nhân viên ở nước ngoài kết nối bằng trình duyệt và tự chọn ngôn ngữ. Giọng nói chỉ nhận dạng một lần và chỉ được xử lý trên máy phụ đề.

**IT làm một lần trên máy phụ đề**

1. Làm theo các bước "máy phụ đề phòng họp" ở trên: bộ cài đầy đủ, gói GPU, "Allow other computers and phones to view subtitles", mật khẩu nhân viên. Breeze có kích thước large-v2: nên có bộ nhớ đồ họa từ 6 GB; card 4 GB cần thử thực tế.
2. Trong "Models (model packs)", cài "**Breeze ASR 25（台灣華語、中英夾雜）**" (khoảng 1,5 GB).
3. Chỉ định Breeze cho tiếng Trung:
   - **Từ r28**: ở mục "Model for each language", dòng "Chinese", chọn Breeze ASR 25 cho "Live subtitles" rồi bấm "Apply model settings".
   - **r25 và r26**: trang cài đặt không có dòng "Chinese". Cách duy nhất là trang nhân viên trên máy phụ đề: chọn "Mọi người đều nói tiếng Trung", tải lại trang, rồi bấm "Cài đặt" trong cửa sổ "Nên cài mô hình giọng nói chính xác hơn" (cài xong mô hình tự được chỉ định cho tiếng Trung). Sau đó **đừng bấm "Apply model settings"**, vì sẽ xóa chỉ định cho tiếng Trung. Nên cập nhật lên r28.
4. Tường lửa: quy tắc ở trên chỉ mở cùng mạng con. Với nhà máy nước ngoài, thay `-RemoteAddress` bằng các mạng con của họ (ví dụ `10.10.0.0/16,10.20.0.0/16`) và nhờ nhóm mạng xác nhận TCP 19781 từ từng nhà máy tới máy phụ đề thông suốt.
5. Nhập thuật ngữ của khóa học (công ty, nhà máy, hệ thống, tên người) vào bảng thuật ngữ.
6. Chất lượng bản dịch: chế độ cục bộ dùng M2M100, ở mức trung bình với tiếng Indonesia và tiếng Việt; muốn tốt hơn, chuyển máy phụ đề sang chế độ máy chủ và dịch bằng nền tảng AI của tập đoàn hoặc mô hình lớn nội bộ (nhận dạng vẫn chạy trên máy phụ đề).

**Chương trình thực tế hoạt động thế nào**

- Gói mô hình tiếng Trung được dùng cho phụ đề một chiều nghe tiếng Trung: nhân viên nói tiếng Trung chọn "Mọi người đều nói tiếng Trung", và nhân viên nói ngoại ngữ chọn "Tiếng Trung → ngôn ngữ của bạn". Chế độ lớp học (một micro, hai ngôn ngữ) và "Tôi cũng nói" dùng mô hình đa ngôn ngữ, không dùng Breeze.
- "Mọi người đều nói tiếng Trung" nghe nguồn nào là tùy loại cuộc họp (**từ r28**):
  - "Chỉ đọc phụ đề": **âm thanh máy tính phát ra** (máy phụ đề tham gia Teams và nghe giảng viên). Đừng tắt tiếng loa hoặc tai nghe.
  - "Cùng một phòng học" và "Máy phụ đề phòng họp": **micro** (giảng viên nói vào máy này hoặc micro của phòng). Dùng micro đã chọn trong "Âm thanh và micro", chưa chọn thì dùng micro mặc định của Windows; nếu hoàn toàn không có micro thì phiên không bắt đầu và trang báo không tìm thấy micro.
  - Cả hai đều dùng gói mô hình tiếng Trung (Breeze). Mỗi phiên chỉ nghe một nguồn; bắt đầu lại "Mọi người đều nói tiếng Trung" ở loại cuộc họp khác sẽ thay phiên đang chạy.
  - Đến r26 loại cuộc họp không ảnh hưởng: luôn nghe âm thanh máy tính phát ra (nên "Máy phụ đề phòng họp" với "Mọi người đều nói tiếng Trung" không nghe được micro của phòng).
- Một ngôn ngữ chỉ được dịch khi có người xem chọn nó. Chỉ có chữ phụ đề được gửi đi nên lưu lượng rất nhỏ.
- Khi bật "Speech recognition API", âm thanh được gửi cho API trước và Breeze chỉ là dự phòng. Muốn âm thanh ở lại trong công ty, đừng bật API bên ngoài.

**Chưa thử trên máy thật**: độ trễ của Breeze với phụ đề trực tiếp (tùy card đồ họa), việc thu micro cho "Mọi người đều nói tiếng Trung" (đám mây không có thiết bị âm thanh nên mới chỉ kiểm tra việc chuyển số hiệu micro cho chương trình chính), truy cập giữa các nhà máy, và nhiều người xem cùng lúc. Ngày 2026-11-18 mới chỉ xác nhận trên đám mây việc tải mô hình với một câu tiếng Trung và cách hoạt động nêu trên (kiểm thử tự động). Hãy thử trước với một buổi học.

### Thay đổi ở trang cài đặt IT (r29)

- **“Where data goes” ở đầu trang**: dựa trên các giá trị đang hiện trên trang, luôn cho biết “Audio” và “Text” được gửi đi đâu (chỉ máy này, máy chủ GPU của công ty, dịch vụ nội bộ, nền tảng AI của tập đoàn, hoặc ra ngoài công ty). Chỉ cần một mục ra khỏi công ty là cả thanh chuyển màu cam. Thanh này cũng theo các thay đổi chưa lưu, nên có thể kiểm tra trước khi lưu.
- **Nơi nhận dữ liệu của LLM nay dựa theo địa chỉ**: nếu loại máy chủ là “Internal server” nhưng địa chỉ là tên miền hoặc IP công cộng bên ngoài công ty, trang nhân viên sẽ hiện “dịch vụ AI bên ngoài công ty” (đến r28 chỉ xét loại máy chủ nên địa chỉ bên ngoài vẫn hiện là nội bộ). Khi máy chủ nội bộ dùng tên miền (không phải địa chỉ 10.x, 192.168.x và không phải tên máy không có dấu chấm), dưới ô địa chỉ sẽ có ô “This is a server inside the company”; hãy đánh dấu sau khi xác nhận. **Sau khi nâng cấp, hãy mở trang cài đặt một lần và xem thanh trên cùng**: máy chủ nội bộ dùng tên miền sẽ bị coi là bên ngoài cho đến khi đánh dấu ô đó.
- **Các mục ít thay đổi được thu gọn sẵn**: bảng thuật ngữ, cập nhật, báo lỗi, mô hình. Giá trị hiện tại hiện ở bên phải tiêu đề (số thuật ngữ, có tự kiểm tra hay không, người nhận, số gói mô hình); bấm tiêu đề để mở.
- **Thanh lưu luôn ở cuối cửa sổ**: hiện “Unsaved changes” và kết quả lưu. “Apply model settings” vẫn là nút riêng trong mục Models.
- **Chế độ cục bộ ẩn phần cài đặt máy chủ.**
- **Bật xem từ xa mà chưa đặt mật khẩu nhân viên**: có cảnh báo màu cam dưới ô đánh dấu.
- Tiêu đề trang trước đây ghi thay đổi có hiệu lực ngay; thực tế là từ lần phụ đề hoặc bản ghi tiếp theo. Câu chữ đã được sửa.
- **Hai nút kiểm tra** (r30): “Test the LLM connection” và “Test the GPU server”, kết quả hiện ngay dưới từng nút. Sau khi kiểm tra LLM thành công, trang sẽ xem tên trong “Translation model” và “Minutes (summary) model” có trong danh sách của máy chủ hay không và cảnh báo nếu không có (gõ sai tên mô hình là nguyên nhân phổ biến nhất khiến phụ đề không được dịch).
- **Đổi mật khẩu IT** (r30): cửa sổ ngay trên trang, không hiện ký tự, nhập hai lần; ít nhất 6 ký tự.
- **Máy không có internet** (r30): mục Models hiện “This computer cannot reach GitHub right now, so only model packs in the company shared folder are listed”. Đây là bình thường, không phải lỗi.
- **Cảnh báo dữ liệu ra khỏi công ty** (r30) có vạch cam dày bên trái để phân biệt với thông báo thường.

### Biểu tượng dùng trong giao diện (r29)

- Biểu tượng loại cuộc họp là SVG một màu vẽ ngay trong trang, không còn dùng emoji (emoji trên Windows 10 và 11 trông khác nhau).
- Các trạng thái “đang nghe, đang chuẩn bị, đang xử lý, đang kết nối lại, đang kiểm tra” dùng biểu tượng động lấy từ [Ultra Lab Motion Icons](https://github.com/ppcvote/ultralab-anim-icons) v0.3.1 (giấy phép MIT). Chỉ 8 biểu tượng đang dùng được nhúng vào trang; không tải gì từ internet. Biểu tượng không chuyển động khi Windows tắt hiệu ứng động (Settings → Accessibility → Visual effects → Animation effects).

### Thông tin cuộc họp, từ nghe sai, gõ để trả lời (r32)

**Thông tin cuộc họp này**: chương trình họp, người tham dự, mã hàng mà nhân viên dán trước khi bắt đầu phụ đề (hoặc trước khi gửi bản ghi âm).

| | Bảng thuật ngữ (r23) | Thông tin cuộc họp này (r32) |
|---|---|---|
| Ai quản lý | IT, cả công ty dùng chung | Nhân viên tự dán, chỉ dùng cho cuộc họp này |
| Nội dung | Tên công ty, nhà máy, tên hệ thống | Người tham dự, sản phẩm, mã hàng, chương trình của cuộc họp này |
| Chỉ định cách dịch, cách viết nghe sai | Được | Không |

- **Lưu trữ**: trình duyệt của nhân viên (mở lại vẫn còn); khi bắt đầu phụ đề được ghi vào `group_data\meeting-notes.txt` (văn bản thuần, bị xóa khi phiên sau không điền). Tối đa 4.000 ký tự. Tệp chẩn đoán không chứa tệp này, danh sách công việc cũng không hiển thị nội dung.
- **Nhận dạng**: các từ ngắn (mỗi từ tối đa 40 ký tự, nhiều nhất 40 từ, tổng 200 ký tự) làm từ gợi ý, đặt trước các từ của bảng thuật ngữ (gợi ý có giới hạn độ dài, khoảng 220 token). Dòng có dấu chấm hoặc dài hơn 80 ký tự được coi là câu và không làm từ gợi ý.
- **Dịch (chế độ máy chủ)**: 1.200 ký tự đầu được đặt ở đầu mỗi prompt dịch, ghi rõ chỉ để tham khảo. Câu nào cũng mang thêm đoạn này: LLM cục bộ (Ollama, vLLM) chậm hơn một chút, dịch vụ AI bên ngoài tính thêm lượng đầu vào. M2M100 ở chế độ cục bộ không dùng được.
- **Dữ liệu đi đâu**: đi theo phần dịch và phần nhận dạng giọng nói. Khi bật API nhận dạng giọng nói, từ gợi ý được gửi tới API đó cùng mỗi đoạn âm thanh; khi LLM ở ngoài công ty, phần bối cảnh được gửi ra ngoài công ty. Trong hai trường hợp này trang nhân viên hiện nhắc nhở màu cam dưới ô nhập.
- Khi không ai nói, Whisper đôi khi chép lại gợi ý: kết quả nằm trọn trong các từ gợi ý và trải qua từ hai từ trở lên sẽ bị bỏ.

**Từ nghe sai** (chế độ máy chủ): văn bản phụ đề đến từ nhận dạng giọng nói nên có từ đồng âm và từ nghe sai. Trước đây prompt dịch yêu cầu LLM "dịch từng chữ ngay cả khi nghĩa không rõ", nên nghe sai thì dịch sai theo. Từ r32 đổi thành: "khi một từ có vẻ bị nghe sai, hãy dịch theo nghĩa hợp lý nhất dựa vào ngữ cảnh; tên riêng không nhận ra thì giữ nguyên như nghe được; không bình luận". Phụ đề gốc không bị sửa, chỉ bản dịch thay đổi. Nếu thấy LLM đoán quá nhiều, đặt biến môi trường hệ thống Windows `PCG_TRANSLATE_GUESS=off` để quay về cách cũ (khởi động lại chương trình sau khi đặt).

**Gõ để trả lời**: ở cuối màn hình phụ đề, nhân viên gõ bằng ngôn ngữ của mình và ngôn ngữ của người kia hiện bằng chữ lớn.

- Chương trình đang chạy phụ đề sẽ dịch: cùng một M2M100 ở chế độ cục bộ (không tốn thêm bộ nhớ), cùng một LLM ở chế độ máy chủ. Dữ liệu đi đến cùng nơi với phần dịch phụ đề.
- Chỉ dùng được trên máy đang thu âm (`/api/simple/say` từ chối máy khác); kết quả chỉ trả về trang đã gõ, không gửi cho người xem bằng điện thoại.
- Mỗi lần một câu, tối đa 300 ký tự; quá 30 giây không có kết quả sẽ báo thất bại. Ở chế độ cục bộ, lần đầu dùng một chiều dịch sẽ chậm hơn vài giây.
- "Mọi người đều nói tiếng Trung" chỉ nhận dạng, không dịch, nên không có chức năng này.

**Đã kiểm chứng đến đâu** (2026-11-22): kiểm thử đơn vị; WebUI thật với bộ máy thay thế được thao tác thực tế trong trình duyệt (giao diện tiếng Trung, tiếng Indonesia và tiếng Việt, kể cả chiều rộng điện thoại); phần tự kiểm tra trên Windows trước mỗi lần phát hành thật sự nhận dạng bằng mô hình small kèm từ gợi ý và thật sự dịch câu đã gõ bằng M2M100, không đạt thì không phát hành. **Chưa kiểm chứng trong cuộc họp thực tế**: từ gợi ý giúp được bao nhiêu với giọng người thật, và quy tắc "từ nghe sai" hoạt động thế nào trên từng LLM. Hãy thử trong cuộc họp của chính bạn.

Cách làm tham khảo phần bối cảnh bài nói, prompt phụ đề và cửa sổ trả lời của [OwnVoice Meet](https://github.com/Zaious/ownvoice-meet) (Apache-2.0); mã được viết lại cho bản tập đoàn, không sao chép mã nguồn.

### Bản ghi lời, tự kết thúc, lượng dùng hôm nay, số đo bên cạnh mô hình (r33)

**Bản ghi lời của phụ đề trực tiếp**

- WebUI ghi lại từng câu gửi tới màn hình phụ đề vào `group_data\live\<giờ bắt đầu>.jsonl` (ghi trong lúc họp nên chương trình treo vẫn còn) và giữ 10 phiên gần nhất. Nội dung là văn bản cuộc họp, nằm trên máy này giống các tệp nhật ký đã có trong `logs\`; tệp chẩn đoán không chứa các tệp này.
- Chỉ máy đang thu âm mới tải được (`/simple/live/transcript/…` từ chối máy khác); người xem bằng điện thoại không lấy được.
- **Tạo biên bản cuộc họp** (chế độ máy chủ): bản ghi lời được giao cho `--summarize` của chương trình chính với mô hình biên bản do IT cài đặt, cùng hàng đợi với danh sách bản ghi âm (mỗi lần một việc). Văn bản được gửi tới LLM, cùng nơi với biên bản từ bản ghi âm. Khi quá ít câu (dưới 2 đoạn sau khi gộp) hoặc không có tiếng Trung thì dùng cách tóm tắt cũ, không có các phần quyết định / việc cần làm / rủi ro.

**Tự kết thúc khi lâu không có phụ đề**

- Trang cài đặt IT, "End automatically after this long without subtitles (minutes)": mặc định 20, 0 = không bao giờ (1–600). Kiểm tra mỗi 30 giây.
- Tính theo "không có phụ đề mới", không theo âm lượng: thời gian chỉ có nhạc hoặc tiếng ồn không ra chữ cũng được tính. Thời gian nhân viên bấm "Tạm dừng" không tính; xử lý bản ghi âm không bị ảnh hưởng.
- Khi kết thúc, màn hình phụ đề (kể cả người xem bằng điện thoại) hiện "Hơn N phút không có phụ đề mới nên phiên đã tự kết thúc". Lớp học cả ngày có giờ nghỉ dài thì tăng giá trị này hoặc dặn nhân viên bấm Tạm dừng trước.

**Lượng dùng API nhận dạng giọng nói hôm nay**: thẻ "Speech recognition API" hiện số lần gửi, số phút âm thanh và số lần chạm giới hạn trong hôm nay của máy này (lưu ở `group_data\asr-usage.json`, mỗi ngày tính lại). Hạn mức dùng chung cho cả tài khoản, máy khác không tính ở đây; lượng còn lại thực tế xem ở trang quản trị của nhà cung cấp.

**Tỷ lệ lỗi đo được bên cạnh từng mô hình**: trong "Models", mỗi gói nhận dạng hiện tỷ lệ lỗi đo trên bộ dữ liệu công khai, so với mô hình small có sẵn, và tốc độ khi không có card đồ họa. Con số và giới hạn giống mục "Kết quả đo: tỷ lệ lỗi của từng mô hình" ở trên; sau khi chạy lại phép so sánh, hãy điền số mới vào `group/model_bench.py`.

**Đã kiểm chứng đến đâu** (2026-11-22): kiểm thử đơn vị; WebUI thật với bộ máy thay thế được thao tác trọn quy trình trong trình duyệt (tự kết thúc, tải về, biên bản, trang cài đặt IT; giao diện tiếng Trung và tiếng Indonesia); "tạo biên bản cuộc họp" còn được chạy qua `--summarize` thật của chương trình chính với máy chủ LLM giả (chế độ gốc mở cửa sổ và chờ phím ESC khi xong, sẽ làm công việc nền bị treo; nay không chờ nữa). **Chưa kiểm chứng với LLM thật và cuộc họp thực tế**: chất lượng của biên bản.

### Bố cục phụ đề mới, AI dịch lại và giải thích, ngôn ngữ của bản ghi lời (r34)

**"Chưa hiểu? AI dịch lại và giải thích"** (chỉ ở chế độ máy chủ; M2M100 ở chế độ cục bộ không nhận chỉ dẫn được nên nút không hiện)

- Nội dung gửi đi: **nguyên văn** của tối đa 6 câu gần nhất trong phiên đang chạy, trong vòng 120 giây trước câu cuối và tổng cộng không quá 1.500 ký tự, kèm thông tin cuộc họp và bảng thuật ngữ. Gửi tới cùng một LLM do IT cài đặt, cùng nơi với phần dịch phụ đề.
- Ai dùng được: mọi người đang xem phụ đề, kể cả người kết nối bằng điện thoại (cần mật khẩu nhân viên như khi xem). Mỗi người 6 giây một lần.
- Mỗi lần bấm là một yêu cầu tới LLM: dịch vụ AI bên ngoài sẽ tính phí, còn LLM cục bộ xử lý từng yêu cầu một (cùng hàng đợi với phần gõ để trả lời). Chờ tối đa 80 giây.
- Câu trả lời chỉ hiện trên màn hình đã bấm; không ghi vào bản ghi lời, không lưu lại.
- Câu trả lời tiếng Trung nếu phát hiện là chữ giản thể sẽ được đổi sang chữ phồn thể Đài Loan.

**Bố cục phụ đề**

- Chế độ hội thoại: câu mới nghe được luôn nằm ở vùng chữ lớn trên cùng; các câu trước ở bên dưới, câu mới ở trên, trang không còn tự cuộn xuống. Chế độ phụ đề nền đen (hai câu mới nhất) không đổi.
- Thanh mức âm: chương trình chính vốn đã gửi mức âm mỗi 0,2 giây; nay được vẽ cạnh "Đang hiện phụ đề". Khi chưa nhận được dữ liệu mức âm thì thanh không hiện, để không bị hiểu lầm là "không có âm thanh".

**Ngôn ngữ của bản ghi lời**: khi tải có thể chọn "Nguyên văn và bản dịch" hoặc chỉ một ngôn ngữ (địa chỉ có tham số như `?lang=zh`). Câu không có bản ở ngôn ngữ đó (ví dụ dịch thất bại) sẽ bị bỏ qua. Biên bản cuộc họp luôn dùng bản hai ngôn ngữ.

**Đã kiểm chứng đến đâu** (2026-11-28): kiểm thử đơn vị; WebUI thật với bộ máy thay thế và máy chủ LLM giả được thao tác trong trình duyệt (giao diện tiếng Trung, tiếng Indonesia và chiều rộng điện thoại). **Chưa kiểm chứng với LLM thật**: chất lượng câu trả lời và thời gian chờ. Hãy thử trong cuộc họp của chính bạn.

Ý tưởng bố cục và ý tưởng "AI dịch và giải thích" tham khảo [SubKun Live Transcribe](https://subkun.com/zh-tw/live-transcribe/); mã, kiểu dáng và prompt được viết riêng cho bản tập đoàn. Mô hình nhận dạng của nó (IBM Granite Speech 5.0 TurboCTC, Apache-2.0) chỉ hỗ trợ tiếng Anh, Pháp, Đức, Tây Ban Nha, Bồ Đào Nha, Ý và Nhật, không có tiếng Trung, Indonesia, Việt hay Hindi, nên bản này chưa dùng.

### Ghi chú trực tiếp, sửa từ nghe nhầm, nghe lại ghi âm từ bản ghi lời (r35)

Mục "Khác" của trang cài đặt có thêm ba công tắc. Có hiệu lực từ phiên phụ đề kế tiếp sau khi lưu:

| Công tắc | Mặc định | Cần | Tải thêm |
|---|---|---|---|
| Ghi chú trực tiếp | Bật | Chế độ máy chủ (LLM) | Khoảng một yêu cầu LLM thêm mỗi 1–2 phút |
| Sửa từ nghe nhầm trong lúc họp | **Tắt** | Chế độ máy chủ (LLM) | **Thêm một yêu cầu cho mỗi câu phụ đề**, và thêm một lần dịch khi có sửa |
| Ghi âm trong khi phụ đề trực tiếp | **Tắt** | Chế độ nào cũng được (kể cả chế độ cục bộ) | Dung lượng đĩa (MP3, vài chục MB mỗi giờ) |

**Ghi chú trực tiếp**

- Khi nào cập nhật: có ít nhất 4 câu phụ đề mới và đã 45 giây kể từ lần trước; hoặc có câu mới và đã 150 giây. Khi tạm dừng thì không cập nhật.
- Nội dung gửi đi: các câu mới (tối đa 60), bản tóm tắt hiện tại cùng các quyết định và việc cần làm đã ghi, và 600 ký tự đầu của "tài liệu cuộc họp này". Gửi đến cùng máy chủ LLM mà IT đã cài, dùng **mô hình dịch** (đổi sang mô hình khác có thể khiến máy chủ gỡ mô hình dịch và phụ đề bị khựng).
- Dùng một kênh nền riêng (`.pcg_bg`), nên mười mấy giây tóm tắt không chặn việc gõ trả lời hay "AI dịch lại và giải thích".
- Ngôn ngữ của ghi chú: ngôn ngữ "phía tôi" của phiên đó (bên kia nói tiếng Indonesia và tôi đọc tiếng Trung → tiếng Trung).
- Cuộc họp mà mọi người đều nói tiếng Trung (chỉ nhận dạng, không dịch) cũng có: engine kết nối đến cùng LLM theo tệp cài đặt. Nút "AI dịch lại và giải thích" của r34 trước đây bấm sẽ lỗi trong cuộc họp như vậy; nay đã sửa luôn.
- Mọi người đang xem đều thấy (kể cả điện thoại, vẫn cần mật khẩu nhân viên). Được lưu trong tệp bản ghi lời của phiên và đính ở cuối bản tải về "Nguyên văn và bản dịch".
- Giới hạn: mục mới được nối vào sau, mục cũ không bị viết lại; đoạn cuối trước khi phiên kết thúc có thể chưa kịp ghi. Muốn biên bản đầy đủ hãy dùng "Tạo biên bản cuộc họp".

**Sửa từ nghe nhầm** (mặc định tắt; nên thử trước ở một cuộc họp)

- Sau mỗi câu phụ đề, câu đó, ba câu trước và các thuật ngữ trong bảng thuật ngữ cùng "tài liệu cuộc họp này" được gửi cho LLM để liệt kê từ nghe nhầm. LLM chỉ đề xuất; quy tắc của chương trình quyết định:

  | Trường hợp | Xử lý |
  |---|---|
  | Từ đề xuất có trong bảng thuật ngữ hoặc tài liệu cuộc họp và phát âm hoặc cách viết gần giống | Sửa ngay |
  | Cả hai đều là chữ Hán, cùng số chữ, phát âm giống nhau (đồng âm) | Sửa ngay |
  | Từ đề xuất trông như tên riêng (có chữ hoa hoặc chữ số) và phát âm gần giống, nhưng không có trong bảng thuật ngữ | Hỏi một lần trên máy tính phụ đề: "Có phải là … không?" |
  | Các trường hợp khác (đổi nghĩa, thêm chữ, trau chuốt, dịch, từ tiếng Anh thông thường) | Giữ nguyên |

- Câu được sửa sẽ được dịch lại và có nhãn "Đã sửa: A → B". Trên máy tính phụ đề, "Hoàn lại" khôi phục câu đó và cách sửa ấy không dùng lại trong phiên này. Cách sửa mà nhân viên xác nhận cũng chỉ có hiệu lực trong phiên đó — từ nào hay gặp nên thêm vào bảng thuật ngữ để ngay khi nhận dạng đã viết đúng.
- Phát âm chữ Hán được so bằng bảng pinyin kèm theo (`group/data/pinyin.tsv`, hơn 20.000 chữ), nên "蘇卡布米" và Sukabumi được coi là phát âm gần giống.
- Bản thân phụ đề không bao giờ bị chậm: việc kiểm tra chạy nền từng câu một, khi hàng chờ quá 4 câu thì bỏ câu cũ nhất (không kiểm tra). Mỗi lần kiểm tra chờ tối đa 25 giây.
- Dữ liệu đi đến cùng nơi với việc dịch phụ đề (cùng LLM). Số yêu cầu LLM tăng khoảng gấp đôi, chi phí cũng vậy nếu dùng dịch vụ AI bên ngoài.

**Ghi âm trong khi phụ đề trực tiếp, và trang bản ghi lời**

- Khi bật, mỗi phiên trực tiếp cũng được ghi âm (tính năng ghi âm của dự án gốc) vào thư mục `recordings\` trong thư mục chương trình và chuyển thành MP3 khi kết thúc. **Không tải lên và không tự xóa**: bản ghi lời chỉ giữ 10 phiên gần nhất, nhưng tệp âm thanh vẫn còn, vì vậy hãy dọn định kỳ. Việc ghi âm tự dừng khi đĩa gần đầy; phụ đề không bị ảnh hưởng.
- Sau phiên, "Mở bản ghi lời" trên màn hình phụ đề hoặc trang chính mở trang bản ghi lời mới (`/simple/live/view/<phiên>`, **chỉ trên máy tính phụ đề**): từng câu, ghi chú trực tiếp, các từ đã sửa, và — nếu có ghi âm — nút ▶ cạnh mỗi câu để phát từ đoạn đó.
- Vị trí là ước tính: thời điểm nhận phụ đề, trừ thời gian nhận dạng và dịch cùng độ dài ước chừng của câu, rồi lùi thêm 1,5 giây. Thường bắt đầu sớm vài giây chứ không đúng ngay câu đó.
- Ở chế độ hai chiều và chế độ lớp học, micro và âm thanh máy tính được ghi thành hai tệp riêng; trang tự đổi tệp theo người nói câu đó.
- Hãy báo cho người tham dự trước khi ghi âm theo quy định của công ty.

**Ngôn ngữ của trình cài đặt**: trình cài đặt nay có 繁體中文, English, Bahasa Indonesia, Tiếng Việt và हिन्दी. Đến r34, tệp ngôn ngữ tiếng Trung phồn thể và tiếng Hindi được tải về lúc đóng gói, không tìm thấy nên bị bỏ qua, vì vậy trình cài đặt chỉ có tiếng Anh, tiếng Indonesia và tiếng Việt. Các tệp nay nằm trong kho mã (`group/windows/lang/`), thiếu một tệp là không đóng gói.

**Đã kiểm chứng đến đâu** (2026-11-29): kiểm thử đơn vị; WebUI thật, engine thay thế (kênh sự kiện và lớp ghi âm thật) và máy chủ LLM giả được thao tác trong trình duyệt (tự sửa, hỏi một lần, hoàn lại, cập nhật ghi chú và nhảy đến câu, nghe lại ghi âm sau khi kết thúc; giao diện tiếng Trung và tiếng Anh, chiều rộng điện thoại, chế độ phụ đề nền đen). **Chưa kiểm chứng**: LLM thật đề xuất và ghi chú chính xác đến đâu, máy chủ có chịu nổi thêm một yêu cầu cho mỗi câu không, vị trí nghe lại lệch bao nhiêu giây trong cuộc họp thật, và giao diện cài đặt tiếng Trung phồn thể, tiếng Hindi trên máy thật.

"Tên mới thì hỏi một lần, chỉ sửa từ phát âm gần giống" và ghi chú trực tiếp tham khảo [Cicada](https://github.com/wquguru/cicada) (Apache-2.0, © wquguru); bảng pinyin lấy từ dự án đó (xem `group/data/README.md`). Mã và prompt được viết riêng cho bản này.

### Kết nối cổng AI nội bộ của công ty: cài đặt một lần bấm, và chọn mô hình giọng nói từ danh sách (r36, r37)

Trang cài đặt IT có tiếng Trung, tiếng Anh và tiếng Indonesia; tên mục dưới đây theo bản tiếng Anh.

**Group AI gateway: one-click setup** (r37)

Ở đầu trang cài đặt có thêm khung "Group AI gateway: one-click setup". Dán khóa rồi bấm "Apply and test"; trang sẽ được đặt thành:

| Mục | Đặt thành |
|---|---|
| Chế độ | Chế độ máy chủ (Server mode) |
| Loại và địa chỉ LLM | Company AI gateway; `https://llm-gateway.pouchen.com/v1` |
| Mô hình dịch, mô hình biên bản | `transcribe-text-pcbit` |
| Speech recognition API | Bật, cùng địa chỉ, mô hình `transcribe-live-pcbit`, đánh dấu "This is a service inside the company" |
| Khóa | Khóa vừa dán được điền cho cả LLM lẫn nhận dạng giọng nói (để trống = dùng khóa đã lưu) |

Sau đó chương trình thử cả hai kết nối. Cả hai thành công thì bấm "Save" ở cuối trang là xong; nếu một bên không được, lý do hiện ở phần tương ứng.

- Địa chỉ và hai tên mô hình nằm trong chương trình (theo công bố của nền tảng AI tập đoàn). **Khóa không nằm trong chương trình**: xin từ người quản trị nền tảng AI tập đoàn; khóa chỉ lưu trên máy tính đó.
- Nếu mô hình trên cổng bị đổi tên, phép thử sẽ báo không tìm thấy mô hình: chọn mô hình dịch từ danh sách thả xuống và mô hình giọng nói ở "Models on the server", rồi lưu.
- Nhân viên thấy "trong nội bộ công ty", không có thông báo dữ liệu gửi ra ngoài.

**Loại LLM mới "Company AI gateway (OpenAI-compatible, e.g. LiteLLM)"** (r37)

- Dành cho dịch vụ nội bộ đứng sau cổng như LiteLLM: đường dẫn tương thích OpenAI (`/v1/chat/completions`, `/v1/models`) nhưng được tính là trong nội bộ công ty. Điền địa chỉ đến `/v1`; bắt buộc có khóa.
- Khác biệt: "External AI service" luôn bị tính là ngoài công ty dù điền địa chỉ nào; "Internal server" dành cho Ollama, vLLM và tự nhận biết loại máy chủ.
- **Đính chính hướng dẫn r36**: r36 viết chọn "External AI service" rồi đánh dấu "This is a server inside the company". Loại đó không có ô đánh dấu này, làm theo thì trang nhân viên hiện "dịch vụ AI bên ngoài". Máy nào đã cài như vậy ở r36, hãy đổi loại thành "Company AI gateway" rồi lưu lại (hoặc dùng cài đặt một lần bấm).

**Mô hình giọng nói chỉ cần chọn** (r36)

- Khi bấm "Test connection" ở "Speech recognition API", chương trình đồng thời hỏi máy chủ danh sách mô hình (`GET /models`) và hiện ở "Models on the server". Tên trông giống nhận dạng giọng nói (transcribe, whisper, asr, stt…) xếp trước, phần còn lại ở "Other models"; chọn xong là tự điền vào ô "Model".
- Thử khi ô "Model" để trống: nếu tên mặc định (`gpt-4o-transcribe`) không có trên máy chủ này, chương trình không thử với tên đó mà yêu cầu chọn một mô hình trong danh sách rồi thử lại.
- Nếu máy chủ không có API `/models` hoặc khóa sai thì danh sách không hiện, vẫn gõ tên như cũ. Đổi địa chỉ thì danh sách được ẩn đi.
- Ở phần nhận dạng giọng nói, hãy đánh dấu "This is a service inside the company": cổng dùng tên miền, nếu không đánh dấu sẽ bị coi là dịch vụ bên ngoài.

**Trường hợp không kết nối được**: mô hình giọng nói dạng truyền trực tiếp thời gian thực (Realtime API qua WebSocket, không phải `/audio/transcriptions`) hiện chưa hỗ trợ. Với mô hình văn bản dạng suy luận, chương trình không gửi "mức suy luận" nên bản dịch có thể chậm; hãy báo lại nếu phụ đề không theo kịp.

**Đã kiểm chứng đến đâu** (2026-12-01): kiểm thử đơn vị; cổng giả được thao tác trong trình duyệt (chưa có khóa, có khóa và cả hai phép thử thành công, lưu, tải lại, khóa sai; giao diện tiếng Trung, tiếng Anh, tiếng Indonesia); tệp cài đặt đã lưu được đối chiếu với địa chỉ mà engine gọi (`…/v1/chat/completions`, `…/v1/audio/transcriptions`). Có một nơi báo "Test connection" của API nhận dạng giọng nói thành công với cổng của tập đoàn. **Chưa kiểm chứng**: chúng tôi không kết nối được tới cổng của tập đoàn, nên phép thử phía LLM, chất lượng nhận dạng và tốc độ dịch trong cuộc họp thật chưa có phản hồi.

### Máy chủ nhận dạng: một máy có card đồ họa nhận dạng giọng nói cho mọi người (r38)

Trang cài đặt IT có tiếng Trung, tiếng Anh và tiếng Indonesia; tên mục dưới đây theo bản tiếng Anh.

Phần lớn máy tính của nhân viên không chạy nổi mô hình lớn. "Máy phụ đề phòng họp" phục vụ một cuộc họp mà mọi người cùng xem; **máy chủ nhận dạng** phục vụ mỗi người tự họp tại bàn của mình: máy nhân viên vẫn thu âm và cắt thành từng câu như thường, gửi từng câu đến một máy có card đồ họa NVIDIA và nhận lại văn bản.

| | Máy phụ đề phòng họp | Máy chủ nhận dạng |
|---|---|---|
| Phù hợp | Một phòng, một cuộc họp | Cuộc họp riêng của từng người |
| Nhân viên cần làm gì | Quét mã QR và xem trang | Không cần làm gì; dùng như thường |
| Số cuộc họp cùng lúc | Một | Nhiều (cần đo, xem bên dưới) |
| Dịch ở đâu | Máy phụ đề | Máy nhân viên, hoặc LLM |

**Trên máy làm máy chủ (IT làm một lần)**

1. Cài bộ cài đầy đủ và gói GPU NVIDIA, cài các mô hình cần dùng ở "Model management" (tiếng Trung nên dùng Breeze ASR 25; các ngôn ngữ khác dùng large-v3-turbo hoặc gói medium theo ngôn ngữ) và chỉ định mô hình cho từng ngôn ngữ.
2. IT settings → "Recognition server" → "Create a key". Khóa **chỉ hiện một lần**; hãy sao chép ngay. Tệp cài đặt chỉ lưu mã băm nên về sau không ai xem lại được (mất thì tạo khóa mới).
3. Đánh dấu "Let other computers send audio to this computer for recognition" → "Save" → bấm "Restart the program now" khi được nhắc.
4. Mở cổng vào 19781 trong Windows Firewall (cùng quy tắc với máy phụ đề); nên dùng IP cố định.
5. Bấm "Test how many meetings this computer can serve at once": giọng nói tổng hợp mô phỏng 1, 2, 4, 6, 8, 12 và 16 máy gửi từng câu theo nhịp họp, đo mỗi câu phải chờ bao lâu và cho biết máy gánh được khoảng bao nhiêu cuộc họp (câu trả về trong 3 giây là đạt). Mất vài phút và không chạy được khi máy này đang chạy phụ đề.

**Trên máy nhân viên**: IT settings → đánh dấu "Speech recognition API" → bấm "Company recognition server" → thay IP trong địa chỉ bằng IP của máy chủ (trang cài đặt của máy chủ có ghi địa chỉ đầy đủ) → dán khóa → "Test connection" → "Save". Mô hình luôn là `pcg-whisper`; mô hình thật do máy chủ quyết định.

**Những điều cần biết**

- **Âm thanh đi đâu**: chỉ đến máy đó, xử lý trong bộ nhớ, không lưu và không ghi lại nội dung; máy chủ chỉ đếm (số câu hôm nay, số phút, số máy đang dùng, thời gian chờ mỗi câu). IP nội bộ tự động được tính là trong công ty nên nhân viên không thấy thông báo "gửi ra ngoài".
- **Máy chủ tắt, quá bận hoặc mất mạng**: câu đó được nhận dạng ngay trên máy nhân viên và phụ đề không dừng, chỉ là mấy câu đó dùng mô hình nhỏ.
- **Một card đồ họa xử lý từng câu một**; các câu khác xếp hàng. Khi hàng chờ quá 8 câu hoặc chờ quá 10 giây, máy chủ trả lời "bận" và máy gửi tạm dừng vài giây rồi thử lại.
- **Bộ nhớ đồ họa**: tối đa 3 mô hình được giữ sẵn; nhiều hơn thì bỏ mô hình lâu chưa dùng nhất (nạp lại mất vài giây). Breeze ASR 25 khoảng 3 GB, các mô hình khác khoảng 1,5 GB mỗi cái (ước tính). Khi có nhiều ngôn ngữ mà card chỉ 8 GB, dùng large-v3-turbo cho mọi ngôn ngữ còn lại sẽ tiết kiệm hơn.
- **Vừa làm máy phụ đề**: được, nhưng cả hai dùng chung card nên khi đông người mỗi câu sẽ chậm hơn một chút.
- **Kết nối không mã hóa**: http thường trong mạng công ty, nên âm thanh và khóa là văn bản rõ trong mạng đó. Đừng dùng giữa các cơ sở hoặc qua mạng không tin cậy.
- **Chỉ nhận dạng giọng nói**: dịch và biên bản vẫn do máy nhân viên hoặc LLM xử lý.
- Công dụng giống mô hình giọng nói trên cổng AI của tập đoàn: nếu kết nối được tới cổng và đủ chính xác thì cứ dùng cổng. Tính năng này dành cho cơ sở muốn dùng mô hình như Breeze ASR 25 hoặc không kết nối được tới cổng.

**Đã kiểm chứng đến đâu** (2026-12-08): kiểm thử đơn vị (khóa, âm thanh, hàng chờ, bỏ mô hình, thống kê, đo sức tải, route); trang cài đặt được thao tác trong trình duyệt với mô hình giả; kiểm thử tự động trước khi phát hành trên Windows sạch gửi âm thanh qua HTTP tới mô hình small thật và chạy một lần đo sức tải ngắn (**máy thử trên đám mây không có card đồ họa nên chỉ đo được tốc độ CPU**). **Chưa kiểm chứng**: tốc độ và sức tải trên card đồ họa thật, dòng RTX 50 có dùng được không, và hai máy trao đổi qua mạng công ty thật. Xin hãy bấm "Test how many meetings this computer can serve at once" trên máy đó và cho chúng tôi biết kết quả.

### Đổi tên thành “Phiên dịch cuộc họp Lingu”, cùng trợ lý nhỏ Lingu (r39)

**Tên gọi**: giao diện, lối tắt trên màn hình, menu Start và mục “Ứng dụng đã cài đặt” của Windows nay mang tên “Phiên dịch cuộc họp Lingu” (tiếng Trung 靈咕會議翻譯, tiếng Anh Lingu Meeting Translator, tiếng Indonesia Penerjemah Rapat Lingu, tiếng Hindi Lingu मीटिंग अनुवादक). Mục đích là để phân biệt với các công cụ của chính tập đoàn. Tính năng và cách dùng không thay đổi.

**Những gì không đổi** (vì vậy máy đang dùng r38 trở về trước vẫn cập nhật như cũ: gói cập nhật nhỏ, cập nhật một lần bấm và thư mục dùng chung đều dùng được)

- Tên tệp cài đặt và tệp cập nhật: `PCG-Meeting-Translator-Setup-….exe`, `PCG-Update-….exe`, `PCG-GPU-Pack-….exe`
- Thư mục cài đặt (`D:\PCG-live-whisper`), tệp cài đặt cấu hình, nơi lưu bản ghi âm và bản chép lời
- Địa chỉ dự án GitHub và tên tệp trong thư mục dùng chung của công ty

**Sau khi cập nhật**

- Lối tắt trên màn hình và trong menu Start mang tên cũ sẽ bị xóa và thay bằng lối tắt tên mới (tên cũ của cả năm ngôn ngữ đều bị xóa).
- Lối tắt mà nhân viên tự sao chép sang chỗ khác hoặc ghim trên thanh tác vụ sẽ không bị xóa. Lối tắt đó vẫn dùng được (trỏ đến cùng tệp khởi động) nhưng tên và biểu tượng vẫn là cũ; hãy nhờ nhân viên ghim lại.
- Windows lưu bộ nhớ đệm biểu tượng: đôi khi phải đăng xuất rồi đăng nhập lại mới thấy biểu tượng mới.

**Lingu xuất hiện ở đâu**: bên cạnh tiêu đề trang nhân viên; trên trang phụ đề khi chưa có ai nói (có phụ đề là nhường chỗ ngay, và không hiện ở chế độ phụ đề nền đen); trong phần hướng dẫn và cửa sổ “có phiên bản mới”; biểu tượng thẻ trình duyệt, lối tắt và màn hình cài đặt. Trang cài đặt IT và trang bản chép lời chỉ có hình nhỏ cạnh tiêu đề.

**Tệp hình**: nằm trong `group/lingu/` (PNG, tổng khoảng 0,5 MB), được cung cấp tại `/simple/lingu/lingu-*.png`. Các hình này **không cần mật khẩu** (hình công khai, giống biểu tượng thẻ); giới hạn IP nguồn vẫn áp dụng. Chỉ cung cấp tệp PNG trong thư mục đó có tên bắt đầu bằng `lingu-`; tên khác luôn trả về 404.

**Số phiên bản (chuẩn bị cho việc đổi cách ghi sau này)**: số phiên bản của r39 vẫn như cũ (`2026.12.9.r39`). Từ r39, việc kiểm tra cập nhật nhận biết thêm dạng ba phần như `1.0.0`, bên cạnh dạng "năm.tháng.ngày.r+lần chạy" hiện nay, và luôn coi dạng mới là mới hơn. Nếu phiên bản sau chuyển sang dạng mới, **máy đang dùng r38 trở về trước sẽ không hiểu và không hiện "có phiên bản mới"**: hãy cập nhật lên r39 trước, hoặc cài lại bằng bộ cài đầy đủ. Ghi chú phát hành của phiên bản đổi cách ghi sẽ nhắc lại điều này.

**Đã kiểm chứng đến đâu** (2026-12-09): kiểm thử đơn vị (đường dẫn hình, mọi hình mà các trang dùng đều tồn tại, tập lệnh cài đặt xóa lối tắt cũ, tên tệp và AppId không đổi); các trang thật với bộ máy thay thế được thao tác trong trình duyệt (sáng và tối, tiếng Trung, tiếng Indonesia, tiếng Việt, bề rộng điện thoại); trên GitHub, máy Windows sạch biên dịch bộ cài, cài đặt im lặng, chạy tự kiểm tra và mở các trang. **Chưa xem trên máy thật**: lối tắt cũ có được xóa sạch sau khi cập nhật từ r38 không, và biểu tượng mới có hiện ngay không. Vui lòng kiểm tra trên máy đầu tiên bạn cập nhật.

### Danh sách máy đã cài và thống kê lượt tải (0.10.0)

Hai công cụ để trả lời "bao nhiêu máy đã cài, mỗi máy đang ở phiên bản nào, ai chưa cập nhật". Cả hai đều không cần thêm máy chủ.

**1. Danh sách máy đã cài (thấy từng máy)**

1. Trong **thư mục dùng chung của công ty** đã điền ở mục "Updates" trên trang cài đặt IT, tạo một thư mục con tên `roster`.
2. Quyền: **chỉ cho nhân viên ghi vào thư mục con `roster`**; tầng chứa tệp cập nhật vẫn để chỉ-đọc (nếu nhân viên sửa được tệp cập nhật, máy khác có thể cài phải chương trình đã bị sửa).
3. Từ đó mỗi máy sẽ ghi một tệp nhỏ `<tên máy>.json` vào `roster` khi mở trang nhân viên (nhiều nhất khoảng 6 giờ một lần).
4. Trang cài đặt IT → "Updates" → "Install roster" → "Show roster": liệt kê tên máy, phiên bản và lần mở gần nhất; máy chưa cập nhật nằm trên cùng. (Trang cài đặt IT có tiếng Trung, tiếng Anh và tiếng Indonesia.)

- **Ghi những gì**: chỉ tên máy, số phiên bản và thời điểm mở gần nhất. Không có tài khoản, không có nội dung cuộc họp; chỉ ghi vào thư mục dùng chung của công ty, không gửi ra ngoài công ty.
- **Cách tắt**: không có thư mục con `roster` thì không ghi gì (chương trình không tự tạo). Muốn dừng, xóa hoặc đổi tên thư mục.
- **Máy nào xuất hiện**: máy dùng 0.10.0 trở lên và trang cài đặt IT trỏ tới cùng thư mục dùng chung. Máy dùng r39 / 0.9.0 hoặc cũ hơn không đăng ký; máy không điền thư mục dùng chung cũng không.
- **"Phiên bản mới nhất" tính thế nào**: phiên bản mới nhất mà máy bạn bấm "Show roster" tìm được (thư mục dùng chung hoặc GitHub); khi tắt "Check for new versions" thì chỉ so với phiên bản của chính máy đó.
- Máy **hơn 30 ngày không mở** được nhắc riêng (có thể không còn dùng); xóa tệp của máy đó khỏi `roster` để bỏ đi.
- **Tệp trong thư mục do máy khác ghi**: chương trình chỉ đọc tệp `.json` có tên bình thường, tối đa 2 KB, và chỉ hiển thị nội dung dưới dạng văn bản; tên máy là do từng máy tự báo, không phải bằng chứng danh tính.
- Nếu không truy cập hoặc không ghi được vào thư mục dùng chung thì việc sử dụng không bị ảnh hưởng: việc ghi chạy nền và thử lại sau 10 phút.
- Khi tên máy có ký tự không phải ASCII hoặc ký hiệu, tên tệp dùng dấu gạch dưới kèm một mã ngắn (tránh trùng); danh sách vẫn hiển thị tên gốc.

**2. Thống kê lượt tải (chỉ có số lượt)**

Trang dự án GitHub → Actions → "下載統計" (Thống kê lượt tải) → Run workflow; khoảng nửa phút sau, phần tóm tắt của lần chạy cho biết bộ cài đầy đủ và gói cập nhật nhỏ của từng phiên bản được tải bao nhiêu lần. Cũng có thể chạy `python -m group.download_stats` trên bất kỳ máy nào có Python. Báo cáo bằng tiếng Trung.

- Đây là số lượt tải tệp, **không phải số máy đã cài**: một người tải hai lần tính hai, một bộ cài có thể dùng cho nhiều máy, và máy cài hoặc cập nhật từ thư mục dùng chung hoàn toàn không thấy được.
- Chỉ đọc số liệu công khai của GitHub, không thay đổi gì.

**Đã kiểm chứng đến đâu** (2026-12-10): kiểm thử đơn vị (ghi, đọc, tệp độc hại, không treo khi không truy cập được thư mục); bấm "Show roster" trên trang thật trong trình duyệt bằng tiếng Trung, tiếng Anh và tiếng Indonesia, cả ở bề rộng điện thoại. **Chưa thử trên thư mục dùng chung Windows thật (đường dẫn UNC, quyền miền).**

## ③ Máy nhân viên cần phụ đề trực tiếp

### Windows

1. Tải phiên bản tập đoàn vào `C:\jt-live-whisper`:
   - Có Git: `git clone https://github.com/fairy715/PCG-live-whisper.git C:\jt-live-whisper`
   - Không có Git: trên trang GitHub bấm Code → Download ZIP, giải nén, rồi đặt **các tệp bên trong** vào `C:\jt-live-whisper`
2. Mở PowerShell bằng quyền quản trị:
   ```powershell
   cd C:\jt-live-whisper
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   Khi được hỏi máy chủ GPU ở cuối, nhập địa chỉ ② (nhận dạng do máy GPU đảm nhận, máy cá nhân không cần card đồ họa tốt)
3. Đặt máy chủ LLM: nhập địa chỉ Ollama của ② khi mở WebUI lần đầu (sẽ được ghi nhớ)
4. Lối tắt trên màn hình tạo theo cách này mở WebUI đầy đủ; hãy tạo dấu trang cho nhân viên: **`http://localhost:19781/simple`** (bộ cài ngoại tuyến không gặp vấn đề này: lối tắt "Lingu Meeting Translator" mở thẳng trang đơn giản)

### Mac

```bash
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper
bash install.sh
```

Lần đầu sử dụng, cấp quyền "Screen & System Audio Recording" cho Terminal (sẽ có nhắc), sau đó thoát hẳn Terminal rồi mở lại.

## Cập nhật

```bash
cd ~/Apps/jt-live-whisper        # Windows: cd C:\jt-live-whisper
git pull
./install.sh                     # Windows: .\install.ps1 (bổ sung gói mà phiên bản mới cần)
sudo systemctl restart jt-live-whisper-webui    # chỉ trên ①
```

Khi tác giả gốc phát hành phiên bản mới (ứng dụng hiện "có phiên bản mới" khi khởi động), hãy gộp vào phiên bản tập đoàn trước rồi mới cập nhật; không dùng trực tiếp `--upgrade`. GitHub tự kiểm tra cập nhật của dự án gốc mỗi thứ Hai và mở issue khi có nội dung mới.

## Vận hành

| Mục | Vị trí / lệnh |
|---|---|
| Trạng thái dịch vụ, nhật ký lỗi | `systemctl status jt-live-whisper-webui`, `journalctl -u jt-live-whisper-webui` |
| Danh sách công việc của trang đơn giản | `group_data/jobs.json` |
| Nhật ký đầy đủ của một công việc | `group_data/job_<mã công việc>.log` (nhân viên thấy mã công việc trên màn hình) |
| Bản ghi âm nhân viên tải lên | `recordings/simple/` |
| Biên bản và bản chép lời | `logs/` |
| Kiểm tra tình trạng | `./install.sh --doctor` |

**Bản ghi âm và kết quả không bao giờ tự xóa**: bản ghi âm cuộc họp là dữ liệu nhạy cảm; hãy dọn định kỳ theo quy định lưu trữ dữ liệu của công ty (ví dụ giữ 90 ngày).

### Báo lỗi (từ r16)

* **Nhân viên**: “Báo lỗi” ở cuối trang → mô tả chuyện gì đã xảy ra → “Tạo báo cáo”. Trình duyệt tải về `PCG-report-<tên máy>-<ngày giờ>.zip`, nhân viên gửi tệp đó cho IT. Chỉ tạo được trên chính máy đó (nhật ký là của máy đó).
* **IT**: trên trang cài đặt, mục "**Problem reports**" (trang cài đặt IT hiển thị bằng tiếng Anh) cho phép điền nơi nhân viên gửi báo cáo (email hoặc nhóm Teams); thông tin này hiện cho nhân viên. Nếu là email, sẽ có thêm nút “Gửi email cho IT” (đã điền sẵn tiêu đề và mô tả; nhân viên tự đính kèm tệp zip). Nút "**Create a diagnostic file for this computer**" trên cùng thẻ tạo tệp cho IT; khi bật "Allow other computers and phones to view subtitles", IT cũng có thể lấy từ máy của mình bằng mật khẩu IT.
* **Trong tệp zip**: `summary.txt` (phiên bản, cấu hình máy, bộ nhớ, ổ đĩa, gói GPU, gói mô hình, trình duyệt, mô tả của nhân viên), `report.json` (cùng dữ liệu, thêm trạng thái và lỗi của 20 tác vụ ghi âm gần nhất và tham số phụ đề trực tiếp), `config.json` (cài đặt, **khóa, mật khẩu và mã băm được thay bằng `***`**), `logs/` (400 dòng cuối của `webui.log`, `webui-error.log`, `update.log`, `install.log`, `gpu_check.log`, và nhật ký của 3 tác vụ gần nhất, ưu tiên tác vụ lỗi).
* **Không có trong tệp zip**: bản ghi âm, bản ghi lời, biên bản, tên tệp ghi âm và chủ đề cuộc họp. Nhật ký chương trình có thể có một phần nội dung phụ đề; nhân viên có thể bỏ chọn “Kèm nhật ký chương trình gần đây”.
* Mỗi máy chỉ giữ 10 tệp chẩn đoán gần nhất (`group_data\reports\`).
* Tệp chẩn đoán có thể chứa một phần cuộc họp: **không đăng lên issue GitHub công khai**. Mẫu “Báo lỗi” trên GitHub chỉ hỏi phiên bản, hiện tượng và các bước.
