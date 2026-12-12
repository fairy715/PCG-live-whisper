# 這台電腦的翻譯模型實測：M2M100、MADLAD-400（2026-12-12）

> **結論：兩個都只能「看個大概」，重要的會議請用大模型翻譯。**
> - 跟大模型實測用同一套 12 句、10 個方向。大模型（`gemini-3.5-flash-lite`、Groq 的 GPT OSS 120B）120 句裡明顯錯誤各 6 句；
>   這兩個本機模型光是印尼文、越南文和中文互譯的 48 句，M2M100 大約 35 句有明顯錯誤、MADLAD-400 大約 26 句（程式作者自己看的，不是母語者）。
> - **M2M100（安裝檔內建）**：快（平均 0.8～1.4 秒一句，沒有顯示卡、只用 1 個執行緒），但專業用語常翻錯：良率→「利率」、模具→「列印」、
>   膠水→印尼文的「椰子水」、機台→越南文的「飛機」；人名 Budi 會不見；120 句裡有 3 句完全沒有譯文。
> - **MADLAD-400 3B（模型包，Google）**：錯的句子比較少、句子比較通順，但**會自己加原文沒有的內容**（48 句裡大約 10 句）：
>   「良率 92%」翻成「三分球進球率為 92%，是他生涯最高」、單號後面多出「合約編號 45-001」「供應商代碼 89700」、
>   「再加兩個人」後面多出「一個是工人，另一個是服務員」。這種錯看起來很通順，比翻不出來更難發現。
>   速度是 M2M100 的三倍慢（平均 2.6～4.4 秒一句、最慢 9 秒；程式固定用 CPU 跑它），120 句裡有 7 句沒有譯文。
> - 在有顯示卡的電腦上，M2M100 會改用顯示卡（更快），品質不變；這次沒有量顯示卡上的速度。
> - 重跑：GitHub → Actions →「本機翻譯模型比較」（`group/bench_mt.py`）。句子是程式作者編的，不會用到公司的資料。

以下是工具產生的原始結果。

日期：2026-12-12　機器：4 個邏輯核心、沒有顯示卡（GitHub 的機器）；執行緒數照產品的規則（語音辨識 2、翻譯 1；MADLAD-400 用前面那個數字）

句子與大模型實測（`group/bench_llm.py`）是同一套：12 句、程式作者編的，不是母語者寫的。

## 速度與有沒有譯文

| 方向 | m2m100：有譯文／少了該留的字／平均／最慢 | madlad：有譯文／少了該留的字／平均／最慢 |
|---|---|---|
| id2zh | 12/12／1／808 毫秒／1210 毫秒 | 12/12／1／2622 毫秒／4686 毫秒 |
| vi2zh | 12/12／1／826 毫秒／1246 毫秒 | 12/12／0／2725 毫秒／5512 毫秒 |
| hi2zh | 12/12／0／792 毫秒／1017 毫秒 | 12/12／0／2587 毫秒／4258 毫秒 |
| en2zh | 12/12／1／878 毫秒／1278 毫秒 | 12/12／1／2918 毫秒／5199 毫秒 |
| zh2id | 11/12／0／1245 毫秒／2020 毫秒 | 11/12／1／3283 毫秒／7360 毫秒 |
| zh2vi | 11/12／0／1353 毫秒／2105 毫秒 | 11/12／1／4365 毫秒／9087 毫秒 |
| zh2hi | 12/12／2／1275 毫秒／2532 毫秒 | 10/12／2／3826 毫秒／6686 毫秒 |
| zh2en | 12/12／1／1116 毫秒／2164 毫秒 | 11/12／0／3497 毫秒／8695 毫秒 |
| vi2id | 11/12／0／1067 毫秒／1959 毫秒 | 11/12／2／3034 毫秒／5081 毫秒 |
| id2vi | 12/12／2／951 毫秒／1956 毫秒 | 11/12／2／3359 毫秒／5713 毫秒 |

