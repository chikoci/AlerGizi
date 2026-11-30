from typing import List, Optional
from pydantic import BaseModel, Field


class AllergenInfo(BaseModel):
    bahan: str = Field(description="Nama bahan dalam komposisi yang menjadi sumber alergen")
    kategori_alergen: str = Field(description="Kategori alergen resmi BPOM (misal: Susu, Gluten, Kedelai, Kacang, Telur, Ikan)")
    status_bahaya: str = Field(description="Tingkat risiko alergi: WASPADA atau BAHAYA")
    kutipan_pasal: str = Field(default="Peraturan BPOM No. 31/2018 Pasal 41-43", description="Dasar regulasi rujukan")


class GGLNutrisi(BaseModel):
    takaran_saji_gram: Optional[float] = Field(default=None, description="Takaran saji dalam gram/ml jika tertera")
    gula_gram: Optional[float] = Field(default=None, description="Kandungan gula per sajian (gram)")
    natrium_mg: Optional[float] = Field(default=None, description="Kandungan natrium per sajian (miligram)")
    lemak_total_gram: Optional[float] = Field(default=None, description="Kandungan lemak total per sajian (gram)")
    persen_gula_harian: Optional[float] = Field(default=None, description="Persentase terhadap batas harian Kemenkes (50g)")
    persen_natrium_harian: Optional[float] = Field(default=None, description="Persentase terhadap batas harian Kemenkes (2000mg)")
    persen_lemak_harian: Optional[float] = Field(default=None, description="Persentase terhadap batas harian Kemenkes (67g)")
    status_gula: str = Field(description="Kategori status: AMAN | WASPADA | BERLEBIH | TIDAK_DAPAT_DITENTUKAN")
    status_natrium: str = Field(description="Kategori status: AMAN | WASPADA | BERLEBIH | TIDAK_DAPAT_DITENTUKAN")
    status_lemak: str = Field(description="Kategori status: AMAN | WASPADA | BERLEBIH | TIDAK_DAPAT_DITENTUKAN")


class PemanisBuatanInfo(BaseModel):
    terdeteksi: bool = Field(description="Apakah terdapat bahan pemanis buatan")
    jenis_pemanis: List[str] = Field(default_factory=list, description="Daftar nama pemanis buatan yang ditemukan")
    peringatan_wajib: Optional[str] = Field(default=None, description="Kalimat peringatan wajib BPOM jika menggunakan pemanis buatan")


class ExecutionTraceStep(BaseModel):
    step: int = Field(description="Nomor urut langkah eksekusi agen")
    fase: str = Field(description="Tahapan siklus nalar-tindak (GUARDRAIL_INPUT, PERSEPSI_LLM, TOOL_CALL, RAG_RETRIEVAL, GUARDRAIL_OUTPUT)")
    nalar: str = Field(description="Alasan atau keputusan agen pada langkah ini")
    tool: Optional[str] = Field(default=None, description="Nama tool yang dipanggil jika ada")
    status_tool: str = Field(default="OK", description="Status eksekusi: OK | RETRY | GAGAL | DIBLOKIR | BATAS_TERCAPAI")
    ringkasan_hasil: str = Field(description="Ringkasan temuan atau keluaran pada langkah ini")
    keputusan: str = Field(description="Keputusan lanjut atau berhenti (LANJUT | BERHENTI)")


class GuardrailReport(BaseModel):
    lapis_aktif: List[str] = Field(
        default_factory=lambda: [
            "Lapis 1: Filter Masukan & Anti-Injection",
            "Lapis 2: Instruksi Sistem & Negative Constraints",
            "Lapis 3: Kewenangan Tool Terbatas (Kode Python)",
            "Lapis 4: Verifikasi Silang Keluaran & Anti-Override",
            "Lapis 5: Persetujuan Manusia (Human-in-the-Loop)"
        ],
        description="Daftar lapisan guardrails yang aktif menjaga eksekusi"
    )
    diblokir: bool = Field(default=False, description="Apakah permintaan diblokir oleh guardrails")
    alasan_blokir: Optional[str] = Field(default=None, description="Alasan penolakan jika diblokir guardrails")
    intervensi_output: List[str] = Field(default_factory=list, description="Catatan intervensi Lapis 4 saat mengoreksi keluaran model")
    memerlukan_hitl: bool = Field(default=False, description="Apakah kondisi mengharuskan konfirmasi sadar pengguna (HITL)")
    alasan_hitl: Optional[str] = Field(default=None, description="Mengapa konfirmasi manusia diperlukan")
    pesan_aksi_hitl: Optional[str] = Field(default=None, description="Penjelasan spesifik apa yang terjadi bila pengguna menyetujui aksi")


