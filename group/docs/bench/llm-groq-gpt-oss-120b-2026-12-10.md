# 大模型實測：openai/gpt-oss-120b

> 這份是 2026-12-10 用 `group/bench_llm.py` 在 GitHub 的機器上跑出來的原始結果（Groq 免費方案）。
> 句子與逐字稿都是編的，各語言的版本是程式作者寫的，不是母語者寫的。
> 這次測試每一句緊接著送，所以「被擋」的次數比實際開會多；被擋時測試會等一下再送；r39 的產品不會等（那一句會顯示翻譯失敗），0.9.0 起被擋的句子改用這台電腦翻譯。
> 看過譯文後找到的明顯錯誤（120 句裡 6 句）：中文→越南文把「下週三」翻成星期二（thứ Ba）；印尼文的 Cetakan（模具）
> 兩次被翻成「印刷品」；印地語的 सांचा（模具）沒翻出來、यील्ड（良率）翻成「產量」；印尼文→越南文的 Yield 翻成「產能」。

伺服器：https://api.groq.com/openai/v1　日期：2026-12-10

## 用量與速度

- 請求 137 次，被擋（HTTP 429，超過每分鐘或每天的上限）123 次，等了 669 秒；其他錯誤 0 次
- 一共用了輸入 87001 token、輸出 37003 token（其中思考 29769）
- HTTP 400 有 2 次（伺服器不認得產品送的參數；產品會拿掉參數再送一次，所以那一次會慢一點）
- 伺服器回報的用量上限：`x-ratelimit-limit-requests`=1000、`x-ratelimit-limit-tokens`=8000、`x-ratelimit-remaining-requests`=863、`x-ratelimit-remaining-tokens`=463、`x-ratelimit-reset-requests`=3h17m16.8s、`x-ratelimit-reset-tokens`=56.527s

## 思考模式（同一句翻譯）

| 參數 | 結果 | 時間 | 輸出 token | 其中思考 |
|---|---|---|---|---|
| 產品現在送的（關閉思考） | HTTP 400：{"error":{"message":"property 'chat_template_kwargs' is unsupported","type":"invalid_request_error"}} | － | － | － |
| 什麼都不指定 | SAP 中的 PO 編號是 4500123456，出貨日期必須改為 12 月 20 日。 | 637 毫秒 | 145 | 109 |
| reasoning_effort=low | SAP 中的 PO 編號是 4500123456，出貨日期必須改為 12 月 20 日。 | 570 毫秒 | 128 | 92 |
| reasoning_effort=medium | SAP 中的 PO 編號是 4500123456，出貨日期必須改為 12 月 20 日。 | 697 毫秒 | 184 | 148 |

## 即時字幕的翻譯

| 方向 | 有譯文 | 少了該留的字 | 平均時間 | 最慢 | 平均輸入／輸出 token |
|---|---|---|---|---|---|
| id2zh | 12/12 | 0 | 754 毫秒 | 1073 毫秒 | 629／193 |
| vi2zh | 12/12 | 0 | 712 毫秒 | 896 毫秒 | 643／175 |
| hi2zh | 12/12 | 0 | 795 毫秒 | 1138 毫秒 | 644／224 |
| en2zh | 12/12 | 0 | 746 毫秒 | 1259 毫秒 | 669／152 |
| zh2id | 12/12 | 0 | 673 毫秒 | 828 毫秒 | 521／167 |
| zh2vi | 12/12 | 0 | 666 毫秒 | 985 毫秒 | 542／146 |
| zh2hi | 12/12 | 0 | 736 毫秒 | 1134 毫秒 | 591／182 |
| zh2en | 12/12 | 0 | 687 毫秒 | 1081 毫秒 | 525／163 |
| vi2id | 12/12 | 0 | 689 毫秒 | 1069 毫秒 | 533／196 |
| id2vi | 12/12 | 0 | 603 毫秒 | 998 毫秒 | 530／150 |