### id2zh

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | 您將於下週三傳送貨物，請提前確認貨物數量。 | 請確認訂單數量，以便於下週三發貨。 | 這批貨下週三出貨，請先確認數量。 |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | 第三線利率昨天是92%，比上週下降了3個百分點。 | 昨天三線收益率為92 % ， 比上週下降了3個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | SAP 的 PO 號碼為 4500123456。 發貨日期必須在12月20日更改。 | SAP中的訂單編號為4500123456,SAP中可用的定購單碼是： 發貨日期應更改為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | 列印將到達明天下午2點，請安排人來測試列印。 | 明天下午2點印刷品到達，請安排人來試版。 | 模具明天下午兩點會送到，請安排人員試模。 |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | 這個問題的原因是溫度過高。 我們已經降至160度。 | 造成這種問題的原因是膠水溫度過高，粘合劑熱量太大。 我們已經把溫度降低到160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | 請在今天回到工作之前向QC部門傳送檢查報告。（少了 Budi） | 布迪，請在今天回去上班之前把檢查報告發給質量部。（少了 Budi） | Budi，請你今天下班前把檢驗報告寄給品管部。 |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | 客戶要求訂單數量增加5000對到8000對。 | 客戶要求將訂單量從5000雙增加到8000對。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |
| Sistem gudang tadi pagi mati sekitar 30 menit. | 今天早上，倉庫系統大約30分鐘。 | 早上倉庫系統停機了大約30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | 我們需要在包裝站上新增另外兩個人， 否則，交貨不會被抓住。 | 我們需要在包裝站增加兩個人，一個是工人，另一個是服務員。 否則，交貨時間就會被拖延。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |
| Material warna ini stoknya masih berapa? | 這些顏色還剩下多少？ | 這個顏色的材料還有多少庫存？ | 請問這個顏色的材料還有多少庫存？ |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | 從下個月開始，夜間轉換為晚上10點到早上6點。 | 從下個月起，夜班改為晚上10點至早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | 是的，哦，昨天談到的機器，還有一個奇怪的聲音。 | 昨天討論的那臺機器，仍然有些怪異的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |

### vi2zh

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | 此貨物將於下週星期三出發，請提前確認數量。 | 此批貨物將於下週三發貨，請您提前確認數量。 | 這批貨下週三出貨，請先確認數量。 |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | 昨天的三號轉會的成功率為92%, 比上週低三分。 | 昨天的三分球進球率為92%，是他生涯最高。 比上週下降了3個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | SAP 購買訂單號碼為 4500123456。 交貨日期必須交換到12月20日。 | SAP 中的採購訂單編號為4500123456，即是450.001.234.56。 交貨日期必須更改為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | 將到明天下午2點交付，請安排模具測試員。 | 模具將於明天下午2點前交付，請安排人員進行測試。 | 模具明天下午兩點會送到，請安排人員試模。 |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | 這個問題的原因是貼上溫度過高， 我們已經調整到160度。 | 造成這種問題的原因是膠水溫度過高，粘合力不足。 我們把它調低了160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | 今天，在你離開之前，請向QC部門傳送檢查報告。（少了 Budi） | Budi，今天下班前請你把檢查報告發給QC部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | 客戶要求將訂單數量從5000倍增加到8000倍。 | 客戶要求將訂單數量從5000雙增加到8000對。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | 今天早上，倉庫關閉了30分鐘。 | 今天早上，倉庫系統暫停了大約30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | 我們需要在包裝站裡再有兩個人。 否則，就不會出貨了。 | 我們需要在包裝站增加兩個人，這是因為我們的工作量很大。 否則，我們將無法發貨。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |
| Vật liệu màu này còn tồn kho bao nhiêu? | 這些顏色還儲存多少？ | 還有多少這種顏色的材料？ | 請問這個顏色的材料還有多少庫存？ |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | 從下個月開始，夜間從晚上10點到早上6點。 | 從下個月起，夜班改為晚上10點至早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | 是的，是的，上次說的那臺機器，仍然有奇怪的尖叫聲。 | 那個，嗯，上次說的那臺機器，還是有些怪異。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |

### hi2zh

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। | 此貨物將於下週三傳送，請先確認數量。 | 該商品將於下週三發貨，請先確認數量。 | 這批貨下週三出貨，請先確認數量。 |
| लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। | 線三的昨天的黃金為92%，比上週低三分。 | 昨天，三線收益率為92%，比上週下降了3個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |
| SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। | SAP 購買訂單號碼是 4500123456，交付日期為 12 月 20 日。 | SAP的採購訂單號為4500123456，交貨日期為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |
| सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। | 明天下午2點到達，請安排人為特里爾。 | 桑查明天下午2點到達，請安排人員參加試鏡。 | 模具明天下午兩點會送到，請安排人員試模。 |
| इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। | 這個問題的原因是粘膜的溫度過高， 我們把它放到160度。 | 造成這種問題的原因是膠水溫度過高，導致粘合力不足。 我們把它轉了160度，現在是180度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |
| Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। | Budi，請在今天工作結束之前向質量部門傳送檢查報告。 | Budi, 請在今天工作結束前將檢查報告傳送給質量部門。 | Budi，請你今天下班前把檢驗報告寄給品管部。 |
| ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। | 客戶要求訂單數量從5000對增加到8000對。 | 客戶要求將訂單數量從5000雙增加到8000對，並且提出了一個新的價格。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |
| गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। | 倉庫系統今天早上關閉了大約30分鐘。 | 倉庫系統今天上午關閉了大約30分鐘，並且在2月1日重新啟動。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |
| हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। | 我們需要在包裝站上還有兩個人，否則發貨時間不會。 | 我們需要在包裝站多加兩個人，否則發貨就不會按時。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |
| इस रंग की सामग्री का कितना स्टॉक बचा है? | 這個顏色的物質剩下多少庫存？ | 該顏色材料還剩多少庫存？ | 請問這個顏色的材料還有多少庫存？ |
| अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। | 從下個月的夜間交換將從晚上10點到早上6點。 | 從下個月起，夜班將改為晚上10點至早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |
| वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। | 那，阿姆，那臺機器，上次說的話，在裡面仍然有一個奇怪的聲音。 | 嗯，上次談到的那臺機器仍然在發出奇怪的聲音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |

### en2zh

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| This batch ships next Wednesday. Please confirm the quantity first. | 此行船將於下週三發行，請先確認數量。 | 這批將於下週三發貨，請先確認數量。 請您在訂單中註明產品的數量。 | 這批貨下週三出貨，請先確認數量。 |
| Line three's yield yesterday was 92 percent, three percentage points lower than last week. | 路線三昨天的收益為92%, 比上週低3個百分點 | 昨天三號線的產量為92%，比上一日提高了10個百分點。 比上週下降了3個百分點。 | 三號線昨天的良率是 92%，比上週低了三個百分點。 |
| The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. | SAP 購買訂單號碼為 4500123456。 交付日期必須在12月20日之前更改。 | SAP採購訂單號為4500123456,SAP定單編號是450128975。 並且交貨日期需要更改為12月20日。 | SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 |
| The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. | 明天下午2點到達， 請安排人為模組審判。 | 模具將於明天下午2點到達。 請安排人員進行模具試驗。 | 模具明天下午兩點會送到，請安排人員試模。 |
| The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. | 這個問題的原因是粘液溫度過高； 我們已經調整到160度。 | 造成這種問題的原因是膠水溫度過高；膠水溫率太高。 我們已經將其調整為160度。 | 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 |
| Budi, please send the inspection report to the QC department before you leave work today. | 是的， 請在今天離開工作之前向QC部門傳送檢查報告。（少了 Budi） | 拜託，你要堅強。 請在今天離開工作前將檢查報告傳送給QC部門。（少了 Budi） | Budi，請你今天下班前把檢驗報告寄給品管部。 |
| The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. | 客戶要求將訂單數量從5000對增加到8000對。 | 客戶要求將訂單數量從5000雙增加到8000對。 | 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 |
| The warehouse system was down for about 30 minutes this morning. | 今天早上，倉庫系統下載了大約30分鐘。 | 今天上午，倉庫系統停機約30分鐘。 | 倉庫的系統今天早上當機了大約 30 分鐘。 |
| We need two more people at the packing station, otherwise we won't make the shipment. | 我們需要在包裝站的另外2人。 否則，我們不會傳送。 | 我們需要在包裝站多加兩個人，打包員。 否則我們不會進行裝運。 | 我們需要再加兩個人到包裝站，不然趕不上出貨。 |
| How much stock is left of the material in this color? | 這個顏色的材料剩下多少庫存？ | 此顏色的材料剩餘庫存多少？ | 請問這個顏色的材料還有多少庫存？ |
| Starting next month, the night shift changes to 10 p.m. to 6 a.m. | 從下個月開始，夜間轉變為 10 p. m. 到 6 a. m. | 從下個月起，夜班改為晚上10點至早上6點。 | 下個月開始，夜班改成晚上 10 點到早上 6 點。 |
| That, um, the machine we talked about last time, it still has a strange noise. | 那，烏姆，我們上次談到的機器，它仍然有一個奇怪的噪音。 | 上次我們談到的那臺機器，它仍然有奇怪的噪音。 | 那個，嗯，就是上次說的那個機台，還是有異音。 |

