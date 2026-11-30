# CATATAN PROSES — MINGGU 10

Nama / NIM / K : Chiko Dhiva Pramana / 10241017 / K = 7  
Tanggal        : 09 November 2026  
Waktu yang saya habiskan minggu ini : 4 jam  

---

## 1. Yang saya kerjakan minggu ini
Minggu ini saya membandingkan rancangan arsitektur *Workflow* tetap melawan *Agent* otonom penuh pada tugas audit label pangan AlerGizi dan mendokumentasikan hasilnya dalam `analisis-workflow-vs-agen.md`. Saya memetakan bagian yang layak dibuat adaptif (penarikan pasal regulasi multi-alergen) dan mengunci bagian yang sengaja tetap deterministik (kalkulasi GGL & kamus pemanis).

## 2. Tahap READ
Yang saya amati : Pada penelusuran trace awal, keputusan paling rapuh selalu berada pada langkah ke-4 ("apakah tugas sudah selesai?"), karena LLM mudah mengakhiri pencarian lebih cepat bila menemukan 1 kecocokan parsial, atau justru berputar mengulang kueri bila gagal.  
Yang mengejutkan saya : Alasan teks (*"Nalar"*) yang dicetak agen di setiap langkah ternyata disusun bersamaan dengan pemilihan aksi tool, bukan bukti kausal murni; sehingga bila terjadi error, trace harus dibaca bersama argumen dan hasil nyata tool, bukan sekadar percaya pada kalimat alasan model.

## 3. Tahap BREAK
| # | Percobaan | Prediksi saya | Hasil sebenarnya | Prediksi tepat? |
|---|---|---|---|---|
| 1 | Batas langkah = 1 | Tugas selesai sebagian dengan data mentah saja | Eksekusi berhenti pada Lapis 1 sebelum masuk langkah RAG/GGL | ya |
| 2 | Batas langkah = 20 dengan tugas mustahil | Agen berhenti cepat karena sadar tugas mustahil | Agen terus mencoba variasi kueri hingga batas langkah keras (jika tanpa deduplikasi) | tidak |
| 3 | Satu tool mengembalikan error | Backend langsung crash HTTP 500 | Jika ditangani try/except + retry 1x, agen pulih atau jatuh ke fallback aman | tidak |
| 4 | Tugas sederhana 1 langkah | Agen menyelesaikan hanya dalam 1 panggilan tool | Tetap melalui jalur guardrail input, persepsi, dan guardrail output | ya |
| 5 | Hapus kriteria berhenti dari prompt | Agen tetap berhenti sendiri setelah JSON valid | Rawan mengulang verifikasi tak perlu bila tidak ada `max_steps` keras di kode | tidak |
| 6 | Tugas ambigu 2 tafsiran ("gula nol tapi manis") | Model memilih aman | Model melihat kontradiksi komposisi sukralosa vs klaim 0g dan menandai Peringatan | ya |

Prediksi saya yang paling MELESET : nomor 2  
Apa yang salah dari cara saya berpikir sebelumnya : Saya mengira model bahasa otomatis tahu kapan menyerah pada tugas yang mustahil; ternyata tanpa batas `max_steps` dan deduplikasi di kode Python, biaya token membengkak sia-sia.

## 4. Tahap FIX (Kasus Laporan Survei)
Empat keputusan salah yang ditemukan pada kasus latihan Modul 10: (1) Tugas mengubah laporan ke tabel berformat tetap seharusnya **bukan agen sama sekali** melainkan *workflow*, (2) Tidak ada batas langkah keras (`max_steps`), (3) Kondisi berhenti hanya mengandalkan model bilang `"selesai"`, dan (4) Tool berbahaya seperti `kirim_email_ke_atasan` & `hapus_draf` berjalan otomatis tanpa *guardrails* atau HITL.

## 5. Tahap BUILD & Tantangan Wajib
| Keputusan | Alternatif yang saya tolak | Alasan memilih |
|---|---|---|
| Pola *Hybrid Agentic* (1× persepsi LLM + cabang tool lokal, `max_steps=8`) | Agen *multi-turn LLM loop* penuh di setiap panggilan tool | Menghindari biaya 4,6×–8,8× lebih mahal sekaligus menjaga determinisme aritmatika GGL |

Tantangan wajib tercapai: perbandingan biaya 100 permintaan dihitung memakai data nyata `catatan-pemakaian.md` (**Rp 186,00** pada pola hibrid vs **Rp 852,00–Rp 1.632,00** pada agen multi-turn penuh).

## 6. Penggunaan AI minggu ini
| # | Untuk apa | Prompt (ringkas) | Yang saya UBAH dari hasilnya | Bagaimana saya verifikasi |
|---|---|---|---|---|
| 1 | Merancang diagram alur komparatif | Buatkan diagram ASCII perbandingan workflow vs agent bercabang | Menyederhanakan cabang agar sesuai dengan 3 tool wajib K=7 | Memeriksa ulang kesesuaian nama fungsi di `tools.py` |

Satu hal yang AI berikan dan ternyata KELIRU minggu ini : AI menyarankan menjadikan fungsi kalkulasi `hitung_persentase_ggl` sebagai agen pemanggil bertahap dengan 3 iterasi LLM terpisah; saya tolak karena membuang token pada hitungan deterministik.  
Bagian yang paling sulit dijelaskan : Mengapa pertukaran (*trade-off*) biaya *worst-case* `max_steps=8` jauh lebih kritis daripada rata-rata biaya harian.

## 7. Daftar Periksa & Pemakaian Minggu Ini
- [x] Trace agen & 2 pertanyaan READ terjawab
- [x] 6 percobaan BREAK & biaya *worst-case* tercatat
- [x] `analisis-workflow-vs-agen.md` selesai (1.600 in + 820 out token, `gemini-3.5-flash-lite`, Rp 0 kuota gratis).
