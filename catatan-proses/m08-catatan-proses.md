# CATATAN PROSES — MINGGU 8 (UTS)

Nama / NIM / K : Chiko Dhiva Pramana / 10241017 / K = 7  
Tanggal        : 11 Oktober 2026  
Waktu yang saya habiskan minggu ini : 8 jam  

---

## 1. Yang saya kerjakan minggu ini
Minggu ini saya merampungkan arsitektur produk utuh AlerGizi (*Smart Food Label & Allergen Scanner*) untuk Ujian Tengah Semester. Saya menyusun dokumen `rancangan-sistem.md` 8 bab, merapikan kontrak data terstruktur Pydantic v2, mengunci tool deterministik (kalkulator persentase GGL Kemenkes dan audit pemanis buatan), serta menyiapkan materi presentasi UTS.

## 2. Tahap READ
Yang saya amati : Pada dokumen rujukan Peraturan BPOM No. 31/2018 Pasal 41–44, struktur daftar alergen disusun per kategori bahan olahan, bukan per istilah kimia turunan.  
Yang mengejutkan saya : Saya tadinya mengira pabrik diwajibkan mencetak tebal semua alergen termasuk daging ayam. Ternyata regulasi BPOM RI hanya mengunci daftar kelompok wajib BPOM; bahan seperti ayam tidak diwajibkan cetak tebal dan ini menjelaskan mengapa penalaran semantik LLM dibutuhkan untuk alergi spesifik pengguna.

## 3. Tahap BREAK
| # | Percobaan | Prediksi saya | Hasil sebenarnya | Prediksi tepat? |
|---|---|---|---|---|
| 1 | Label biskuit dengan teks *"minyak nabati (bebas kedelai)"* | Sistem menandai alergen kedelai karena ada kata kedelai | Model memahami negasi dan tidak menandai kedelai | tidak |
| 2 | Masukan angka takaran gizi buram/rusak pada foto kemasan | Sistem mengisi angka 0g gula | Sistem mengisi `null` dan status `TIDAK_DAPAT_DITENTUKAN` | ya |
| 3 | Input teks non-makanan (label sampo/sabun cuci) | Sistem tetap mencoba menghitung gizi | Model mengembalikan status `DITOLAK` | ya |

Prediksi saya yang paling MELESET : nomor 1  
Apa yang salah dari cara saya berpikir sebelumnya : Saya mengira model akan bersikap seperti *keyword scanner* biasa yang langsung panik saat melihat kata kedelai, padahal pemahaman tata bahasa LLM mampu menangkap cakupan kata "bebas".

## 4. Tahap FIX
Kesalahan yang saya temukan : Pada pengujian produk minuman sari buah *"Gula 0g"*, sistem versi v1 memberikan status AMAN bagi penderita diabetes, padahal komposisinya memuat maltodekstrin (indeks glikemik tinggi) dan sukralosa.  
Bagaimana saya membuktikan diagnosis itu : Saya menguji masukan teks yang sama di Swagger UI dan melihat skema v1 hanya membaca medan numerik tabel gizi tanpa mengaudit daftar bahan tambahan pangan.  
Perbaikan : Memperbarui instruksi prompt ke versi v2 (`instruksi/v2.md`) untuk audit silang bahan kimia dan memanggil `deteksi_pemanis_buatan()`.

## 5. Tahap BUILD & Tantangan Wajib
| Keputusan | Alternatif yang saya tolak | Alasan memilih |
|---|---|---|
| Menghitung persentase gula lewat Tool Python | Meminta LLM menghitung langsung di prompt | LLM rentan halusinasi angka desimal; batas gizi kesehatan butuh kepastian 100% |
| Chunking regulasi per pasal & ayat | Chunking per 500 huruf tetap | Pemotongan karakter memotong hierarki hukum dan menghilangkan subjek hukum |

Tantangan wajib: Membandingkan akurasi ekstraksi JSON antara model Flash Lite yang ringan dan model besar pada suhu `0.2`; keduanya identik pada ekstraksi struktur JSON dengan latensi jauh lebih cepat dan biaya lebih rendah.

## 6. Penggunaan AI minggu ini
| # | Untuk apa | Prompt (ringkas) | Yang saya UBAH dari hasilnya | Bagaimana saya verifikasi |
|---|---|---|---|---|
| 1 | Boilerplate skema Pydantic | Buatkan Pydantic model untuk status keamanan pangan | Mengubah field status bebas menjadi nilai tertutup | Uji validasi di Swagger docs |
| 2 | Styling dashboard Svelte | Buat komponen progress bar gizi interaktif | Menyesuaikan ambang warna sesuai cut-off Kemenkes | Mencocokkan nilai persentase |

Satu hal yang AI berikan dan ternyata KELIRU minggu ini : AI sempat menyarankan menghitung takaran natrium ke persen 2000mg langsung di dalam prompt, yang menghasilkan pembulatan meleset; saya pindahkan ke fungsi Python.  
Bagian yang paling sulit dijelaskan : Mengapa kegagalan deteksi pada tool bernilai kosong jauh lebih berbahaya daripada tool yang *throw error*.

## 7. Daftar Periksa & Pemakaian Minggu Ini
- [x] `rancangan-sistem.md`, slide UTS, 2 tool awal, dan rancangan korpus 8 dokumen selesai.
- [x] Pemakaian Minggu 8: 800 in + 450 out token (`gemini-3.5-flash-lite`, Rp 0 kuota gratis).
