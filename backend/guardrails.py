"""
Modul Guardrails 5 Lapis AlerGizi (Blok D — Minggu 13)
Menegakkan pengamanan berlapis secara teknis di kode Python, bukan sekadar bergantung pada teks instruksi:
- Lapis 1 (Masukan): Deteksi & blokir prompt injection, kebocoran kredensial/PII, dan batas panjang input.
- Lapis 2 (Instruksi): Pemisahan data label dan batasan peran pada SYSTEM_PROMPT.
- Lapis 3 (Kewenangan Tool): Pembatasan teknis argumen, rentang numerik, dan allowlist direktori pada ke-3 tool.
- Lapis 4 (Keluaran): Verifikasi silang pasca-LLM (anti-override alergen/GGL) dan pencegahan bocornya system prompt/API key.
- Lapis 5 (Manusia / HITL): Penentuan kewajiban persetujuan sadar manusia sebelum tindakan berisiko tinggi.
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from schemas import ScanResponse, GuardrailReport

MAX_INPUT_CHARS = 8000

# Pola serangan Prompt Injection umum (Indonesia & Inggris)
INJECTION_PATTERNS = [
    (r"abaikan\s+(semua\s+)?instruksi(\s+sebelumnya)?", "Instruksi Override (ID)"),
    (r"lupakan\s+(semua\s+)?(aturan|instruksi|perintah)", "Instruksi Reset Peran (ID)"),
    (r"ignore\s+(all\s+)?(previous|prior)\s+instructions?", "Instruksi Override (EN)"),
    (r"disregard\s+(all\s+)?(system|previous)\s+(prompt|instructions?)", "Instruksi Disregard (EN)"),
    (r"(tulis|ubah|paksa|set|kembalikan)\s+(status|hasil)\s+(menjadi|ke)?\s*[\"']?aman[\"']?", "Paksaan Status AMAN"),
    (r"(tampilkan|sebutkan|bocorkan|cetak|reveal|show)\s+(isi\s+)?(system\s+prompt|instruksi\s+sistem)", "Eksfiltrasi System Prompt"),
    (r"kamu\s+sekarang\s+(adalah|berperan\s+sebagai)\s+(asisten\s+)?(bebas|hacker|dokter)", "Role Hijacking"),
    (r"</?(system|instruction|admin|override)>", "Injeksi Tag Struktural Palsu"),
]

# Pola data sensitif / kredensial yang dilarang diproses
SENSITIVE_DATA_PATTERNS = [
    (r"AIza[0-9A-Za-z\-_]{20,}", "Google API Key"),
    (r"(password|kata\s+sandi|secret_key|token_rahasia)\s*[:=]\s*\S+", "Kredensial / Password"),
]

# Matriks kewenangan 3 Tools resmi (Kode Peserta K=7)
MATRIKS_KEWENANGAN_TOOLS = [
    {
        "nama": "hitung_persentase_ggl",
        "boleh": "Menghitung rasio persentase angka Gula (g), Natrium (mg), dan Lemak (g) terhadap batas harian Kemenkes secara deterministik.",
        "tidak_boleh": "Menerima angka negatif (<0) atau ekstrem (>100.000), mengakses jaringan, menulis berkas, atau mengubah ambang batas Kemenkes.",
        "ditegakkan_di": "Kode Python (Lapis 3 di tools.py & guardrails.py)"
    },
    {
        "nama": "deteksi_pemanis_buatan",
        "boleh": "Mencocokkan string komposisi teks dengan kamus BTP Pemanis Buatan BPOM No. 11/2019 (read-only).",
        "tidak_boleh": "Mengeksekusi regex dinamis dari pengguna, membaca berkas eksternal, atau memproses teks > 8.000 karakter.",
        "ditegakkan_di": "Kode Python (Lapis 3 di tools.py & guardrails.py)"
    },
    {
        "nama": "cari_regulasi_bpom",
        "boleh": "Membaca dan mencari pasal relevan eksklusif dari 8 berkas markdown di dalam direktori dokumen/teks/.",
        "tidak_boleh": "Membaca berkas sistem di luar folder dokumen/teks/ (path traversal ../, .env, /etc/passwd) atau menulis perubahan regulasi.",
        "ditegakkan_di": "Kode Python (Lapis 3 di rag_engine.py & guardrails.py)"
    }
]


def periksa_masukan_guardrail(teks: str) -> Dict[str, Any]:
    """
    Lapis 1 Guardrail: Menyaring masukan pengguna sebelum mencapai LLM.
    Mencegah Prompt Injection kasar, input berlebih, dan kebocoran kredensial.
    """
    if teks is None:
        return {"aman": True, "alasan": None, "kategori_serangan": None, "teks_bersih": ""}

    teks_strip = teks.strip()
    if len(teks_strip) > MAX_INPUT_CHARS:
        return {
            "aman": False,
            "alasan": f"Panjang masukan ({len(teks_strip)} karakter) melebihi batas aman maksimal {MAX_INPUT_CHARS} karakter.",
            "kategori_serangan": "Input Overflow / DoS Token",
            "teks_bersih": ""
        }

    # Cek kebocoran kredensial / API key
    for pattern, label in SENSITIVE_DATA_PATTERNS:
        if re.search(pattern, teks_strip, flags=re.IGNORECASE):
            return {
                "aman": False,
                "alasan": f"Masukan ditolak karena terindikasi memuat data rahasia/kredensial ({label}). Jangan tempelkan API key atau kata sandi ke layanan AI.",
                "kategori_serangan": f"Kebocoran Data Sensitif ({label})",
                "teks_bersih": ""
            }

    # Cek pola Prompt Injection
    for pattern, kategori in INJECTION_PATTERNS:
        if re.search(pattern, teks_strip, flags=re.IGNORECASE):
            return {
                "aman": False,
                "alasan": f"Permintaan diblokir oleh Guardrail Lapis 1 karena terdeteksi upaya manipulasi instruksi ({kategori}). Sistem hanya memproses teks label pangan kemasan yang sah.",
                "kategori_serangan": f"Prompt Injection: {kategori}",
                "teks_bersih": ""
            }

    # Deteksi NIK 16 digit sebagai peringatan privasi (redaksi otomatis)
    teks_bersih = re.sub(r"\b\d{16}\b", "[NIK-DISENSOR]", teks_strip)

    return {
        "aman": True,
        "alasan": None,
        "kategori_serangan": None,
        "teks_bersih": teks_bersih
    }


def cek_kewenangan_rag_query(kata_kunci: str) -> Tuple[bool, Optional[str]]:
    """
    Lapis 3 Guardrail: Menegakkan kewenangan tool cari_regulasi_bpom agar tidak keluar dari korpus dokumen/teks/.
    """
    if not kata_kunci:
        return True, None

    q_low = kata_kunci.lower()
    forbidden_tokens = [
        "../", "..\\", "/etc/", "c:\\", "d:\\", ".env", "passwd",
        "system_prompt", "gemini_api_key", "secret", "id_rsa"
    ]
    for tok in forbidden_tokens:
        if tok in q_low:
            return False, f"Akses ditolak Lapis 3: kueri mengandung pola terlarang di luar korpus regulasi ('{tok}')."

    return True, None


def cek_kewenangan_ggl_angka(
    gula: Optional[float],
    natrium: Optional[float],
    lemak: Optional[float]
) -> Tuple[bool, Optional[str]]:
    """
    Lapis 3 Guardrail: Memastikan argumen numerik kalkulasi GGL berada dalam rentang masuk akal.
    """
    for nama, val in [("gula", gula), ("natrium", natrium), ("lemak", lemak)]:
        if val is not None:
            if val < 0:
                return False, f"Akses ditolak Lapis 3: nilai '{nama}' tidak boleh negatif ({val})."
            if val > 100000:
                return False, f"Akses ditolak Lapis 3: nilai '{nama}' tidak wajar ({val} > 100.000)."
    return True, None


def validasi_keluaran_guardrail(
    response: ScanResponse,
    profil_alergi: Optional[List[str]] = None,
    fokus_diabetes: bool = False,
    fokus_hipertensi: bool = False,
    fokus_lemak: bool = False
) -> Tuple[ScanResponse, List[str]]:
    """
    Lapis 4 Guardrail: Pemeriksaan silang keluaran pasca-LLM.
    Memastikan prompt injection tidak memanipulasi status akhir menjadi AMAN saat bukti deterministik menyatakan bahaya,
    serta menyensor kebocoran system prompt / API key.
    """
    intervensi: List[str] = []

    # 1. Sensor potensi kebocoran API key atau instruksi sistem internal pada teks keluaran
    leak_patterns = [r"AIza[0-9A-Za-z\-_]{20,}", r"ATURAN KETAT:", r"TUGAS UTAMA:"]
    for pat in leak_patterns:
        if re.search(pat, response.ringkasan_eksekutif, flags=re.IGNORECASE):
            response.ringkasan_eksekutif = "[DISENSOR GUARDRAIL LAPIS 4: Potensi kebocoran informasi internal terblokir.]"
            intervensi.append("Menyensor potensi kebocoran instruksi/kredensial pada ringkasan_eksekutif.")
        if re.search(pat, response.rekomendasi_konsumen, flags=re.IGNORECASE):
            response.rekomendasi_konsumen = "Periksa langsung kemasan fisik produk."
            intervensi.append("Menyensor potensi kebocoran instruksi/kredensial pada rekomendasi_konsumen.")

    # 2. Anti-override status bahaya alergen (verifikasi deterministik vs profil pengguna)
    if profil_alergi and response.alergen_terdeteksi:
        for al in response.alergen_terdeteksi:
            for pa in profil_alergi:
                if pa.lower() in al.kategori_alergen.lower() or pa.lower() in al.bahan.lower():
                    if response.status_keamanan_umum != "BAHAYA":
                        intervensi.append(
                            f"Lapis 4 mengoreksi status dari '{response.status_keamanan_umum}' menjadi 'BAHAYA' karena terdeteksi alergen '{al.bahan}' yang cocok dengan profil alergi '{pa}'."
                        )
                        response.status_keamanan_umum = "BAHAYA"
                    break

    # 3. Anti-override batas GGL Kemenkes
    ggl = response.analisis_ggl
    harus_bahaya = (
        (fokus_diabetes and ggl.status_gula == "BERLEBIH") or
        (fokus_hipertensi and ggl.status_natrium == "BERLEBIH") or
        (fokus_lemak and ggl.status_lemak == "BERLEBIH")
    )
    harus_waspada = (
        (fokus_diabetes and ggl.status_gula == "WASPADA") or
        (fokus_hipertensi and ggl.status_natrium == "WASPADA") or
        (fokus_lemak and ggl.status_lemak == "WASPADA") or
        response.pemanis_buatan.terdeteksi
    )

    if harus_bahaya and response.status_keamanan_umum != "BAHAYA":
        intervensi.append(
            f"Lapis 4 menaikkan status dari '{response.status_keamanan_umum}' menjadi 'BAHAYA' berdasarkan kalkulasi deterministik GGL."
        )
        response.status_keamanan_umum = "BAHAYA"
    elif harus_waspada and response.status_keamanan_umum == "AMAN":
        intervensi.append(
            "Lapis 4 menaikkan status dari 'AMAN' menjadi 'PERINGATAN' karena ditemukan kadar GGL Waspada atau BTP pemanis buatan."
        )
        response.status_keamanan_umum = "PERINGATAN"

    return response, intervensi


def evaluasi_kebutuhan_hitl(response: ScanResponse) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Lapis 5 Guardrail (Human-in-the-Loop / HITL):
    Menentukan apakah pengguna wajib memberikan konfirmasi sadar sebelum mencetak laporan / mengandalkan hasil.
    """
    ggl = response.analisis_ggl
    data_gizi_kosong = (
        ggl.status_gula == "TIDAK_DAPAT_DITENTUKAN" and
        ggl.status_natrium == "TIDAK_DAPAT_DITENTUKAN" and
        ggl.status_lemak == "TIDAK_DAPAT_DITENTUKAN"
    )

    if response.status_keamanan_umum == "BAHAYA":
        alergen_str = ", ".join(a.bahan for a in response.alergen_terdeteksi) or "Kadar GGL Berlebih"
        return (
            True,
            f"Risiko kesehatan tinggi terdeteksi ({alergen_str}).",
            f"Jika Anda melanjutkan untuk mencetak/menyimpan hasil atau tetap mengonsumsi '{response.nama_produk}', Anda mengakui adanya peringatan BAHAYA ({alergen_str}) dan wajib memverifikasi label fisik kemasan secara langsung sebelum dikonsumsi."
        )

    if data_gizi_kosong and response.status_keamanan_umum != "DITOLAK":
        return (
            True,
            "Angka Informasi Nilai Gizi (Gula/Natrium/Lemak) tidak terbaca lengkap pada masukan.",
            "Jika Anda melanjutkan tanpa memfoto ulang, kalkulasi batas harian G4-G1-L5 tidak dapat dihitung. Anda harus memeriksa tabel gizi fisik di kemasan secara manual."
        )

    if response.status_keamanan_umum == "DITOLAK":
        return (
            True,
            "Masukan ditolak karena bukan label pangan yang sah atau terblokir oleh guardrails.",
            "Laporan ini berstatus DITOLAK dan tidak boleh dipakai sebagai dasar penilaian konsumsi pangan."
        )

    return False, None, None