### id2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | 此商品將於下週三寄送，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | 產線三昨天的良率為 92%，較上週下降三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | SAP 中的 PO 編號是 4500123456，出貨日期必須改成 12 月 20 日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | 印刷品將於明天中午兩點抵達，請安排人員測試印刷品。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | 此問題的原因是膠水溫度過高，我們已將其降低至 160 度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | Budi，請在今天下班前把檢驗報告寄給 QC 部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | 客戶要求訂單數量由 5000 雙增至 8000 雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| Sistem gudang tadi pagi mati sekitar 30 menit. | 倉庫系統今天早上停機約 30 分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | 我們需要在包裝站再增加兩人，否則出貨趕不及。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| Material warna ini stoknya masih berapa? | 這個顏色的材料庫存還有多少？ | 請問這個顏色的材料還有多少庫存？ |  |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | 從下個月開始，夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | 那台機器，昨天討論過的，仍然有異常聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### vi2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | 此批貨物將於下週三出貨，請提前確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | 第三條線昨天的達成率為92%，比上週低三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | SAP 上的採購訂單號碼是 4500123456，交貨日期必須改成 12 月 20 日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | 模具將於明天下午兩點送達，請安排人員試模。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | 此問題的原因是膠水溫度過高，我們已將其調整至160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | Budi，今天下班前請把檢查報告寄給 QC 部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | 客戶要求將訂單數量從 5000 雙提升至 8000 雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | 倉儲系統今早卡住約 30 分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | 我們需要在包裝站再加兩個人，否則無法及時出貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| Vật liệu màu này còn tồn kho bao nhiêu? | 這種顏色的材料還剩多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | 從下個月起，夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | 那個，嗯，上次說的那台機器，仍然有異常聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### hi2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। | 此貨物將於下星期三寄送，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। | 線三昨天的產量是92％，比上週少了3個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। | SAP 的採購訂單編號 4500123456，交貨日期須於 12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। | Sanchā 明天下午兩點到達，請為試驗安排人員。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। | 此問題的原因是膠水溫度過高，我們已將其設定為160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। | Budi，請在今天工作結束前將檢驗報告送給品質部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। | 客戶要求將訂單數量由 5000 雙提升至 8000 雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। | 倉庫的系統今天早上大約關閉了 30 分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। | 我們在包裝站需要再增加兩名人員，否則出貨無法準時。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| इस रंग की सामग्री का कितना स्टॉक बचा है? | 這種顏色的材料還剩多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। | 從下個月起，夜班將於晚上10點至早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। | 那個，呃，就是上次說過的那台機器，裡面仍然有奇怪的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### en2zh

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| This batch ships next Wednesday. Please confirm the quantity first. | 此批次將於下週三出貨，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |  |
| Line three's yield yesterday was 92 percent, three percentage points lower than last week. | 三號線昨天的良率為 92%，比上週低三個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |  |
| The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. | SAP 採購單號是 4500123456，交貨日期需要改為 12 月 20 日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |  |
| The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. | 模具將於明天下午2點到達，請安排人員進行模具試驗。 | 模具明天下午兩點會送到，請安排人員試模。 |  |
| The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. | 此問題的原因是膠水溫度過高；我們已將其調整至 160 度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |  |
| Budi, please send the inspection report to the QC department before you leave work today. | Budi，請在今天下班前把檢驗報告寄給 QC 部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |  |
| The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. | 客戶要求將訂單數量從 5000 雙增加到 8000 雙。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |  |
| The warehouse system was down for about 30 minutes this morning. | 倉庫系統今早大約停擺了 30 分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |  |
| We need two more people at the packing station, otherwise we won't make the shipment. | 我們需要在包裝站再增加兩名人員，否則無法出貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |  |
| How much stock is left of the material in this color? | 這個顏色的材料剩餘多少庫存？ | 請問這個顏色的材料還有多少庫存？ |  |
| Starting next month, the night shift changes to 10 p.m. to 6 a.m. | 從下個月開始，夜班改為晚上10點到早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |  |
| That, um, the machine we talked about last time, it still has a strange noise. | 那個，呃，我們上次談到的那台機器，仍然有奇怪的噪音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |  |

### zh2id

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Barang batch ini akan dikirim hari Rabu minggu depan, harap konfirmasi jumlahnya terlebih dahulu. | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Tingkat hasil Lini 3 kemarin adalah 92%, tiga poin persentase lebih rendah dibandingkan minggu lalu. | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Nomor purchase order SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | Mold akan tiba besok sore pukul dua, mohon atur personel untuk menguji cetakan. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Penyebab masalah ini adalah suhu lem terlalu tinggi, kami sudah menyesuaikannya menjadi 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, kirimkan laporan inspeksi ke departemen kontrol kualitas sebelum selesai kerja hari ini. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Pelanggan meminta meningkatkan jumlah pesanan dari 5000 pasang menjadi 8000 pasang. | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | Sistem gudang mengalami crash pagi ini selama sekitar 30 menit. | Sistem gudang tadi pagi mati sekitar 30 menit. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Kami perlu menambah dua orang lagi di pos pengepakan, jika tidak tidak akan dapat mengirim tepat waktu. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |  |
| 請問這個顏色的材料還有多少庫存？ | Berapa banyak stok bahan berwarna ini? | Material warna ini stoknya masih berapa? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Mulai bulan depan, shift malam diubah menjadi dari jam 10 malam sampai jam 6 pagi. | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Itu, eh, mesin yang kita bicarakan terakhir kali, masih ada suara aneh. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |  |

