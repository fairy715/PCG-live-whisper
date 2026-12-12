# 大模型實測：gemini-3.5-flash-lite

> 這份是 2026-12-12 用 `group/bench_llm.py` 在 GitHub 的機器上跑出來的原始結果（Google AI Studio 免費方案的金鑰，
> 網址 `https://generativelanguage.googleapis.com/v1beta/openai`，每一句之間停 4.5 秒）。
> 句子是編的，各語言的版本是程式作者寫的，不是母語者寫的。下面的原始結果是翻譯那一輪；即時紀要與會議紀錄是同一天另外跑的，結果寫在這一段。
>
> **結論：Google Gemini 裡面，字幕翻譯用 `gemini-3.5-flash-lite`。** 120 句都有譯文、沒有被擋，每句 0.5～0.6 秒（最慢 0.9 秒）。
> 看過譯文後找到的明顯錯誤（120 句裡 6 句）：越南文→印尼文有一句後半段的字全部黏在一起（沒有空格）、同一個方向把「三個百分點」
> 翻成「百分之三」；「良率」在中文→印尼文翻成 Hasil produksi（產量）、越南文→中文翻成「達成率」、印尼文→越南文翻成 Hiệu suất（效率）；
> 中文→印地語把人名 Budi 寫成印地文字母。模具（Cetakan、सांचा）、日期、單號、數量都對。
>
> **即時紀要與會議紀錄（同一天、同一個模型）**：即時紀要中文、印尼文各 2 次，格式都正確，每次 1.0～1.4 秒。
> 會後會議紀錄跑了 5 次（每次 6 個請求、5～6 秒），逐字稿裡埋的 9 件事每次都抓到。
> 前兩次寫「重點摘要」時回的 JSON 壞掉：一次是 `{"summary":"…"`（少了結尾的 `}`），一次是 `{"summary":"…" Br}`（引號後面多了幾個字），
> 當時的程式把 `{"summary":"…` 原樣印在摘要裡。程式改成讀得懂這兩種（`translate_meeting.py` 的 `_pcg_json_close`）之後連跑 3 次都正常。
> `gemini-3.5-flash` 的會議紀錄也跑了 1 次：9 件事都抓到、摘要的 JSON 正常、「事件與影響」列得比較多（8 條，Flash-Lite 是 2～5 條），但花了 62 秒。
>
> **免費方案的上限（2026-12-12 一直送到被擋，Google 的拒絕訊息寫的）**：`gemini-3.5-flash-lite` 每分鐘 15 次（每天的上限沒有測）；
> `gemini-3.5-flash` 每天 20 次（用量算在 `gemini-3.6-flash` 名下，那一天送到第 21 次被擋）；`gemini-3.8-flash` 每分鐘 5 次、每天 20 次
> （那一天 16 次請求裡 13 次是伺服器錯誤，一樣算進 20 次）。額度在太平洋時間午夜（台灣時間下午 4 點）重新計算。
>
> 同一天別的 Gemini 模型（同一把免費金鑰）：
> - `gemini-3.1-flash-lite`：120 句裡 5 句等到逾時沒有譯文，平均 1.2～5.5 秒、最慢 19 秒。
> - `gemini-3.5-flash`：免費一天約 20 次，只測了印尼文→中文 12 句：11 句有譯文（用詞比 Flash-Lite 自然一點），但平均 6.8 秒、最慢 22 秒，1 句逾時。
> - `gemini-3.8-flash`：同樣 12 句，10 句有譯文，平均 17 秒，2 句伺服器回 503。
> - `gemini-4-hydrogen`：同樣 12 句，只有 4 句有譯文，其餘逾時。
> - `gemini-4-neon`：沒有回應（第三方資料說要付費才能用）；`gemini-4-carbon`、`gemini-4-argon` 沒有測。
> - 這幾個比較大的模型慢，可能是免費方案排在後面，也可能是模型自己會先思考；付費方案的速度沒有測過。

伺服器：https://generativelanguage.googleapis.com/v1beta/openai　日期：2026-12-12

## 用量與速度

- 請求 125 次，被擋（HTTP 429，超過每分鐘或每天的上限）0 次，等了 0 秒；其他錯誤 0 次
- 一共用了輸入 57829 token、輸出 2613 token（其中思考 0）
- HTTP 400 有 1 次（伺服器不認得產品送的參數；產品會拿掉參數再送一次，所以那一次會慢一點）

## 即時字幕的翻譯

