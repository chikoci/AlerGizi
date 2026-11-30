# CATATAN PROSES — MINGGU 12 (STUDI KASUS & PEER REVIEW)

Nama / NIM / K : Chiko Dhiva Pramana / 10241017 / K = 7  
Tanggal        : 23 November 2026  
Waktu yang saya habiskan minggu ini : 3 jam  

---

## 1. Yang saya kerjakan minggu ini
Minggu ini saya tidak menambah fitur agen baru sesuai aturan Blok D Minggu 12, melainkan melakukan pembedahan kritis terhadap studi kasus arsitektur agen produksi (ASDOS-AI & GuruPintar), menyusun skenario serangan masukan berpasangan, serta melakukan *peer review* antar-rekan dan menindaklanjuti masukan antarmuka/model pada AlerGizi.

## 2. Tahap READ — Pembedahan Studi Kasus
1. **Bagian agentic vs non-agentic:** Titik keputusan dan pencarian referensi dibuat adaptif, sedangkan penyimpanan nilai, autentikasi, dan kalkulasi tetap deterministik.
2. **Keterlibatan manusia (HITL):** Tindakan berdampak permanen atau yang memengaruhi pihak luar (rilis nilai / umpan balik resmi) tetap melalui peninjauan manusia.
3. **Penanganan ketidaktahuan:** Sistem produksi yang baik menolak atau mengeskalasi ke manusia saat dokumen tidak ditemukan, bukan mengarang jawaban.
4. **Pemilihan model:** Tugas rutin ekstraksi memakai model ringan (Flash Lite), menghindari biaya model besar di semua titik.
5. **Observabilitas:** Mencatat *execution trace* dan penggunaan token sangat vital untuk evaluasi biaya dan audit pasca-insiden.
6. **Yang sengaja tidak dibangun:** Otomasi keputusan penuh tanpa pengawasan manusia sengaja dihindari.

## 3. Tahap BREAK & Kritik Arsitektur
* **Keputusan yang layak dipinjam ke AlerGizi:** (1) Pemisahan *task state* dan trace eksekusi yang mudah diaudit, serta (2) Keharusan persetujuan sadar manusia sebelum keluaran berisiko tinggi (seperti produk status `BAHAYA` pada alergi fatal) dicetak atau diandalkan.
* **Keputusan yang TIDAK cocok untuk AlerGizi:** Menyimpan seluruh riwayat percakapan jangka panjang pengguna (*long-term user health memory*), karena AlerGizi harus menghindari penyimpanan data riwayat kesehatan pribadi untuk meminimalkan risiko kebocoran privasi.

## 4. Tindak Lanjut Masukan & Temuan Teknis Minggu Ini
* Dari hasil uji coba antarmuka Svelte & konektivitas API bersama rekan, ditemukan masalah keterlambatan/hang UI bila backend belum menyala dan kendala model lama `gemini-2.5-flash` yang dinonaktifkan untuk key baru serta lonjakan *503* pada varian standard.
* Tindak lanjut konkret: Memindahkan *endpoint* default ke `gemini-3.5-flash-lite` yang lebih cepat dan stabil, serta menambahkan `AbortController` batas waktu 25 detik di `frontend/src/App.svelte`.

## 5. Daftar Periksa & Pemakaian Minggu Ini
- [x] Pembedahan 6 pertanyaan studi kasus & 3 kritik terstruktur selesai
- [x] Pembaruan antarmuka frontend & pemakaian token M12: 3.600 in + 1.950 out token (`gemini-3.5-flash-lite`, Rp 0 kuota gratis).