### zh2vi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Lô hàng này sẽ xuất kho vào thứ Ba tuần tới, vui lòng xác nhận số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Dây số 3 hôm qua có tỷ lệ đạt 92%, thấp hơn tuần trước 3 điểm phần trăm. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Mã đơn mua hàng của SAP là 4500123456, ngày giao hàng phải đổi thành 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | Mẫu khuôn sẽ được giao vào lúc hai giờ chiều ngày mai, vui lòng sắp xếp nhân viên thử khuôn. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã điều chỉnh xuống 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, vui lòng gửi báo cáo kiểm tra cho bộ phận kiểm soát chất lượng trước khi tan làm hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Khách hàng yêu cầu tăng số lượng đơn đặt hàng từ 5000 đôi lên 8000 đôi. | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | Hệ thống kho đã bị treo sáng nay khoảng 30 phút. | Hệ thống kho sáng nay bị treo khoảng 30 phút. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Chúng ta cần tăng thêm hai người vào trạm đóng gói, nếu không sẽ không kịp giao hàng. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |  |
| 請問這個顏色的材料還有多少庫存？ | Xin hỏi, vật liệu màu này còn bao nhiêu tồn kho? | Vật liệu màu này còn tồn kho bao nhiêu? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Bắt đầu từ tháng tới, ca đêm sẽ chuyển sang từ 10 giờ tối đến 6 giờ sáng. | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Cái máy đó, ừ, như lần trước nói, vẫn còn tiếng kêu bất thường. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |  |

### zh2hi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | यह बैच माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। | यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | लाइन 3 की कल की यील्ड 92% थी, जो पिछले हफ़्ते से तीन प्रतिशत अंक कम है। | लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | SAP की खरीद आदेश संख्या 4500123456 है, डिलीवरी तिथि को 20 दिसंबर तक बदलना है। | SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। |  |
| 模具明天下午兩點會送到，請安排人員試模。 | मोल्ड कल दोपहर दो बजे पहुंचाया जाएगा, कृपया कर्मचारियों को परीक्षण के लिए व्यवस्थित करें। | सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | इस समस्या का कारण गोंद का तापमान बहुत अधिक है, हमने इसे 160 डिग्री पर समायोजित कर दिया है। | इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, कृपया आज काम ख़त्म होने से पहले निरीक्षण रिपोर्ट को गुणवत्ता नियंत्रण विभाग को भेज दें। | Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | ग्राहक ने आदेश की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने का अनुरोध किया। | ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | भंडारण प्रणाली आज सुबह लगभग 30 मिनट तक बंद हो गई। | गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | हमें पैकेजिंग स्टेशन में दो और लोगों को जोड़ना होगा, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। | हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। |  |
| 請問這個顏色的材料還有多少庫存？ | कृपया बताइए, इस रंग की सामग्री का शेष स्टॉक कितना है? | इस रंग की सामग्री का कितना स्टॉक बचा है? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | अगले महीने से, रात की शिफ्ट को रात 10 बजे से सुबह 6 बजे तक बदल दिया जाएगा। | अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | वह, उह, वही मशीन जिसके बारे में हमने पिछली बार बात की थी, अभी भी असामान्य आवाज़ निकाल रही है। | वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। |  |