### zh2id

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Jumlah ini akan dikeluarkan minggu depan, silakan periksa jumlahnya terlebih dahulu. | Silakan pastikan kuantitas terlebih dahulu. | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Kadar positif hari ini adalah 92%, tiga poin lebih rendah dari minggu lalu. | Keberhasilan jalur tiga kemarin adalah 92%, turun tiga poin persentase dari minggu lalu. | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Nomor pembelian SAP adalah 4500123456, Tarikh pengiriman akan diubah hingga 20 Desember. | Nomor pembelian SAP adalah 4500123456, dengan nomor kontrak 45-001. Tanggal akhir akan diubah menjadi 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |
| 模具明天下午兩點會送到，請安排人員試模。 | Kegiatan ini akan disampaikan esok pukul 2 petang. Silakan jadikan tes karyawan. | 2.00 sore, silakan lakukan tes model dengan kami. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Masalah ini disebabkan oleh suhu air kelapa yang terlalu tinggi, kita sudah mencapai 160 derajat. | Masalahnya adalah suhu lem terlalu tinggi, kami telah mengaturnya menjadi 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi yang | Budi, aku ingin kau tahu. Silakan kirim laporan inspeksi ke QA sebelum Anda keluar dari kantor hari ini. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | （沒有譯文） | （沒有譯文） | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | Sistem penyimpanan dimulai sekitar 30 menit pagi ini. | Sistem gudangnya sudah berjalan selama sekitar 30 menit pagi ini. | Sistem gudang tadi pagi mati sekitar 30 menit. |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Kami perlu menambahkan dua orang lagi ke stasiun pembungkusan, jika tidak, kami tidak dapat mengusir barang. | Kami butuh dua orang lagi di stasiun pengemasan, kalau tidak kami akan kehabisan waktu. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |
| 請問這個顏色的材料還有多少庫存？ | Berapa banyak bahan yang tersisa dalam stok warna ini? | Berapa banyak stok bahan warna ini? | Material warna ini stoknya masih berapa? |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Mulai dari bulan berikutnya, Kelas malam ditukar pada pukul 10 malam hingga 6 pagi. | Mulai bulan depan, jam kerja malam akan berubah menjadi 22.00 hingga 6.00 WIB.（少了 10） | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | yang itu, Oh ya, Yang terakhir kali saya katakan, Atau ada suara yang berbunyi. | Itu, itu, itu. Yah, baiklah. Ada suara aneh. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |

### zh2vi

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | Thay vào đó, hàng hóa này sẽ được giao hàng ba tuần tới. Vui lòng kiểm tra số lượng trước. | Đây là một đơn hàng sẽ được gửi vào thứ Tư, xin vui lòng kiểm tra số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Tỷ lệ tốt của ngày hôm qua là 92%. Ít hơn 3 điểm so với tuần trước. | Tỷ lệ thành công của đường 3 ngày hôm qua là 92%, giảm ba điểm phần trăm so với tuần trước. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | Số đơn hàng của SAP là 4500123456, thời gian giao hàng sẽ được thay đổi vào ngày 20 tháng 12. | Mã số đơn vị mua hàng của SAP là 4500123456, mã số đơn vị cung cấp là 89700. Thời hạn nộp hồ sơ được chuyển sang ngày 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |
| 模具明天下午兩點會送到，請安排人員試模。 | Các mẫu sẽ được gửi vào ngày mai vào lúc 2 giờ chiều, xin vui lòng sắp xếp mẫu nhân viên. | Đồ đúc sẽ được gửi vào ngày mai lúc 2 giờ chiều, xin vui lòng sắp xếp nhân viên thử mẫu. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | Nguyên nhân của vấn đề này là nhiệt độ của nước sét quá cao, Chúng tôi đã đi đến 160 độ. | Nguyên nhân của vấn đề này là do nhiệt độ keo quá cao, và vì thế nó bị hỏng. Chúng tôi đã điều chỉnh 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | Budi, xin vui lòng gửi báo cáo kiểm tra cho bộ quản lý hàng hóa trước khi đi làm hôm nay. | Budi, anh gửi báo cáo kiểm tra cho bộ phận quản lý hàng hóa trước khi nghỉ việc hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Khách hàng yêu cầu tăng số lượng đặt hàng từ 5000 cặp lên 8000 cặp. | Khách hàng yêu cầu tăng số lượng đơn đặt hàng từ 5000 đôi lên 8000. | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | （沒有譯文） | （沒有譯文） | Hệ thống kho sáng nay bị treo khoảng 30 phút. |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | Chúng tôi cần thêm 2 người nữa vào trạm đóng gói, Nếu không, không thể rút tiền. | Nếu không, chúng tôi sẽ không thể vận chuyển hàng hóa. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |
| 請問這個顏色的材料還有多少庫存？ | Bạn có biết bao nhiêu màu sắc trong kho không? | Còn bao nhiêu vật liệu còn trong kho màu này? | Vật liệu màu này còn tồn kho bao nhiêu? |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Bắt đầu từ tháng tới, Các buổi tối được thay đổi vào lúc 10 giờ tối đến 6 giờ sáng. | Bắt đầu từ tháng tới, bắt đầu với các cuộc họp của Hội đồng. Các ca đêm được thay đổi từ 22 giờ tối đến 6 giờ sáng.（少了 10） | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | Cái này, hay, là cái máy bay lần cuối nói, cũng có tiếng khác. | Đó là, ừm, trạm mà tôi đã nói đến lần trước đó, và nó vẫn có tiếng động. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |

### zh2hi

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | अगले हफ्ते तीन बार यह मुद्रा जारी की जाएगी, कृपया पहले मात्रा की जांच करें। | यह बैच अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। | यह माल अगले बुधवार को भेजा जाएगा, कृपया पहले मात्रा की पुष्टि करें। |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | तीसरे नंबर लाइन की अच्छी दर कल 92 प्रतिशत थी, जो पिछले हफ्ते की तुलना में तीन प्रतिशत कम थी। | कल लाइन3की सफलता दर 92% थी, जो पिछले सप्ताह की तुलना में तीन प्रतिशत अंक कम है। | लाइन तीन की कल की यील्ड 92 प्रतिशत थी, जो पिछले हफ्ते से तीन प्रतिशत अंक कम है। |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | एसएपी की खरीद संख्या 4500123456 है, जो 20 दिसंबर तक स्थानांतरित की जाएगी।（少了 SAP） | एसएपी की खरीद संख्या 4500123456 है और इसकी समय सीमा को बदलकर 20 दिसंबर कर दिया गया है।（少了 SAP） | SAP का खरीद आदेश नंबर 4500123456 है, डिलीवरी की तारीख 20 दिसंबर करनी है। |
| 模具明天下午兩點會送到，請安排人員試模。 | कल दोपहर दो बजे से रिलीज हो जाएगी। कृपया कर्मचारियों की जांच करें। | कल दोपहर2बजे तक मोल्ड आ जाएगा और फिर यह 15 मिनट में आपके पास पहुंच जाएगा। कृपया एक कर्मचारी परीक्षण की व्यवस्था करें। | सांचा कल दोपहर दो बजे पहुँचेगा, कृपया ट्रायल के लिए लोगों की व्यवस्था करें। |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | इस समस्या का कारण यह है कि पानी का तापमान बहुत अधिक है, हम 160 डिग्री तक पहुंच गए हैं। | इस समस्या का कारण यह है कि गोंद बहुत गर्म था और इसलिए इसे जोड़ना मुश्किल हो गया। हमने 160 डिग्री पर सेट कर दिया है। | इस समस्या का कारण गोंद का तापमान बहुत ज़्यादा होना है, हमने इसे 160 डिग्री कर दिया है। |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | कृपया आज नौकरी छोड़ने से पहले जांच रिपोर्ट भेजें।（少了 Budi） | बुदी, कृपया आज काम से बाहर होने से पहले निरीक्षण रिपोर्ट को उत्पाद नियंत्रण विभाग में भेजें।（少了 Budi） | Budi, कृपया आज काम खत्म होने से पहले निरीक्षण रिपोर्ट गुणवत्ता विभाग को भेज दें। |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | ग्राहकों को 5000 से 8000 जोड़ों तक ऑर्डर की संख्या बढ़ाने के लिए कहा जाता है। | （沒有譯文） | ग्राहक ने ऑर्डर की मात्रा 5000 जोड़ी से बढ़ाकर 8000 जोड़ी करने को कहा है। |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | आज सुबह लगभग 30 मिनट तक भंडारण प्रणाली बंद हो गई। | आज सुबह लगभग 30 मिनट के लिए भंडार की प्रणाली चालू थी। | गोदाम का सिस्टम आज सुबह लगभग 30 मिनट के लिए बंद हो गया था। |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | हमें पैकेजिंग स्टेशन पर दो और व्यक्तियों को जोड़ने की आवश्यकता है, अन्यथा हम माल को बाहर नहीं निकाल सकते हैं। | हमें पैकिंग स्टेशन पर दो और लोगों की जरूरत है, अन्यथा हम जल्दी से सामान नहीं भेज पाएंगे। | हमें पैकिंग स्टेशन पर दो और लोग चाहिए, नहीं तो शिपमेंट समय पर नहीं हो पाएगा। |
| 請問這個顏色的材料還有多少庫存？ | इस रंग की सामग्री में कितने स्टॉक हैं? | （沒有譯文） | इस रंग की सामग्री का कितना स्टॉक बचा है? |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | अगले महीने शुरू होता है, रात का काम शाम 10 बजे से सुबह 6 बजे तक बदल जाता है। | अगले महीने से शुरू होने वाली यह योजना 15 सितंबर को समाप्त होगी। रात की शिफ्ट को बदलकर 10 बजे से6बजे कर दिया गया। | अगले महीने से रात की शिफ्ट रात 10 बजे से सुबह 6 बजे तक होगी। |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | यह, ठीक है, यह पिछली बार कहा गया था कि विमान, या तो एक अजीब ध्वनि है। | वह, खैर, उस स्टेशन के बारे में जो मैंने पिछले बार कहा था, वहां भी कुछ असामान्य आवाजें थीं। | वो, अम्म, वही मशीन जिसकी पिछली बार बात हुई थी, उसमें अभी भी अजीब आवाज़ आ रही है। |