| 方向 | 有譯文 | 少了該留的字 | 平均時間 | 最慢 | 平均輸入／輸出 token |
|---|---|---|---|---|---|
| id2zh | 12/12 | 0 | 547 毫秒 | 620 毫秒 | 504／19 |
| vi2zh | 12/12 | 0 | 522 毫秒 | 890 毫秒 | 508／18 |
| hi2zh | 12/12 | 0 | 510 毫秒 | 602 毫秒 | 501／18 |
| en2zh | 12/12 | 0 | 501 毫秒 | 618 毫秒 | 536／18 |
| zh2id | 12/12 | 0 | 559 毫秒 | 902 毫秒 | 446／22 |
| zh2vi | 12/12 | 0 | 512 毫秒 | 625 毫秒 | 472／24 |
| zh2hi | 12/12 | 1 | 519 毫秒 | 720 毫秒 | 458／21 |
| zh2en | 12/12 | 0 | 616 毫秒 | 924 毫秒 | 468／29 |
| vi2id | 12/12 | 0 | 552 毫秒 | 684 毫秒 | 460／22 |
| id2vi | 12/12 | 0 | 571 毫秒 | 780 毫秒 | 462／22 |

### id2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | 這件商品下週三寄出，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | 第三條產線昨天的良率是百分之九十二，比上週下降了三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | SAP 中的採購訂單編號是 4500123456，交貨日期必須更改為 12 月 20 日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | 模具將於明天下午兩點到達，請安排人員進行試模。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | 這問題的原因是膠水溫度太高，我們已經把它降到 160 度了。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | Budi，請在今天下班前將檢驗報告發送給品管部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | 客戶要求將訂單數量從 5000 雙增加到 8000 雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| Sistem gudang tadi pagi mati sekitar 30 menit. | 今天早上倉庫系統大約當機了 30 分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | 我們需要在包裝工作站再增加兩個人，否則會趕不上出貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| Material warna ini stoknya masih berapa? | 這個顏色的材料還剩多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | 從下個月開始，大夜班改為晚上 10 點到早上 6 點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | 那個，呃，昨天討論的那台機器，還是有奇怪的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### vi2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | 這批貨將於下週三出貨，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | 昨天第三產線的達成率是百分之九十二，比上週低了三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | SAP上的採購訂單編號是4500123456，交貨日期必須更改為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | 模具將於明天下午兩點送達，請安排人員進行試模。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | 這個問題的原因是膠水溫度過高，我們已經將其調降至160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | Budi，請你在今天下班前把檢測報告寄給品管部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | 客戶要求將訂單數量從五千雙增加到八千雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | 倉儲系統今天早上當機了大約30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | 我們需要在包裝站再增加兩個人，否則會來不及出貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| Vật liệu màu này còn tồn kho bao nhiêu? | 這種顏色的材料目前庫存還有多少？ | 請問這個顏色的材料還有多少庫存？ |  |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | 從下個月開始，夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | 那個，嗯，上次說的那台機器，還是有奇怪的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### hi2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। | 這批貨將於下週三寄出，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। | 第三條線昨天的良率是92%，比上週低了三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। | SAP的採購訂單號碼是4500123456，交貨日期必須是12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। | 模具將於明天下午兩點到達，請安排人員進行試模。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। | 這個問題的原因是膠水溫度太高，我們已經把它調到160度了。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। | Budi，請在今天下班前將檢驗報告發送給品質部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। | 客戶要求將訂單數量從5000雙增加到8000雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। | 倉庫的系統今天早上大約停機了30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। | 我們包裝站需要再多兩個人，否則出貨會來不及。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| इस रंग की सामग्री का कितना स्टॉक बचा है? | 這種顏色的材料還剩多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। | 下個月開始夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। | 那個，嗯，就是上次談過的那台機器，現在還是有奇怪的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### en2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| This batch ships next Wednesday. Please confirm the quantity first. | 這批貨將在下週三出貨。請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Line three's yield yesterday was 92 percent, three percentage points lower than last week. | 第三產線昨天的良率是百分之九十二，比上週低了三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. | SAP採購訂單號碼是4500123456，交貨日期需要更改為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. | 模具將在明天下午兩點到達，請安排人員進行試模。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. | 這個問題的原因是膠水溫度過高，我們已經將其調整到160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, please send the inspection report to the QC department before you leave work today. | Budi，請在今天下班前將檢驗報告寄給QC部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. | 客戶要求將訂單數量從5000雙增加到8000雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| The warehouse system was down for about 30 minutes this morning. | 今天早上倉庫系統當機了大約30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| We need two more people at the packing station, otherwise we won't make the shipment. | 我們需要在包裝工作站增加兩名人手，否則我們將無法趕上出貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| How much stock is left of the material in this color? | 這種顏色的材料還剩下多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| Starting next month, the night shift changes to 10 p.m. to 6 a.m. | 從下個月開始，大夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| That, um, the machine we talked about last time, it still has a strange noise. | 那個，嗯，我們上次討論的那台機器，它還是有奇怪的噪音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### zh2id

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Pengiriman barang ini akan dilakukan Rabu depan, mohon konfirmasi jumlahnya terlebih dahulu. | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Hasil produksi Jalur 3 kemarin adalah 92%, turun tiga poin persentase dari minggu lalu. | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Nomor pesanan pembelian SAP adalah 4500123456, dan tanggal pengirimannya harus diubah menjadi 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | Cetakan akan dikirim besok pukul dua siang, mohon atur personel untuk melakukan uji coba cetakan. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Penyebab masalah ini adalah suhu lem yang terlalu tinggi, kami sudah menyetelnya ke 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, mohon kirimkan laporan inspeksi ke departemen kontrol kualitas sebelum jam pulang kerja hari ini. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Pelanggan meminta untuk meningkatkan jumlah pesanan dari 5.000 pasang menjadi 8.000 pasang. | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | Sistem gudang mengalami gangguan selama sekitar 30 menit pagi ini. | Sistem gudang tadi pagi mati sekitar 30 menit. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Kami perlu menambahkan dua orang lagi ke stasiun pengepakan, jika tidak, kami tidak akan dapat mengejar jadwal pengiriman. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |  |
| 請問這個顏色的材料還有多少庫存？ | Berapa banyak stok bahan untuk warna ini yang tersisa? | Material warna ini stoknya masih berapa? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Mulai bulan depan, shift malam diubah dari jam 10 malam sampai jam 6 pagi. | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Um, itu, mesin yang kita bicarakan terakhir kali masih mengeluarkan suara yang tidak biasa. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |  |