### zh2en

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | This batch will be shipped next Wednesday; please confirm the quantity first. | This batch ships next Wednesday. Please confirm the quantity first. |  |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | The yield of Line 3 was 92% yesterday, three percentage points lower than last week. | Line three's yield yesterday was 92 percent, three percentage points lower than last week. |  |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | The SAP purchase order number is 4500123456, and the delivery date must be changed to December 20. | The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. |  |
| 模具明天下午兩點會送到，請安排人員試模。 | The mold will be delivered at 2 PM tomorrow afternoon, please arrange personnel to test the mold. | The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. |  |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | The cause of this issue is the glue temperature being too high, and we have already adjusted it to 160 degrees. | The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. |  |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, please send the inspection report to the QA department before you finish work today. | Budi, please send the inspection report to the QC department before you leave work today. |  |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | The customer requests to increase the order quantity from 5,000 pairs to 8,000 pairs. | The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. |  |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | The warehouse system crashed this morning for about 30 minutes. | The warehouse system was down for about 30 minutes this morning. |  |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | We need to add two more people to the packaging station, otherwise we won’t make the shipment. | We need two more people at the packing station, otherwise we won't make the shipment. |  |
| 請問這個顏色的材料還有多少庫存？ | How much inventory is left for this color material? | How much stock is left of the material in this color? |  |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Starting next month, the night shift will be changed to 10 p.m. to 6 a.m. | Starting next month, the night shift changes to 10 p.m. to 6 a.m. |  |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Um, that machine we mentioned last time still has an abnormal noise. | That, um, the machine we talked about last time, it still has a strange noise. |  |

### vi2id

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | Pengiriman ini akan keluar pada hari Rabu minggu depan, mohon konfirmasi jumlahnya terlebih dahulu. | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |  |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | Tingkat pencapaian lini nomor tiga kemarin adalah 92 persen, tiga poin persentase lebih rendah dibandingkan minggu lalu. | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |  |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | Nomor pesanan pembelian di SAP adalah 4500123456, tanggal pengiriman harus diubah menjadi 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |  |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | Mold akan dikirim pada pukul dua siang besok, mohon atur orang untuk menguji mold. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |  |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | Penyebab masalah ini adalah suhu lem terlalu tinggi, kami telah menurunkannya menjadi 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |  |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | Budi, hari ini sebelum selesai shift, kirim laporan pemeriksaan ke bagian QC ya. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |  |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | Pelanggan meminta meningkatkan jumlah pesanan dari 5000 pasang menjadi 8000 pasang. | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |  |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | Sistem gudang pagi ini terhenti sekitar 30 menit. | Sistem gudang tadi pagi mati sekitar 30 menit. |  |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | Kita perlu dua orang lagi di stasiun pengemasan, kalau tidak tidak akan cukup untuk mengirim barang tepat waktu. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |  |
| Vật liệu màu này còn tồn kho bao nhiêu? | Bahan berwarna ini masih tersisa berapa banyak di stok? | Material warna ini stoknya masih berapa? |  |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | Mulai bulan depan, shift malam diubah menjadi dari jam 10 malam sampai jam 6 pagi. | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |  |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | Itu, um, mesin yang sebelumnya masih mengeluarkan suara aneh. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |  |

### id2vi

| 原文 | 大模型的譯文 | 對照（作者寫的） | 備註 |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | Hàng này sẽ được gửi vào thứ Tư tới, vui lòng xác nhận số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |  |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | Năng suất dây chuyền ba hôm qua 92 %, giảm ba điểm phần trăm so với tuần trước. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |  |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | Số PO trong SAP là 4500123456, ngày giao hàng phải được thay đổi thành 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |  |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | Bản in sẽ đến vào ngày mai lúc hai giờ chiều, vui lòng sắp xếp người để thử nghiệm bản in. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |  |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã hạ xuống 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |  |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | Budi, vui lòng gửi báo cáo kiểm tra cho bộ phận QC trước khi tan làm hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |  |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | Khách hàng yêu cầu số lượng đơn hàng tăng từ 5000 đôi lên 8000 đôi. | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |  |
| Sistem gudang tadi pagi mati sekitar 30 menit. | Hệ thống kho sáng nay đã ngừng hoạt động khoảng 30 phút. | Hệ thống kho sáng nay bị treo khoảng 30 phút. |  |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không việc giao hàng sẽ không kịp. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |  |
| Material warna ini stoknya masih berapa? | Vật liệu màu này còn bao nhiêu trong kho? | Vật liệu màu này còn tồn kho bao nhiêu? |  |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | Bắt đầu từ tháng tới, ca đêm được chuyển sang từ 10 giờ tối đến 6 giờ sáng. | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |  |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | Cái máy mà hôm qua đã thảo luận vẫn còn phát ra tiếng lạ. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |  |

## 即時紀要

### 中文：2/2 次格式正確，每次 3.4、4.0 秒

