# REFLEKSI AKHIR — AlerGizi

**Nama / NIM / K:** Chiko Dhiva Pramana / 10241017 / Kode Peserta $K=7$  
**Program Studi:** Sistem Informasi — Institut Teknologi Kalimantan (ITK)

---

### 1. Keputusan rancangan apa yang paling Anda sesali, dan apa yang akan Anda lakukan berbeda?
Keputusan yang paling saya sesali adalah **terlalu awal menggantungkan alur pada satu model generasi spesifik (`gemini-2.5-flash`) di kode dan dokumentasi** tanpa menyiapkan lapisan abstraksi *fallback* dan skrip pengujian set uji (*batch evaluation harness*) sejak awal Blok B. Ketika model tersebut dinonaktifkan untuk kunci API baru dan model lain mengalami lonjakan trafik *503 UNAVAILABLE*, aplikasi sempat terhenti total dan mengharuskan pembaruan sinkron di banyak file. Jika mengulang dari awal, saya akan memasang *model gateway* dengan daftar *fallback* otomatis serta kerangka *test harness* otomatis sejak Minggu 5.

### 2. Kesalahan apa yang Anda buat sepanjang semester yang tidak tertangkap oleh siapa pun kecuali Anda sendiri?
Ada dua kesalahan yang saya temukan sendiri sebelum diuji orang lain: **pertama**, pada antarmuka `ScanResponse` di TypeScript `frontend/src/App.svelte`, saya sempat melewatkan definisi field `referensi_regulasi?: string[]` meskipun kode HTML tabel sudah memanggilnya, sehingga menghasilkan 4 peringatan tipe di editor; **kedua**, pada tahap awal pengembangan UI, tombol cetak sertifikat laporan hanya menampilkan teks peringatan tanpa benar-benar menahan fungsi `window.print()` saat status produk `BAHAYA`. Kedua celah itu saya temukan saat audit mandiri dan langsung saya perbaiki dengan `svelte-check` hingga 0 error serta logika penahanan `handlePrintClick()`.

### 3. Bagaimana AI membantu Anda, dan di titik mana ia menyesatkan Anda?
AI sangat membantu mempercepat pembuatan boilerplate antarmuka Svelte, penyusunan unit test, dan penataan struktur JSON Schema Pydantic sehingga saya bisa fokus merancang aturan regulasi pangan BPOM/Kemenkes. Namun AI beberapa kali menyesatkan pada tiga titik kritis: (1) saat awal merancang perhitungan GGL, AI menyarankan agar penghitungan persentase gula/natrium dilakukan langsung oleh LLM di dalam prompt — yang berisiko menghasilkan pembulatan keliru; (2) saat menangani pelanggaran batas kewenangan tool (`ValueError`), AI sempat menyarankan mekanisme *retry* otomatis seperti error jaringan biasa padahal pelanggaran otoritas tidak boleh dicoba ulang; dan (3) pada beberapa draf awal, AI menyarankan pustaka berat seperti ChromaDB yang justru tidak diperlukan untuk 8 dokumen hukum ringkas yang lebih akurat dan cepat diproses lewat *pasal-based chunking in-memory*.

### 4. Kalau produk Anda dipakai orang sungguhan mulai besok, apa yang paling membuat Anda khawatir?
Kekhawatiran terbesar saya adalah **ketergantungan pengguna berisiko anafilaksis berat terhadap foto kemasan yang buram, terlipat, atau memiliki *indirect prompt injection* secara visual**. Meskipun sistem sudah dilengkapi deteksi alergen 10 kelompok BPOM, kalkulasi deterministik GGL, guardrails Lapis 4, dan konfirmasi *Human-in-the-Loop*, kesalahan baca satu kata kecil (*typo OCR* pada foto pantulan cahaya minimarket yang mengkilap) atau bahan alergen non-standar yang ditulis dengan istilah industri lokal tetap berpotensi menimbulkan *false negative* yang fatal secara medis. Oleh karena itu, AlerGizi tidak boleh pernah diposisikan sebagai pengganti pemeriksaan mata langsung pada fisik kemasan maupun nasihat dokter.
