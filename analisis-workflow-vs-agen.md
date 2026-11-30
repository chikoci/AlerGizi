# ANALISIS KOMPARATIF: WORKFLOW VS AGENT — AlerGizi

**Mata Kuliah:** Kapita Selekta: AI Engineering | 2 SKS — Ganjil 2026/2027  
**Mahasiswa:** Chiko Dhiva Pramana (NIM: 10241017) | **Kode Peserta K:** 7  
**Referensi Modul:** Blok D — Minggu 10 (`analisis-workflow-vs-agen.md`)

---

## 1. Identifikasi Tugas Berlangkah Majemuk

Pada **AlerGizi**, tugas audit label pangan olahan di dunia nyata tidak selalu selesai dalam satu putaran statis:
* **Masukan sangat beragam:** Ada kemasan tinggi gula tanpa alergen, ada kemasan bebas gula namun mengandung 3 alergen turunan (*whey*, *lesitin kedelai*, *tepung terigu*) dan 2 pemanis buatan (*sukralosa*, *asesulfam-K*), dan ada pula masukan non-pangan atau teks buram tanpa nilai gizi.
* **Kebutuhan berlangkah majemuk:**
  1. Memeriksa keamanan masukan (Lapis 1).
  2. Mengekstrak entitas bahan & angka gizi (Persepsi Multimodal).
  3. Menentukan dan menjalankan tool yang relevan tergantung temuan (jika ada angka gizi $\rightarrow$ kalkulasi GGL; jika terindikasi pemanis $\rightarrow$ cek BPOM No. 11/2019; untuk setiap kandidat alergen $\rightarrow$ kueri dinamis RAG pasal hukum BPOM).
  4. Memvalidasi silang status akhir (Lapis 4) dan memutuskan apakah manusia wajib menyetujui (Lapis 5 / HITL).

---

## 2. Perbandingan Dua Rancangan (Diagram Alur)

### Rancangan A: *Workflow* Tetap (Linear Berantai)
Seluruh langkah dan pemanggilan tool dieksekusi kaku dari awal hingga akhir tanpa mempertimbangkan temuan di tengah jalan:

```text
[Masukan Foto/Teks]
       │
       ▼
[1. Panggil LLM Ekstraksi]
       │
       ▼
[2. Jalankan hitung_persentase_ggl] ──► (Wajib jalan meski data kosong)
       │
       ▼
[3. Jalankan deteksi_pemanis_buatan] ─► (Wajib jalan meski bukan produk manis)
       │
       ▼
[4. Jalankan cari_regulasi_bpom 1x] ──► (Hanya kueri generik tunggal)
       │
       ▼
[5. Kembalikan JSON ke Pengguna]
```

### Rancangan B: Agen Penuh vs *Hybrid Agentic* (Orkestrasi Bercabang — **Dipilih**)
Persepsi awal dibatasi oleh *guardrails*, lalu siklus nalar–tindak memilih cabang tool secara dinamis berdasarkan temuan aktual, dengan batas keras `batas_langkah_maks = 8`:

```text
[Masukan Foto/Teks]
       │
       ▼
[1. Guardrail Lapis 1: Filter Masukan] ──(Injection/Rahasia?)──► [BERHENTI: DITOLAK (0 Token LLM)]
       │ (Lolos)
       ▼
[2. Persepsi LLM Multimodal] ──(Non-Pangan?)───────────────────► [BERHENTI: DITOLAK dengan Jujur]
       │ (Label Sah)
       ▼
┌─────────────────────────────────────────────────────────────┐
│  SIKLUS NALAR-TINDAK BERCABANG (Batas Keras: max_steps = 8) │
│                                                             │
│  • Ada angka gizi?  ──► Tool 1: hitung_persentase_ggl (1x)  │
│  • Ada teks bahan?  ──► Tool 2: deteksi_pemanis_buatan      │
│  • Tiap alergen/BTP ──► Tool 3: cari_regulasi_bpom (RAG)    │
│    (Dengan deduplikasi kueri agar tidak berputar ulang)     │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
[Guardrail Lapis 4: Verifikasi Silang & Anti-Override]
                               │
                               ▼
[Guardrail Lapis 5: Penentuan HITL] ──► [Simpan Task State Eksternal + Output JSON]
```

---

## 3. Perbandingan Lima Sumbu Evaluasi

| Sumbu Evaluasi | Rancangan A (*Workflow* Tetap) | Agen Penuh (*Fully Autonomous ReAct*) | **Pilihan: *Hybrid Agentic* (Bercabang Terbatas)** |
|---|---|---|---|
| **1. Keterdugaan** | Sangat tinggi (alur sama persis 100%). | Rendah (model bisa memilih urutan & mengulang kueri acak). | **Tinggi-Sedang** (langkah awal & akhir deterministik, cabang tool adaptif namun dibatasi `max_steps=8`). |
| **2. Biaya Token** | Tetap & murah (~1x panggilan LLM). | Mahal & tak terduga (setiap langkah memanggil ulang LLM dengan riwayat yang membengkak). | **Hemat & Terkendali** (1x persepsi LLM + eksekusi tool Python lokal Rp 0, penolakan Lapis 1 menghabiskan **0 token LLM**). |
| **3. Kemudahan Uji** | Mudah diuji per modul. | Sulit diuji karena jalur eksekusi non-deterministik. | **Mudah diuji** (`agent_orchestrator.py` memisahkan *task state* & mendukung *mock/override* tiap komponen). |
| **4. Penanganan Kegagalan** | Rapuh: jika 1 kueri RAG meleset atau API timeout, hasil cacat. | Bisa mencoba ulang sendiri, tetapi rawan *infinite loop* menghabiskan kuota. | **Tangguh**: retry 1x untuk kegagalan sementara tool + pemutusan paksa pada `max_steps` + fallback aman. |
| **5. Mutu Hasil** | Kaku: sitasi pasal sering terlalu umum untuk produk multi-alergen. | Kaya konteks, namun rawan melenceng dari skema jika terlalu bebas. | **Optimal**: sitasi pasal BPOM spesifik per alergen yang ditemukan, namun angka GGL dijamin bebas halusinasi. |