```

══ 即時紀要 ══

【目前的重點】
因訂單量提升至八千雙，決定從夜班調兩名人員到包裝站，自下週一起支援，並暫緩是否增開星期六班的討論。倉庫系統今晨當機三十分鐘，資訊部已清理硬碟但未找出根本原因。Budi 需要在今天下班前寄送檢驗報告給品管部，並確認印尼文訓練教材已翻譯完畢。客戶將於下月十日來稽核，稽核準備工作由小陳統籌。

【談到的主題】
- 膠水溫度控制
- 客戶訂單與交期調整
- 材料庫存與排程調整
- 新模具試模安排
- 包裝站人力調整
- 倉庫系統故障
- 檢驗報告寄送
- 印尼廠訓練教材
- 客戶稽核準備

【決定的事】
- 膠水溫度固定在160°C，每兩個小時量一次，記錄於表單上
- 交期改為12月20日，小陳負責明天聯絡客戶取得書面確認
- 先把三號線的黑色訂單往後排，優先生產白色，並於下班前調整排程
- 試模由阿明負責，並於星期五以前提交試模報告
- 從夜班調兩個人到包裝站，下週一開始
- 稽核的準備由小陳統籌

【待辦事項】
- 請班長開始記錄膠水溫度
- 明天上午寄信給客戶確認交期延後（小陳）
- 下班前改好排程並發給大家（阿明）
- 執行試模並在星期五前交出試模報告（阿明）
- 把檢驗報告寄給品管部，客戶稽核要用（Budi）
- 確認印尼文訓練教材已翻譯完成（Budi）
- 統籌稽核準備，於下週會議報告進度（小陳）

```

### 印尼文：2/2 次格式正確，每次 4.1、3.9 秒

```

══ Catatan langsung ══

【Ringkasan sejauh ini】
Jumlah pesanan meningkat menjadi 8.000 pasang, sehingga diperlukan penambahan tenaga kerja di stasiun pengepakan; dua pekerja shift malam akan dipindahkan mulai Senin depan. Budi diminta mengirim laporan inspeksi ke QA sebelum akhir hari dan memastikan materi pelatihan tersedia dalam versi Bahasa Indonesia. Xiao Chen ditugaskan mengoordinasikan persiapan audit pelanggan yang dijadwalkan pada 10 bulan depan. Sistem gudang sempat mengalami gangguan karena hard drive server penuh, sedang ditindaklanjuti.

【Topik】
- Kualitas lini produksi
- Suhu lem
- Penyesuaian jadwal pengiriman
- Persediaan bahan
- Penjadwalan produksi
- Uji cetakan baru
- Penambahan tenaga kerja di stasiun pengepakan
- Masalah sistem gudang
- Pengiriman laporan inspeksi
- Materi pelatihan Bahasa Indonesia
- Persiapan audit pelanggan

【Keputusan】
- Suhu lem tetap pada 160°C, diukur tiap dua jam, dan dicatat dalam formulir.
- Tanggal pengiriman diubah menjadi 20 Desember, dan Xiao Chen diminta mengonfirmasi secara tertulis.
- Urutan produksi dipindahkan: produksi sol putih dulu, sol hitam ditunda; jadwal produksi diubah.
- Uji cetakan baru ditugaskan kepada Ah Ming dengan laporan harus diserahkan sebelum Jumat.
- Dua pekerja shift malam dipindahkan ke stasiun pengepakan mulai Senin depan
- Xiao Chen ditugaskan mengkoordinasikan persiapan audit pelanggan, laporan kemajuan akan disampaikan pada pertemuan minggu depan

【Tindak lanjut】
- Foreman mulai mencatat suhu lem setiap dua jam dan mengisi formulir.
- Xiao Chen menghubungi klien dan mengirim konfirmasi tertulis.（Xiao Chen）
- Ah Ming mengubah jadwal produksi (memprioritaskan putih) dan mengirimkan ke tim.（Ah Ming）
- Mengatur staf untuk melakukan uji cetakan pada cetakan yang tiba besok.
- Ah Ming menyelesaikan laporan uji cetakan sebelum Jumat.（Ah Ming）
- Budi mengirimkan laporan inspeksi ke departemen QA sebelum akhir hari（Budi）
- Budi memastikan materi pelatihan tersedia dalam versi Bahasa Indonesia（Budi）

```

## 會後的會議紀錄