### zh2vi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Lô hàng này sẽ xuất xưởng vào thứ Tư tuần tới, vui lòng xác nhận số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Tỷ lệ sản phẩm đạt chất lượng của tuyến số 3 ngày hôm qua là 92%, thấp hơn ba điểm phần trăm so với tuần trước. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Số đơn đặt hàng mua của SAP là 4500123456, thời gian giao hàng cần đổi thành ngày 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | Khuôn mẫu sẽ được giao vào lúc 2 giờ chiều ngày mai, vui lòng bố trí nhân sự để thử khuôn. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Nguyên nhân của vấn đề này là do nhiệt độ keo quá cao, chúng tôi đã điều chỉnh về mức 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, vui lòng gửi báo cáo kiểm tra cho bộ phận quản lý chất lượng trước khi tan làm hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | Hệ thống của kho hàng sáng nay đã bị treo khoảng 30 phút. | Hệ thống kho sáng nay bị treo khoảng 30 phút. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Chúng ta cần thêm hai người vào trạm đóng gói, nếu không sẽ không kịp tiến độ xuất hàng. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |  |
| 請問這個顏色的材料還有多少庫存？ | Xin hỏi vật liệu màu này còn bao nhiêu tồn kho? | Vật liệu màu này còn tồn kho bao nhiêu? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Từ tháng sau, ca đêm sẽ đổi thành từ 10 giờ tối đến 6 giờ sáng. | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Cái đó, ừm, chính là cái máy mà lần trước đã nói, vẫn có tiếng ồn lạ. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |  |

### zh2hi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | यह खेप अगले बुधवार को भेजी जाएगी, कृपया पहले मात्रा की पुष्टि कर लें। | यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | लाइन नंबर तीन की कल की अच्छी उपज दर 92% थी, जो पिछले सप्ताह से तीन प्रतिशत अंक कम थी। | लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | SAP का खरीद आदेश नंबर 4500123456 है, और डिलीवरी की तारीख बदलकर 20 दिसंबर करनी होगी। | SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। |  |
| 模具明天下午兩點會送到，請安排人員試模。 | मोल्ड कल दोपहर दो बजे आ जाएगा, कृपया ट्रायल के लिए कर्मचारियों की व्यवस्था करें। | सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | इस समस्या का कारण यह है कि गोंद का तापमान बहुत अधिक था, हमने इसे 160 डिग्री पर समायोजित कर दिया है। | इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | बुडी, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता नियंत्रण विभाग को भेज दें। | Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। | 少了 Budi |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | ग्राहक ने ऑर्डर की मात्रा 5000 जोड़े से बढ़ाकर 8000 जोड़े करने का अनुरोध किया है। | ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | आज सुबह गोदाम का सिस्टम लगभग 30 मिनट के लिए क्रैश हो गया था। | गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | हमें पैकेजिंग स्टेशन पर दो और लोगों को जोड़ने की आवश्यकता है, अन्यथा हम शिपमेंट के साथ समय पर नहीं पहुँच पाएंगे। | हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। |  |
| 請問這個顏色的材料還有多少庫存？ | इस रंग की सामग्री का कितना स्टॉक बचा है? | इस रंग की सामग्री का कितना स्टॉक बचा है? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | अगले महीने से, नाइट शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। | अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | वह, उम, यानी कि पिछली बार जिस मशीन की बात की थी, उसमें अभी भी अजीब सी आवाज़ आ रही है। | वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। |  |