class AgentExecutionMeta(BaseModel):
    task_id: str = Field(default="", description="ID keadaan tugas tersimpan di luar percakapan")
    mode_eksekusi: str = Field(default="hybrid_agentic", description="Pola orkestrasi: hybrid_agentic (workflow + cabang agentic)")
    langkah_dijalankan: int = Field(default=0, description="Jumlah langkah yang benar-benar dijalankan")
    batas_langkah_maks: int = Field(default=5, description="Batas keras jumlah langkah (max_steps)")
    status_berhenti: str = Field(default="SELESAI", description="SELESAI | BATAS_LANGKAH_TERCAPAI | DIBLOKIR_GUARDRAIL | GAGAL_TOOL")
    model_digunakan: str = Field(default="gemini-3.5-flash-lite", description="Model LLM yang mengeksekusi persepsi")
    token_masuk: int = Field(default=0, description="Jumlah token prompt masuk (dari usage_metadata atau estimasi)")
    token_keluar: int = Field(default=0, description="Jumlah token keluaran (dari usage_metadata atau estimasi)")
    estimasi_token_total: int = Field(default=0, description="Total token masukan + keluaran")
    trace: List[ExecutionTraceStep] = Field(default_factory=list, description="Jejak langkah eksekusi yang dapat diaudit")


class ScanResponse(BaseModel):
    nama_produk: str = Field(description="Nama produk makanan atau estimasi kategori produk")
    status_keamanan_umum: str = Field(description="Status akhir: AMAN, PERINGATAN, BAHAYA, atau DITOLAK")
    ringkasan_eksekutif: str = Field(description="Penjelasan ringkas hasil audit dalam 1-2 kalimat bahasa manusia")
    alergen_terdeteksi: List[AllergenInfo] = Field(default_factory=list, description="Daftar seluruh alergen yang teridentifikasi")
    analisis_ggl: GGLNutrisi = Field(description="Analisis batas konsumsi Gula Garam Lemak Kemenkes")
    pemanis_buatan: PemanisBuatanInfo = Field(description="Analisis Bahan Tambahan Pangan pemanis buatan")
    referensi_regulasi: List[str] = Field(default_factory=list, description="Daftar pasal regulasi resmi yang ditarik dinamis melalui mesin RAG")
    rekomendasi_konsumen: str = Field(description="Anjuran porsi aman atau alternatif tindakan untuk konsumen")
    disclaimer_etis: str = Field(
        default="Sistem ini adalah asisten penilai label pangan awal, bukan pengganti diagnosis medis klinis atau jaminan ketiadaan reaksi anafilaksis berat.",
        description="Pernyataan batas tanggung jawab sistem"
    )
    guardrail_report: GuardrailReport = Field(default_factory=GuardrailReport, description="Laporan status pengaman 5 lapis guardrails")
    agent_meta: AgentExecutionMeta = Field(default_factory=AgentExecutionMeta, description="Metadata orkestrasi agentic, batas langkah, dan trace")


class ScanTextRequest(BaseModel):
    komposisi_teks: str = Field(description="Teks komposisi bahan dan nilai gizi makanan")
    profil_alergi: List[str] = Field(default_factory=list, description="Profil alergi pengguna (opsional, misal: ['Susu', 'Gluten'])")
    fokus_diabetes: bool = Field(default=False, description="Apakah pengguna sedang membatasi gula")
    fokus_hipertensi: bool = Field(default=False, description="Apakah pengguna sedang membatasi garam/natrium")
    fokus_lemak: bool = Field(default=False, description="Apakah pengguna sedang membatasi lemak/kolesterol")
    batas_langkah_maks: int = Field(default=8, ge=1, le=20, description="Batas keras jumlah langkah agen")