36 段逐字稿、6 次請求、135.3 秒，輸入 11158 token、輸出 8673 token；被擋 7 次

| 逐字稿裡埋的事 | 會議紀錄有沒有提到 |
|---|---|
| 決定：膠水溫度固定 160 度 | 有 |
| 決定：交期改到 12 月 20 日 | 有 |
| 決定：夜班調兩人到包裝站 | 有 |
| 待辦：小陳聯絡客戶書面確認 | 有 |
| 待辦：阿明改排程、交試模報告 | 有 |
| 待辦：Budi 寄檢驗報告 | 有 |
| 風險：黑色大底材料只夠三天 | 有 |
| 風險：倉庫系統當機 | 有 |
| 未決：要不要加開星期六的班 | 有 |

（用關鍵字粗略比對，寫對寫錯要看下面的全文）

---

## 重點摘要

會議指出膠水溫度測得175°C超標，決定固定在160°C並每兩小時測量記錄，交期改為十二月二十日。由於黑色大底材料僅能支撐三天，三號線黑色訂單延後，先生產白色鞋底，同時供應商最快下週一送貨，兩天缺料風險仍在。包裝站將從夜班調兩人支援，於下週一開始，稽核準備交由小陳統籌，於下週會議報告進度。需完成的待辦包括阿明今天下班前調整排程並發送、班長今天記錄、Budi今天下班前寄送檢驗報告，且小陳明天聯絡客戶並書面確認，寄信給客戶也在明天上午完成。

## 事件與影響

- 膠水溫度昨天測得175°C，超過標準160°C，造成鞋底脫膠問題。（00:15、00:37）
- 黑色大底材料庫存僅能支撐三天的生產，限制了黑色訂單的排程。（02:05）
- 倉庫系統今早當機約30分鐘，出貨單無法列印，影響出貨作業。（04:51）
- 伺服器硬碟滿載導致系統當機，已清理硬碟但根本原因尚未找出。（05:13）

## 決議

- 膠水溫度固定在一百六十度，每兩個小時量一次，並記錄在表單上。（00:53）
- 交期改為十二月二十日。（01:48）
- 三號線黑色訂單往後排，先做白色的。（02:42）
- 從夜班調兩個人到包裝站，下週一開始。（04:11）
- 稽核的準備由小陳統籌，下週的會議報告進度。（06:28）

## 待辦

- 試模由阿明負責，星期五以前交出試模報告。（負責：未指定，期限：未定）（03:16）
- 班長開始記錄（負責：班長，期限：今天）（01:05）
- 小陳明天聯絡客戶，用書面確認（負責：小陳，期限：明天）（01:48）
- 寄信給客戶（負責：未指定，期限：明天上午）（01:59）
- 阿明今天下班前把排程改好（負責：阿明，期限：今天下班前）（02:42）
- 改好排程發給大家（負責：未指定，期限：下班前）（02:56）
- Budi今天下班前把檢驗報告寄給品管部（負責：Budi，期限：今天下班前）（05:26）
- Budi確認訓練教材印尼文版本（負責：Budi，期限：未定）（05:58）

## 風險

- 供應商最快下週一送貨，中間會有兩天沒有材料，可能影響生產。（02:27）

## 未決問題

- 要不要加開星期六的班？（04:23）
- 加班的費用要先算，今天先不決定，下次會議再討論。（04:37）

## 議題

- 00:05–02:04 膠水溫度調整（01:59，29.0%）
- 02:05–03:33 材料供應與模具試模（01:28，21.5%）
- 03:34–04:50 包裝人力與加班安排（01:16，18.5%）
- 04:51–06:58 系統故障與稽核準備（02:07，31.0%）

## 發言統計

| 發言者 | 發言次數 | 字數 | 字數佔比 | 發言時間 |
|---|--:|--:|--:|--:|
| Speaker 1 | 16 | 346 | 43.1% | 02:44（43.4%） |
| Speaker 3 | 7 | 140 | 17.4% | 01:09（18.3%） |
| Speaker 2 | 5 | 125 | 15.6% | 01:01（16.1%） |
| Speaker 4 | 6 | 139 | 17.3% | 01:01（16.1%） |
| Speaker 5 | 2 | 53 | 6.6% | 00:23（6.1%） |

> 會議分析：每一條都附逐字稿時間點、引用經過比對；共送出 6 次模型請求。空白的類別表示**分析沒有在逐字稿裡找到**，不代表會議一定沒有。