---

## 4. Keputusan Akhir & Bagian yang Sengaja TIDAK Dibuat Agentic

**Keputusan yang Dipilih:** Arsitektur ***Hybrid Agentic* (Orkestrasi Bercabang dengan Batas Langkah Keras)**.
* **Pertukaran yang Diterima:** Kami menukar sedikit kompleksitas kode orkestrator (`agent_orchestrator.py`) dan penyimpanan *task state* eksternal agar sistem mampu melakukan penarikan regulasi RAG secara adaptif untuk banyak alergen sekaligus tanpa membuang biaya pemanggilan LLM berulang di setiap iterasi tool.

**Bagian yang SENGAJA Tidak Dibuat Agentic:**
1. **Kalkulasi Persentase GGL (`hitung_persentase_ggl`):** Operasi pembagian matematis terhadap batas Kemenkes (50g / 2000mg / 67g) bersifat 100% deterministik. Menyerahkannya ke penalaran agen justru membuka risiko salah hitung (*arithmetic hallucination*).
2. **Validasi Batas Kewenangan & Anti-Injection (`guardrails.py`):** Keputusan menolak akses `../.env`, angka gizi negatif, atau mengoreksi status `BAHAYA` saat alergen cocok dengan profil pengguna **tidak boleh diserahkan kepada kebijaksanaan model AI**, melainkan ditegakkan kaku di kode Python (Lapis 1, 3, dan 4).
3. **Format Keluaran Akhir (`ScanResponse` Pydantic):** Skema JSON harus tetap statis dan tervalidasi ketat agar antarmuka Svelte tidak pernah gagal me-render laporan keselamatan pangan.

---

## 5. Tantangan Wajib: Perbandingan Biaya untuk 100 Permintaan

Mengacu pada data nyata di [`catatan-pemakaian.md`](catatan-pemakaian.md) dan profil tarif referensi model cepat Flash / Flash-Lite:
* Tarif acuan dokumentasi kontrak (`catatan-pemakaian.md`): **Input \$0,075 / 1M token** dan **Output \$0,30 / 1M token** (Kurs **Rp 16.000 / USD**).
* Rata-rata beban 1 permintaan khas AlerGizi (1 foto/teks label + JSON terstruktur): **~550 token masuk** dan **~250 token keluar**.

### A. Biaya 100 Permintaan — *Workflow* Tetap & *Hybrid Agentic* (1x Persepsi LLM + Tool Lokal)
* **Total Token Masuk (100 req):** $100 \times 550 = 55.000$ token $\rightarrow (55.000 / 1.000.000) \times \$0,075 \times 16.000 = \mathbf{Rp\ 66,00}$
* **Total Token Keluar (100 req):** $100 \times 250 = 25.000$ token $\rightarrow (25.000 / 1.000.000) \times \$0,30 \times 16.000 = \mathbf{Rp\ 120,00}$
* **Total Biaya 100 Permintaan:** **Rp 186,00** (~**Rp 1,86 per permintaan**; secara riil di kuota gratis Google AI Studio = **Rp 0**).

### B. Biaya 100 Permintaan — Agen Penuh (*Multi-Turn LLM Loop*) & Skenario Terburuk (*Worst-Case `max_steps = 8`*)
Jika setiap langkah pemanggilan tool mengirim ulang riwayat percakapan ke LLM (rata-rata 5 giliran pada kasus biasa, atau **8 giliran** pada skenario terburuk hingga batas langkah):
* **Skenario Agen Penuh Biasa (5 giliran LLM/req, konteks kumulatif ~3.500 token masuk + 900 token keluar):**
  * Input: $100 \times 3.500 = 350.000$ token $\rightarrow \text{Rp } 420,00$
  * Output: $100 \times 900 = 90.000$ token $\rightarrow \text{Rp } 432,00$
  * **Total:** **Rp 852,00** (**~4,58 kali lebih mahal** dibanding arsitektur *Hybrid Agentic*).
* **Skenario Terburuk (*Worst-Case* Mentok Batas Langkah `max_steps = 8` pada Agen Penuh):**
  * Input kumulatif hingga langkah ke-8 ($\pm 7.200$ token/req $\rightarrow 720.000$ token/100 req): **Rp 864,00**
  * Output hingga langkah ke-8 ($\pm 1.600$ token/req $\rightarrow 160.000$ token/100 req): **Rp 768,00**
  * **Total Biaya Terburuk 100 Permintaan:** **Rp 1.632,00** (**~8,77 kali lebih mahal** dari desain *Hybrid Agentic* kita, atau **Rp 16,32 per permintaan** pada kasus terburuk).

**Kesimpulan Pertukaran Biaya:**  
Dengan memilih pola **Hybrid Agentic (orkestrasi bercabang dengan eksekusi tool Python lokal + batas `max_steps=8`)**, kita memperoleh ketangkasan pemilihan cabang dan sitasi pasal dinamis tanpa membayar kelipatan biaya 4,6× hingga 8,8× seperti agen *multi-turn LLM* penuh.