### zh2en

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| 這批貨下週三出貨，請先確認數量。 | This package will be issued next week, please check the number first. | This batch will ship next Wednesday, please confirm quantity first. | This batch ships next Wednesday. Please confirm the quantity first. |
| 三號線昨天的良率是 92%，比上週低了三個百分點。 | Third line's good rate yesterday was 92%, three percentage points lower than last week. | Yesterday's pass rate on Line 3 was 92%, down three percentage points from last week. | Line three's yield yesterday was 92 percent, three percentage points lower than last week. |
| SAP 的採購單號是 4500123456，交期要改到 12 月 20 日。 | SAP’s acquisition number is 4500123456, the delivery period is to be changed to December 20. | SAP's procurement number is 4500123456, and the delivery date will be changed to December 20. | The SAP purchase order number is 4500123456, and the delivery date needs to change to December 20th. |
| 模具明天下午兩點會送到，請安排人員試模。 | The mold will be sent tomorrow at 2 p.m., please arrange staff testing. | The molds will arrive tomorrow at 2pm, and the delivery time is 14:00. Please arrange a personal trial. | The mold will arrive at 2 p.m. tomorrow, please arrange people for the mold trial. |
| 這個問題的原因是膠水溫度太高，我們已經調到 160 度。 | We have reached 160 degrees. | The problem is caused by the glue being too hot, which causes it to melt. We've adjusted to 160 degrees. | The cause of this problem is that the glue temperature was too high; we have already adjusted it to 160 degrees. |
| Budi，請你今天下班前把檢驗報告寄給品管部。 | and Buddy,（少了 Budi） | Budi, please send the inspection report to P&C before you leave today. | Budi, please send the inspection report to the QC department before you leave work today. |
| 客戶要求把訂單數量從 5000 雙增加到 8000 雙。 | Customers are required to increase the number of orders from 5000 couples to 8000 couples. | （沒有譯文） | The customer asked to increase the order quantity from 5000 pairs to 8000 pairs. |
| 倉庫的系統今天早上當機了大約 30 分鐘。 | The storage system was operated for about 30 minutes this morning. | The warehouse system was up and running for about 30 minutes this morning. | The warehouse system was down for about 30 minutes this morning. |
| 我們需要再加兩個人到包裝站，不然趕不上出貨。 | We need to add two more people to the packaging station, Otherwise, they cannot get out the money. | Otherwise, we won't be able to ship. | We need two more people at the packing station, otherwise we won't make the shipment. |
| 請問這個顏色的材料還有多少庫存？ | How much of this color material is in stock? | How much stock is left of this color? | How much stock is left of the material in this color? |
| 下個月開始，夜班改成晚上 10 點到早上 6 點。 | Starting the next month, the night classes are changed to 10 a.m. to 6 a.m.. | Starting next month, night shifts will be changed to 10 p.m. - 6 a.m. | Starting next month, the night shift changes to 10 p.m. to 6 a.m. |
| 那個，嗯，就是上次說的那個機台，還是有異音。 | That, yeah, is the last time the aircraft said, or there is an alien. | That, uh, that station I mentioned last time, it still has some noise. | That, um, the machine we talked about last time, it still has a strange noise. |

