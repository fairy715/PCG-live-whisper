# Edisi grup PCG: arsitektur dan instalasi (untuk IT)

[中文](INSTALL.md) · [English](IT-GUIDE-en.md) · [Bahasa Indonesia](IT-GUIDE-id.md) · [Tiếng Việt](IT-GUIDE-vi.md)

**Panduan bergambar untuk IT** (halaman Pengaturan IT, paket, mengajukan kunci Google dan Groq, langkah demi langkah dengan gambar layar): [PANDUAN-IT-BERGAMBAR-id.md](PANDUAN-IT-BERGAMBAR-id.md) · [PDF](docs/guide/PANDUAN-IT-BERGAMBAR-id.pdf)

<!-- Jika panduan ini diubah, perbarui keempat bahasa (INSTALL.md, IT-GUIDE-en.md, IT-GUIDE-id.md, IT-GUIDE-vi.md). -->

## Arsitektur

```
                         ┌──────────────── Jaringan perusahaan ─────────┐
                         │                                              │
  Komputer karyawan (browser) │ ① Server aplikasi (Linux, tanpa GPU)    │
  ───────────────────    │   ─────────────────────────────              │
  http://server-aplikasi:19781/simple ─→ WebUI (termasuk halaman /simple) │
  unggah rekaman → unduh notulen │ antrean: satu per satu, sisanya menunggu │
                         │   penyimpanan: recordings/, hasil logs/      │
                         │        │ pengenalan suara   │ terjemahan/ringkasan │
                         │        ▼                     ▼              │
                         │   ② Host GPU (Ubuntu + NVIDIA)               │
                         │   ─────────────────────────────              │
                         │   Layanan pengenalan suara GPU (port 8978)   │
                         │   LLM Ollama (port 11434)                    │
                         │     terjemahan gemma4:26b, ringkasan qwen3.8:27b │
                         │        ▲                     ▲              │
  ③ Komputer karyawan yang perlu subtitle langsung ─┘───┘              │
  (dipasang di masing-masing Windows/Mac)                               │
  menangkap suara yang diputar di PC itu → http://localhost:19781/simple │
                         └──────────────────────────────────────────────┘
```

| Peran | Fungsi | Perangkat keras yang disarankan |
|---|---|---|
| ① Server aplikasi | Halaman web, antrean pekerjaan, menyimpan rekaman dan notulen | Linux (Ubuntu 22.04 / Debian 12 ke atas), 2 vCPU, RAM 4 GB, disk sesuai volume rekaman (satu jam m4a sekitar 30–60 MB) |
| ② Host GPU | Pengenalan suara, terjemahan, ringkasan (bagian paling berat) | NVIDIA DGX Spark, atau RTX 4090/5090 (VRAM 24 GB ke atas) + RAM 64 GB; menjalankan pengenalan suara dan LLM sekaligus |
| ③ Komputer karyawan | Hanya yang perlu **subtitle langsung** yang memasang | Windows 10/11 atau Mac; pengenalan suara dan terjemahan dikerjakan ②, jadi PC kantor biasa sudah cukup |

- **Mode lokal dan server internal: suara dan teks tidak keluar dari jaringan perusahaan.** Dengan Open WebUI grup, teks dikirim ke model di belakangnya (pastikan luna/deepseek berada di dalam grup); dengan "Layanan AI eksternal", data keluar perusahaan (lihat "Mode server: tiga cara menghubungkan LLM" di bawah)
- ① dan ② boleh satu mesin, tetapi penulis asli menyarankan dipisah: saat host GPU menjalankan LLM, halaman web dan pengolahan file lebih stabil di mesin lain
- Subtitle langsung harus berjalan di ③ sendiri: yang ditangkap adalah **suara yang diputar di komputer itu** (Teams, Zoom), dan server tidak bisa mendapatkannya

## Sebelum memasang

1. **Jangan gunakan perintah instalasi satu baris dari penulis asli** (`curl … jasoncheng7115 … | bash`, `irm … | iex`): yang terpasang adalah versi asli, tanpa bahasa baru dan halaman sederhana
2. **Jangan memperbarui dengan `./install.sh --upgrade`**: perintah ini mengunduh versi asli dan menimpa edisi grup (edisi grup sudah memblokirnya dan menyarankan git pull)
3. Repositori bisa bersifat privat: mengunduh memerlukan akses GitHub (akun, atau minta administrator membuat deploy key hanya-baca)

## ② Host GPU

1. Pasang driver NVIDIA dan CUDA (`nvidia-smi` menampilkan kartu grafis)
2. Pasang Ollama dan unduh modelnya:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull gemma4:26b       # terjemahan
   ollama pull qwen3.8:27b      # ringkasan, koreksi transkrip
   ```
   Agar bisa dijangkau di LAN: tambahkan `OLLAMA_HOST=0.0.0.0` di pengaturan systemd Ollama, dan buka firewall hanya untuk ① dan subnet komputer karyawan
3. Layanan pengenalan suara GPU **tidak perlu dipasang manual**: di akhir instalasi ① akan ditanya tentang server GPU; masukkan alamat host dan layanan dipasang otomatis lewat SSH

## ① Server aplikasi

```bash
# 1. Unduh edisi grup (sebagai pengguna biasa, bukan root)
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper

# 2. Pasang sebagai server (WebUI berjalan sebagai layanan systemd jt-live-whisper-webui)
bash install.sh --server
```

Selama instalasi:
- `sudo apt` menambahkan paket sistem seperti ffmpeg
- **"Kata sandi admin" dan "kata sandi hanya-baca" dicetak sekali saja: segera catat**
- Di akhir akan ditanya server GPU: masukkan alamat ②, layanan pengenalan suara GPU dipasang lewat SSH
- Server LLM: atur alamat Ollama ② di WebUI (`http://server-aplikasi:19781`, dengan kata sandi admin), atau tulis sebagai `llm_host` di `config.json`

### Halaman pengaturan IT (tanpa mengedit file konfigurasi)

Buka halaman pengaturan IT **di komputer yang ingin diatur** ("Pengaturan IT" di bagian bawah halaman sederhana):

- Komputer karyawan (dipasang dengan penginstal offline): `http://localhost:19781/simple/admin`
- Server aplikasi: `http://server-aplikasi:19781/simple/admin`

1. **Pertama kali**: buka di komputer itu dan buat kata sandi IT (minimal 6 karakter). Setelah itu selalu diminta, juga secara lokal
2. **Mode**: mode lokal (CPU, terjemahan M2M100, tanpa notulen AI) / mode server (server LLM menerjemahkan dan membuat notulen AI; server GPU opsional)
3. **Alamat server**: isi URL server LLM (wajib) dan server GPU (opsional) → klik "Tes koneksi" → model di server ditampilkan untuk dipilih.
   Tanpa server GPU, pengenalan suara tetap di komputer ini (memakai "model pengenalan lokal"); hanya terjemahan dan notulen yang dikirim ke LLM
4. **Kata sandi karyawan**: diminta saat terhubung dari komputer lain (tidak untuk lokal)
5. Klik "Simpan": berlaku saat subtitle atau rekaman berikutnya dimulai; tidak perlu restart

Pengaturan disimpan di `config.json` yang sama (kata sandi berupa hash), dengan format yang sama seperti program asli.

### Pembaruan sekali klik

"Pembaruan" di halaman pengaturan IT:

