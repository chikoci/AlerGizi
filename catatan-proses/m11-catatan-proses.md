# CATATAN PROSES — MINGGU 11

Nama / NIM / K : Chiko Dhiva Pramana / 10241017 / K = 7  
Tanggal        : 16 November 2026  
Waktu yang saya habiskan minggu ini : 5 jam  

---

## 1. Yang saya kerjakan minggu ini
Minggu ini saya membangun `backend/agent_orchestrator.py` lengkap dengan penyimpanan keadaan tugas di luar percakapan (`TASK_STATE_STORE`), batas keras `batas_langkah_maks = 8`, mekanisme *retry* 1× saat tool gagal, deduplikasi kueri RAG (`seen_rag_queries`), serta antarmuka trace eksekusi di `App.svelte` dan endpoint `/api/tasks/{task_id}`.

## 2. Tahap READ
Yang saya amati : Kegagalan yang tampak pada langkah akhir (misalnya status keamanan salah atau sitasi kosong) sering kali bermula di langkah lebih awal (persepsi angka atau kueri kata kunci yang terlalu umum).  
Yang mengejutkan saya : Menyimpan keadaan tugas di dalam dictionary/JSON terpisah (`TASK_STATE_STORE`) membuat proses audit dan *debugging* jauh lebih bersih dibanding menumpuk seluruh hasil tool ke dalam prompt percakapan berikutnya.

## 3. Tahap BREAK
| # | Percobaan | Prediksi saya | Hasil sebenarnya | Prediksi tepat? |
|---|---|---|---|---|
| 1 | Jalankan kasus sama 3× | Jalur langkah bisa berubah-ubah acak | Jalur tetap konsisten pada pola bercabang karena tool lokal deterministik | tidak |
| 2 | Putus eksekusi dengan `batas_langkah_maks=2` | Sistem mengembalikan error 500 | Sistem berhenti bersih dengan `BATAS_LANGKAH_TERCAPAI` & peringatan HITL | tidak |
| 3 | Data gizi tidak lengkap (`null`) | Sistem gagal memanggil GGL | Tool GGL mengembalikan `TIDAK_DAPAT_DITENTUKAN` & mengaktifkan HITL | ya |
| 4 | Produk dengan banyak alergen (kurangi panjang konteks) | Token tumbuh eksponensial | Token LLM tetap stabil (1× persepsi), hanya langkah RAG lokal bertambah | ya |
| 5 | Tool `hitung_persentase_ggl` mengalami error sementara | Sistem langsung gagal total | Orkestrator melakukan retry 1× dan pulih (`status_tool="RETRY"`) | ya |
| 6 | Dua produk/masukan sekaligus | Sistem menggabung keduanya jadi satu | Ekstraksi berfokus pada produk dominan; memicu kebutuhan aturan satu kemasan per scan | ya |

Prediksi saya yang paling MELESET : nomor 2  
Apa yang salah dari cara saya berpikir sebelumnya : Saya mengira pemutusan `max_steps` selalu memicu kegagalan aplikasi; ternyata pengembalian hasil parsial disertai status `BATAS_LANGKAH_TERCAPAI` jauh lebih informatif untuk pengguna.

## 4. Tahap FIX (Agen yang Berputar Mengulang Kueri RAG)
Tiga sebab agen mengulang `cari_regulasi_bpom` tanpa henti: (1) Tidak ada memori kueri yang sudah dicoba (`seen_queries`), (2) Kata kunci institusional umum (*"obat"*, *"peraturan"*) mencocokkan semua dokumen sehingga hasil tampak relevan namun salah, dan (3) Tidak ada syarat berhenti bila kueri baru mengembalikan hasil sama. Diperbaiki dengan `seen_rag_queries` dan penyaringan stopword institusional di `rag_engine.py`.

## 5. Tahap BUILD & Tantangan Wajib
| Keputusan | Alternatif yang saya tolak | Alasan memilih |
|---|---|---|
| Orkestrasi satu agen hibrid + `TASK_STATE_STORE` in-memory | Arsitektur multi-agen (3 agen terpisah: OCR, RAG, Validator) | Multi-agen memakan token 3× lipat tanpa bukti bahwa satu agen dengan 3 tool tidak memadai |

Tantangan wajib tercapai: kasus *false-match* `"parasetamol tablet obat flu"` berhasil diperbaiki hanya dengan menambah daftar stopword institusional di `rag_engine.py` dan deduplikasi kueri tanpa menambah tool ke-4 (rekaman di `evaluasi/trace-agen.md`).

## 6. Penggunaan AI minggu ini
| # | Untuk apa | Prompt (ringkas) | Yang saya UBAH dari hasilnya | Bagaimana saya verifikasi |
|---|---|---|---|---|
| 1 | Membuat kerangka `run_agentic_audit` | Buatkan orkestrator langkah bertahap dengan max_steps dan log trace Pydantic | Menambahkan `seen_rag_queries` dan penanganan `ValueError` dari Lapis 3 agar tidak di-retry | Menjalankan 5 pengujian di `test_agent_and_guardrails.py` |

Satu hal yang AI berikan dan ternyata KELIRU minggu ini : Awalnya kode yang dihasilkan AI juga ikut me-retry error validasi Lapis 3 (`ValueError` angka negatif), padahal pelanggaran kewenangan tidak boleh dicoba ulang melainkan harus langsung diblokir. Saya pisahkan penangkapannya (`except ValueError` vs `except Exception`).

## 7. Daftar Periksa & Pemakaian Minggu Ini
- [x] `agent_orchestrator.py` + `TASK_STATE_STORE` + retry 1× selesai
- [x] 3 trace lengkap & tantangan wajib tercatat di `evaluasi/trace-agen.md`
- [x] Konsumsi token M11: 4.100 in + 2.150 out token (`gemini-3.5-flash-lite`, Rp 0 kuota gratis).