### vi2id

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. | Pengiriman ini akan keluar pada hari Rabu minggu depan, Silakan mengkonfirmasi jumlah terlebih dahulu. | Pengiriman ini akan dikirimkan pada Rabu, minggu depan. Silakan konfirmasikan kuantitas terlebih dahulu. . | Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. |
| Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. | Kadar pencapaian dari transfer ketiga kemarin adalah 92 persen, lebih rendah dari minggu sebelumnya tiga poin peratus. | 3 poin persen lebih rendah dari minggu sebelumnya.（少了 92） | Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. |
| Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. | Nomor pembelian di SAP adalah 4500123456, Tanggal pengiriman harus ditukar pada tanggal 20 Desember. | Nomor pesanan pembelian di SAP adalah 4500123456, nomor ini merupakan kode order. Tanggal pengiriman harus diubah menjadi 20 Desember. | Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. |
| Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. | Kertas akan diserahkan sampai jam dua sore besok, Silakan jadikan orang yang menguji. | Mould akan dikirimkan besok pukul 14.00, silakan atur tester untuk mengujinya. | Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. |
| Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. | Penyebab masalah ini adalah suhu pelekat yang terlalu tinggi, Kami telah menyesuaikan ke 160 derajat. | Penyebab dari masalah ini adalah suhu lem yang terlalu tinggi, sehingga menyebabkan kerusakan pada permukaan. Kami telah menyesuaikan 160 derajat. | Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. |
| Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. | Budi, hari ini, sebelum memulai, Anda harus mengirimkan laporan pemeriksaan ke departemen QC. | Budi, sebelum hari ini berakhir siklus kerja Anda bisa mengirimkan laporan inspeksi ke departemen QC. | Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. |
| Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. | （沒有譯文） | （沒有譯文） | Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. |
| Hệ thống kho sáng nay bị treo khoảng 30 phút. | Sistem gudang pagi ini digantung sekitar 30 menit. | Sistem penyimpanan terhenti selama 30 menit pagi ini. | Sistem gudang tadi pagi mati sekitar 30 menit. |
| Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. | Kami membutuhkan dua orang lagi di stasiun pembungkusan, Jika tidak, tidak akan ada waktu untuk mengeluarkan barang. | Jika tidak, barang akan terlambat dikirim. | Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. |
| Vật liệu màu này còn tồn kho bao nhiêu? | Berapa banyak bahan warna yang tersisa? | Berapa banyak bahan berwarna ini yang tersisa? | Material warna ini stoknya masih berapa? |
| Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. | Dari bulan berikutnya, malam berubah menjadi dari 10 petang hingga 6 pagi. | Mulai bulan berikutnya, shift malam berubah menjadi pukul 22.00 hingga jam 6.00 pagi.（少了 10） | Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. |
| Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. | Itu, ya, mesin yang sebelumnya mengatakan itu, masih ada jeritan aneh. | Itu, um, mesin yang terakhir kali mengatakannya, masih berbunyi aneh. | Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. |

### id2vi