### zh2en

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | This batch of goods will be shipped next Wednesday, please confirm the quantity first. | This batch ships next Wednesday. Please confirm the quantity first. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | The yield rate of Line 3 yesterday was 92%, which was three percentage points lower than last week. | Line three's yield yesterday was 92 percent, three percentage points lower than last week. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | The SAP purchase order number is 4500123456, and the delivery date needs to be changed to December 20th. | The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | The molds will be delivered tomorrow afternoon at two o'clock, please arrange personnel for mold testing. | The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | The cause of this issue is that the glue temperature is too high, and we have already adjusted it to 160 degrees. | The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, please send the inspection report to the Quality Control Department before off work today. | Budi, please send the inspection report to the QC department before you leave work today. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | The customer requested to increase the order quantity from 5,000 pairs to 8,000 pairs. | The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | The warehouse system crashed for about 30 minutes this morning. | The warehouse system was down for about 30 minutes this morning. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | We need to add two more people to the packing station, otherwise we won't make the shipment deadline. | We need two more people at the packing station, otherwise we won't make the shipment. |  |
| 請問這個顏色的材料還有多少庫存？ | How much inventory of this color material do we have left? | How much stock is left of the material in this color? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Starting next month, the night shift will be changed from 10 PM to 6 AM. | Starting next month, the night shift changes to 10 p.m. to 6 a.m. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Um, well, that machine we talked about last time still has an abnormal noise. | That, um, the machine we talked about last time, it still has a strange noise. |  |

### vi2id

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | Pengiriman ini akan dikirim pada hari Rabu minggu depan, mohon konfirmasi jumlahnya terlebih dahulu. | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |  |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | Tingkat pencapaian lini produksi nomor tiga kemarin adalah 92 persen, tiga persen lebih rendah dari minggu lalu. | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |  |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | Nomor pesanan pembelian di SAP adalah 4500123456, tanggal pengiriman harus diubah ke tanggal 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |  |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | Cetakan akan dikirimkan pada pukul dua siang besok, mohonaturoranguntukmengujicetakantersebut. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |  |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | Penyebab dari masalah ini adalah suhu lem yang terlalu tinggi, kami telah menyesuaikannya turun menjadi 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |  |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | Budi, hari ini sebelum jam pulang kerja, tolong kirimkan laporan pemeriksaan ke bagian QC ya. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |  |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | Pelanggan meminta untuk meningkatkan jumlah pesanan dari 5000 pasang menjadi 8000 pasang. | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |  |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | Sistem gudang pagi ini macet sekitar 30 menit. | Sistem gudang tadi pagi mati sekitar 30 menit. |  |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | Kita membutuhkan dua orang lagi di stasiun pengemasan, jika tidak, pengiriman barang tidak akan tepat waktu. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |  |
| Vật liệu màu này còn tồn kho bao nhiêu? | Berapa banyak sisa stok bahan warna ini? | Material warna ini stoknya masih berapa? |  |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | Mulai bulan depan, shift malam diubah dari jam 10 malam sampai jam 6 pagi. | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |  |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | Itu, eh, mesin yang dibicarakan terakhir kali, masih mengeluarkan suara aneh. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |  |

### id2vi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | Hàng này sẽ được giao vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |  |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | Hiệu suất dây chuyền ba ngày hôm qua là 92 phần trăm, giảm ba điểm phần trăm so với tuần trước. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |  |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | Số PO trong SAP là 4500123456, ngày giao hàng phải được đổi thành ngày 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |  |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | Khuôn sẽ đến vào lúc hai giờ chiều mai, vui lòng sắp xếp người để thử khuôn. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |  |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã hạ xuống 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |  |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | Budi, vui lòng gửi báo cáo kiểm tra cho bộ phận QC trước khi tan làm hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |  |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | Khách hàng yêu cầu tăng số lượng đặt hàng từ 5000 đôi lên 8000 đôi. | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |  |
| Sistem gudang tadi pagi mati sekitar 30 menit. | Hệ thống kho sáng nay đã bị lỗi khoảng 30 phút. | Hệ thống kho sáng nay bị treo khoảng 30 phút. |  |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp tiến độ giao hàng. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |  |
| Material warna ini stoknya masih berapa? | Chất liệu màu này hiện vẫn còn bao nhiêu trong kho? | Vật liệu màu này còn tồn kho bao nhiêu? |  |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | Bắt đầu từ tháng sau, ca đêm được đổi thành từ 10 giờ tối đến 6 giờ sáng. | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |  |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | Cái máy mà hôm qua chúng ta thảo luận ấy, vẫn còn phát ra âm thanh lạ. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |  |