- **Periksa versi baru** (aktif secara bawaan): jika ada pembaruan kecil baru, karyawan melihat "Versi baru" dan "Perbarui sekarang" di atas halamannya
  - **Nomor versi (mulai 0.9.0)**: sekarang mayor.minor.patch (misalnya `0.9.0`); r39 (`2026.12.9.r39`) adalah versi terakhir berformat "tahun.bulan.hari.rN". **Komputer dengan r38 atau lebih lama tidak mengenali nomor baru dan tidak ditawari 0.9.0 atau yang lebih baru** (dari GitHub maupun folder bersama): perbarui dulu ke [r39](https://github.com/fairy715/PCG-live-whisper/releases/tag/v2026.12.9.r39), atau bagikan pembaruan kecil untuk diklik dua kali (paket tidak berubah, jadi bisa dipasang di r38 dan yang lebih lama); untuk distribusi massal pakai `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`. Komputer dengan r39 tetap diperbarui sekali klik.
- **Siapa yang boleh memperbarui**: karyawan sendiri (bawaan) / hanya IT (perlu kata sandi IT)
- **Sumber pembaruan**:
  1. **Folder bersama perusahaan** (opsional, misalnya `\\fileserver\PCG\update`): taruh `PCG-Update-<versi>.exe` dan file `.sha256` dengan nama yang sama dari halaman rilis di sana. Komputer tanpa internet yang bisa menjangkau jaringan perusahaan juga bisa memperbarui sekali klik
  2. **Halaman rilis GitHub**: dipakai otomatis oleh komputer yang terhubung internet (tidak bisa dipakai jika repositori dijadikan privat; gunakan folder bersama)
- Setelah klik perbarui: unduh (atau salin dari folder bersama) → cocokkan sidik jari file, hapus dan jangan pasang jika tidak cocok → tutup aplikasi → pasang → pemeriksaan mandiri → buka kembali otomatis; halaman yang terbuka dimuat ulang sendiri
  - **Dipasang di latar belakang (mulai versi berikutnya)**: tanpa jendela penginstal dan tanpa kotak pesan. Karyawan hanya melihat aplikasi tertutup sebentar dan halaman menampilkan "Memperbarui"; halaman dimuat ulang sendiri setelah selesai. Jika pembaruan gagal, halaman langsung menampilkan penyebabnya (baris "[錯誤]" yang ditulis ke `update.log` saat pembaruan ini) dan meminta karyawan mengeklik "Laporkan masalah" lalu memberikan filenya ke IT. Komputer dengan versi 0.11.1 atau lebih lama juga diperbarui di latar belakang saat pindah ke versi ini: versi lama menjalankan pembaruan dengan jendela kemajuan, lalu file pembaruan yang baru menjalankan ulang dirinya di latar belakang dan menulis "改在背景安裝" (beralih ke pemasangan latar belakang) di `update.log`
  - **Mulai 0.11.1, pembaruan juga menghapus salinan ganda model suara**: pemasang lengkap sampai 0.11.0 berisi model Whisper yang sama dua kali (`hf_cache\blobs` di folder instalasi adalah salinan tambahan, sekitar 460 MB; aplikasi membaca yang ada di `hf_cache\models--…\snapshots`). Pembaruan kecil dan pemasang lengkap yang baru sama-sama menghapus salinan tambahan itu, lalu menjalankan pemeriksaan mandiri. Hanya dihapus jika pasti salinan ganda (tidak ada pintasan di folder yang menunjuk ke sana dan salinan lainnya berukuran sama); jika tidak, atau jika tidak bisa dihapus, hanya dicatat satu baris di `update.log` dan pembaruan tetap berjalan. Pemasang lengkap juga turun dari 2,0 GB menjadi sekitar 1,6 GB
- Tidak bisa memperbarui saat subtitle langsung atau pemrosesan rekaman berjalan; versi yang memerlukan penginstal lengkap hanya menampilkan "hubungi IT"
- Log: `group_data\update.log`; file unduhan: `group_data\updates\`
- **File sidik jari `.sha256`**: setiap pembaruan kecil memiliki file `.sha256` dengan nama yang sama, berisi sidik jari SHA-256 dari exe tersebut (satu baris, 64 karakter)
  - Folder bersama: taruh `.exe` dan `.sha256` bersamaan; sidik jari dicocokkan sebelum memasang dan pembaruan ditolak jika tidak cocok; tanpa `.sha256` tetap terpasang, tetapi tanpa pemeriksaan
  - GitHub: file ini tidak diperlukan; aplikasi membaca sidik jari aset rilis langsung, dan tidak memasang jika tidak ada
  - Pemeriksaan manual (PowerShell): `Get-FileHash .\PCG-Update-<versi>.exe -Algorithm SHA256`; file utuh jika hash sama dengan isi `.sha256` (huruf besar/kecil tidak berpengaruh)
- **Jendela fitur baru** (pembaruan setelah r19): saat staf membuka halaman, jendela "Ada versi baru" menampilkan fitur baru versi ini, dengan pilihan "Perbarui sekarang" atau "Nanti saja"; "Nanti saja" tetap menampilkan pemberitahuan pembaruan di atas halaman seperti biasa dan jendela tidak muncul lagi sampai halaman dibuka berikutnya. Di folder bersama Anda bisa menaruh juga `PCG-Update-<versi>.whats-new.json` (halaman rilis menyertakan `whats-new.json`; cukup ganti namanya); tanpa file itu hanya nomor versi yang ditampilkan

### Mode server: tiga cara menghubungkan LLM

"Jenis server" di halaman pengaturan IT:

| Jenis | Kapan dipakai | URL | Kunci API |
|---|---|---|---|
| Open WebUI grup | Sekarang (luna, deepseek) | Alamat Open WebUI yang dibuka di browser | Wajib |
| Server internal | Setelah RTX Spark / DGX Spark tersedia, atau Ollama, vLLM sendiri | `host:11434` | Biasanya tidak perlu |
| Gateway AI perusahaan (r37) | Gateway internal yang kompatibel OpenAI seperti LiteLLM; untuk gateway grup pakai "Pengaturan sekali klik" di bagian atas | Alamat gateway sampai `/v1` | Wajib |
| Layanan AI eksternal | OpenAI, DeepSeek, Google Gemini, OpenRouter, Groq, dll. | Klik tombol untuk mengisi base URL | Wajib |

Server GPU (pengenalan suara) terpisah dari LLM; kombinasi apa pun bisa, misalnya LLM di Open WebUI grup dan pengenalan suara di RTX Spark sendiri.
Jika server GPU sudah diisi tetapi sedang tidak bisa dijangkau, pengenalan suara otomatis beralih ke model kecil di komputer karyawan, jadi tidak macet.

#### Open WebUI grup (luna, deepseek)

1. Buat kunci API di Open WebUI: masuk → avatar di kanan atas → Settings → Account → API keys → Create
   (Tidak ada opsi ini: minta administrator AI grup mengizinkan API Keys di "Admin settings → User permissions")
2. Halaman pengaturan IT: mode "Mode server", jenis "Open WebUI grup", isi URL (misalnya `https://ai.domain-perusahaan`), tempel kuncinya
3. Klik "Tes koneksi" dan pilih dari daftar: **terjemahan: luna** (cepat, subtitle langsung tidak tertunda), **notulen: deepseek** (model penalaran, lambat tetapi lengkap)
4. Tanpa server GPU, kosongkan kolom GPU: pengenalan suara berjalan di CPU komputer karyawan (model small)

Catatan: kunci bersifat **pribadi** dan pemakaian dicatat atas nama pemiliknya; disarankan memakai akun khusus. Komputer karyawan harus bisa menjangkau alamat Open WebUI.

#### Server internal (RTX Spark, DGX Spark)

Setelah tersedia, satu mesin bisa menjadi "LLM" sekaligus "pengenalan suara GPU":

- **LLM**: pasang Ollama di Spark, unduh modelnya dan buat bisa dijangkau di LAN (`OLLAMA_HOST=0.0.0.0`). Di halaman pengaturan IT pilih jenis "Server internal" dan isi `IP-Spark:11434`
- **Pengenalan suara GPU**: Spark menjalankan layanan pengenalan suara GPU dari penulis asli (`remote_whisper_server.py`, mendukung DGX Spark aarch64).
  Isi `IP-Spark` dan port `8978` di "Server GPU" pada halaman pengaturan IT
  - DGX Spark (DGX OS / Ubuntu): jalankan `bash install.sh` dari mesin Linux atau Mac; saat ditanya server GPU, isi alamat Spark; layanan dipasang lewat SSH dan diatur berjalan saat boot
  - Laptop RTX Spark (Windows on Arm): layanan pengenalan suara hanya ada untuk Linux dan harus dipasang di WSL2; **uji setelah perangkat tiba**
- Komputer karyawan menjangkau layanan GPU **hanya lewat URL**; tidak perlu dan tidak memakai SSH (layanan berjalan dengan systemd di Spark)
- LLM tanpa pengenalan suara GPU juga bisa: terjemahan dan notulen tetap berjalan

#### Layanan AI eksternal (OpenAI, DeepSeek, Gemini…)

- **Isi rapat keluar dari perusahaan** dan ditagih sesuai pemakaian: pastikan dulu sesuai aturan data perusahaan; gunakan Open WebUI atau server internal untuk rapat rahasia
- Ajukan kunci dengan akun perusahaan dan atur batas pemakaian bulanan di situs layanannya
- Pilih jenis "Layanan AI eksternal" → klik OpenAI / DeepSeek / Google Gemini / OpenRouter / Groq untuk mengisi URL → tempel kunci → Tes koneksi → pilih model
- Layanan lain yang kompatibel dengan OpenAI juga bisa: isi base URL dari dokumentasinya (biasanya diakhiri `/v1`). Azure OpenAI tidak didukung (cara autentikasi berbeda); gunakan OpenRouter atau proxy LiteLLM
- **Sampai r39, memilih Groq sebagai LLM tidak berfungsi (diperbaiki di 0.9.0)**: program memanggil LLM tanpa User-Agent, dan Groq menjawab setiap permintaan seperti itu dengan HTTP 403 (error code: 1010), termasuk "Tes koneksi". Groq sebagai API pengenalan suara tidak terpengaruh

##### Batas pemakaian dan "Subtitle diterjemahkan dengan" (0.9.0)

Layanan luar membatasi pemakaian per menit, dan paket gratis sangat rendah. Blok LLM di halaman pengaturan IT punya pilihan baru, "Subtitle diterjemahkan dengan":

| Pilihan | Terjemahan subtitle dan transkrip | Notulen, catatan langsung, penjelasan AI | Kapan dipilih |
|---|---|---|---|
| LLM (bawaan) | LLM | LLM | Server internal, Open WebUI grup, layanan luar berbayar |
| Model terjemahan di komputer ini | Komputer ini (M2M100, sama seperti mode lokal) | LLM | Paket gratis layanan luar: hanya untuk notulen |

- Dengan "LLM", saat batas pemakaian tercapai (HTTP 429): kalimat subtitle yang diblokir, dan selama waktu tunggu yang diminta server (minimal 2 detik, maksimal 10 menit, 20 detik jika tidak disebutkan), otomatis diterjemahkan di komputer ini, lalu kembali ke LLM. Notulen, catatan langsung, dan penjelasan AI menunggu lalu mengirim ulang (paling banyak 6 kali). Jika komputer ini tidak punya model terjemahan, kalimat yang diblokir tetap tampil "terjemahan gagal"
- Dengan "Model terjemahan di komputer ini": catatan langsung memakai "Model notulen" (atau "Model terjemahan" jika kosong); kolom "Model terjemahan" hanya dipakai penjelasan AI dan koreksi kata yang salah dengar
- Teks tetap dikirim ke LLM (catatan dan notulen), jadi tampilan "ke mana data dikirim" tidak berubah
- Kolom konfigurasi: `pcg_simple.translate_engine` (`local` = komputer ini; kosong = LLM)
- Diuji pada 2026-12-10 dengan server simulasi (termasuk 429); peralihan ke terjemahan lokal belum dicoba di rapat nyata dengan kunci asli

**Memakai Groq GPT OSS 120B gratis hanya untuk notulen**: mode "Mode server" → jenis "Layanan AI eksternal" → klik Groq → tempel kunci → Tes koneksi → "Subtitle diterjemahkan dengan": "Model terjemahan di komputer ini" → "Model notulen": `openai/gpt-oss-120b` ("Model terjemahan" juga diisi `openai/gpt-oss-120b`; **jangan pakai `openai/gpt-oss-20b`**, lihat hasil uji di bawah) → Simpan.

**Hasil uji (2026-12-10, paket gratis Groq, `group/bench_llm.py`, [hasil lengkap dalam bahasa Mandarin](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md))**: GPT OSS 120B menerjemahkan semua 12 kalimat di masing-masing 10 arah, 0,6–0,8 detik per kalimat; setelah diperiksa 6 kalimat jelas salah (misalnya Mandarin→Vietnam mengubah "Rabu depan" menjadi Selasa). Format catatan langsung benar 4 dari 4 kali, dan notulen menemukan semua 9 hal yang disisipkan di transkrip. Paket gratis mengizinkan 8.000 token per menit dan 1.000 permintaan per hari, dan satu kalimat terjemahan memakai sekitar 820 token: sekitar 9 kalimat per menit, tidak cukup untuk subtitle langsung, tetapi cukup untuk notulen (sekitar 6 permintaan per rapat). Kalimat uji ditulis oleh pembuat program, bukan penutur asli.

**GPT OSS 20B tidak disarankan (hari yang sama, set uji yang sama, [hasil lengkap dalam bahasa Mandarin](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md))**: di paket gratis batasnya sama dengan 120B (8.000 token per menit), jadi menggantinya tidak mengurangi risiko dibatasi. 9 kalimat terjemahan jelas salah (120B: 6). Notulen setelah rapat diuji dua kali dan keduanya hanya menemukan 2 dari 9 hal yang ditanam; keputusan dan tindak lanjut kosong sama sekali. Penyebabnya: model menghabiskan seluruh jatah keluarannya untuk berpikir dan tidak menulis jawaban (server melaporkan `finish_reason: length` dengan isi kosong); 2 dari 8 permintaan catatan langsung juga gagal. Sampai r39 program tidak memberi peringatan untuk hal ini: hasilnya hanya notulen yang sangat sedikit isinya. **Mulai 0.9.0 ada peringatan**: notulen diawali "⚠ 這份會議紀錄可能不完整" (notulen ini mungkin tidak lengkap: model tidak menyelesaikan N jawabannya), dan bila catatan langsung gagal dua kali berturut-turut, panel catatan di halaman subtitle menulis "Catatan langsung belum diperbarui selama beberapa menit" (satu kali gagal tidak dilaporkan, karena putaran berikutnya merangkum kalimat-kalimat itu). Jika melihat salah satu peringatan ini, ganti modelnya.

**Model terjemahan di komputer ini jauh lebih buruk daripada model besar (diuji 2026-12-12, kalimat yang sama, [hasil lengkap](docs/bench/mt-local-m2m100-madlad-2026-12-12.md))**: model besar membuat sekitar 6 kesalahan jelas dari 120 kalimat. M2M100 bawaan membuat kesalahan jelas pada sekitar 35 dari 48 kalimat antara bahasa Indonesia/Vietnam dan Mandarin (yield menjadi "suku bunga", cetakan menjadi "cetak/print"), 0,8–1,4 detik per kalimat. Paket MADLAD-400 lebih sedikit salahnya (sekitar 26) tetapi **menambahkan isi yang tidak ada di kalimat asli** pada sekitar 10 dari 48 kalimat, dan tiga kali lebih lambat (2,6–4,4 detik). Pakai "model terjemahan komputer ini" hanya untuk memahami garis besar; untuk rapat penting pakai model besar. Jumlah kesalahan dinilai oleh pengembang, bukan penutur asli. Untuk mengulang: GitHub → Actions → "本機翻譯模型比較".

**Jangan pakai Gemma 26B lewat API Google untuk terjemahan (diuji 2026-12-12, kunci paket gratis, [hasil lengkap](docs/bench/llm-gemma-4-26b-google-2026-12-12.md))**: `gemma-4-26b-a4b-it` adalah model terjemahan bawaan penulis asli (dijalankan di server GPU sendiri dengan mode berpikir dimatikan). Di API Google, dari 120 terjemahan tidak ada yang bisa dipakai (96 mendapat HTTP 503 atau timeout; sisanya berisi proses berpikir model), dan catatan langsung gagal 4 dari 4 kali; hanya notulen setelah rapat yang berhasil (9 hal yang disisipkan semuanya ditemukan, 87 detik). Dengan Google, pakai `gemini-3.5-flash-lite` untuk terjemahan.

**`qwen/qwen3.8-27b` di Groq cocok untuk notulen (diuji 2026-12-12 di paket gratis Groq dengan transkrip yang sama, [hasil lengkap dalam bahasa Mandarin](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md))**: notulen setelah rapat menemukan semua 9 hal yang ditanam dan paling lengkap di antara semua model yang sudah diuji (9 kejadian, 7 tindak lanjut); ini model yang sama dengan yang dipilih penulis asli sebagai model notulen bawaan (`qwen3.8:27b`). Paket gratis membolehkan 7.000 token masukan dan 1.000 token keluaran per menit serta 1.000 permintaan per hari: transkrip 7 menit butuh 132 detik (8 permintaan dibatasi; program menunggu lalu mengirim lagi), jadi rapat satu jam diperkirakan butuh sepuluh menit lebih (belum diukur). **Jangan dipakai untuk menerjemahkan subtitle**: 4 dari 24 kalimat Indonesia↔Mandarin jelas salah (nomor pesanan pembelian menjadi "nomor pesanan penjualan", yield menjadi "tingkat produksi", ada `Keriterjemahan:` di depan terjemahan), dan 1.000 token keluaran per menit tidak cukup. **Sampai 0.10.1, catatan langsung berbahasa Mandarin sebagian keluar dalam aksara Sederhana**: program sejak dulu mengubah aksara Sederhana ke Tradisional di notulen setelah rapat, dan catatan langsung mendapat perubahan yang sama mulai 0.11.0 (catatan berbahasa Mandarin selalu diubah ke aksara Tradisional Taiwan; bahasa lain tidak disentuh); bila "Subtitle diterjemahkan dengan" diatur ke model terjemahan di komputer ini, catatan langsung memakai model notulen, jadi sampai 0.10.1 memilih Qwen di sana akan menampilkan hal ini. Pengaturannya sama seperti paragraf GPT OSS 120B di atas, dengan `qwen/qwen3.8-27b` sebagai model notulen.

**Dengan Google Gemini, pakai `gemini-3.5-flash-lite`: mulai 0.10.1, tombol "Google Gemini" langsung mengisi model terjemahan dan model notulen (sampai 0.10.0 harus diketik sendiri) (diuji 2026-12-12 dengan kunci paket gratis dan kalimat yang sama, [hasil lengkap dalam bahasa Mandarin](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md))**: semua 12 kalimat di masing-masing 10 arah diterjemahkan tanpa dibatasi, 0,5–0,6 detik per kalimat; setelah diperiksa 6 kalimat jelas salah ("yield" menjadi hasil produksi, tingkat pencapaian, atau efisiensi di 3 kalimat; satu kalimat Vietnam→Indonesia kata-katanya menempel tanpa spasi). Cetakan, tanggal, dan nomor pesanan semuanya benar. Pada hari yang sama `gemini-3.1-flash-lite` kehabisan waktu di 5 kalimat; `gemini-3.5-flash`, `gemini-3.8-flash`, dan `gemini-4-hydrogen` butuh 7–17 detik atau lebih per kalimat di paket gratis dan juga kehabisan waktu, terlalu lambat untuk subtitle langsung (paket gratis hanya sekitar 20 permintaan per hari untuk model-model ini, jadi masing-masing hanya diuji 12 kalimat; kecepatan di paket berbayar belum diukur). Jatah gratis Flash-Lite adalah 15 permintaan per menit (pada 2026-12-12 kami terus mengirim sampai ditolak Google, dan pesan penolakannya menyebut angka itu; batas harian tidak diukur, pihak ketiga melaporkan 500). `gemini-3.5-flash` dan `gemini-3.8-flash` bisa dipakai gratis, tetapi pesan penolakan Google menyebut **5 permintaan per menit dan 20 per hari** (pemakaian `gemini-3.5-flash` dihitung atas nama `gemini-3.6-flash`; untuk `gemini-3.8-flash`, 13 dari 16 permintaan hari itu adalah galat server dan tetap dihitung dalam 20 itu): tidak cukup untuk satu rapat, jadi pakai paket berbayar untuk rapat sungguhan; isi yang dikirim lewat paket gratis dapat dipakai Google untuk memperbaiki produknya. **Notulen dan catatan langsung juga diuji**: catatan langsung 4 dari 4 kali formatnya benar (1,0–1,4 detik per kali); notulen setelah rapat dijalankan 5 kali, 9 hal yang ditanam selalu ditemukan, 5–6 detik per notulen. Pada dua kali pertama JSON ringkasannya rusak (sekali tanpa `}` penutup, sekali ada beberapa karakter liar setelah tanda kutip penutup), dan sampai 0.10.0 bagian ringkasan menampilkan `{"summary":"…` apa adanya; mulai 0.10.1 program membacanya dengan benar, dan 3 kali berturut-turut setelah perbaikan hasilnya normal. `gemini-3.5-flash` menulis notulen sedikit lebih lengkap (sekitar satu menit per rapat), jadi di paket berbayar model notulen bisa diganti ke model itu. Google mengembalikan nama model dengan awalan `models/`; mulai 0.10.1 awalan itu dibuang dari daftar (`gemini-3.5-flash-lite` maupun `models/gemini-3.5-flash-lite` sama-sama bisa dipakai).

Kolom konfigurasi (untuk pemecahan masalah): `llm_url`, `llm_api_key`, `llm_api_style` (`openwebui` / `openai` / kosong = internal, dideteksi otomatis), `remote_whisper.host`.

Disarankan juga membatasi IP sumber (hanya subnet perusahaan) di "Pengaturan keamanan" pada WebUI lengkap.

**URL untuk karyawan: `http://server-aplikasi:19781/simple`** (WebUI lengkap ada di `/`, untuk IT)

### Mengajukan kunci API eksternal (Google, Groq)

Paket seperti "Semua di Google" dan "Google + Groq" (bagian berikutnya) memerlukan kunci. Kunci diajukan oleh IT atau penanggung jawab yang ditunjuk perusahaan dengan **akun perusahaan**, bukan akun pribadi (pemakaian dan tagihan tercatat atas nama pemilik akun; jika orangnya keluar, kuncinya ikut hilang). Panduan bergambar: [PANDUAN-IT-BERGAMBAR-id.md](PANDUAN-IT-BERGAMBAR-id.md).

**Periksa dulu sebelum mengajukan**

- **Data apa yang keluar dari perusahaan**: dengan API pengenalan suara Google, **suara** rapat dikirim ke Google; LLM menerima teks subtitle, transkrip, dan isi notulen. Kotak "Ke mana data dikirim" di bagian atas halaman Pengaturan IT menampilkannya, dan halaman karyawan menampilkan peringatan oranye.
- **Apakah aturan data perusahaan mengizinkannya**. Untuk rapat rahasia pakai Open WebUI grup, server GPU milik perusahaan, atau matikan API eksternal.
- **Beda gratis dan berbayar**:
  - Batas paket gratis sangat rendah, tidak cukup untuk satu rapat, hanya untuk uji coba. Hasil uji 2026-12: Google `gemini-3.5-flash-lite` 15 permintaan per menit; `gemini-3.5-transcribe` 3 per menit dan 25 per hari; Groq 1.000 permintaan per hari dan 1.000 token keluaran per menit.
  - Isi yang dikirim lewat paket gratis Google boleh dipakai Google untuk memperbaiki produknya; untuk rapat sungguhan pakai kunci berbayar.
  - Cara Groq memperlakukan data yang dikirim: baca syarat layanan dan kebijakan privasi Groq sebelum mengajukan (dokumen ini tidak memeriksanya).
- **Siapa yang membayar dan berapa batas bulanannya**: keduanya bisa diberi batas pengeluaran bulanan (caranya di bawah).

**Google (Gemini API)**

1. Masuk ke Google AI Studio dengan akun Google perusahaan: <https://aistudio.google.com/apikey>
2. Klik "**Create API key**", beri nama, lalu pilih proyek Google Cloud. Jika belum ada proyek, buat di daftar pilihan yang sama. Saat pertama kali dipakai, AI Studio mungkin sudah membuat satu proyek dan kunci secara otomatis.
3. Salin kuncinya (diawali `AIza`).
4. **Beralih ke berbayar**: di halaman API keys atau Projects, klik "**Set up billing**" di samping proyek, lalu tautkan atau buat akun Cloud Billing dan tambahkan cara pembayaran. Setelah tertaut, peningkatan terjadi otomatis dan biasanya langsung berlaku. Jika diminta mengisi saldo terlebih dahulu, ikuti petunjuk di layar.
5. **Batas bulanan**: halaman "**Spend**" di AI Studio → "**Monthly spend cap**" → "**Edit spend cap**". Perlu peran editor, owner, atau admin di proyek itu. Google menyebut fitur ini eksperimental, dan tagihan tertunda sekitar 10 menit sehingga bisa sedikit terlampaui; atur sedikit di bawah anggaran.
6. Sesuai petunjuk paket, tempel kunci yang sama di dua tempat: "Kunci API" LLM dan kunci API pengenalan suara.

**Groq**

1. Masuk ke <https://console.groq.com> dengan akun perusahaan.
2. Pilih "**API Keys**" → "**Create API Key**" → beri nama, lalu **langsung salin** (diawali `gsk_`; kunci lengkap mungkin tidak bisa dilihat lagi, harus dibuat ulang).
3. **Beralih ke berbayar (Developer)**: Settings → **Billing**, tambahkan cara pembayaran.
4. **Batas bulanan**: Settings → Billing → **Limits**, isi jumlah per bulan (hanya akun berbayar). Pemakaian tercatat dengan jeda sekitar 10–15 menit sehingga bisa sedikit terlampaui. Setelah batas tercapai Groq menolak permintaan berikutnya: notulen tidak dibuat, dan pengenalan suara kembali ke komputer ini.
5. Batas yang berlaku sekarang: <https://console.groq.com/settings/limits>
6. Paket "Google + Groq": tempel kunci Groq di "Pakai LLM lain untuk notulen"; paket "Hanya notulen: Groq": tempel di "Kunci API" LLM.

Nama tombol di atas ditulis pada 2026-12-15 berdasarkan penjelasan tagihan Google ([Billing](https://aistudio.google.com/docs/billing)) dan ringkasan pihak ketiga untuk Groq; langkahnya belum dicoba langsung. Kedua layanan sering mengubah tampilan; yang berlaku adalah penjelasan resminya.

**Menyimpan kunci dengan aman**

- Jangan mengirim kunci lewat email, aplikasi chat, atau Teams, dan jangan menulisnya di dokumen bersama atau GitHub. IT menempelkannya langsung di halaman pengaturan tiap komputer.
- Kunci disimpan di `config.json` komputer itu. Halaman pengaturan hanya menampilkan "sudah diatur", karyawan tidak bisa melihatnya, dan file diagnostik "Laporkan masalah" menyamarkannya.
- Kunci tidak bisa disertakan di dalam penginstal (penginstal bersifat publik), jadi IT menempelkannya sekali di tiap komputer.
- Jika satu kunci dipakai di banyak komputer, pemakaian dan batasnya dihitung bersama untuk seluruh akun. Agar terpisah, ajukan satu kunci per pabrik.
- **Kunci bocor atau penanggung jawab keluar**: hapus kunci itu di AI Studio atau Groq, buat yang baru, lalu tempel ulang di setiap komputer.
- Jika berpindah layanan (host berbeda), halaman pengaturan otomatis mencentang "Hapus kunci API yang tersimpan" sehingga kunci lama tidak dikirim ke layanan baru.

### Paket pengaturan: cara memadukan pengenalan suara, terjemahan, dan notulen (0.11.0)

Pengenalan suara, terjemahan subtitle, dan notulen adalah tiga pekerjaan terpisah dan masing-masing bisa memakai layanan yang berbeda. Halaman pengaturan IT punya kartu baru “**Paket pengaturan**” (di bawah “Pengaturan sekali klik” gateway AI grup) yang memuat lima kombinasi yang sudah diuji di bawah ini; “**Isi**” memasukkan URL dan nama model ke halaman.

- **Kunci tidak pernah diisikan**; tempel sendiri. Jika Anda pindah ke layanan lain (host berbeda) sementara ada kunci yang tersimpan, “Hapus kunci API yang tersimpan” dicentang otomatis: kunci lama tidak dikirim ke layanan baru.
- “Isi” hanya mengisi kolom: jalankan tiap uji sekali, lalu tekan “Simpan” di bawah. Muat ulang halaman untuk membatalkan.
- Gateway AI grup tidak ada di kartu ini (pakai “Pengaturan sekali klik” di atasnya): modelnya belum diuji dengan kalimat yang sama.
- Paket gratis Google dan Groq dibatasi per menit dan per hari sehingga tidak cukup untuk rapat sebenarnya; pakai kunci berbayar (di paket gratis Google boleh memakai isi untuk memperbaiki produknya).

| Paket | Pengenalan suara | Terjemahan subtitle | Notulen, koreksi transkrip, catatan langsung | Data dikirim ke | Kunci | Kapan dipilih |
|---|---|---|---|---|---|---|
| **Semua di Google** | Google `gemini-3.5-transcribe-live` | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Suara dan teks ke Google | 1 | Tidak ada batasan khusus: pengenalan paling akurat, paling sederhana |
| **Google + Groq** | sama | sama | Groq `qwen/qwen3.8-27b` | Suara ke Google; teks ke Google dan Groq | 2 | Ingin notulen paling lengkap |
| **Suara tidak keluar perusahaan** | Komputer ini, atau server GPU / server pengenalan perusahaan | Google `gemini-3.5-flash-lite` | Google `gemini-3.5-flash-lite` | Hanya teks ke Google | 1 | Suara tidak boleh keluar perusahaan |
| **Semua di server GPU milik perusahaan** (susunan penulis asli) | Server GPU perusahaan | Ollama `gemma4:26b` | Ollama `qwen3.8:27b` | Tidak ada yang keluar | tidak perlu | Punya server sekelas DGX Spark |
| **Hanya notulen: Groq + terjemahan di komputer ini** | Komputer ini | Komputer ini (M2M100) | Groq `qwen/qwen3.8-27b` | Hanya teks ke Groq | 1 (kunci gratis bisa) | Uji coba, tanpa anggaran; subtitle hanya garis besar |

Paket kedua memakai “**Pakai LLM lain untuk notulen**”, baru di versi ini (dijelaskan di bawah).

#### Angka hasil uji tiap bagian

Semua diuji dengan dataset publik atau kalimat karangan, tidak pernah dengan rekaman perusahaan; rekaman bersih dan kalimat karangan lebih mudah daripada rapat sebenarnya, jadi angka ini hanya untuk membandingkan.

**Pengenalan suara** (tingkat kesalahan, makin rendah makin baik)

| Model | Mandarin | Indonesia | Vietnam | Hindi | Inggris | Campuran Mandarin-Inggris | Kalimat |
|---|---|---|---|---|---|---|---|
| Google `gemini-3.5-transcribe-live` | **4,6%** | **2,2%** | **4,0%** | **9,9%** | **3,1%** | **15,8%** | 40 per bahasa |
| Whisper large-v3-turbo (40 kalimat yang sama) | 5,6% | 6,6% | 9,3% | 30,7% | 4,5% | 22,7% | 40 per bahasa |
| Whisper large-v3-turbo (perlu kartu grafis) | 5,9% | 6,0% | 9,0% | 31,5% | 4,8% | 18,2% | 200 per bahasa |
| Breeze ASR 25 (MediaTek, perlu kartu grafis) | 5,6% | — | — | — | — | 15,2% | 200 per bahasa |
| Whisper small (bawaan, tanpa kartu grafis) | 9,8% | 14,9% | 20,9% | 57,1% | 6,2% | 25,7% | 200 per bahasa |

Sumber: bagian “Hasil uji: tingkat kesalahan tiap model” dan “Menghubungkan Google” di bawah. Penulis asli juga menyarankan large-v3-turbo.

**Terjemahan subtitle** (12 kalimat yang sama × 10 arah = 120; “kesalahan jelas” dihitung oleh penulis program dengan membaca hasilnya, bukan oleh penutur asli)

| Model | Diterjemahkan | Kesalahan jelas | Per kalimat | Hasil lengkap |
|---|---|---|---|---|
| Google `gemini-3.5-flash-lite` | 120/120 | 6 | 0,5–0,6 dtk | [laporan](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 120/120 | 6 | 0,6–0,8 dtk (sering dibatasi di paket gratis) | [laporan](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| Groq `qwen/qwen3.8-27b` | 24/24 (hanya Indonesia↔Mandarin) | 4 | 0,3–0,4 dtk | [laporan](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| `gemma4:26b` di server sendiri (penulis asli) | tidak kami uji (tidak punya mesinnya) | tidak diuji | median 0,8 dtk (diukur penulis asli di DGX Spark) | `CHANGELOG.md` penulis asli |
| `gemma-4-26b-a4b-it` lewat API Google | **0/120 bisa dipakai** | — | kebanyakan HTTP 503 atau timeout | [laporan](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| M2M100 di komputer ini (bawaan) | 117/120 | sekitar 35 dari 48 kalimat Indonesia/Vietnam↔Mandarin | 0,8–1,4 dtk (tanpa kartu grafis) | [laporan](docs/bench/mt-local-m2m100-madlad-2026-12-12.md) |
| MADLAD-400 3B di komputer ini (paket model) | 113/120 | sekitar 26 dari 48 yang sama, sekitar 10 di antaranya menambah isi yang tidak ada di aslinya | 2,6–4,4 dtk | sama |

**Notulen setelah rapat** (transkrip yang sama: 7 menit, 36 segmen, 9 hal disisipkan)

| Model | Hal ditemukan | Seberapa banyak yang dicatat | Waktu | Hasil lengkap |
|---|---|---|---|---|
| Groq `qwen/qwen3.8-27b` | 9/9 | 9 kejadian, 7 tugas (paling lengkap) | 132 dtk (dibatasi 8 kali di paket gratis) | [laporan](docs/bench/llm-groq-qwen3.8-27b-2026-12-12.md) |
| Google `gemini-3.5-flash-lite` | 9/9 (di kelima percobaan) | 2–5 kejadian, 5–6 tugas | 5–6 dtk | [laporan](docs/bench/llm-gemini-3.5-flash-lite-2026-12-12.md) |
| Groq `openai/gpt-oss-120b` | 9/9 | — | 135 dtk (dibatasi 7 kali di paket gratis) | [laporan](docs/bench/llm-groq-gpt-oss-120b-2026-12-10.md) |
| `gemma-4-26b-a4b-it` lewat API Google | 9/9 | 7 kejadian, 6 tugas | 87 dtk | [laporan](docs/bench/llm-gemma-4-26b-google-2026-12-12.md) |
| Groq `openai/gpt-oss-20b` | **2/9** | keputusan dan tugas kosong | — | [laporan](docs/bench/llm-groq-gpt-oss-20b-2026-12-10.md) |
| `qwen3.8:27b` di server sendiri (penulis asli) | tidak kami uji | bawaan penulis asli: setelah koreksi transkrip 342 segmen, tingkat kesalahan karakter bahasa Inggris turun dari 9,67% ke 9,48% | — | `BENCHMARKS.md` penulis asli |

**Catatan langsung** (Mandarin dan Indonesia, masing-masing 2 putaran): `gemini-3.5-flash-lite` 4/4 format benar, 1,0–1,4 dtk; Groq `qwen/qwen3.8-27b` 4/4, 1,6–4,4 dtk (kadang menulis aksara Mandarin sederhana; program mengubahnya ke tradisional); Groq `openai/gpt-oss-120b` 4/4, 3,4–4,1 dtk; Gemma 26B lewat API Google gagal keempatnya.

**Yang terlihat dari angka**

- **Pengenalan**: `gemini-3.5-transcribe-live` milik Google lebih akurat daripada Whisper large-v3-turbo di keenam bahasa, terutama Indonesia, Vietnam, dan Hindi. Jika suara tidak boleh keluar: di komputer dengan kartu grafis pakai Breeze ASR 25 untuk Mandarin dan large-v3-turbo untuk lainnya; tanpa kartu grafis hanya ada model small bawaan, yang banyak salah di luar Mandarin dan Inggris.
- **Terjemahan**: pakai LLM. `gemini-3.5-flash-lite` cepat dan tidak pernah dibatasi; model terjemahan di komputer ini hanya memberi garis besar (MADLAD-400 juga mengarang isi).
- **Notulen**: Qwen 27B paling lengkap; Flash-Lite jauh lebih cepat tetapi lebih ringkas. Untuk mendapat keduanya pakai “Google + Groq”.
- **Tidak disarankan**: Gemma 26B lewat API Google untuk terjemahan (tidak ada satu kalimat pun yang bisa dipakai); GPT OSS 20B untuk notulen (2 dari 9 hal).
- **Semua tetap di dalam** memerlukan server: `gemma4:26b` butuh sekitar 17 GB dan `qwen3.8:27b` sekitar 18 GB memori; kartu grafis laptop (kebanyakan 4–8 GB) tidak sanggup. Kami tidak punya mesin seperti itu, jadi angka pada baris itu adalah hasil ukur penulis asli.

#### Pakai LLM lain untuk notulen

Di blok “Server” halaman pengaturan IT, di bawah “Model notulen (ringkasan)”, ada kotak centang baru “**Pakai LLM lain untuk notulen**”. Centang, isi jenis, URL, dan kunci server itu, tekan “Uji server ini” (daftar pilihan “Model notulen (ringkasan)” lalu menampilkan model server itu), kemudian tekan “Simpan”.

| Pekerjaan | Dikirim ke | Model |
|---|---|---|
| Terjemahan subtitle dan transkrip | server utama | Model terjemahan |
| Terjemahkan ulang dan jelaskan dengan AI, perbaikan kata yang salah dengar | server utama | Model terjemahan |
| Catatan langsung | server kedua | Model notulen (ringkasan) |
| Notulen setelah rapat, koreksi transkrip rekaman | server kedua | Model notulen (ringkasan) |

- **Tiap server memakai kuncinya sendiri**: kunci server utama tidak pernah dikirim ke server kedua, begitu juga sebaliknya. Jika URL server kedua diganti (host berbeda), kuncinya harus ditempel lagi; yang tersimpan tidak dipakai ulang.
- **Jika server kedua tidak bisa dihubungi**: notulen dan koreksi transkrip kali itu dilewati (tidak dikirim ke server utama, yang kemungkinan besar tidak punya model itu); catatan langsung kembali ke server utama dengan model terjemahan.
- **Tidak berlaku** di mode lokal, atau jika server kedua punya host dan port yang sama dengan server utama (penyimpanan ditolak; hapus centangnya dan cukup isi model lain di “Model notulen (ringkasan)”).
- “Data dikirim ke mana” mencantumkan kedua server; jika salah satunya di luar perusahaan, ditandai keluar perusahaan.
- “Pengaturan sekali klik” gateway AI grup menghapus centang ini (satu gateway sudah cukup).
- Kolom konfigurasi (untuk debug): `sum_llm_url`, `sum_llm_api_style`, `sum_llm_api_key`, `pcg_simple.sum_llm_gateway`.
- **Sejauh mana sudah diverifikasi** (2026-12-12): diuji dengan dua server simulasi untuk memastikan tiap permintaan dikirim ke server yang benar dengan kunci yang benar; halaman pengaturan IT diklik langsung di browser (Mandarin, Inggris, Indonesia, termasuk lebar ponsel); dijalankan dengan kunci asli sebagai “terjemahan Google + notulen Groq”: 36 permintaan semuanya membawa kunci servernya sendiri, 24 dari 24 kalimat diterjemahkan, catatan langsung benar 4 dari 4 kali, 9 hal yang disisipkan semuanya ditemukan di notulen ([hasil lengkap](docs/bench/llm-two-servers-google-groq-2026-12-12.md)). **Belum dicoba di komputer Windows sungguhan dalam rapat sebenarnya.**

## Instalasi offline di komputer karyawan (bisa tanpa internet atau server GPU)

**Lihat [windows/README.md](windows/README.md)**: penginstal tunggal, secara bawaan mode lokal (CPU);
jika nanti ada server GPU, IT cukup mengganti di `/simple/admin`. "③" di bawah adalah cara instalasi lain jika ada internet.

### Pemakaian CPU (saat komputer karyawan mengenali suara secara lokal)

Saat subtitle langsung dan rekaman diproses di CPU komputer karyawan (mode lokal, atau mode server yang hanya terhubung ke server LLM):

- Pengenalan suara + terjemahan lokal bersama-sama memakai sekitar **3/4 inti**, tidak pernah lebih dari jumlah inti fisik (laptop 4 inti: pengenalan 2–3, terjemahan 1), menyisakan ruang untuk Teams dan program lain
- Di Windows prosesnya berjalan dengan prioritas **di bawah normal**: saat CPU sibuk, program di depan didahulukan, sehingga Teams dan mouse tidak tersendat
  - **Otomatis kembali ke normal saat subtitle tertinggal** (r20): jika satu potongan suara belum selesai dikenali lebih dari 6 detik (misalnya video Teams memakai seluruh CPU), prioritas sementara dikembalikan ke normal; subtitle sedikit lebih lambat tetapi tetap muncul. Setelah 30 detik berturut-turut lancar, prioritas diturunkan lagi. Sebelumnya, di laptop 2 inti dengan Teams terbuka subtitle berhenti total dan baru muncul sekaligus setelah Teams ditutup
  - **Laptop hemat daya 2 inti 4 utas** (misalnya i3-10110U): pengenalan suara memakai 2 utas (sebelumnya 1)
- **Memotong ucapan saat jeda** (r21, bawaan subtitle langsung lokal): sebelumnya 5 detik suara terakhir dikenali ulang setiap 3 detik (setiap potongan suara 1,7 kali); sekarang suara dipotong saat pembicara berhenti dan dikenali sekali, dan terjemahan menunggu kalimat selesai. Pada uji dengan 38 detik bahasa Inggris yang sama (Whisper base, 2 utas) CPU pengenalan turun dari 20,9 ke 13,3 detik (37% lebih sedikit), dan subtitle muncul sebagai kalimat utuh, bukan potongan yang berulang. Jika Whisper terjebak mengulang kalimat yang sama, potongan itu dikenali sekali lagi dengan suhu berbeda dan sisa pengulangan disimpan sekali saja. Untuk kembali ke cara lama: variabel lingkungan sistem Windows `PCG_LIVE_SEGMENT=window` (mulai ulang program setelahnya)
- **Model subtitle langsung lokal "Otomatis"** (bawaan mulai r21): komputer 2 inti memakai paket **Whisper base** jika terpasang (jika tidak, small bawaan, dan halaman Pengaturan IT menyarankan memasangnya); komputer dengan paket GPU yang lulus pemeriksaan memakai paket large-v3-turbo atau medium jika terpasang; lainnya memakai small bawaan. Halaman Pengaturan IT menampilkan model yang dipakai komputer ini. Komputer yang sebelumnya menyimpan small tetap memakai small; pilih "Otomatis (disarankan)" lalu simpan untuk beralih
- Komputer lama masih berat, subtitle tertinggal: pasang dulu paket **Whisper base (multibahasa)** di "Model", lalu pilih sebagai "Model subtitle langsung lokal" (lebih cepat, lebih banyak salah). **Aplikasi tidak pernah mengunduh model sendiri** (instalasi offline tidak mengunduh), jadi halaman pengaturan hanya menampilkan model yang ada di komputer ini
- Penyesuaian (variabel lingkungan sistem Windows, lalu buka ulang aplikasi):
  - `PCG_CPU_THREADS=8`: jumlah total thread (misalnya PC desktop kuat yang ingin berjalan penuh)
  - `PCG_NORMAL_PRIORITY=1`: kembali ke prioritas normal

### API pengenalan suara (r24, opsional)

"**API pengenalan suara**" di halaman Pengaturan IT menyerahkan pengenalan suara ke API yang kompatibel dengan OpenAI (`/audio/transcriptions`). Biasanya lebih akurat daripada model kecil di komputer staf, dan laptop tidak perlu menjalankan pengenalan.

| Tujuan | Alamat | Ke mana suara dikirim | Biaya |
|---|---|---|---|
| OpenAI | `https://api.openai.com/v1`, model misalnya `gpt-4o-transcribe`, `gpt-4o-mini-transcribe`, `whisper-1` | **Keluar dari perusahaan** | Ditagih menurut durasi suara sesuai harga resmi OpenAI; setiap komputer yang menampilkan subtitle dihitung sendiri |
| Groq (r26) | `https://api.groq.com/openai/v1`, model `whisper-large-v3-turbo` (bawaan) atau `whisper-large-v3` | **Keluar dari perusahaan** | Ada kuota gratis dengan batas pemakaian (lihat di bawah); dapatkan kunci di [console.groq.com/keys](https://console.groq.com/keys) |
| Layanan pengenalan di dalam perusahaan (RTX Spark, atau server kompatibel OpenAI milik tim lain) | Misalnya `http://10.x.x.x:8000/v1` | Tetap di dalam perusahaan | Tanpa biaya tambahan |

- Isi alamat, model, dan kunci (layanan internal boleh tanpa kunci), lalu tekan "**Uji koneksi**": satu detik senyap dikirim untuk memeriksa alamat, kunci, dan model
- **Layanan eksternal harus memakai https dan kunci**; alamat dengan IP internal atau nama host biasa dianggap internal, dan untuk layanan internal dengan nama domain centang "Ini layanan di dalam perusahaan"
- Jika aktif: setiap kalimat subtitle langsung (potongan yang dipotong saat jeda) dikirim sekali; rekaman dipotong saat jeda menjadi potongan paling lama 25 detik. **Didahulukan daripada server GPU**, dan bahasa Inggris juga dikirim ke API (Moonshine tidak dipakai)
- **Jika API tidak terjangkau, terlalu lama, atau kuncinya salah**: potongan itu dikenali di komputer ini, sehingga subtitle tidak berhenti; setelah 3 kali gagal berturut-turut API dijeda 2 menit, dan 10 menit jika kunci atau model salah
- Istilah glosarium dikirim sebagai petunjuk (`prompt`), dan ejaan salah dengar tetap dikembalikan
- Jika suara keluar dari perusahaan, pemberitahuan oranye tampil di halaman Pengaturan IT dan di bagian atas halaman staf. Matikan untuk rapat rahasia atau gunakan layanan internal
- Kunci disimpan di `config.json` komputer ini (`pcg_simple.asr_api_key`) dan disamarkan di file diagnostik; variabel lingkungan sistem Windows `PCG_ASR_API=off` mematikan API untuk sementara
- Mode "Saya juga berbicara" (dua arah) tetap mengirim suara yang tumpang-tindih setiap 3 detik, sekitar 1,7 kali pemakaian satu arah
- **Groq (r26)**: tekan "Groq (kuota gratis)" di halaman pengaturan untuk mengisi alamat dan model, tempel kunci, lalu tekan "Uji koneksi". Pengenalan memakai Whisper large-v3, lebih akurat daripada model small bawaan; program tetap mengirim ke API lebih dulu dan kembali ke komputer ini bila API tidak bisa dipakai
  - **Kuota gratis punya batas, dipakai bersama oleh satu akun.** Angka dari situs pihak ketiga (Groq bisa mengubahnya kapan saja; periksa [halaman batas di konsol Groq](https://console.groq.com/settings/limits)): sekitar 20 permintaan per menit, sekitar 2.000 permintaan per hari, sekitar 7.200 detik suara per jam, dan sekitar 28.800 detik (8 jam) per hari
  - Dalam praktik: satu komputer pada "Hanya baca subtitle" (satu permintaan per kalimat) membuat sekitar 8–15 permintaan per menit, jadi kira-kira 2–4 jam per hari; beberapa komputer dengan satu kunci pada waktu yang sama, atau "Saya juga berbicara" (satu permintaan tiap 3 detik, tepat 20 per menit), cepat mencapai batas
  - **Saat batas tercapai (HTTP 429)**: potongan itu langsung dikenali di komputer ini, dan API dijeda selama waktu yang diminta Groq (minimal 15 detik, maksimal 10 menit, 60 detik jika tidak disebutkan), lalu dipakai lagi secara otomatis; subtitle tidak berhenti, hanya akurasinya kembali ke model lokal selama itu. "Uji koneksi" menampilkan "Tersambung, tetapi batas pemakaian tercapai"
  - Kunci tidak bisa disertakan di dalam penginstal (penginstal bersifat publik), jadi IT mengisinya sekali di tiap komputer; untuk pemakaian besar, gunakan layanan berbayar atau layanan pengenalan di dalam perusahaan
  - Diuji pada 2026-11-18 dengan server simulasi (termasuk 429); belum diuji dengan kunci Groq asli
- Diuji pada 2026-11-18 dengan server API tiruan; belum diuji dengan kunci OpenAI asli, jadi tekan "Uji koneksi" saat pertama kali mengatur

#### Menghubungkan Google (Gemini API, 0.10.0)

Halaman pengaturan IT → "API pengenalan suara" → tekan "**Google**": alamat menjadi `https://generativelanguage.googleapis.com/v1beta`; tempel kunci dari [Google AI Studio](https://aistudio.google.com/apikey) lalu tekan "Uji koneksi". API Google tidak kompatibel dengan OpenAI, jadi program menghubunginya secara terpisah (`group/asr_google.py`); hal lain (pemotongan, kembali ke komputer ini saat gagal, jeda saat batas pemakaian) sama seperti di atas.

| Model | Apa itu | Yang perlu diketahui |
|---|---|---|
| `gemini-3.5-transcribe` | Khusus pengenalan suara | Satu permintaan untuk tiap potongan suara. Paket gratis hanya 25 permintaan per hari, jadi belum selesai diukur |
| `gemini-3.5-live-translate-preview`, `gemini-4-live-translate` | Penerjemah lisan langsung (suara masuk, suara terjemahan keluar) | Bisa dipakai untuk pengenalan: program hanya mengambil "apa yang didengarnya". **Tetapi untuk tiap potongan ia juga membuat suara terjemahan dan tetap ditagih** (bagian termahalnya, yang tidak kita pakai), dan tiap potongan membuka koneksi sendiri sehingga lebih lambat. Versi 3.5 kini digolongkan Google sebagai model lama; penggantinya `gemini-4-live-translate` |
| `gemini-3.5-transcribe-live` (bawaan, disarankan) | Transkripsi langsung | Satu koneksi per potongan. Satu-satunya dari keempat model yang selesai diukur; lebih akurat daripada Whisper large-v3-turbo (tabel di bawah); model yang diisi saat menekan "Google" sejak 2026-12-11 |

- **Suara dikirim ke Google**: selalu ditandai "keluar dari perusahaan" (walaupun "Ini layanan di dalam perusahaan" dicentang). Pada kuota gratis Google boleh memakai kiriman Anda untuk memperbaiki produknya; pakai kunci berbayar untuk rapat sungguhan dan jangan dipakai untuk rapat rahasia.
- Permintaan membawa `store=false` (meminta Google tidak menyimpan potongan itu sebagai catatan yang bisa diambil lagi); kunci ditaruh di header, tidak di alamat.
- Petunjuk bahasa dan istilah glosarium ikut dikirim; kalau Google menolak kolom itu, program membuangnya lalu mengirim ulang (dan tidak mengirimnya lagi).
- Subtitle tetap diterjemahkan oleh mesin terjemahan yang biasa; terjemahan dari model penerjemah lisan tidak dipakai.
- **Sejauh mana sudah diverifikasi** (2026-12-10): keempat model sudah dijalankan dengan kunci Google yang asli (paket gratis) di mesin GitHub dan mengembalikan teks; `gemini-3.5-transcribe` hanya mendapat beberapa kalimat (paket gratis hanya 25 permintaan per hari), tiga model lainnya masing-masing 240 kalimat (tabel di bawah). **Belum pernah dipakai rapat di PC Windows dengan kunci asli**; tombol "Uji koneksi" baru dicoba ke Google dengan kunci palsu (untuk memastikan pesan kesalahannya benar). Tekan "Uji koneksi" saat pertama kali mengatur.
- **Kunci paket gratis tidak bisa dipakai untuk rapat**: batas yang dilaporkan Google untuk `gemini-3.5-transcribe` adalah 3 permintaan per menit dan 25 per hari (pesan yang terlihat pada 2026-12-10); rapat mengirim satu potongan suara setiap beberapa detik. Tingkatkan kunci ke paket berbayar di Google AI Studio.
- **Membandingkan dengan Whisper**: GitHub → Actions → "語音辨識模型比較" (perbandingan model pengenalan suara), isi `models` dengan `whisper-large-v3-turbo,google-transcribe,google-transcribe-live,google-live-translate-4`. Tambahkan dulu secret `LLM_BENCH_KEY_GEMINI` (kunci Google) di Settings → Secrets and variables → Actions; yang dikirim hanya kalimat dari dataset publik.

**Hasil uji: Google dibanding Whisper large-v3-turbo** (2026-12-10, 40 kalimat per bahasa, kalimat yang sama untuk semua model; tingkat kesalahan makin rendah makin baik)

| Model | Mandarin | Indonesia | Vietnam | Hindi | Inggris | Campuran Mandarin-Inggris | Waktu untuk potongan 10 detik |
|---|---|---|---|---|---|---|---|
| Whisper large-v3-turbo (paket model lokal) | 5.6% | 6.6% | 9.3% | 30.7% | 4.5% | 22.7% | sekitar 10 detik tanpa GPU |
| `gemini-3.5-transcribe-live` | **4.6%** | **2.2%** | **4.0%** | **9.9%** | **3.1%** | **15.8%** | sekitar 3–4 detik |
| `gemini-4-live-translate` | 11.0% | 4.9% | 7.1% | 16.7% | 10.8% | 40.1% | sekitar 7 detik |
| `gemini-3.5-live-translate-preview` | 16.2% | 13.4% | 23.8% | 32.4% | 15.8% | 28.9% | sekitar 7 detik |
| `gemini-3.5-transcribe` | belum selesai diukur | | | | | | sekitar 1 detik |

- **Model transkripsi Google (`gemini-3.5-transcribe-live`) lebih akurat daripada Whisper large-v3-turbo di keenam kolom**, paling jauh di Hindi (9,9% lawan 30,7%).
- **Model penerjemah lisan tidak sepadan untuk pengenalan suara**: `gemini-4-live-translate` lebih akurat daripada Whisper untuk bahasa Indonesia, Vietnam, dan Hindi, tetapi lebih buruk untuk Mandarin, Inggris, dan campuran; versi 3.5 hampir selalu lebih buruk. Model penerjemah lisan tidak bisa diberi tahu bahasa yang sedang diucapkan, jadi kadang salah mengenali bahasa (kata Vietnam muncul di kalimat Mandarin); model ini juga menahan beberapa kata terakhir sambil menunggu ucapan berikutnya, sehingga program menambahkan 2 detik hening setelah setiap potongan.
- `gemini-3.5-transcribe` hanya mengembalikan beberapa kalimat pertama: 1 karakter salah dari 3 kalimat Mandarin, 3 kata salah dari 3 kalimat Inggris — terlalu sedikit untuk disebut tingkat kesalahan.
- Baris `gemini-3.5-transcribe-live` diukur ulang pada 2026-12-11 dengan program yang sekarang (2 detik hening ditambahkan setelah setiap potongan). Dengan 0,8 detik, teks final untuk kalimat percakapan pendek sering tidak datang (program menunggu 6 detik lalu memakai teks sementara, sekitar 8 detik per potongan); dengan 2 detik, tingkat kesalahan campuran turun dari 18,5% menjadi 15,8% dan satu potongan butuh sekitar 2–3 detik; bahasa lain kurang lebih sama.
- Untuk 2 dari 240 kalimat, Google tidak menjawab (balasannya "permintaan sedang tinggi, coba lagi nanti" dan "layanan tidak tersedia"); 2 kalimat itu tidak dihitung dalam tingkat kesalahan. Saat rapat, potongan seperti itu dikenali oleh model lokal.
- Datanya adalah kalimat yang dibacakan (FLEURS) dan rekaman percakapan (ASCEND), bukan rekaman rapat perusahaan; dengan 40 kalimat angkanya bisa meleset beberapa poin.

### Glosarium (nama dan istilah, r23)

Nama perusahaan, lokasi pabrik, nama sistem, dan nama orang sering salah dengar atau salah terjemah oleh model umum. Setelah "**Glosarium**" di halaman Pengaturan IT diisi:

| Tahap | Yang dilakukan | Berlaku di mana |
|---|---|---|
| Pengenalan suara | Istilah glosarium diberikan ke Whisper sebagai petunjuk, sehingga bunyi yang mirip lebih memilih istilah ini | Bahasa Mandarin, Indonesia, Vietnam, dll. yang dikenali di komputer staf (Whisper). Subtitle bahasa Inggris (Moonshine) dan pengenalan di server GPU tidak memakai petunjuk |
| Setelah pengenalan | Ejaan yang didaftarkan sebagai "sering salah dengar" dikembalikan ke istilah yang benar | Semua (termasuk subtitle bahasa Inggris dan server GPU) |
| Terjemahan | Mode server: model besar diminta memakai terjemahan yang ditentukan dan membiarkan istilah tanpa terjemahan apa adanya. Mode lokal (M2M100): istilah diganti dengan terjemahan yang ditentukan sebelum diterjemahkan | Paling andal di mode server; di mode lokal biasanya berhasil, tidak dijamin |

Format: satu istilah per baris. Setelah "`=`" terjemahan yang diwajibkan (opsional), setelah "`|`" ejaan yang sering salah dengar; menempel dari Excel juga bisa (tiga kolom: istilah, terjemahan, ejaan salah dengar).

```
寶成 | 寶城 | 保成 = Pou Chen
MES
Sukabumi | Suka Bumi
# baris yang diawali # adalah komentar
```

- Berlaku mulai subtitle atau rekaman **berikutnya** setelah disimpan; maksimal 500 istilah dan 20000 karakter. Hanya 60 istilah pertama yang diberikan ke Whisper sebagai petunjuk (lebih banyak justru memperburuk), jadi **taruh istilah penting di depan**
- **Dipakai semua komputer**: taruh `glossary.txt` (UTF-8) dengan format yang sama di folder bersama perusahaan yang diatur di "Pembaruan"; setiap komputer membacanya saat subtitle atau rekaman dimulai, dan memakai salinan terakhir jika folder tidak terjangkau. Untuk istilah yang sama, isian di komputer ini didahulukan
- Istilah bahasa Inggris 3 huruf atau kurang (misalnya ME) harus sama persis huruf besar/kecilnya, agar "me" biasa tidak dianggap istilah
- Petunjuk hanya menaikkan peluang, bukan jaminan: untuk istilah yang masih salah dengar, menambahkan ejaan salahnya setelah "`|`" adalah cara paling pasti
- Glosarium disimpan di `config.json` komputer ini (`pcg_simple.glossary`) dan ikut dalam file diagnostik "Laporkan masalah"

### Manajemen model (paket model, mulai r15)

Penginstal utama hanya berisi yang dasar (Whisper small, M2M100, Moonshine untuk bahasa Inggris); model lain dibuat sebagai **paket model**, dipasang di "Model" pada halaman pengaturan IT:

| Paket model | Kegunaan | Ukuran | Lisensi |
|---|---|---|---|
| PhoWhisper small / medium | Pengenalan suara bahasa Vietnam | sekitar 240 / 740 MB | BSD-3-Clause |
| Whisper small bahasa Indonesia (maleo-ai) | Pengenalan suara bahasa Indonesia | sekitar 240 MB | Apache-2.0 |
| Whisper medium bahasa Indonesia (cahya) | Pengenalan suara bahasa Indonesia | sekitar 740 MB | Apache-2.0 |
| Whisper small / medium bahasa Hindi (vasista22) | Pengenalan suara bahasa Hindi | sekitar 240 / 740 MB | Apache-2.0 |
| Breeze ASR 25 (MediaTek Research, r25) | Pengenalan suara Mandarin Taiwan dan campuran Mandarin-Inggris; ukuran large-v2, perlu kartu NVIDIA untuk subtitle langsung | sekitar 1,5 GB | Apache-2.0 |
| Whisper base / medium / large-v3-turbo (multibahasa, OpenAI) | "Model pengenalan lokal" untuk semua bahasa (termasuk Mandarin), juga dipakai untuk dua arah dan mode kelas | sekitar 80 / 740 / 800 MB | Apache-2.0 (base, medium) / MIT (large-v3-turbo) |
| MADLAD-400 3B | Terjemahan lokal (lebih lambat; dalam uji terjemahan ada tambahan isi, bandingkan dulu sebelum mengganti) | sekitar 2,8 GB | Apache-2.0 |

**Rekomendasi otomatis saat halaman dibuka** (r25): berdasarkan komputer ini dan "bahasa lawan bicara" yang terakhir dipilih staf, program merekomendasikan satu paket model yang belum terpasang, satu per satu: akselerasi GPU + Mandarin → Breeze ASR 25; Vietnam / Indonesia / Hindi → paket untuk bahasa itu (medium jika ada akselerasi GPU, small jika tidak; mulai r39 paket bahasa Indonesia tidak lagi direkomendasikan, lihat hasil uji di bawah: tanpa kartu grafis paket small tidak lebih akurat daripada model bawaan, dan dengan kartu grafis large-v3-turbo lebih akurat); ada akselerasi GPU dan belum ada model multibahasa besar → large-v3-turbo; komputer 2 inti → base. Staf bisa menekan "Pasang" (paket langsung ditetapkan untuk bahasa itu), "Nanti saja" (paket ini diingatkan lagi setelah 7 hari), atau "Jangan ingatkan lagi". Jika "siapa yang boleh memperbarui" hanya IT, jendela hanya meminta staf menghubungi IT. Rekomendasi terkait perangkat keras tidak ditampilkan jika IT sudah menetapkan "model subtitle langsung lokal". Tidak ada rekomendasi jika daftar tidak terbaca (tanpa internet dan tidak ada `catalog.json` di folder bersama) atau ruang disk kurang.

Bahasa Indonesia small memakai maleo-ai/whisper-small-id (Apache-2.0); cahya/whisper-small-id hanya bertanda "cc", sehingga pemakaian komersial tidak bisa dipastikan dan otomatis dilewati saat pembuatan paket.

#### Paket yang perlu dipasang (saran)

**Hanya di komputer yang membutuhkan**: misalnya komputer karyawan Taiwan yang sering rapat dengan rekan Indonesia dipasangi paket bahasa Indonesia. Komputer milik karyawan asing (memilih "Mandarin → bahasa saya") mendengar bahasa Mandarin dan **tidak perlu** paket bahasa.

| Bahasa | Subtitle langsung (laptop biasa, CPU) | Subtitle langsung (kartu NVIDIA + paket GPU) | Rekaman |
|---|---|---|---|
| Vietnam | PhoWhisper small | PhoWhisper medium | PhoWhisper medium |
| Indonesia | Tetap pakai model bawaan (hasil uji paket small tidak lebih baik, r39) | Whisper large-v3-turbo (hasil uji lebih akurat daripada paket medium bahasa Indonesia, r39) | Whisper large-v3-turbo; tanpa kartu grafis pakai Whisper medium bahasa Indonesia (cahya, lebih cepat) |
| Hindi | Whisper small bahasa Hindi | Whisper medium bahasa Hindi | Whisper medium bahasa Hindi |
| Terjemahan lokal | Tetap M2M100 bawaan | Tetap M2M100 bawaan | Sementara tetap M2M100; putuskan MADLAD-400 setelah dibandingkan |

- small sekitar 240 MB, medium sekitar 740 MB; keduanya untuk satu bahasa sekitar 1 GB
- medium 2–4 kali lebih lambat dari small di CPU: pakai small untuk subtitle langsung di laptop biasa (model bawaan untuk bahasa Indonesia), medium untuk rekaman
- Uji pengenalan saat pembuatan paket (suara sintetis): PhoWhisper medium dan Indonesia small benar seluruhnya; PhoWhisper small dan Indonesia medium masing-masing salah satu kata. Uji dengan rekaman nyata
- Dalam mode server dengan server GPU, pengenalan suara dilakukan di server dan paket di komputer karyawan tidak dipakai

#### Hasil uji: tingkat kesalahan tiap model (dataset publik, 2026-12-09)

Saran di atas didukung hasil uji: setiap model dijalankan sekali pada dataset suara publik lalu dibandingkan dengan teks acuan. 200 kalimat per bahasa (tabel sampai r38 diukur pada 2026-11-19 dengan 50 kalimat; untuk versi ini semuanya diukur ulang); tingkat kesalahan = karakter (Mandarin) atau kata (bahasa lain) yang salah ÷ jumlah karakter/kata pada teks acuan, **makin rendah makin baik**.

| Model | Mandarin | Indonesia | Vietnam | Hindi | Inggris | Campuran Mandarin-Inggris | Waktu proses ÷ panjang suara |
|---|---|---|---|---|---|---|---|
| Whisper base (paket) | 17,0% | 31,7% | 41,4% | 106,5% | 9,7% | 36,8% | 0,1 |
| **Whisper small (bawaan installer)** | 9,8% | 14,9% | 20,9% | 57,1% | 6,2% | 25,7% | 0,3 |
| Paket small khusus bahasa itu | — | 14,3% | 12,5% | 16,9% | — | — | 0,2 (Hindi 0,4) |
| Whisper medium (paket) | 5,9% | 8,6% | 12,6% | 39,4% | 4,7% | 23,9% | 1,1 |
| Paket medium khusus bahasa itu | — | 8,0% | 10,2% | 13,2% | — | — | 0,5–0,8 (Hindi 1,5) |
| Whisper large-v3-turbo (paket) | 5,9% | 6,0% | 9,0% | 31,5% | 4,8% | 18,2% | 1,2 |
| Breeze ASR 25 (paket) | 5,6% | — | — | — | — | 15,2% | 1,4 |

- "Khusus bahasa itu": PhoWhisper untuk bahasa Vietnam, maleo-ai (small) / cahya (medium) untuk bahasa Indonesia, vasista22 untuk bahasa Hindi.
- Kolom terakhir diukur pada mesin 4 inti **tanpa kartu grafis**: 0,2 berarti suara 10 detik diproses dalam 2 detik; mendekati atau di atas 1 tidak bisa mengikuti subtitle langsung dan memerlukan kartu NVIDIA dengan paket GPU. Anggap kolom ini sebagai perkiraan kasar: kecepatan mesin GitHub berbeda setiap kali dijalankan, dan model yang sama bisa berbeda 0,1–0,3 di antara dua pengukuran.

**Yang terlihat dari angka ini**

- **Model small bawaan adalah titik lemahnya**: kecuali bahasa Inggris, menggantinya mengurangi kesalahan 40% sampai lebih dari separuh; paling jelas pada bahasa Hindi (57,1% → 13,2%).
- **Bahasa Vietnam dan Hindi bisa membaik tanpa kartu grafis**: paket small keduanya berjalan hampir secepat model bawaan dan menurunkan tingkat kesalahan dari 20,9% / 57,1% menjadi 12,5% / 16,9%. Untuk komputer yang sering mendengarkan kedua bahasa ini, inilah langkah paling murah.
- **Paket bahasa Indonesia tidak sepadan untuk dipasang**: paket small tidak lebih akurat daripada model bawaan (14,3% vs 14,9%, selisih 23 kata dari 3902; dengan 50 kalimat hasilnya terlihat jauh lebih baik, yaitu 9,2%), dan paket medium (8,0%) kalah dari large-v3-turbo yang umum (6,0%). Karena itu mulai r39 program tidak lagi merekomendasikan paket bahasa Indonesia: komputer tanpa kartu grafis tetap memakai model bawaan, komputer dengan kartu grafis memakai large-v3-turbo. Untuk rekaman bahasa Indonesia di komputer tanpa kartu grafis, paket medium tetap jauh lebih akurat daripada model bawaan dan lebih cepat daripada large-v3-turbo (waktu prosesnya sekitar setengah panjang suara).
- **Bahasa Mandarin tidak punya pilihan murah**: model bawaan 9,8%; yang jelas lebih baik adalah medium (5,9%), large-v3-turbo (5,9%), dan Breeze ASR 25 (5,6%), dan ketiganya berada di batas atau melewati batas subtitle langsung pada komputer biasa, jadi perlu kartu grafis.
- **Komputer dengan kartu grafis**: Breeze ASR 25 untuk bahasa Mandarin dan campuran Mandarin-Inggris; bahasa Hindi harus memakai paket medium khususnya (13,2%; large-v3-turbo 31,5%); large-v3-turbo untuk bahasa Indonesia (6,0%); untuk bahasa Vietnam large-v3-turbo (9,0%) dan PhoWhisper medium (10,2%) hampir sama, jadi boleh pilih salah satu. Kalau hanya ingin satu model umum, pakai large-v3-turbo: kecuali untuk bahasa Hindi, model ini paling akurat atau mendekati yang paling akurat.
- **Breeze dan large-v3-turbo tidak bisa dibedakan pada bahasa Mandarin murni** (5,6% vs 5,9%, selisih 21 karakter dari 7055); selisih pada campuran Mandarin-Inggris lebih jelas (15,2% vs 18,2%).

**Batasan (angka ini tidak bisa langsung dipakai untuk rapat sebenarnya)**

- Datanya rekaman bacaan yang bersih; rapat sebenarnya memiliki mikrofon yang jauh, orang berbicara bersamaan, dan logat, sehingga tingkat kesalahannya lebih tinggi daripada tabel. Urutan antarmodel tetap bisa dijadikan acuan.
- Data bahasa Mandarin berasal dari Tiongkok daratan, bukan logat Taiwan; keunggulan Breeze ASR 25 pada bahasa Mandarin Taiwan mungkin terlihat lebih kecil daripada sebenarnya.
- 200 kalimat per bahasa: selisih sekitar satu poin persen belum tentu berarti benar-benar berbeda. Dengan kalimat yang lebih sedikit, kesimpulannya makin tidak pasti: paket small bahasa Indonesia terukur 9,2% dengan 50 kalimat dan 14,3% dengan 200 kalimat.
- Bahasa Hindi dengan base melebihi 100%, artinya model mengeluarkan banyak kata salah tambahan; penyebabnya belum diperiksa per kalimat.
- Kalau rapat sebenarnya jauh lebih buruk daripada tabel ini, penyebabnya biasanya suara (mikrofon terlalu jauh, gema ruangan); mengganti model atau kartu grafis tidak membantu untuk hal itu.

**Data dan menjalankan ulang**: bahasa Mandarin, Indonesia, Vietnam, Hindi, dan Inggris memakai [FLEURS](https://huggingface.co/datasets/google/fleurs) (Google, CC-BY 4.0), campuran Mandarin-Inggris memakai [ASCEND](https://huggingface.co/datasets/CAiRE/ASCEND) (CAiRE, CC-BY-SA 4.0); tidak ada rekaman perusahaan yang dipakai. Skripnya `group/bench_asr.py`; jalankan ulang di GitHub lewat Actions → "語音辨識模型比較" → Run workflow (bahasa, jumlah kalimat, dan model bisa dipilih). Dengan 200 kalimat, semua model tidak selesai dalam satu kali jalan (batasnya 350 menit per jalan), jadi kali ini dibagi menjadi 5 kali jalan; yang paling lama sekitar 3 jam 53 menit. Hasil kali ini: catatan eksekusi [1](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279144568), [2](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279173077), [3](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279185833), [4](https://github.com/fairy715/PCG-live-whisper/actions/runs/48279200559), [5](https://github.com/fairy715/PCG-live-whisper/actions/runs/48282054796).

#### Menurut spesifikasi komputer (laptop baru)

Periksa dulu apakah ada kartu grafis NVIDIA (Task Manager → "Performance" → GPU):

| Komputer | Model pengenalan lokal (Mandarin, dua arah, mode kelas) | Subtitle langsung bahasa asing | Rekaman |
|---|---|---|---|
| **Dengan kartu NVIDIA** (RTX 4050/4060/5050/5060 dll.) | Pasang paket GPU, lalu Whisper medium atau large-v3-turbo (multibahasa) dan pilih | medium untuk setiap bahasa | medium untuk setiap bahasa; large-v3-turbo untuk Mandarin |
| **Laptop baru 2025–2026** (Core Ultra, Ryzen AI; RAM 16 GB, 8 inti ke atas) | small bawaan; coba Whisper medium (multibahasa), kembali ke small jika subtitle tertinggal | small untuk setiap bahasa (coba medium) | medium untuk setiap bahasa |
| **Laptop biasa atau lama** (RAM 8 GB, 4 inti) | small bawaan; jika tertinggal, Whisper base (multibahasa) | small untuk setiap bahasa | medium untuk setiap bahasa (lebih lama) |

- "Chip AI (NPU)" yang diiklankan di laptop baru tidak dipakai: pengenalan suara hanya memakai CPU atau kartu NVIDIA
- Disarankan RAM 16 GB ke atas: dengan Teams, browser, dan model medium terbuka, 8 GB akan sesak

#### Langkah pemasangan (sekali di setiap komputer yang membutuhkan)

1. Perbarui komputer itu ke **r15 atau lebih baru** (versi ada di bagian bawah halaman; jika lebih lama, klik "Periksa pembaruan")
2. Di komputer itu buka `http://localhost:19781/simple/admin` dan masukkan kata sandi IT (paket hanya bisa dipasang di komputer itu sendiri)
3. Gulir ke "**Model (paket model)**" → "Tersedia", klik "Pasang" untuk paket yang diinginkan dan tunggu bilah kemajuan selesai (paket small sekitar 1–3 menit, tergantung jaringan)
4. Di "**Model untuk setiap bahasa**", pilih "Subtitle langsung" dan "Rekaman" sesuai tabel di atas, lalu klik "**Terapkan pengaturan model**"
5. Mulai satu subtitle langsung "lawan bicara berbahasa …" untuk memeriksa: jika teks muncul dengan normal, selesai
6. Tidak diperlukan lagi: klik "Hapus" di "Terpasang di komputer ini"; bahasa yang memakainya kembali ke model bawaan

Banyak komputer: IT terlebih dulu menaruh `catalog.json` dan file `*.zip` yang diperlukan dari [halaman rilis](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs) di folder bersama perusahaan (folder yang diisi di "Pembaruan"); setiap komputer menyalin dari jaringan perusahaan, lebih cepat daripada mengunduh dari GitHub setiap kali.

Catatan: halaman pengaturan IT tersedia dalam bahasa Indonesia: pilih **Bahasa Indonesia** di kanan atas. Nama tombol di panduan ini mengikuti versi bahasa Indonesia.

#### Rincian

- **Sumber**: [halaman rilis model-packs](https://github.com/fairy715/PCG-live-whisper/releases/tag/model-packs) di GitHub; komputer tanpa internet: IT menaruh `catalog.json` dan file paket dari halaman itu di folder bersama yang diisi di "Pembaruan" (atau subfolder `models`-nya)
- **Pemasangan**: hanya di komputer itu (perlu kata sandi IT); SHA-256 setiap file dicocokkan dan tidak ada yang dipasang jika tidak cocok; paket ditaruh di `models\packs\<id>`
- **Penetapan**: di "Model untuk setiap bahasa", pilih model untuk subtitle langsung dan rekaman, klik "Terapkan pengaturan model"; berlaku saat subtitle atau rekaman berikutnya dimulai
  - Hanya dipakai untuk subtitle langsung dan rekaman **satu arah** dalam bahasa itu ("lawan bicara berbahasa …"); dua arah (sisi mikrofon berbahasa Mandarin) dan mode kelas tetap memakai model multibahasa bawaan
  - Jika MADLAD-400 dipilih untuk terjemahan lokal, semua terjemahan di mode lokal memakainya (beberapa detik per kalimat; subtitle langsung di komputer lama akan tertinggal, jadi coba dulu untuk rekaman)
- **Hapus**: bahasa yang memakainya otomatis kembali ke model bawaan
- Cara paket dibuat: `.github/workflows/model-packs.yml` (unduh dari Hugging Face, ubah ke CTranslate2 int8, hanya menerima lisensi yang mengizinkan pemakaian komersial, uji pengenalan/terjemahan, pasang sekali sebelum dirilis)

### Subtitle langsung bahasa Inggris (Moonshine)

- Saat "lawan bicara berbahasa Inggris" dikenali di komputer karyawan, dipakai **Moonshine medium** (khusus bahasa Inggris, lisensi MIT, sekitar 250 MB, termasuk dalam penginstal offline): latensi sekitar 0,3 detik dan jauh lebih ringan di CPU daripada Whisper
- Dua arah ("Saya juga berbicara"), mode kelas, dan bahasa lain tetap memakai Whisper (Moonshine hanya mengerti bahasa Inggris)
- Jika ada server GPU (pengenalan suara di server), tetap memakai Whisper di server
- Kembali ke Whisper: tambahkan `"english_asr": "whisper"` di bawah `pcg_simple` dalam `config.json`
- Model Moonshine untuk bahasa selain Inggris berlisensi non-komersial dan tidak dipakai edisi grup

### Paket GPU NVIDIA (komputer karyawan dengan kartu NVIDIA)

- "Paket GPU NVIDIA" dirilis terpisah dan tidak ada di antara file rilis terbaru aplikasi: [unduh langsung](https://github.com/fairy715/PCG-live-whisper/releases/download/gpu-cuda12-v1/PCG-GPU-Pack-cuda12-v1.exe) (sekitar 670 MB) · [keterangan](https://github.com/fairy715/PCG-live-whisper/releases/tag/gpu-cuda12-v1) (tag `gpu-cuda12-v…`). Isinya: CUDA 12 cuBLAS, cuDNN 9, NVRTC
- Hanya untuk kartu NVIDIA (GeForce, RTX, MX); grafis Intel dan AMD tidak didukung
- Memerlukan Lingu Meeting Translator r13 atau lebih baru dan driver NVIDIA yang mendukung CUDA 12 (kira-kira 2023 ke atas)
- Dipasang ke `gpu\cuda12` di folder Lingu Meeting Translator; pemasangan ulang aplikasi atau pembaruan kecil tidak menghapusnya; cukup dipasang sekali
- Setelah dipasang, otomatis diperiksa dan hasilnya ditampilkan (pemasangan senyap tidak menampilkan apa pun; lihat `group_data\gpu_check.log`); jika kartu tidak bisa dipakai, aplikasi tetap memakai CPU
- Pemeriksaan manual: jalankan `python\python.exe gpu\gpu_check.py` di folder instalasi
- Format komputasi dipilih otomatis: seri GTX 10 / MX (compute capability 6.x) memakai int8, seri RTX 20 ke atas memakai float16
- Pembuatan di cloud tidak memiliki kartu grafis untuk diuji: coba dulu di komputer dengan kartu NVIDIA sebelum disebarkan

### Komputer subtitle (satu komputer dengan kartu grafis, semua orang terhubung ke sana)

Penginstal utama hanya berisi model small: berjalan di laptop biasa, tetapi bahasa Indonesia dan Vietnam lebih banyak salah kenal. Untuk subtitle yang lebih akurat, jadikan **satu komputer dengan kartu grafis NVIDIA sebagai "komputer subtitle"**: komputer ini menangkap suara, mengenali, dan menerjemahkan, sementara yang lain membaca subtitle di browser ponsel atau laptop. Komputer karyawan tidak perlu diubah.

**Disarankan**: kartu grafis NVIDIA dengan memori video minimal 4 GB (mis. RTX 3050 ke atas). Kartu 2 GB seperti MX330 mungkin terlalu lambat; uji dulu.

**Saran otomatis** (r25): saat staf membuka halaman, program bertanya ke `nvidia-smi` apakah komputer ini punya kartu grafis NVIDIA. Jika ada, memori videonya minimal 4 GB, dan paket belum terpasang, muncul jendela yang menyarankan pemasangan: "Unduh paket" (penginstal di halaman rilis GitHub, sekitar 706 MB), "Nanti saja" (diingatkan lagi setelah 7 hari), atau "Jangan ingatkan lagi". Jika "siapa yang boleh memperbarui" diatur hanya IT, jendela hanya meminta staf menghubungi IT dan tidak menampilkan unduhan. Kartu grafis diskret AMD dan Intel tidak bisa memakai paket ini (hanya mendukung NVIDIA CUDA), jadi tidak ada pengingat; komputer tanpa driver NVIDIA (tanpa `nvidia-smi`) juga tidak terdeteksi. Untuk komputer tanpa internet, IT perlu membawakan penginstal paketnya.

**Pengaturan (IT, sekali, di komputer subtitle)**

1. Pasang penginstal lengkap, lalu paket GPU NVIDIA (setelah terpasang, kartu grafis diperiksa otomatis).
2. Halaman pengaturan IT → "Model (paket model)" → pasang "Whisper large-v3-turbo (multibahasa)".
3. Di "Model pengenalan lokal", pilih large-v3-turbo untuk "Subtitle langsung", lalu klik "Simpan".
4. (Opsional) Paket bahasa (medium) untuk Indonesia, Vietnam, dan Hindi: pilih di "Model untuk setiap bahasa", lalu klik "Terapkan pengaturan model". Hanya dipakai untuk "Hanya baca subtitle".
5. Centang "Izinkan komputer dan ponsel lain menonton subtitle", isi "Kata sandi karyawan", simpan, lalu tekan "**Mulai ulang program sekarang**" yang muncul di halaman (sekitar 10 detik, mulai r20; tidak perlu mengakhiri python.exe di Task Manager). Jika staf memulai skenario "komputer subtitle ruang rapat" sebelum program dimulai ulang, program akan memulai ulang sendiri dulu
   - Penulis asli menambahkan "Allow other computers to connect" di "Security settings" WebUI lanjutan (`/`) pada 2.34.1: saat edisi grup dibuka dari pintasan desktop, **yang menentukan adalah opsi di halaman Pengaturan IT di atas**; abaikan kotak centang di WebUI lanjutan (r22)
6. Izinkan koneksi masuk di Windows Firewall (perlu administrator: buka PowerShell sebagai administrator):
   ```powershell
   New-NetFirewallRule -DisplayName "Lingu Meeting Translator" -Direction Inbound -Protocol TCP -LocalPort 19781 -RemoteAddress LocalSubnet -Action Allow -Profile Domain,Private
   ```
   Ini hanya mengizinkan subnet lokal. Jika jaringan perusahaan punya beberapa subnet, ganti `LocalSubnet` dengan rentang sebenarnya (mis. `10.10.0.0/16`).
7. Beri komputer subtitle IP tetap (atau reservasi DHCP) agar alamat di kode QR tidak berubah.

**Saat rapat**

1. Komputer subtitle bergabung ke rapat Teams (online), atau memakai mikrofon ruang rapat (di ruangan: pilih "**Komputer subtitle**", mulai r19).
2. Pilih bahasa lalu klik Mulai: pada pilihan ruang rapat kode QR langsung tampil (selain itu klik "Bagikan" di layar subtitle); tampilkan kode QR di proyektor.
3. Semua orang memindai kode QR (atau membuka `http://<IP komputer subtitle>:19781/simple/live`), memasukkan kata sandi karyawan, dan memilih bahasa yang ditampilkan besar lewat menu bahasa di kanan atas. Ponsel hanya bisa melihat, tidak bisa menghentikan subtitle.

**Batasan**

- **Subtitle multibahasa (mulai r19)**: penonton memilih bahasanya sendiri di kanan atas (Mandarin, Indonesia, Vietnam, Hindi, Inggris). Jika sebuah kalimat tidak dalam bahasa itu, komputer subtitle menerjemahkan satu salinan lagi; mis. di sesi "Mandarin ⇄ Indonesia", penonton yang memilih Vietnam melihat bahasa Vietnam. Pengenalan suara tidak bertambah, hanya terjemahan: di CPU komputer subtitle pada mode lokal (kartu grafis jika ada paket GPU), atau di server LLM pada mode server; bahasa yang tidak dipilih siapa pun tidak diterjemahkan. Di komputer yang lambat, hapus centang "Subtitle multibahasa" di halaman IT. Ucapan bahasa Jepang dan Korea hanya bisa ditambah ke Mandarin.
- Hanya komputer dan ponsel di jaringan perusahaan yang sama yang bisa terhubung.
- Keamanan: mulai r18 hanya koneksi lewat alamat IP atau nama komputer yang diterima; gunakan kata sandi karyawan yang panjang (belum ada penguncian setelah salah berulang).

### Pengajar di Taiwan mengajar dalam bahasa Mandarin, pabrik luar negeri membaca subtitle: Breeze untuk Mandarin, suara tetap di dalam perusahaan

Langkah untuk karyawan ada di skenario 8 pada contoh penggunaan. Satu komputer subtitle ikut kelas Teams dan mengenali bahasa Mandarin pengajar dengan kartu grafis dan **Breeze ASR 25** (MediaTek Research, dilatih untuk Mandarin Taiwan dan campuran Mandarin-Inggris); karyawan di luar negeri tersambung lewat browser dan memilih bahasanya sendiri. Suara dikenali satu kali, dan hanya diproses di komputer subtitle.

**IT melakukannya sekali di komputer subtitle**

1. Ikuti langkah "komputer subtitle ruang rapat" di atas: penginstal lengkap, paket GPU, "Izinkan komputer dan ponsel lain menonton subtitle", kata sandi staf. Breeze berukuran large-v2: disarankan memori video 6 GB atau lebih; kartu 4 GB perlu diuji.
2. Di "Model (paket model)", pasang "**Breeze ASR 25（台灣華語、中英夾雜）**" (sekitar 1,5 GB).
3. Tetapkan Breeze untuk bahasa Mandarin:
   - **Mulai r28**: di "Model untuk setiap bahasa", baris "Mandarin", pilih Breeze ASR 25 untuk "Subtitle langsung" lalu tekan "Terapkan pengaturan model".
   - **r25 dan r26**: halaman pengaturan tidak punya baris "Mandarin". Satu-satunya cara adalah halaman staf di komputer subtitle: pilih "Semua berbahasa Mandarin", muat ulang, lalu tekan "Pasang" pada jendela "Disarankan memasang model suara yang lebih akurat" (setelah terpasang, model otomatis ditetapkan untuk Mandarin). Setelah itu **jangan tekan "Terapkan pengaturan model"**, karena menghapus penetapan Mandarin. Disarankan memperbarui ke r28.
4. Firewall: aturan di atas hanya membuka subnet yang sama. Untuk pabrik luar negeri, ganti `-RemoteAddress` dengan subnet mereka (misalnya `10.10.0.0/16,10.20.0.0/16`) dan minta tim jaringan memastikan TCP 19781 dari tiap lokasi ke komputer subtitle terbuka.
5. Isi istilah pelajaran (perusahaan, pabrik, sistem, nama) ke glosarium.
6. Kualitas terjemahan: mode lokal memakai M2M100, biasa saja untuk bahasa Indonesia dan Vietnam; agar lebih baik, alihkan komputer subtitle ke mode server dan terjemahkan dengan platform AI grup atau model besar internal (pengenalan tetap di komputer subtitle).

**Cara kerja program yang sebenarnya**

- Paket model Mandarin dipakai untuk subtitle satu arah yang mendengarkan bahasa Mandarin: staf berbahasa Mandarin yang memilih "Semua berbahasa Mandarin", dan staf berbahasa asing yang memilih "Mandarin → bahasa Anda". Mode kelas (satu mikrofon, dua bahasa) dan "Saya juga berbicara" memakai model multibahasa, bukan Breeze.
- Suara yang didengarkan "Semua berbahasa Mandarin" bergantung pada jenis rapat (**mulai r28**):
  - "Hanya baca subtitle": **suara yang diputar komputer** (komputer subtitle yang ikut Teams dan mendengar pengajar). Speaker atau headset jangan dibisukan.
  - "Satu ruang kelas" dan "Komputer subtitle": **mikrofon** (pengajar berbicara ke komputer ini atau mikrofon ruangan). Dipakai mikrofon yang dipilih di "Suara dan mikrofon", atau mikrofon bawaan Windows jika belum dipilih; jika tidak ada mikrofon sama sekali, sesi tidak dimulai dan halaman menyatakan mikrofon tidak ditemukan.
  - Keduanya memakai paket model Mandarin (Breeze). Satu sesi mendengarkan satu sumber; memulai lagi "Semua berbahasa Mandarin" pada jenis rapat lain menggantikan sesi yang sedang berjalan.
  - Sampai r26 jenis rapat tidak berpengaruh: selalu suara yang diputar komputer (jadi "Komputer subtitle" dengan "Semua berbahasa Mandarin" tidak mendengar mikrofon ruangan).
- Sebuah bahasa baru diterjemahkan jika ada penonton yang memilihnya. Yang dikirim keluar hanya teks subtitle, jadi lalu lintas data kecil.
- Jika "API pengenalan suara" aktif, suara dikirim ke API lebih dulu dan Breeze hanya cadangan. Agar suara tetap di dalam perusahaan, jangan aktifkan API eksternal.

**Belum diuji di komputer nyata**: jeda Breeze pada subtitle langsung (bergantung kartu grafis), penangkapan mikrofon untuk "Semua berbahasa Mandarin" (cloud tidak punya perangkat audio, jadi yang diuji hanya penerusan nomor mikrofon ke program utama), akses antar lokasi, dan banyak penonton sekaligus. Pada 2026-11-18 hanya pemuatan model dengan satu kalimat Mandarin dan cara kerja di atas (uji otomatis) yang dipastikan di cloud. Coba dulu pada satu kelas.

### Perubahan pada halaman Pengaturan IT (r29)

- **“Ke mana data dikirim” di bagian atas**: berdasarkan nilai yang sedang tampil di halaman, selalu ditunjukkan ke mana “Suara” dan “Teks” dikirim (hanya komputer ini, server GPU perusahaan, layanan internal, platform AI grup, atau ke luar perusahaan). Jika salah satunya keluar dari perusahaan, seluruh baris menjadi oranye. Baris ini juga mengikuti perubahan yang belum disimpan, jadi bisa diperiksa sebelum menyimpan.
- **Tujuan data LLM kini mengikuti alamat**: jika jenis server “Server internal” tetapi alamatnya domain atau IP publik di luar perusahaan, halaman staf menampilkan “layanan AI di luar perusahaan” (sampai r28 hanya jenisnya yang dilihat, sehingga alamat eksternal tetap tampil sebagai internal). Jika server internal memakai nama domain (bukan alamat 10.x atau 192.168.x dan bukan nama host tanpa titik), di bawah alamat muncul kotak “Ini server di dalam perusahaan”; centang setelah dipastikan. **Setelah memperbarui, buka halaman pengaturan sekali dan baca baris atas**: server internal yang dialamatkan dengan nama domain dianggap eksternal sampai kotak itu dicentang.
- **Bagian yang jarang diubah awalnya tertutup**: glosarium, pembaruan, laporan masalah, model. Nilai saat ini tampil di kanan judul (jumlah istilah, periksa otomatis atau tidak, kontak, jumlah paket model); klik judul untuk membuka.
- **Baris simpan tetap di bawah jendela**: menampilkan “Ada perubahan yang belum disimpan” dan hasil penyimpanan. “Terapkan pengaturan model” tetap tombol terpisah di dalam Model.
- **Mode lokal menyembunyikan pengaturan server.**
- **Menonton jarak jauh aktif tanpa kata sandi staf**: muncul peringatan oranye di bawah kotak centang.
- Judul halaman sebelumnya menulis perubahan langsung berlaku; sebenarnya berlaku mulai subtitle atau rekaman berikutnya. Teksnya sudah diperbaiki.
- **Dua tombol uji** (r30): “Uji koneksi LLM” dan “Uji server GPU”, masing-masing menampilkan hasil di bawahnya. Setelah uji LLM berhasil, halaman memeriksa apakah nama di “Model terjemahan” dan “Model notulen (ringkasan)” ada di daftar server dan memperingatkan jika tidak ada (salah ketik nama model adalah penyebab paling umum subtitle tidak diterjemahkan).
- **Ganti kata sandi IT** (r30): jendela di halaman, isian tersembunyi, dimasukkan dua kali; minimal 6 karakter.
- **Komputer tanpa internet** (r30): Model menampilkan “Komputer ini sedang tidak bisa menjangkau GitHub, jadi hanya paket model di folder bersama perusahaan yang ditampilkan”. Ini normal, bukan kesalahan.
- **Peringatan bahwa data keluar dari perusahaan** (r30) memiliki garis oranye tebal di kiri, agar berbeda dari pemberitahuan biasa.

### Ikon yang dipakai di antarmuka (r29)

- Ikon jenis rapat adalah SVG satu warna yang digambar di halaman, bukan emoji lagi (emoji tampil berbeda di Windows 10 dan 11).
- Status “mendengarkan, menyiapkan, memproses, menyambung ulang, menguji” memakai ikon bergerak dari [Ultra Lab Motion Icons](https://github.com/ppcvote/ultralab-anim-icons) v0.3.1 (Lisensi MIT). Hanya 8 ikon yang dipakai yang disematkan di halaman; tidak ada yang dimuat dari internet. Ikon tidak bergerak jika efek animasi Windows dimatikan (Settings → Accessibility → Visual effects → Animation effects).

### Informasi rapat ini, kata yang salah dengar, balasan ketik (r32)

**Informasi rapat ini**: agenda, peserta, dan nomor part yang ditempel karyawan sebelum memulai subtitle (atau sebelum mengirim rekaman).

| | Glosarium (r23) | Informasi rapat ini (r32) |
|---|---|---|
| Dikelola oleh | IT, dipakai seluruh perusahaan | Karyawan sendiri, hanya untuk rapat ini |
| Isi | Nama perusahaan, pabrik, nama sistem | Peserta, produk, nomor part, agenda rapat ini |
| Terjemahan tetap, penulisan salah dengar | Bisa | Tidak |

- **Penyimpanan**: browser karyawan (masih ada saat dibuka lagi); saat subtitle dimulai ditulis ke `group_data\meeting-notes.txt` (teks biasa, dihapus bila sesi berikutnya kosong). Paling banyak 4.000 karakter. File diagnostik tidak memuatnya, dan daftar pekerjaan tidak menampilkannya.
- **Pengenalan suara**: kata pendek (maksimal 40 karakter per kata, paling banyak 40 kata, total 200 karakter) menjadi kata petunjuk, ditempatkan sebelum kata-kata glosarium (panjang petunjuk terbatas, sekitar 220 token). Baris yang memiliki titik atau lebih dari 80 karakter dianggap kalimat dan tidak dijadikan kata petunjuk.
- **Terjemahan (mode server)**: 1.200 karakter pertama ditaruh di awal setiap prompt terjemahan, dengan keterangan hanya sebagai rujukan. Setiap kalimat membawa teks tambahan ini: LLM lokal (Ollama, vLLM) menjadi sedikit lebih lambat, dan layanan AI eksternal menghitung input lebih banyak. M2M100 pada mode lokal tidak bisa memakainya.
- **Tujuan data**: mengikuti terjemahan dan pengenalan suara. Bila API pengenalan suara aktif, kata petunjuk dikirim ke API itu bersama setiap potongan suara; bila LLM berada di luar perusahaan, latar ini dikirim ke luar perusahaan. Pada kedua keadaan ini halaman karyawan menampilkan peringatan oranye di bawah kotaknya.
- Saat tidak ada yang berbicara, Whisper kadang menyalin petunjuknya: hasil yang seluruhnya berada di dalam kata petunjuk dan mencakup dua kata atau lebih akan dibuang.

**Kata yang salah dengar** (mode server): teks subtitle berasal dari pengenalan suara dan mengandung kata yang bunyinya mirip atau salah dengar. Dulu prompt terjemahan meminta LLM "menerjemahkan kata demi kata walaupun maknanya tidak jelas", sehingga kesalahan ikut diterjemahkan. Mulai r32 isinya: "bila sebuah kata tampak salah dengar, terjemahkan makna yang paling masuk akal menurut konteks; nama yang tidak dikenal dibiarkan seperti terdengar; jangan berkomentar". Subtitle bahasa asli tidak diubah, hanya terjemahannya. Bila LLM terlalu banyak menebak, atur variabel lingkungan sistem Windows `PCG_TRANSLATE_GUESS=off` untuk kembali ke cara lama (mulai ulang program setelahnya).

**Balasan ketik**: di bagian bawah layar subtitle, karyawan mengetik dalam bahasanya sendiri dan bahasa lawan bicara muncul dengan huruf besar.

- Yang menerjemahkan adalah program yang sedang menjalankan subtitle: M2M100 yang sama pada mode lokal (tanpa memori tambahan), LLM yang sama pada mode server. Tujuan datanya sama dengan terjemahan subtitle.
- Hanya di komputer yang menangkap suara (`/api/simple/say` menolak komputer lain); hasilnya hanya dikembalikan ke halaman yang mengetik dan tidak dikirim ke orang yang menonton di ponsel.
- Satu kalimat setiap kali, paling banyak 300 karakter; bila 30 detik tidak ada hasil, ditampilkan sebagai gagal. Pada mode lokal, pemakaian pertama suatu arah perlu beberapa detik lebih lama.
- "Semua berbahasa Mandarin" hanya mengenali suara tanpa menerjemahkan, jadi tidak ada fitur ini.

**Yang sudah diverifikasi** (2026-11-22): unit test; WebUI asli dengan mesin pengganti yang dioperasikan di browser (antarmuka Mandarin, Indonesia, dan Vietnam, termasuk lebar ponsel); pemeriksaan mandiri Windows sebelum setiap rilis benar-benar mengenali suara dengan model small beserta kata petunjuk dan benar-benar menerjemahkan kalimat ketikan dengan M2M100, dan bila gagal tidak ada yang dirilis. **Belum diverifikasi pada rapat sebenarnya**: seberapa besar bantuan kata petunjuk pada suara orang sungguhan, dan bagaimana aturan "kata yang salah dengar" bekerja pada tiap LLM. Silakan coba pada rapat Anda sendiri.

Pendekatannya mengikuti konteks naskah, prompt subtitle, dan jendela balasan dari [OwnVoice Meet](https://github.com/Zaious/ownvoice-meet) (Apache-2.0); kodenya ditulis ulang untuk edisi grup dan tidak ada kode sumber yang disalin.

### Transkrip, berakhir otomatis, pemakaian hari ini, angka uji di samping model (r33)

**Transkrip subtitle langsung**

- WebUI mencatat setiap kalimat yang dikirim ke layar subtitle di `group_data\live\<waktu mulai>.jsonl` (ditulis selama rapat, jadi tetap ada walaupun program macet) dan menyimpan 10 sesi terakhir. Isinya teks rapat dan tetap berada di komputer ini, seperti file log yang sudah ada di `logs\`; file diagnostik tidak memuatnya.
- Hanya komputer yang menangkap suara yang bisa mengunduhnya (`/simple/live/transcript/…` menolak komputer lain); penonton di ponsel tidak bisa.
- **Jadikan notulen rapat** (mode server): transkrip diserahkan ke `--summarize` milik program utama dengan model notulen yang diatur IT, dalam antrean yang sama dengan daftar rekaman (satu pekerjaan setiap kali). Teks dikirim ke LLM, tujuannya sama dengan notulen dari rekaman. Bila kalimatnya sangat sedikit (kurang dari 2 segmen setelah digabung) atau tidak ada teks Mandarin, dipakai cara ringkasan lama, tanpa bagian keputusan / tindak lanjut / risiko.

**Berakhir otomatis bila lama tidak ada subtitle**

- Halaman Pengaturan IT, "Akhiri otomatis bila sekian lama tidak ada subtitle (menit)": bawaan 20, 0 = tidak pernah (1–600). Diperiksa setiap 30 detik.
- Yang dihitung adalah "tidak ada subtitle baru", bukan volume: waktu yang hanya berisi musik atau bising tanpa teks juga dihitung. Waktu saat karyawan menekan "Jeda" tidak dihitung; pemrosesan rekaman tidak terpengaruh.
- Saat berakhir, layar subtitle (termasuk penonton di ponsel) menampilkan "Lebih dari N menit tidak ada subtitle baru, sesi diakhiri otomatis". Untuk kelas seharian dengan istirahat panjang, perbesar nilainya atau minta karyawan menekan Jeda dulu.

**Pemakaian API pengenalan suara hari ini**: kartu "API pengenalan suara" menampilkan jumlah permintaan, menit suara, dan berapa kali batas pemakaian tercapai hari ini di komputer ini (disimpan di `group_data\asr-usage.json`, direset tiap hari). Kuota dipakai bersama satu akun, komputer lain tidak dihitung di sini; sisa sebenarnya lihat di konsol penyedia layanan.

**Tingkat kesalahan hasil uji di samping tiap model**: di "Model", setiap paket pengenalan suara menampilkan tingkat kesalahan pada dataset publik, pembanding model small bawaan, dan kecepatan tanpa kartu grafis. Angka dan batasannya sama dengan bagian "Hasil uji: tingkat kesalahan tiap model" di atas; setelah pengujian diulang, masukkan angka baru ke `group/model_bench.py`.

**Yang sudah diverifikasi** (2026-11-22): unit test; WebUI asli dengan mesin pengganti dijalankan di browser (berakhir otomatis, unduh, notulen, halaman Pengaturan IT; antarmuka Mandarin dan Indonesia); "jadikan notulen rapat" juga dijalankan lewat `--summarize` asli milik program utama terhadap server LLM tiruan (mode aslinya membuka jendela dan menunggu tombol ESC saat selesai, yang akan membuat pekerjaan latar macet; sekarang tidak menunggu). **Belum diverifikasi dengan LLM asli dan rapat sebenarnya**: mutu notulennya.

### Tata letak baru subtitle, AI menerjemahkan ulang dan menjelaskan, bahasa transkrip (r34)

**"Tidak paham? AI menerjemahkan ulang dan menjelaskan"** (hanya mode server; M2M100 pada mode lokal tidak bisa diberi instruksi, jadi tombolnya tidak muncul)

- Yang dikirim: **teks asli** paling banyak 6 kalimat terakhir dari sesi yang sedang berjalan, dalam 120 detik sebelum kalimat terakhir dan total 1.500 karakter, ditambah informasi rapat ini dan glosarium. Dikirim ke LLM yang sama dengan yang diatur IT, tujuannya sama dengan terjemahan subtitle.
- Siapa yang bisa memakainya: semua yang menonton subtitle, termasuk yang tersambung dari ponsel (perlu kata sandi karyawan, sama seperti menonton). Satu permintaan setiap 6 detik per orang.
- Setiap klik adalah satu permintaan LLM: layanan AI eksternal menagihnya, dan LLM lokal menangani satu per satu (antrean yang sama dengan balasan ketik). Menunggu paling lama 80 detik.
- Jawaban hanya tampil di layar yang meminta; tidak ditulis ke transkrip dan tidak disimpan.
- Jawaban Mandarin yang terdeteksi beraksara sederhana diubah ke aksara tradisional Taiwan.

**Tata letak subtitle**

- Tampilan obrolan: kalimat terbaru yang terdengar tetap di area besar paling atas; kalimat sebelumnya di bawahnya, yang baru di atas, dan halaman tidak lagi menggulir ke bawah sendiri. Tampilan subtitle berlatar hitam (dua kalimat terakhir) tidak berubah.
- Batang level suara: program utama memang sudah mengirim level suara setiap 0,2 detik; sekarang digambar di samping "Subtitle berjalan". Batang disembunyikan sampai data level diterima, supaya tidak disangka "tidak ada suara".

**Bahasa transkrip**: saat mengunduh, pilih "Teks asli dan terjemahan" atau hanya satu bahasa (URL memakai parameter seperti `?lang=zh`). Kalimat yang tidak punya versi dalam bahasa itu (misalnya terjemahan gagal) dilewati. Notulen rapat selalu memakai versi dua bahasa.

**Yang sudah diverifikasi** (2026-11-28): unit test; WebUI asli dengan mesin pengganti dan server LLM tiruan dioperasikan di browser (antarmuka Mandarin dan Indonesia, serta lebar ponsel). **Belum diverifikasi dengan LLM asli**: mutu jawaban dan lama menunggunya. Silakan coba pada rapat Anda sendiri.

Gagasan tata letak dan gagasan "AI menerjemahkan dan menjelaskan" mengikuti [SubKun Live Transcribe](https://subkun.com/zh-tw/live-transcribe/); kode, gaya, dan prompt ditulis sendiri untuk edisi grup. Model pengenalan suaranya (IBM Granite Speech 5.0 TurboCTC, Apache-2.0) hanya mendukung bahasa Inggris, Prancis, Jerman, Spanyol, Portugis, Italia, dan Jepang, tanpa Mandarin, Indonesia, Vietnam, atau Hindi, sehingga tidak dipakai pada versi ini.

### Catatan langsung, memperbaiki kata yang salah dengar, memutar ulang rekaman dari transkrip (r35)

Bagian "Lainnya" di halaman pengaturan punya tiga sakelar baru. Berlaku untuk sesi subtitle berikutnya setelah disimpan:

| Sakelar | Bawaan | Syarat | Beban tambahan |
|---|---|---|---|
| Catatan langsung | Hidup | Mode server (LLM) | Sekitar satu permintaan LLM tambahan tiap 1–2 menit |
| Perbaiki kata yang salah dengar selama rapat | **Mati** | Mode server (LLM) | **Satu permintaan tambahan per subtitle**, ditambah satu terjemahan lagi bila ada yang diperbaiki |
| Rekam suara selama subtitle langsung | **Mati** | Semua mode (mode lokal juga) | Ruang disk (MP3, puluhan MB per jam) |

**Catatan langsung**

- Kapan diperbarui: minimal 4 subtitle baru dan 45 detik sejak pembaruan terakhir; atau ada subtitle baru dan sudah 150 detik. Saat dijeda tidak diperbarui.
- Yang dikirim: kalimat baru (maksimal 60), ringkasan saat ini beserta keputusan dan tindak lanjut yang sudah dicatat, dan 600 karakter pertama "materi rapat ini". Dikirim ke server LLM yang sama, memakai **model terjemahan** (berganti model bisa membuat server melepas model terjemahan sehingga subtitle tersendat).
- Memakai saluran latar belakang terpisah (`.pcg_bg`), jadi belasan detik merangkum tidak menghalangi balasan ketik maupun "AI menerjemahkan ulang dan menjelaskan".
- Bahasa catatan: bahasa "sisi saya" pada sesi itu (lawan bicara berbahasa Indonesia dan saya membaca Mandarin → Mandarin).
- Rapat yang semuanya berbahasa Mandarin (hanya pengenalan suara, tanpa terjemahan) juga mendapatkannya: mesin menyambung ke LLM yang sama dari berkas pengaturan. Tombol "AI menerjemahkan ulang dan menjelaskan" dari r34 sebelumnya gagal di rapat seperti itu; kini ikut diperbaiki.
- Semua yang menonton bisa melihatnya (termasuk ponsel, tetap dengan kata sandi karyawan). Disimpan di berkas transkrip sesi itu dan dilampirkan di akhir unduhan transkrip "Teks asli dan terjemahan".
- Batasan: butir baru ditambahkan di belakang dan yang lama tidak ditulis ulang; bagian terakhir sebelum sesi selesai mungkin belum masuk. Untuk notulen lengkap pakai "Jadikan notulen rapat".

**Memperbaiki kata yang salah dengar** (bawaan mati; coba dulu di satu rapat)

- Setelah setiap subtitle, kalimat itu, tiga kalimat sebelumnya, serta istilah dari glosarium dan "materi rapat ini" dikirim ke LLM untuk mendaftar kata yang salah dengar. LLM hanya mengusulkan; aturan program yang memutuskan:

  | Keadaan | Tindakan |
  |---|---|
  | Kata usulan ada di glosarium atau materi rapat dan bunyi atau ejaannya mirip | Langsung diperbaiki |
  | Keduanya aksara Mandarin, jumlah karakter sama, bunyinya sama (kata sebunyi) | Langsung diperbaiki |
  | Kata usulan tampak seperti nama diri (ada huruf besar atau angka) dan bunyinya mirip, tetapi tidak ada di glosarium | Ditanyakan sekali di komputer subtitle: "Apakah maksudnya …?" |
  | Lainnya (makna berubah, kata ditambah, dirapikan, diterjemahkan, kata Inggris biasa) | Dibiarkan |

- Kalimat yang diperbaiki diterjemahkan ulang dan diberi tanda "Diperbaiki: A → B". Di komputer subtitle, "Kembalikan" memulihkannya dan perbaikan itu tidak dipakai lagi pada sesi tersebut. Perbaikan yang dibenarkan karyawan juga hanya berlaku untuk sesi itu — yang sering muncul sebaiknya dimasukkan ke glosarium agar sejak pengenalan suara sudah ditulis benar.
- Bunyi aksara Mandarin dibandingkan dengan tabel pinyin bawaan (`group/data/pinyin.tsv`, lebih dari 20.000 karakter), sehingga "蘇卡布米" dan Sukabumi dianggap berbunyi mirip.
- Subtitle sendiri tidak pernah melambat: pemeriksaan berjalan di latar belakang satu kalimat tiap kali, dan bila antrean lebih dari 4 kalimat yang paling lama dibuang (tidak diperiksa). Satu pemeriksaan menunggu paling lama 25 detik.
- Tujuan data sama dengan terjemahan subtitle (LLM yang sama). Jumlah permintaan LLM kira-kira menjadi dua kali lipat, begitu pula biayanya bila memakai layanan AI eksternal.

**Merekam selama subtitle langsung, dan halaman transkrip**

- Bila hidup, setiap sesi langsung juga direkam (fitur rekam dari proyek asal) ke folder `recordings\` pada folder program dan diubah menjadi MP3 di akhir. **Tidak diunggah dan tidak dihapus otomatis**: transkrip hanya menyimpan 10 sesi terakhir, tetapi berkas suara tetap ada, jadi bersihkan secara berkala. Perekaman berhenti otomatis bila disk hampir penuh; subtitle tidak terpengaruh.
- Setelah sesi selesai, "Buka transkrip" di layar subtitle atau beranda membuka halaman transkrip baru (`/simple/live/view/<sesi>`, **hanya di komputer subtitle**): setiap kalimat, catatan langsung, kata yang diperbaiki, dan — bila ada rekaman — tombol ▶ di samping tiap kalimat untuk memutar dari bagian itu.
- Posisinya perkiraan: waktu subtitle diterima, dikurangi waktu pengenalan dan penerjemahan serta perkiraan panjang kalimat, lalu dimajukan 1,5 detik lagi. Biasanya mulai beberapa detik lebih awal, tidak tepat di kalimatnya.
- Pada mode dua arah dan mode ruang kelas, mikrofon dan suara komputer direkam ke berkas terpisah; halaman berpindah berkas sesuai siapa yang mengucapkan kalimat itu.
- Beri tahu peserta sebelum merekam sesuai aturan perusahaan.

**Bahasa pemasang**: wizard instalasi kini menyediakan 繁體中文, English, Bahasa Indonesia, Tiếng Việt, dan हिन्दी. Sampai r34 berkas bahasa Mandarin Tradisional dan Hindi diunduh saat pembuatan paket, tidak ditemukan, lalu dilewati, sehingga wizard hanya punya bahasa Inggris, Indonesia, dan Vietnam. Berkasnya kini ada di repositori (`group/windows/lang/`), dan pembuatan paket gagal bila ada yang kurang.

**Sejauh mana sudah diverifikasi** (2026-11-29): uji unit; WebUI asli, mesin pengganti (saluran peristiwa dan kelas perekam asli), dan server LLM tiruan yang dioperasikan di browser (perbaikan otomatis, tanya sekali, kembalikan, pembaruan catatan dan lompat ke kalimat, memutar ulang rekaman setelah selesai; antarmuka Mandarin dan Inggris, lebar ponsel, tampilan subtitle hitam). **Belum diverifikasi**: seberapa tepat usulan dan catatan dari LLM sungguhan, apakah server kuat dengan satu permintaan tambahan per subtitle, berapa detik selisih posisi putar ulang di rapat nyata, serta tampilan wizard Mandarin Tradisional dan Hindi di PC sungguhan.

"Nama baru ditanyakan sekali, hanya memperbaiki kata yang bunyinya mirip" dan catatan langsung mengikuti [Cicada](https://github.com/wquguru/cicada) (Apache-2.0, © wquguru); tabel pinyin berasal dari proyek itu (lihat `group/data/README.md`). Kode dan prompt ditulis sendiri untuk edisi ini.

### Menyambungkan gateway AI perusahaan: pengaturan sekali klik, dan memilih model suara dari daftar (r36, r37)

**Gateway AI grup: pengaturan sekali klik** (r37)

Di bagian atas halaman pengaturan ada kotak baru "Gateway AI grup: pengaturan sekali klik". Tempel kunci lalu klik "Terapkan dan uji"; halaman diatur menjadi:

| Butir | Diatur menjadi |
|---|---|
| Mode | Mode server |
| Jenis dan alamat LLM | Gateway AI perusahaan; `https://llm-gateway.pouchen.com/v1` |
| Model terjemahan, model notulen | `transcribe-text-pcbit` |
| API pengenalan suara | Aktif, alamat yang sama, model `transcribe-live-pcbit`, "Ini layanan di dalam perusahaan" dicentang |
| Kunci | Kunci yang ditempel diisikan ke LLM dan pengenalan suara sekaligus (kosong = pakai kunci yang tersimpan) |

Setelah itu kedua koneksi diuji. Bila keduanya berhasil, klik "Simpan" di bagian bawah dan selesai; bila ada yang gagal, penyebabnya tertulis di bagiannya.

- Alamat dan dua nama model ada di dalam program (sesuai yang diumumkan platform AI grup). **Kunci tidak ada di program**: minta kepada pengelola platform AI grup; kunci hanya disimpan di komputer itu.
- Bila nama model di gateway berubah, uji akan menyatakan model tidak ditemukan: pilih model terjemahan dari daftar tarik-turun dan model suara pada "Model di server", lalu simpan.
- Karyawan melihat "di dalam perusahaan", tanpa pemberitahuan data keluar perusahaan.

**Jenis LLM baru "Gateway AI perusahaan (kompatibel OpenAI, mis. LiteLLM)"** (r37)

- Untuk layanan internal di balik gateway seperti LiteLLM: jalurnya kompatibel OpenAI (`/v1/chat/completions`, `/v1/models`) tetapi dianggap di dalam perusahaan. Isi alamat sampai `/v1`; kunci wajib.
- Bedanya: "Layanan AI eksternal" selalu dianggap di luar perusahaan apa pun alamatnya; "Server internal" untuk Ollama dan vLLM dan mengenali jenis server secara otomatis.
- **Koreksi panduan r36**: r36 menulis pilih "Layanan AI eksternal" lalu centang "Ini server di dalam perusahaan". Jenis itu tidak punya kotak centang tersebut, dan bila diikuti halaman karyawan menampilkan "layanan AI eksternal". Pada komputer yang sudah diatur begitu di r36, ubah jenisnya menjadi "Gateway AI perusahaan" lalu simpan lagi (atau pakai pengaturan sekali klik).

**Model suara cukup dipilih** (r36)

- "Uji koneksi" pada "API pengenalan suara" sekaligus meminta daftar model dari server (`GET /models`) dan menampilkannya di "Model di server". Nama yang tampak seperti pengenalan suara (transcribe, whisper, asr, stt…) di bagian atas, sisanya di "Model lain"; yang dipilih langsung terisi di kolom "Model".
- Menguji dengan "Model" kosong: bila nama bawaan (`gpt-4o-transcribe`) tidak ada di server ini, program tidak mencobanya; Anda diminta memilih dari daftar lalu menguji sekali lagi.
- Bila server tidak punya API `/models` atau kuncinya salah, daftar tidak muncul dan nama diketik seperti biasa. Bila alamat diubah, daftar disembunyikan.
- Di sisi pengenalan suara, centang "Ini layanan di dalam perusahaan": gateway memakai nama domain, dan tanpa centang akan dianggap layanan eksternal.

**Yang tidak bisa**: model suara yang berupa streaming realtime (Realtime API lewat WebSocket, bukan `/audio/transcriptions`) belum didukung. Untuk model teks berjenis penalaran, program tidak mengirim "tingkat penalaran", sehingga terjemahan bisa lambat; laporkan bila subtitle tertinggal.

**Sejauh mana sudah diverifikasi** (2026-12-01): uji unit; gateway tiruan yang dioperasikan di browser (tanpa kunci, dengan kunci dan kedua uji berhasil, simpan, muat ulang, kunci salah; antarmuka Mandarin, Inggris, dan Indonesia); berkas pengaturan yang tersimpan dicocokkan dengan alamat yang dipanggil mesin (`…/v1/chat/completions`, `…/v1/audio/transcriptions`). Satu lokasi melaporkan "Uji koneksi" API pengenalan suara berhasil ke gateway grup. **Belum diverifikasi**: kami tidak bisa menjangkau gateway grup, sehingga uji sisi LLM serta mutu pengenalan dan kecepatan terjemahan di rapat nyata belum dilaporkan.

### Server pengenalan: satu komputer berkartu grafis mengerjakan pengenalan suara untuk semua (r38)

Kebanyakan komputer karyawan tidak kuat menjalankan model besar. "Komputer subtitle ruang rapat" menangani satu rapat yang ditonton bersama; **server pengenalan** menangani setiap orang yang rapat sendiri di mejanya: komputer karyawan tetap menangkap suara dan memotongnya per kalimat, mengirim tiap kalimat ke komputer berkartu grafis NVIDIA, lalu menerima teksnya kembali.

| | Komputer subtitle ruang rapat | Server pengenalan |
|---|---|---|
| Cocok untuk | Satu ruangan, satu rapat | Rapat masing-masing orang |
| Yang dilakukan karyawan | Pindai kode QR dan tonton halaman | Tidak ada; pakai seperti biasa |
| Rapat sekaligus | Satu | Beberapa (perlu diukur, lihat di bawah) |
| Tempat terjemahan | Komputer subtitle | Komputer karyawan, atau LLM |

**Di komputer server (IT, sekali)**

1. Pasang pemasang lengkap dan paket GPU NVIDIA, pasang model yang diinginkan di "Manajemen model" (untuk Mandarin disarankan Breeze ASR 25; bahasa lain large-v3-turbo atau paket medium per bahasa), lalu tetapkan model per bahasa.
2. Pengaturan IT → "Server pengenalan" → "Buat kunci". Kunci **hanya ditampilkan sekali**; langsung salin. Berkas pengaturan hanya menyimpan hash, jadi tidak ada yang bisa melihatnya lagi (ganti bila hilang).
3. Centang "Izinkan komputer lain mengirim suara ke komputer ini untuk dikenali" → "Simpan" → klik "Mulai ulang program sekarang" bila diminta.
4. Izinkan koneksi masuk 19781 di Windows Firewall (aturan yang sama dengan komputer subtitle); disarankan memakai IP tetap.
5. Klik "Uji berapa rapat yang bisa dilayani komputer ini sekaligus": suara sintetis meniru 1, 2, 4, 6, 8, 12, dan 16 komputer yang mengirim kalimat dengan kecepatan rapat, mengukur lama tunggu tiap kalimat, lalu memberi tahu kira-kira berapa rapat yang sanggup dilayani (kalimat kembali dalam 3 detik dianggap baik). Perlu beberapa menit dan tidak bisa dijalankan saat komputer ini sedang menjalankan subtitle.

**Di komputer karyawan**: Pengaturan IT → centang "API pengenalan suara" → klik "Server pengenalan perusahaan" → ganti IP pada alamat dengan IP server (alamat lengkapnya tertulis di halaman pengaturan server) → tempel kunci → "Uji koneksi" → "Simpan". Modelnya selalu `pcg-whisper`; model sebenarnya ditentukan di server.

**Yang perlu diketahui**

- **Ke mana suara pergi**: hanya ke komputer itu, diproses di memori, tidak disimpan dan tidak dicatat; server hanya menghitung (jumlah kalimat hari ini, menit, komputer yang memakai, lama tunggu per kalimat). IP privat otomatis dianggap di dalam perusahaan, sehingga karyawan tidak melihat pemberitahuan "dikirim ke luar".
- **Server mati, terlalu sibuk, atau jaringan putus**: kalimat itu dikenali di komputer karyawan sendiri dan subtitle tidak berhenti, hanya saja memakai model kecil untuk kalimat tersebut.
- **Satu kartu grafis mengerjakan satu kalimat tiap kali**; sisanya antre. Bila antrean lebih dari 8 atau menunggu lebih dari 10 detik, server menjawab "sibuk" dan pengirim berhenti beberapa detik sebelum mencoba lagi.
- **Memori grafis**: paling banyak 3 model tetap dimuat; lebih dari itu yang paling lama tidak dipakai dilepas (memuat ulang perlu beberapa detik). Breeze ASR 25 sekitar 3 GB dan yang lain sekitar 1,5 GB masing-masing (perkiraan). Bila bahasanya banyak dan kartu hanya 8 GB, memakai large-v3-turbo untuk semua bahasa lain lebih hemat.
- **Sekaligus dipakai sebagai komputer subtitle**: bisa, tetapi keduanya berbagi kartu yang sama, jadi kalimat sedikit lebih lambat saat banyak pemakai.
- **Koneksi tidak dienkripsi**: http biasa di jaringan perusahaan, sehingga suara dan kunci berupa teks polos di sana. Jangan dipakai lintas lokasi atau lewat jaringan yang tidak tepercaya.
- **Hanya pengenalan suara**: terjemahan dan notulen tetap dikerjakan komputer karyawan atau LLM.
- Kegunaannya sama dengan model suara di gateway AI grup: bila gateway terjangkau dan cukup akurat, pakai gateway saja. Fitur ini untuk lokasi yang ingin memakai model seperti Breeze ASR 25 atau tidak bisa menjangkau gateway.

**Sejauh mana sudah diverifikasi** (2026-12-08): uji unit (kunci, suara, antrean, pelepasan model, statistik, uji kapasitas, rute); halaman pengaturan dioperasikan di browser dengan model tiruan; uji otomatis sebelum rilis pada Windows bersih mengirim suara lewat HTTP ke model small asli dan menjalankan uji kapasitas singkat (**mesin uji di cloud tidak punya kartu grafis, jadi yang terukur adalah kecepatan CPU**). **Belum diverifikasi**: kecepatan dan kapasitas pada kartu grafis sungguhan, apakah seri RTX 50 bisa dipakai, dan dua komputer yang berkomunikasi lewat jaringan perusahaan sungguhan. Mohon klik "Uji berapa rapat yang bisa dilayani komputer ini sekaligus" di komputer itu dan beri tahu hasilnya.

### Berganti nama menjadi “Penerjemah Rapat Lingu”, dengan asisten kecil Lingu (r39)

**Nama**: tampilan, pintasan desktop, menu Start, dan entri “Aplikasi terinstal” di Windows sekarang bernama “Penerjemah Rapat Lingu” (Mandarin 靈咕會議翻譯, Inggris Lingu Meeting Translator, Vietnam Phiên dịch cuộc họp Lingu, Hindi Lingu मीटिंग अनुवादक). Tujuannya agar berbeda dari alat milik grup sendiri. Fitur dan cara pakainya tidak berubah.

**Yang tidak berubah** (jadi komputer dengan r38 ke bawah diperbarui seperti biasa: pembaruan kecil, pembaruan satu klik, dan folder bersama tetap bisa dipakai)

- Nama file penginstal dan pembaruan: `PCG-Meeting-Translator-Setup-….exe`, `PCG-Update-….exe`, `PCG-GPU-Pack-….exe`
- Folder instalasi (`D:\PCG-live-whisper`), file pengaturan, lokasi rekaman dan transkrip
- Alamat proyek GitHub dan nama file di folder bersama perusahaan

**Setelah diperbarui**

- Pintasan desktop dan menu Start dengan nama lama dihapus dan diganti dengan nama baru (nama lama dalam kelima bahasa dihapus).
- Pintasan yang disalin karyawan ke tempat lain atau disematkan di taskbar tidak dihapus. Pintasan itu tetap berfungsi (menunjuk ke peluncur yang sama), tetapi nama dan ikonnya masih yang lama; minta karyawan menyematkannya ulang.
- Windows menyimpan cache ikon: ikon baru kadang baru muncul setelah keluar lalu masuk lagi.

**Di mana Lingu muncul**: di samping judul halaman karyawan; di halaman subtitle selama belum ada yang berbicara (langsung diganti subtitle begitu ada, dan tidak ditampilkan pada mode subtitle berlatar hitam); pada panduan dan jendela “versi baru”; ikon tab browser, pintasan, dan tampilan penginstal. Halaman pengaturan IT dan halaman transkrip hanya memuat gambar kecil di samping judul.

**File gambar**: di `group/lingu/` (PNG, total sekitar 0,5 MB), disajikan di `/simple/lingu/lingu-*.png`. Gambar ini **tidak memerlukan kata sandi** (gambar publik, sama seperti ikon tab); pembatasan IP sumber tetap berlaku. Hanya file PNG di folder itu yang namanya diawali `lingu-` yang disajikan; nama lain selalu menghasilkan 404.

**Nomor versi (persiapan untuk perubahan format nanti)**: nomor versi r39 tetap seperti biasa (`2026.12.9.r39`). Mulai r39, pemeriksaan pembaruan juga mengenali nomor tiga bagian seperti `1.0.0`, selain format "tahun.bulan.hari.r+urutan" yang sekarang, dan selalu menganggapnya lebih baru. Jika versi berikutnya beralih ke format baru, **komputer dengan r38 ke bawah tidak mengenalinya dan tidak menampilkan "versi baru"**: perbarui dulu ke r39, atau pasang ulang dengan penginstal lengkap. Catatan rilis versi yang beralih format akan mengingatkannya lagi.

**Sejauh mana sudah diverifikasi** (2026-12-09): uji unit (rute gambar, semua gambar yang dipakai halaman tersedia, skrip penginstal menghapus pintasan lama serta nama file dan AppId tidak berubah); halaman asli dengan mesin pengganti dioperasikan di browser (terang dan gelap, Mandarin, Indonesia, Vietnam, lebar ponsel); di GitHub, mesin Windows bersih mengompilasi penginstal, memasang secara senyap, menjalankan pemeriksaan mandiri, dan membuka halaman. **Belum dilihat di komputer sungguhan**: apakah pintasan lama terhapus bersih setelah diperbarui dari r38, dan apakah ikon baru langsung muncul. Mohon periksa di komputer pertama yang Anda perbarui.

### Daftar pemasangan dan statistik unduhan (0.10.0)

Dua alat untuk menjawab "berapa komputer yang sudah memasang, versinya masing-masing, dan siapa yang belum memperbarui". Keduanya tidak memerlukan server tambahan.

**1. Daftar pemasangan (terlihat per komputer)**

1. Di dalam **folder bersama perusahaan** yang diisi pada "Pembaruan" di halaman pengaturan IT, buat subfolder bernama `roster`.
2. Izin: **hanya subfolder `roster` yang boleh ditulis karyawan**; tingkat yang berisi file pembaruan tetap hanya-baca (kalau karyawan bisa mengubah file pembaruan, komputer lain bisa memasang program yang sudah diubah).
3. Setelah itu setiap komputer menulis satu file kecil `<nama komputer>.json` ke `roster` saat halaman karyawan dibuka (paling sering sekitar 6 jam sekali).
4. Halaman pengaturan IT → "Pembaruan" → "Daftar pemasangan" → "Lihat daftar": menampilkan nama komputer, versi, dan waktu terakhir dibuka; yang belum diperbarui ada di paling atas.

- **Apa yang dicatat**: hanya nama komputer, nomor versi, dan waktu terakhir dibuka. Tidak ada akun, tidak ada isi rapat; hanya ditulis ke folder bersama milik perusahaan, tidak dikirim ke luar perusahaan.
- **Cara mematikan**: tanpa subfolder `roster` tidak ada yang dicatat (program tidak pernah membuatnya sendiri). Untuk berhenti, hapus atau ganti nama foldernya.
- **Siapa yang muncul**: komputer dengan versi 0.10.0 ke atas yang pengaturan IT-nya menunjuk ke folder bersama yang sama. Komputer dengan r39 / 0.9.0 atau lebih lama tidak mendaftar; begitu juga komputer yang folder bersamanya tidak diisi.
- **Cara menentukan "versi terbaru"**: versi terbaru yang ditemukan komputer tempat Anda menekan "Lihat daftar" (folder bersama atau GitHub); kalau "Periksa versi baru" dimatikan, hanya dibandingkan dengan versi komputer itu sendiri.
- Komputer yang **tidak dibuka lebih dari 30 hari** diberi tanda (mungkin sudah tidak dipakai); hapus filenya dari `roster` untuk menghilangkannya.
- **File di folder itu ditulis komputer lain**: program hanya membaca file `.json` bernama wajar berukuran sampai 2 KB dan menampilkan isinya sebagai teks biasa; nama komputer adalah apa yang dilaporkan tiap komputer, bukan bukti identitas.
- Kalau folder bersama tidak bisa dijangkau atau ditulis, pemakaian tidak terganggu: penulisan berjalan di latar belakang dan dicoba lagi setelah 10 menit.
- Kalau nama komputer berisi huruf non-ASCII atau simbol, nama file memakai garis bawah ditambah kode pendek (agar tidak bentrok); daftar tetap menampilkan nama aslinya.

**2. Statistik unduhan (hanya jumlah)**

Halaman proyek GitHub → Actions → "下載統計" (Statistik unduhan) → Run workflow; sekitar setengah menit kemudian ringkasan eksekusi menampilkan berapa kali penginstal lengkap dan pembaruan kecil tiap versi diunduh. Bisa juga dijalankan di komputer mana pun yang punya Python: `python -m group.download_stats`. Laporannya berbahasa Mandarin.

- Ini jumlah unduhan file, **bukan jumlah komputer yang memasang**: satu orang mengunduh dua kali dihitung dua, satu penginstal bisa dipakai di banyak komputer, dan komputer yang memasang atau memperbarui dari folder bersama sama sekali tidak terlihat.
- Hanya membaca angka publik GitHub dan tidak mengubah apa pun.

**Sejauh mana sudah diverifikasi** (2026-12-10): tes unit (menulis, membaca, file berbahaya, tidak macet saat folder tidak terjangkau); menekan "Lihat daftar" di halaman asli lewat browser dalam bahasa Mandarin, Inggris, dan Indonesia, juga pada lebar layar ponsel. **Belum dicoba di folder bersama Windows yang sebenarnya (jalur UNC, izin domain).**

## ③ Komputer karyawan yang perlu subtitle langsung

### Windows

1. Unduh edisi grup ke `C:\jt-live-whisper`:
   - Dengan Git: `git clone https://github.com/fairy715/PCG-live-whisper.git C:\jt-live-whisper`
   - Tanpa Git: di halaman GitHub klik Code → Download ZIP, ekstrak, lalu taruh **file di dalamnya** ke `C:\jt-live-whisper`
2. Buka PowerShell sebagai administrator:
   ```powershell
   cd C:\jt-live-whisper
   powershell -ExecutionPolicy Bypass -File install.ps1
   ```
   Saat ditanya server GPU di akhir, isi alamat ② (pengenalan suara dikerjakan host GPU, jadi komputer pribadi tidak perlu kartu grafis yang bagus)
3. Atur server LLM: isi alamat Ollama ② saat pertama kali membuka WebUI (akan diingat)
4. Pintasan desktop yang dibuat dengan cara ini membuka WebUI lengkap; buatkan bookmark untuk karyawan: **`http://localhost:19781/simple`** (penginstal offline tidak mengalami hal ini: pintasan "Lingu Meeting Translator"-nya membuka halaman sederhana)

### Mac

```bash
mkdir -p ~/Apps
git clone https://github.com/fairy715/PCG-live-whisper.git ~/Apps/jt-live-whisper
cd ~/Apps/jt-live-whisper
bash install.sh
```

Saat pertama kali, izinkan "Screen & System Audio Recording" untuk Terminal (akan diminta), lalu tutup Terminal sepenuhnya dan buka kembali.

## Pembaruan

```bash
cd ~/Apps/jt-live-whisper        # Windows: cd C:\jt-live-whisper
git pull
./install.sh                     # Windows: .\install.ps1 (menambahkan paket yang diperlukan versi baru)
sudo systemctl restart jt-live-whisper-webui    # hanya di ①
```

Saat penulis asli merilis versi baru (aplikasi menampilkan "versi baru" saat dimulai), gabungkan dulu ke edisi grup, baru perbarui; jangan langsung memakai `--upgrade`. Pemeriksaan mingguan di GitHub membuka issue jika proyek asli memiliki pembaruan.

## Operasional

| Item | Lokasi / perintah |
|---|---|
| Status layanan, log kesalahan | `systemctl status jt-live-whisper-webui`, `journalctl -u jt-live-whisper-webui` |
| Daftar pekerjaan halaman sederhana | `group_data/jobs.json` |
| Log lengkap satu pekerjaan | `group_data/job_<id pekerjaan>.log` (karyawan melihat id pekerjaan di layar) |
| Rekaman yang diunggah karyawan | `recordings/simple/` |
| Notulen dan transkrip | `logs/` |
| Pemeriksaan kesehatan | `./install.sh --doctor` |

**Rekaman dan hasil tidak pernah dihapus otomatis**: rekaman rapat adalah data sensitif; bersihkan secara berkala sesuai aturan penyimpanan data perusahaan (misalnya simpan 90 hari).

### Laporan masalah (mulai r16)

* **Karyawan**: “Laporkan masalah” di bagian bawah halaman → tulis apa yang terjadi → “Buat laporan”. Browser mengunduh `PCG-report-<komputer>-<tanggal-jam>.zip`, lalu karyawan mengirimnya ke IT. Hanya bisa dibuat di komputer itu sendiri (log-nya milik komputer itu).
* **IT**: di halaman pengaturan, “Laporan masalah” untuk mengisi ke mana karyawan mengirim laporan (email atau grup Teams); ditampilkan ke karyawan. Alamat email juga menambahkan tombol “Email IT” (subjek dan deskripsi sudah terisi; karyawan melampirkan zip sendiri). “Buat file diagnostik komputer ini” di kartu yang sama membuatnya untuk IT; jika “Izinkan komputer dan ponsel lain menonton subtitle” aktif, IT juga bisa mengambilnya dari komputernya sendiri dengan kata sandi IT.
* **Isi zip**: `summary.txt` (versi, spesifikasi komputer, memori, disk, paket GPU, paket model, browser, deskripsi karyawan), `report.json` (data yang sama ditambah status dan error 20 pekerjaan rekaman terakhir serta parameter subtitle langsung), `config.json` (pengaturan, **kunci, kata sandi, dan hash diganti `***`**), `logs/` (400 baris terakhir `webui.log`, `webui-error.log`, `update.log`, `install.log`, `gpu_check.log`, dan log 3 pekerjaan terakhir, yang gagal lebih dulu).
* **Tidak ada di zip**: rekaman, transkrip, notulen, nama file rekaman, dan topik rapat. Log program mungkin berisi sebagian teks subtitle; karyawan bisa menghapus centang “Sertakan log program terbaru”.
* Setiap komputer hanya menyimpan 10 file diagnostik terakhir (`group_data\reports\`).
* File diagnostik mungkin berisi potongan rapat: **jangan ditempel di issue GitHub publik**. Templat “Laporan masalah” di GitHub hanya meminta versi, gejala, dan langkah.
