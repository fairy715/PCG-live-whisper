# Penerjemah Rapat Lingu: panduan bergambar

Panduan langkah demi langkah dengan gambar layar, untuk karyawan yang memakai Penerjemah Rapat Lingu dalam bahasa Indonesia: **memasang aplikasi**, **subtitle langsung saat rapat**, dan **membuat notulen dari rekaman**.

- Versi PDF (untuk dicetak atau dikirim lewat WhatsApp/email): [PANDUAN-BERGAMBAR-id.pdf](docs/guide/PANDUAN-BERGAMBAR-id.pdf)
- Versi teks: [panduan instalasi](INSTALL-GUIDE-id.md) · [contoh penggunaan](USE-CASES-id.md) (lebih banyak jenis rapat) · [panduan IT](IT-GUIDE-id.md)
- Untuk IT (halaman Pengaturan IT, paket, mengajukan kunci Google dan Groq): [PANDUAN-IT-BERGAMBAR-id.md](PANDUAN-IT-BERGAMBAR-id.md)
- Gambar diambil dari versi 0.11.1. Di versi lain, tampilannya bisa sedikit berbeda. Kotak merah di gambar menunjukkan tombol yang perlu diklik.

**Isi**

- [A. Memasang aplikasi (sekali saja)](#a-memasang-aplikasi-sekali-saja)
- [B. Membuka aplikasi pertama kali](#b-membuka-aplikasi-pertama-kali)
- [C. Subtitle langsung saat rapat](#c-subtitle-langsung-saat-rapat)
- [D. Rekaman → notulen](#d-rekaman--notulen)
- [E. Pembaruan](#e-pembaruan)
- [F. Jika ada masalah](#f-jika-ada-masalah)

---

## A. Memasang aplikasi (sekali saja)

Tidak perlu hak administrator dan tidak perlu internet saat memasang. Jika IT sudah memasangkannya, lewati bagian ini.

### A1. Unduh penginstal

1. Buka halaman rilis: **https://github.com/fairy715/PCG-live-whisper/releases/latest**
2. Di bagian **Assets** di bawah halaman, klik `PCG-Meeting-Translator-Setup-<versi>.exe` (sekitar 1,6 GB).
   - Jika browser menulis file ini "tidak umum diunduh", pilih **Simpan** / **Keep** (Edge: klik "…" → "Simpan").
   - Filenya besar. IT juga bisa menaruhnya di folder bersama atau Google Drive untuk Anda.

### A2. Jalankan penginstal

1. Klik dua kali file yang sudah diunduh.
2. Jika muncul jendela biru **"Windows melindungi PC Anda"**: klik **Info selengkapnya**, lalu **Tetap jalankan**.
   Jendela ini muncul karena penginstal tidak memiliki sertifikat tanda tangan kode; ini normal.
3. Jika muncul jendela pilihan bahasa, pilih **Bahasa Indonesia** lalu **OK** (biasanya sudah terpilih otomatis).
4. Jendela penginstal berjudul **Instalasi - Lingu Meeting Translator** (nama aplikasi dalam bahasa Inggris). Pintasan di desktop tetap bernama **Penerjemah Rapat Lingu**.

### A3. Lokasi instalasi

Biarkan lokasi bawaan (`D:\PCG-live-whisper`, atau `C:\PCG-live-whisper` jika tidak ada drive D), lalu klik **Maju**.

![Pilih Lokasi Tujuan: D:\PCG-live-whisper, tombol Maju](docs/images/id/pasang-1-lokasi.png)

### A4. Mulai memasang

Halaman **Siap Memasang** menampilkan lokasi tujuan. Klik **Pasang**.

![Siap Memasang, tombol Pasang](docs/images/id/pasang-2-siap.png)

### A5. Tunggu sampai selesai

Program, Python, dan model dipasang. Sekitar **3–10 menit** (20–30 menit jika ada antivirus). **Jangan tutup jendela ini.**
Jendela menampilkan langkah saat ini (dari 4) dan waktu yang sudah berjalan; langkah 2 ("Memasang paket") paling lama.

![Memasang: Langkah 2 dari 4, jumlah paket terpasang dan waktu berjalan](docs/images/id/pasang-3-proses.png)

### A6. Selesai

Centang **Buka Penerjemah Rapat Lingu sekarang**, lalu klik **Selesai**.

![Halaman akhir: Buka Penerjemah Rapat Lingu sekarang, tombol Selesai](docs/images/id/pasang-4-selesai.png)

Di desktop ada pintasan **Penerjemah Rapat Lingu** (burung hantu dengan headphone). Lain kali, buka aplikasi dari sini.

![Pintasan Penerjemah Rapat Lingu di desktop](docs/images/id/pasang-5-desktop.png)

---

## B. Membuka aplikasi pertama kali

1. Klik dua kali pintasan **Penerjemah Rapat Lingu** di desktop. Browser membuka halaman aplikasi (`http://localhost:19781/simple`). Aplikasi berjalan di komputer Anda sendiri; halaman ini bukan situs internet.
2. Pertama kali, ada **tur panduan** singkat (10 langkah). Klik **Berikutnya** sampai selesai, atau **Lewati**. Tur bisa diulang kapan saja dengan tombol **Panduan** di kanan atas.
3. **Bahasa halaman** dipilih di kanan atas. Pilih **Bahasa Indonesia**; seluruh halaman berganti bahasa dan pilihan Anda diingat.

![Tur panduan saat pertama kali membuka halaman](docs/images/id/tur.png)

---

## C. Subtitle langsung saat rapat

Contoh di bagian ini: **atasan atau pengajar berbicara bahasa Mandarin** (di Teams, Zoom, atau video), dan Anda membaca **subtitle bahasa Indonesia** di komputer Anda.

### C1. Tiga pilihan, lalu Mulai

Di tab **Subtitle langsung**:

1. **Anda berbicara bahasa apa?** → **Bahasa Indonesia**
2. **Jenis rapat apa?** → **Hanya baca subtitle**
3. **Lawan bicara memakai bahasa apa?** → **Mandarin → Indonesia** (sudah dipilih otomatis)

Periksa kalimat di atas tombol: **"Anda mendengar: Mandarin → subtitle: Indonesia"**. Jika benar, klik **Mulai subtitle langsung**. Layar subtitle terbuka; persiapan pertama sekitar 10–20 detik.

![Tiga pilihan dan tombol Mulai](docs/images/id/langkah.png)

- **Topik rapat** (opsional): isi jika rapat banyak istilah teknis, misalnya "Uji produksi mesin nomor tiga".
- **Subtitle selalu di atas semua jendela**: centang jika Teams/Zoom layar penuh, agar subtitle tetap terlihat.
- **Tombol berwarna abu-abu?** Masih ada pilihan yang belum dipilih; klik tombolnya dan halaman memberi tahu langkah yang kurang.
- **Ingin bicara dua arah (Mandarin ⇄ Indonesia)?** Itu dijalankan di komputer **rekan Taiwan**: mereka memilih "中文" → **Saya juga berbicara** → **Bahasa Indonesia**. Di komputer Anda, "Saya juga berbicara" dipakai untuk rapat dengan rekan berbahasa Vietnam, Hindi, atau Inggris.
- Jenis rapat lain (satu ruang kelas, komputer subtitle, menonton di ponsel): lihat [contoh penggunaan](USE-CASES-id.md).

### C2. Sebelum rapat pertama: uji suara

Klik **🔊 Suara dan mikrofon: uji dan pilih perangkat** → **Mulai uji**. Komputer memutar nada pendek; ucapkan juga beberapa kata.

- Batang **"Suara yang diputar komputer ini (ucapan lawan bicara)"** bergerak = suara Teams/Zoom tertangkap. Jika tidak bergerak: speaker dibisukan, volume 0, atau suara keluar lewat headset lain (pilih di **Lanjutan**).
- Batang **"Mikrofon (ucapan saya)"** hanya dipakai jika Anda juga berbicara.
- Klik **Tutup**. Pilihan diingat untuk sesi berikutnya. Uji tidak bisa dilakukan saat subtitle berjalan.

![Uji suara dan mikrofon](docs/images/id/uji-suara.png)

### C3. Nama dan nomor part sering salah? Tempel informasi rapat

Klik **+ Tambahkan informasi rapat ini** dan tempel nama peserta, nama produk, nomor part, atau agenda (satu per baris). Program mengutamakan penulisan ini saat mengenali suara dan menerjemahkan. Informasi ini disimpan di komputer ini; klik **Hapus** untuk rapat lain.

Jika di bagian atas halaman ada peringatan oranye (suara atau teks dikirim ke layanan di luar perusahaan), informasi ini ikut terkirim: **jangan tempel isi rahasia**.

![Informasi rapat ini](docs/images/id/info-rapat.png)

### C4. Membaca layar subtitle

![Layar subtitle](docs/images/id/subtitle.png)

- **Kalimat terbaru selalu paling atas** dengan huruf besar; teks Mandarin aslinya kecil di bawahnya. Kalimat sebelumnya ada di bawah.
- **"Subtitle berjalan"** dan **batang hijau** di kiri atas: batang bergerak berarti suara masuk. Tidak ada subtitle dan batang diam: periksa speaker (lihat C2).
- **Saya baca** (kanan atas): bahasa subtitle. **A− / A+**: ukuran huruf.
- Tombol di bawah:

| Tombol | Fungsi |
|---|---|
| **Berhenti** | Mengakhiri sesi subtitle (lihat C8) |
| **Jeda** | Istirahat sebentar tanpa mengakhiri sesi |
| **Tampilan subtitle** | Layar hitam huruf besar, untuk proyektor |
| **Subtitle mengambang** | Jendela subtitle kecil di atas Teams/Zoom |
| **Bagikan** | Kode QR agar orang lain menonton di ponsel (IT harus mengizinkan) |
| **Ketik balasan** | Menampilkan atau menyembunyikan kotak ketik (lihat C6) |
| **Kembali ke beranda** | Kembali ke halaman utama; subtitle **tidak** berhenti |
| **Hanya bahasa saya** | Sembunyikan teks Mandarin asli |

### C5. Tidak paham? Tanya AI

Klik **Tidak paham? AI menerjemahkan ulang dan menjelaskan**. AI menerjemahkan ulang beberapa kalimat terakhir sebagai satu bagian (angka, tanggal, dan nomor part tidak terlewat) dan menjelaskan istilah teknis serta singkatan. Perlu beberapa detik; jawaban hanya muncul di layar Anda.

Fitur ini ada jika IT memakai mode server (model bahasa besar perusahaan).

![AI menerjemahkan ulang dan menjelaskan](docs/images/id/tanya-ai.png)

### C6. Lawan bicara tidak mengerti? Ketik balasan

Di kotak bawah, ketik dalam bahasa Indonesia, lalu klik **Terjemahkan**. Terjemahan Mandarin muncul dengan huruf besar:

- **Bacakan** atau putar layar dan **tunjukkan**; di rapat online klik **Salin** lalu tempel ke chat Teams/Zoom.
- Tombol **Indonesia → Mandarin ⇄** di kiri menukar arah, sehingga rekan Taiwan juga bisa mengetik dalam bahasa Mandarin di komputer Anda.
- Satu kalimat setiap kali, paling banyak 300 karakter. Penonton di ponsel tidak melihatnya.

![Ketik balasan](docs/images/id/ketik-balasan.png)

### C7. Catatan langsung (jika IT mengaktifkannya)

Tombol **Catatan** di bawah membuka ringkasan rapat sejauh ini: **Ringkasan**, **Keputusan**, **Tindak lanjut** (dengan nama penanggung jawab), dan **Topik**. Diperbarui tiap satu-dua menit; titik merah di tombol berarti ada isi baru. Klik salah satu butir untuk melompat ke subtitle-nya. Cocok jika Anda datang terlambat.

Catatan ditulis AI sambil rapat berjalan, jadi bisa ada yang salah atau terlewat. Untuk notulen resmi, pakai **Jadikan notulen rapat** setelah selesai (C9).

![Catatan langsung](docs/images/id/catatan.png)

### C8. Selesai rapat: Berhenti

Klik **Berhenti**. Halaman bertanya dulu, jadi salah klik tidak langsung menghentikan sesi:

- **Lanjutkan rapat**: kembali ke subtitle.
- **Akhiri subtitle**: sesi selesai; penonton di ponsel melihat "Subtitle selesai".

![Akhiri sesi subtitle](docs/images/id/berhenti.png)

Jika lebih dari 20 menit tidak ada subtitle baru, program mengakhiri sesi sendiri. Untuk istirahat panjang, klik **Jeda** dulu.

### C9. Setelah selesai: transkrip dan notulen

Setiap sesi otomatis disimpan sebagai transkrip di komputer ini (10 sesi terakhir). Di bagian atas layar:

- **Unduh transkrip**: file teks berisi waktu, teks asli, dan terjemahan. Pilih dulu isinya: **Teks asli dan terjemahan**, atau satu bahasa saja.
- **Buka transkrip**: membaca di browser (C10).
- **Jadikan notulen rapat** (mode server): AI membuat notulen (keputusan, tindak lanjut, risiko). Hasilnya muncul di tab **Rekaman → Notulen** beberapa menit kemudian (lihat D2).

![Setelah subtitle selesai](docs/images/id/selesai.png)

### C10. Membaca transkrip dan memutar ulang

**Buka transkrip** menampilkan semua kalimat dan catatan langsung. Jika IT mengaktifkan perekaman, setiap kalimat punya tombol **▶** untuk mendengar lagi apa yang sebenarnya diucapkan (posisinya perkiraan dan dimulai beberapa detik lebih awal).

![Transkrip dengan tombol putar](docs/images/id/transkrip.png)

### C11. Rapat berikutnya

- Halaman langsung menampilkan **Sama seperti terakhir kali**: cukup klik **Mulai subtitle langsung**. Untuk bahasa atau jenis rapat lain, klik **Ubah**.

![Sama seperti terakhir kali](docs/images/id/sama-seperti-terakhir.png)

- Transkrip sesi terakhir juga ada di bagian atas halaman utama (**Sesi subtitle terakhir**), dengan tombol unduh dan notulen yang sama.

![Sesi subtitle terakhir di halaman utama](docs/images/id/sesi-terakhir.png)

---

## D. Rekaman → notulen

Untuk rapat yang sudah direkam (rekaman Teams/Zoom, rekaman ponsel, video).

### D1. Kirim rekaman

1. Buka tab **Rekaman → Notulen**.
2. Klik kotak **Klik untuk memilih file, atau seret ke sini** dan pilih file (mp3, m4a, wav, mp4, dll.).
3. Pilih **bahasa yang paling banyak dipakai** dalam rekaman. Topik rapat dan jumlah pembicara boleh dikosongkan.
4. Klik **Kirim**.

![Mengirim rekaman](docs/images/id/rekaman.png)

- Notulen ditulis dalam **bahasa Mandarin** (untuk atasan di Taiwan); transkrip dan subtitle berisi teks asli dan terjemahan.
- Notulen AI memerlukan mode server. Pada mode lokal hanya ada transkrip dan terjemahan.

### D2. Tunggu, lalu unduh

Setelah dikirim, halaman boleh ditutup. Rapat satu jam perlu sekitar **10–30 menit**. Kembali ke tab **Rekaman → Notulen**: di **Rekaman saya**, statusnya berubah menjadi **Selesai** dan tombol unduhan muncul:

- **Notulen (halaman web)** / **Notulen (teks)**
- **Transkrip (klik waktu untuk memutar)** / **Transkrip (teks)**
- **Subtitle SRT** / **Subtitle VTT** (untuk dipasang di video)

![Daftar rekaman dan unduhan](docs/images/id/rekaman-daftar.png)

---

## E. Pembaruan

**Tidak perlu** menghapus versi lama; pengaturan, rekaman, dan transkrip tetap ada.

- **Pembaruan sekali klik**: jika ada versi baru, halaman menampilkan jendela **Versi baru** dengan daftar yang baru. Klik **Perbarui sekarang**; sekitar 1 menit, aplikasi tertutup sebentar lalu halaman dimuat ulang sendiri. Klik **Nanti saja** untuk memperbarui lain kali.
- Mulai 0.12.0 pembaruan dipasang di latar belakang: tidak ada jendela penginstal. Jika pembaruan tidak berhasil, halaman langsung menampilkan penyebabnya; klik **Laporkan masalah** di bagian bawah halaman dan berikan filenya ke IT.
- Pembaruan tidak bisa dilakukan saat subtitle berjalan atau rekaman sedang diproses.

![Jendela versi baru](docs/images/id/pembaruan-jendela.png)

Setelah **Nanti saja**, pemberitahuan tetap ada di bagian atas halaman:

![Pemberitahuan pembaruan di bagian atas](docs/images/id/pembaruan-bar.png)

- **Pembaruan manual** (jika IT mengirim file `PCG-Update-<versi>.exe`): tutup aplikasi → klik dua kali file itu → jika jendela biru muncul, **Info selengkapnya** → **Tetap jalankan** → selesai sekitar 1 menit.
- Komputer dengan **r38 atau lebih lama** (bagian bawah halaman menampilkan `v2026.12.8.r38` atau sebelumnya) tidak menampilkan pembaruan otomatis ke versi baru. Minta IT memperbaruinya sekali secara manual.

---

## F. Jika ada masalah

### F1. Laporkan masalah ke IT

Di bagian bawah halaman ada **nomor versi** (klik untuk menyalin) dan **Laporkan masalah**.

![Bagian bawah halaman](docs/images/id/bawah-halaman.png)

Klik **Laporkan masalah**, tulis apa yang terjadi, lalu klik **Buat laporan**. File zip akan diunduh; kirim ke IT. Isinya versi, spesifikasi komputer, dan log program, **tanpa** rekaman, transkrip, atau notulen.

![Laporkan masalah](docs/images/id/laporkan.png)

### F2. Masalah umum

| Masalah | Yang dicoba |
|---|---|
| Tidak ada subtitle | Uji suara (C2). Pastikan speaker tidak dibisukan dan suara Teams keluar dari perangkat yang dipilih. |
| Subtitle muncul, tapi nama atau nomor part salah | Tempel informasi rapat sebelum mulai (C3). Istilah yang dipakai seluruh perusahaan bisa dimasukkan IT ke glosarium. |
| Tombol Mulai abu-abu | Masih ada pilihan yang belum dipilih; klik tombolnya untuk melihat langkah yang kurang. |
| Pilihan yang dicari tidak ada | Klik **Tampilkan semua pilihan** di bawah langkah 3. |
| Halaman tidak terbuka | Klik dua kali lagi pintasan di desktop dan tunggu sebentar. Jika tetap tidak bisa, kirim laporan atau hubungi IT. |
| Instalasi gagal | Kirim file `D:\PCG-live-whisper\group_data\install.log` ke IT (jika pembaruan gagal: `update.log`). |
| Diblokir antivirus | Minta IT menambahkan folder instalasi sebagai pengecualian. |

### F3. Tips

- Bicara jelas, satu per satu; mikrofon dekat pembicara.
- Bagian atas halaman menunjukkan di mana suara dan teks diproses. Periksa sebelum rapat rahasia.
- Menghapus aplikasi: Windows **Pengaturan** → **Aplikasi** → **Lingu Meeting Translator** → **Copot pemasangan**. Rekaman, transkrip, dan pengaturan tetap ada di folder instalasi; hapus manual jika tidak diperlukan.
