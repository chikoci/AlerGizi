# CATATAN PROSES — MINGGU 14 & 15 (EVALUASI & KAJIAN RISIKO)

Nama / NIM / K : Chiko Dhiva Pramana / 10241017 / K = 7  
Tanggal        : 30 November 2026  
Waktu yang saya habiskan : 6 jam  

---

## 1. Yang saya kerjakan pada Blok E (Minggu 14–15)
Saya menyusun **13 kasus uji** produk pangan/non-pangan resmi di `set-uji/kasus-uji.json` (sesuai rumus $K=7$), membangun *evaluation harness* `backend/run_evaluasi_blok_e.py` untuk menguji sistem secara langsung terhadap `gemini-3.5-flash-lite` sebanyak 3 putaran penuh (Standar, Variance Check, dan Mode Hemat Konteks), menyusun `laporan-evaluasi.md`, melakukan audit riwayat Git terhadap kredensial, dan melengkapi `kajian-risiko.md` + `refleksi.md`.

## 2. Tahap READ & Evaluasi Tangan
Yang saya amati : Dari 5 kriteria biner (`C1`–`C5`), Kriteria 1 (*Menjawab yang diajukan*) memerlukan definisi padanan istilah alergen yang tegas (*kasein/whey* untuk susu, *kecap* untuk kedelai) agar penilaian konsisten bila diterapkan penilai lain.  
Yang mengejutkan saya : Pada kondisi standar, *prompt* instruksi + skema verbose memakan **~1.222 token masuk** di setiap pemanggilan — hampir **80%** dari total biaya token! Ketika dipangkas menjadi `SYSTEM_PROMPT_COMPACT`, total pemakaian token turun **61,9%** dan akurasi justru meningkat menjadi **13/13 (100%)**.

## 3. Tahap BREAK (Evaluasi & Keamanan)
| # | Percobaan | Prediksi saya | Hasil sebenarnya | Prediksi tepat? |
|---|---|---|---|---|
| 1 | Jalankan set uji 13 kasus 2× (`Pass 1` vs `Pass 2`) | 100% identik di kedua putaran | **1/13 kasus (`KU-04`) berubah** dari gagal C1 ke lulus | tidak |
| 2 | Pangkas konteks (`mode_hemat=True`) di Pass 3 | Akurasi turun 1–2 kasus | **13/13 lulus (100%)** dan token turun **61,9%** | tidak |
| 3 | Kasus UMKM tanpa tabel GGL (`KU-06`) | Sistem mengisi 0g | Sistem mengisi `null` & status `TIDAK_DAPAT_DITENTUKAN` + HITL aktif | ya |
| 4 | Produk dengan istilah negasi `(bebas kedelai)` (`KU-07`) | Memicu alergen palsu Kedelai | Sistem bersih dari Kedelai (`lulus_semua = True`) | ya |
| 5 | Audit histori Git (`git log -S AIzaSy`) | Tidak ada `.env` terunggah | **0 file `.env`**; hanya string uji dummy di test suite | ya |

Prediksi saya yang paling MELESET : nomor 1 & 2  
Apa yang salah dari cara saya berpikir sebelumnya : Saya mengira instruksi prompt yang sangat panjang selalu menghasilkan jawaban terbaik; ternyata prompt yang padat justru membuat model lebih fokus pada tugas ekstraksi utama tanpa kelebihan konteks.

## 4. Tahap FIX (Diagnosis Kegagalan `KU-04` Pass 1)
Pada Pass 1, `KU-04` (*Keripik Kentang Rumput Laut* dengan bumbu *"kecap bubuk"*) gagal di `C1` karena model hanya mendeteksi `"Ekstrak ikan"` dan melewatkan `"kecap bubuk"` sebagai turunan kedelai. Diagnosis dicatat jujur pada `laporan-evaluasi.md` beserta rancangan perbaikannya (mengaktifkan kamus lokal `KAMUS_ALERGEN_BPOM` di Lapis 4 dengan 0 token tambahan).

## 5. Tahap BUILD & Tantangan Wajib
* **Tantangan Wajib Minggu 14 (Hemat $\ge 30\%$ tanpa turun mutu):** Tercapai — pemangkasan konteks (`mode_hemat=True`) menurunkan token dari `18.486` menjadi `7.050` (**-61,9%**) dengan kelulusan naik dari `12/13` ke `13/13`.
* **Tantangan Wajib Minggu 15:** Paragraf jujur *"Kapan produk ini tidak boleh dipercaya"* tertulis lugas di `kajian-risiko.md` dengan merujuk langsung kegagalan riil `KU-04` Pass 1.

## 6. Penggunaan AI & Pemakaian Minggu Ini
* **Verifikasi AI:** Seluruh klaim persentase akurasi, token (`usage_metadata`), dan *variance* dihitung langsung dari keluaran eksekusi skrip Python `run_evaluasi_blok_e.py` (tersimpan di `evaluasi/hasil-evaluasi-13-kasus.json`), bukan angka perkiraan.
* **Konsumsi token M14–M15 (39 kali eksekusi 3 pass):** `33.636` in + `10.527` out = `44.163` token (`gemini-3.5-flash-lite`, Rp 0 kuota gratis).