| 原文 | m2m100 | madlad | 對照（作者寫的） |
|---|---|---|---|
| Barang ini dikirim Rabu depan, mohon konfirmasi jumlahnya dulu. | Hàng hóa này sẽ được gửi vào thứ Tư tới, vui lòng xác nhận số tiền trước. | Đây là sản phẩm sẽ được gửi vào thứ Tư, xin vui lòng xác nhận số lượng trước. | Lô hàng này sẽ xuất vào thứ Tư tuần sau, vui lòng xác nhận số lượng trước. |
| Yield lini tiga kemarin 92 persen, turun tiga poin persen dibanding minggu lalu. | Lợi nhuận của dòng ba hôm qua là 92%, giảm 3 điểm so với tuần trước. | Lợi suất hàng thứ ba hôm qua là 92%, giảm 3 điểm phần trăm so với tuần trước. | Tỷ lệ đạt của chuyền số ba hôm qua là 92 phần trăm, thấp hơn tuần trước ba điểm phần trăm. |
| Nomor PO di SAP adalah 4500123456, tanggal pengiriman harus diubah ke 20 Desember. | Số PO trong SAP là 4500123456, Ngày giao hàng phải được thay đổi vào ngày 20 tháng 12. | Số PO trong SAP là 4500123456, số này được gọi là mã đơn hàng. Ngày giao hàng phải được thay đổi thành ngày 20 tháng 12. | Số đơn mua hàng trên SAP là 4500123456, ngày giao hàng phải đổi sang ngày 20 tháng 12. |
| Cetakan akan tiba besok jam dua siang, tolong atur orang untuk uji coba cetakan. | Bức thư sẽ đến vào ngày mai lúc 2 giờ chiều, xin vui lòng đặt người để thử nghiệm. | Số liệu in sẽ đến vào ngày mai lúc 2 giờ chiều, xin hãy sắp xếp người để kiểm tra số liệu. | Khuôn sẽ được giao đến lúc hai giờ chiều mai, vui lòng sắp xếp người thử khuôn. |
| Penyebab masalah ini adalah suhu lem terlalu tinggi, sudah kami turunkan ke 160 derajat. | Nguyên nhân của vấn đề này là nhiệt độ của kem quá cao, Chúng tôi đã hạ xuống đến 160 độ. | Chúng tôi đã hạ nhiệt độ xuống 160 độ. | Nguyên nhân của vấn đề này là nhiệt độ keo quá cao, chúng tôi đã chỉnh xuống 160 độ. |
| Budi, tolong kirim laporan inspeksi ke bagian QC sebelum pulang kerja hari ini. | Vâng, xin vui lòng gửi báo cáo kiểm tra đến phần QC trước khi trở về làm việc hôm nay.（少了 Budi） | Budi, làm ơn gửi báo cáo kiểm tra đến bộ phận QC trước khi về công việc ngày hôm nay. | Budi, hôm nay trước khi tan ca bạn gửi báo cáo kiểm tra cho bộ phận QC nhé. |
| Pelanggan meminta jumlah pesanan ditambah dari 5000 pasang menjadi 8000 pasang. | Khách hàng yêu cầu số lượng đơn đặt hàng được thêm từ 5000 cặp đến 8000 cặp. | Khách hàng yêu cầu tăng số lượng đơn đặt hàng từ 5.000 cặp lên 8.001 cặp.（少了 8000） | Khách hàng yêu cầu tăng số lượng đơn hàng từ 5000 đôi lên 8000 đôi. |
| Sistem gudang tadi pagi mati sekitar 30 menit. | Hệ thống lưu trữ đã chết vào sáng hôm qua khoảng 30 phút. | （沒有譯文） | Hệ thống kho sáng nay bị treo khoảng 30 phút. |
| Kita perlu tambah dua orang lagi di stasiun pengemasan, kalau tidak pengiriman tidak terkejar. | Chúng tôi cần thêm hai người khác vào trạm đóng gói, Nếu không, giao hàng sẽ không bị bắt. | Nếu không, việc giao hàng sẽ bị chậm trễ. | Chúng ta cần thêm hai người nữa ở trạm đóng gói, nếu không sẽ không kịp xuất hàng. |
| Material warna ini stoknya masih berapa? | Màu sắc này vẫn còn bao nhiêu? | Vật liệu màu này còn bao nhiêu hàng? | Vật liệu màu này còn tồn kho bao nhiêu? |
| Mulai bulan depan, shift malam diubah menjadi jam 10 malam sampai jam 6 pagi. | Bắt đầu từ tháng tới,（少了 10、6） | Từ tháng tới, bắt đầu từ tháng sau. Ca đêm được thay đổi từ 22h00 đến 6h00 sáng.（少了 10） | Từ tháng sau, ca đêm đổi thành từ 10 giờ tối đến 6 giờ sáng. |
| Itu, eh, mesin yang kemarin dibahas itu, masih ada bunyi aneh. | Đó là, ah, máy mà hôm qua đã nói, vẫn còn một âm thanh kỳ lạ. | Đó, ừm, cái máy mà chúng ta đã nói đến ngày hôm qua, vẫn có tiếng lạ. | Cái đó, ừm, cái máy lần trước nói đó, vẫn còn tiếng kêu lạ. |
