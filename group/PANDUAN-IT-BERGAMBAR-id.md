# Penerjemah Rapat Lingu: panduan bergambar untuk IT

Panduan langkah demi langkah dengan gambar layar untuk **staf IT** yang menyiapkan Penerjemah Rapat Lingu di komputer karyawan: membuka halaman Pengaturan IT, memilih paket, **mengajukan kunci API Google dan Groq**, memasukkan kunci, dan pengaturan lainnya.

- Versi PDF (untuk dicetak atau dikirim): [PANDUAN-IT-BERGAMBAR-id.pdf](docs/guide/PANDUAN-IT-BERGAMBAR-id.pdf)
- Panduan untuk karyawan (memasang dan memakai): [PANDUAN-BERGAMBAR-id.md](PANDUAN-BERGAMBAR-id.md)
- Rincian teknis lengkap: [IT-GUIDE-id.md](IT-GUIDE-id.md)
- Gambar diambil dari versi 0.11.1. Kunci di gambar adalah contoh, bukan kunci asli. Kotak merah menunjukkan tombol atau kolom yang perlu diklik atau diisi.

**Isi**

- [A. Memasang di komputer karyawan](#a-memasang-di-komputer-karyawan)
- [B. Membuka halaman Pengaturan IT](#b-membuka-halaman-pengaturan-it)
- [C. Memilih paket pengaturan](#c-memilih-paket-pengaturan)
- [D. Mengajukan kunci API (Google, Groq)](#d-mengajukan-kunci-api-google-groq)
- [E. Memasukkan kunci dan menguji](#e-memasukkan-kunci-dan-menguji)
- [F. Pengaturan lain](#f-pengaturan-lain)
- [G. Jika ada masalah](#g-jika-ada-masalah)

## A. Memasang di komputer karyawan

Langkah pemasangan dengan gambar ada di [panduan karyawan, bagian A](PANDUAN-BERGAMBAR-id.md#a-memasang-aplikasi-sekali-saja). Yang perlu diketahui IT:

- Penginstal: `PCG-Meeting-Translator-Setup-<versi>.exe` (sekitar 1,6 GB) dari [halaman rilis](https://github.com/fairy715/PCG-live-whisper/releases/latest). Tidak perlu hak administrator dan tidak perlu internet saat memasang. Untuk banyak komputer, taruh penginstal di folder bersama perusahaan.
- Lokasi bawaan `D:\PCG-live-whisper` (atau `C:\PCG-live-whisper` jika tidak ada drive D). Log pemasangan: `group_data\install.log` di folder itu.
- **Setiap komputer diatur sendiri-sendiri**: pengaturan dan kunci disimpan di `config.json` komputer itu. Kunci tidak bisa disertakan di dalam penginstal (penginstal bersifat publik), jadi IT membuka halaman Pengaturan IT di setiap komputer sekali.
- Tanpa pengaturan, aplikasi berjalan dalam **mode lokal**: pengenalan dan terjemahan di komputer itu sendiri, tanpa notulen AI.

## B. Membuka halaman Pengaturan IT

### B1. Buka halamannya

Di komputer yang ingin diatur, buka aplikasi (pintasan **Penerjemah Rapat Lingu** di desktop). Di bagian paling bawah halaman, klik **Pengaturan IT**:

![Tautan Pengaturan IT di bagian bawah halaman](docs/images/id/it-tautan.png)

Atau ketik di browser komputer itu: `http://localhost:19781/simple/admin`

### B2. Pertama kali: buat kata sandi IT

Pertama kali dibuka, buat kata sandi IT (minimal 6 karakter), ketik dua kali, lalu klik **Buat kata sandi**. Setelah itu kata sandi ini selalu diminta. Karyawan tidak memerlukannya.

![Buat kata sandi IT](docs/images/id/it-sandi-pertama.png)

Simpan kata sandi ini di pengelola kata sandi tim IT. Kata sandi bisa diganti dari halaman ini (**Ganti kata sandi IT** di bagian bawah).

### B3. Bagian atas halaman

- **Bahasa**: pilih **Bahasa Indonesia** di kanan atas.
- **Ke mana data dikirim**: ringkasan dari isian di bawahnya. Teks kuning dan "Dikirim ke luar perusahaan" berarti suara atau teks rapat keluar dari perusahaan.
- **Mode**: **Mode lokal** (semua di komputer ini, tanpa notulen AI) atau **Mode server** (terjemahan dan notulen memakai LLM). Paket di bagian C memilih **Mode server** secara otomatis.

![Bagian atas: ke mana data dikirim, dan mode](docs/images/id/it-atas.png)

## C. Memilih paket pengaturan

Kartu **Paket pengaturan** berisi lima kombinasi yang sudah diuji. Klik **Isi** pada paket yang dipilih: URL dan nama model langsung terisi. **Kunci tidak ikut terisi**; kunci ditempel sendiri (bagian E). Kotak hijau di bawah menulis langkah selanjutnya.

![Paket pengaturan, tombol Isi pada "Semua di Google"](docs/images/id/it-paket.png)

| Paket | Kunci yang perlu | Data yang keluar | Kapan dipilih |
|---|---|---|---|
| **Semua di Google** | 1 kunci Google | Suara dan teks ke Google | Paling sederhana dan paling akurat, jika aturan data mengizinkan |
| **Google + Groq** | 1 kunci Google + 1 kunci Groq | Suara ke Google; teks ke Google dan Groq | Ingin notulen paling lengkap |
| **Suara tidak keluar perusahaan** | 1 kunci Google | Hanya teks ke Google | Suara rapat tidak boleh keluar |
| **Semua di server GPU milik perusahaan** | tidak perlu | Tidak ada | Perusahaan punya server sekelas DGX Spark |
| **Hanya notulen: Groq** | 1 kunci Groq (gratis bisa) | Hanya teks ke Groq | Uji coba tanpa anggaran; subtitle hanya garis besar |

Angka hasil uji tiap paket ada di [IT-GUIDE-id.md, "Paket pengaturan"](IT-GUIDE-id.md#paket-pengaturan-cara-memadukan-pengenalan-suara-terjemahan-dan-notulen-0110).

## D. Mengajukan kunci API (Google, Groq)

Paket Google dan Groq memerlukan kunci API dari layanan itu. Bagian ini menjelaskan cara mengajukannya. Situs Google dan Groq memerlukan login, jadi bagian ini tanpa gambar layar.

### D1. Sebelum mengajukan

- **Pakai akun perusahaan**, bukan akun pribadi. Pemakaian dan tagihan tercatat atas nama pemilik akun; jika orangnya keluar, kuncinya ikut hilang.
- **Data yang keluar dari perusahaan**: dengan pengenalan suara Google, **suara** rapat dikirim ke Google. LLM menerima teks subtitle, transkrip, dan isi notulen. Pastikan aturan data perusahaan mengizinkannya. Untuk rapat rahasia pakai Open WebUI grup, server GPU perusahaan, atau matikan API eksternal.
- **Gratis hanya untuk uji coba**. Batas paket gratis (hasil uji 2026-12) tidak cukup untuk satu rapat:

| Layanan | Batas paket gratis |
|---|---|
| Google `gemini-3.5-flash-lite` (terjemahan, notulen) | 15 permintaan per menit |
| Google `gemini-3.5-transcribe` (pengenalan suara) | 3 per menit, 25 per hari |
| Groq | 1.000 permintaan per hari, 1.000 token keluaran per menit |

- Isi yang dikirim lewat **paket gratis Google** boleh dipakai Google untuk memperbaiki produknya. Untuk rapat sungguhan pakai **kunci berbayar**.
- Cara Groq memperlakukan data yang dikirim: baca syarat layanan dan kebijakan privasi Groq sebelum mengajukan (panduan ini tidak memeriksanya).
- Tentukan **siapa yang membayar** dan **batas pengeluaran bulanan**. Kedua layanan bisa diberi batas (langkahnya di bawah).

### D2. Kunci Google (Gemini API)

1. Masuk ke **Google AI Studio** dengan akun Google perusahaan: **https://aistudio.google.com/apikey**
2. Klik **Create API key**, beri nama, lalu pilih proyek Google Cloud. Jika belum ada proyek, buat di daftar pilihan yang sama. Saat pertama kali dipakai, AI Studio mungkin sudah membuat satu proyek dan kunci secara otomatis.
3. Salin kuncinya (diawali `AIza`). Simpan sementara di tempat aman, bukan di chat atau email.
4. **Beralih ke berbayar**: di halaman API keys atau Projects, klik **Set up billing** di samping proyek. Tautkan atau buat akun Cloud Billing, lalu tambahkan cara pembayaran. Setelah tertaut, peningkatan terjadi otomatis dan biasanya langsung berlaku. Jika diminta mengisi saldo terlebih dahulu, ikuti petunjuk di layar.
5. **Batas pengeluaran bulanan**: buka halaman **Spend** di AI Studio → **Monthly spend cap** → **Edit spend cap**. Perlu peran editor, owner, atau admin di proyek itu. Google menyebut fitur ini eksperimental, dan tagihan tertunda sekitar 10 menit sehingga bisa sedikit terlampaui; atur sedikit di bawah anggaran.

### D3. Kunci Groq

1. Masuk ke **https://console.groq.com** dengan akun perusahaan.
2. Pilih **API Keys** → **Create API Key** → beri nama. **Langsung salin** kuncinya (diawali `gsk_`): kunci lengkap mungkin tidak bisa dilihat lagi, dan harus dibuat ulang.
3. **Beralih ke berbayar (Developer)**: **Settings** → **Billing**, tambahkan cara pembayaran.
4. **Batas pengeluaran bulanan**: **Settings** → **Billing** → **Limits**, isi jumlah per bulan (hanya akun berbayar). Pemakaian tercatat dengan jeda sekitar 10–15 menit sehingga bisa sedikit terlampaui. Setelah batas tercapai, Groq menolak permintaan berikutnya: notulen tidak dibuat, dan pengenalan suara kembali ke komputer ini.
5. Batas yang berlaku sekarang: **https://console.groq.com/settings/limits**

Nama tombol di D2 dan D3 ditulis pada 2026-12-15 dari penjelasan tagihan Google ([Billing](https://aistudio.google.com/docs/billing)) dan ringkasan pihak ketiga untuk Groq. Langkahnya belum dicoba langsung, dan kedua layanan sering mengubah tampilan; jika berbeda, ikuti penjelasan resmi.

### D4. Menyimpan kunci dengan aman

- **Jangan** mengirim kunci lewat email, WhatsApp, Teams, atau chat lain, dan jangan menulisnya di dokumen bersama atau GitHub. Tempel langsung di halaman Pengaturan IT tiap komputer.
- Setelah disimpan, halaman pengaturan hanya menampilkan **"sudah diatur"**. Karyawan tidak bisa melihat kuncinya, dan file diagnostik "Laporkan masalah" menyamarkannya.
- Jika satu kunci dipakai di banyak komputer, **pemakaian dan batasnya dihitung bersama** untuk seluruh akun. Agar terpisah, ajukan satu kunci per pabrik.
- **Kunci bocor atau penanggung jawab keluar**: hapus kunci itu di AI Studio atau Groq, buat yang baru, lalu tempel ulang di setiap komputer.

## E. Memasukkan kunci dan menguji

Contoh di bawah memakai paket **Semua di Google** (C), lalu **Google + Groq**.

### E1. Kunci LLM (terjemahan dan notulen)

Di kartu **Server**, bagian **LLM (terjemahan, notulen)**: paket sudah memilih **Layanan AI eksternal** dan mengisi URL Google.

1. Tempel kunci Google di **Kunci API**.
2. Klik **Uji koneksi LLM**. Berhasil jika muncul kotak hijau **"Server LLM bisa dijangkau (…)"**.

![Kunci API LLM dan Uji koneksi LLM](docs/images/id/it-kunci-llm.png)

- Kotak kuning menjelaskan bahwa transkrip dan subtitle dikirim ke luar perusahaan dan ditagih.
- **Hapus kunci API yang tersimpan** tercentang otomatis jika sebelumnya tersimpan kunci untuk layanan lain: kunci lama tidak dikirim ke Google. Biarkan tercentang.

### E2. Kunci API pengenalan suara

Di kartu **API pengenalan suara**: paket sudah mencentang **Gunakan API untuk pengenalan suara** dan memilih **Google**.

1. Tempel **kunci Google yang sama** di **Kunci API**.
2. Klik **Uji koneksi**. Berhasil jika muncul **"Terhubung: alamat, kunci, dan model dapat dipakai."**

![Kunci API pengenalan suara dan Uji koneksi](docs/images/id/it-kunci-asr.png)

Jika API Google tidak terjangkau atau batasnya tercapai, potongan suara itu dikenali di komputer ini, jadi subtitle tidak berhenti.

### E3. Google + Groq: notulen memakai Groq

Pada paket **Google + Groq**, **Pakai LLM lain untuk notulen** sudah tercentang dan URL Groq sudah terisi.

1. Isi kunci Google di E1 dan E2 seperti di atas.
2. Tempel **kunci Groq** di **Kunci API** pada bagian ini.
3. Klik **Uji server ini**.

![Pakai LLM lain untuk notulen: kunci Groq dan Uji server ini](docs/images/id/it-groq.png)

### E4. Periksa ke mana data dikirim

Kembali ke atas halaman dan baca kotak **Ke mana data dikirim**. Contoh untuk Google + Groq:

![Ke mana data dikirim: suara ke Google, teks ke Google dan Groq](docs/images/id/it-tujuan.png)

### E5. Simpan

Klik **Simpan** di bagian bawah halaman. Pengaturan berlaku saat subtitle atau rekaman berikutnya dimulai; aplikasi tidak perlu dibuka ulang.

![Tombol Simpan](docs/images/id/it-simpan.png)

Setelah disimpan, buka halaman karyawan dan coba **Uji suara** serta beberapa menit subtitle langsung (lihat [panduan karyawan, bagian C](PANDUAN-BERGAMBAR-id.md#c-subtitle-langsung-saat-rapat)).

## F. Pengaturan lain

### F1. Kata sandi karyawan

Diperlukan jika orang lain membuka halaman atau subtitle komputer ini dari komputer atau ponsel lain (fitur **Bagikan**). Tidak diperlukan di komputer itu sendiri. Kosong = tidak berubah.

![Kata sandi karyawan](docs/images/id/it-sandi-karyawan.png)

### F2. Pembaruan

- **Periksa versi baru**: jika ada versi baru, karyawan melihat **Perbarui sekarang** di atas halamannya.
- **Siapa yang boleh memperbarui**: **Karyawan sendiri (disarankan)** atau **Hanya IT** (perlu kata sandi IT).
- **Folder bersama perusahaan** (opsional, misalnya `\\fileserver\PCG\update`): taruh `PCG-Update-<versi>.exe` dan file `.sha256`-nya di sana, agar komputer tanpa internet juga bisa diperbarui sekali klik.
- **Lihat daftar**: komputer mana yang sudah memasang dan versinya (perlu folder bersama).

![Kartu Pembaruan](docs/images/id/it-pembaruan.png)

Komputer dengan r38 atau lebih lama tidak mengenali nomor versi baru: perbarui dulu ke r39 atau kirim pembaruan kecil untuk diklik dua kali (rincian di [IT-GUIDE-id.md](IT-GUIDE-id.md#pembaruan-sekali-klik)).

### F3. Laporan masalah

Isi **ke mana karyawan mengirim laporan masalah** (email atau grup Teams). Teks ini tampil kepada karyawan saat mereka membuat laporan. **Buat file diagnostik komputer ini** membuat file zip untuk IT (versi, spesifikasi, pengaturan dengan kunci disamarkan, log; tanpa rekaman, transkrip, atau notulen).

![Kartu Laporan masalah](docs/images/id/it-laporan.png)

## G. Jika ada masalah

| Pesan atau gejala | Artinya / yang dilakukan |
|---|---|
| "Server LLM tidak bisa dijangkau: Kunci API salah, tidak punya izin, atau kuota habis" | Kunci salah atau tidak lengkap, atau kuota habis. Salin ulang kunci (D2, D3); periksa tagihan dan batas bulanan. |
| "Kunci salah atau tidak punya izin" (pengenalan suara) | Sama seperti di atas, untuk kunci di E2. |
| "Tersambung, tetapi batas pemakaian tercapai" | Batas per menit atau per hari tercapai (biasanya paket gratis). Selama dibatasi, komputer ini yang mengenali. Untuk rapat sungguhan pakai paket berbayar. |
| "Alamat atau nama model salah" | Klik **Isi** pada paket lagi, atau pilih model dari daftar. |
| "“…” tidak ada di daftar model server ini" | Nama model salah; pilih dari daftar tarik-turun di kolom model. |
| "Ada perubahan yang belum disimpan" | Klik **Simpan** di bagian bawah. |
| Subtitle berjalan tetapi notulen tidak muncul | Periksa kunci Groq (E3) atau batas bulanan Groq (D3). |
| Karyawan melaporkan masalah | Minta file dari **Laporkan masalah**, atau buat sendiri di F3. Log: `group_data\update.log` (pembaruan), `group_data\install.log` (pemasangan). |

Rincian semua pengaturan, hasil uji, dan cara kerja: [IT-GUIDE-id.md](IT-GUIDE-id.md).
