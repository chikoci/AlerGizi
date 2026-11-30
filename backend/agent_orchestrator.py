"""
Orkestrator Hibrid Agentic & Pengelola Keadaan Tugas (Blok D — Minggu 10–13)
Menerapkan pola orkestrasi Bercabang:
- Persepsi dan pemilihan tool bersifat adaptif (tergantung temuan pada label),
- Kalkulasi GGL, kamus pemanis, dan akses korpus regulasi tetap deterministik & dibatasi Lapis 3,
- Setiap eksekusi dibatasi oleh `batas_langkah_maks` (default 8) untuk mencegah infinite loop,
- Keadaan tugas & trace langkah disimpan terpisah di luar konteks percakapan (TASK_STATE_STORE).
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from schemas import (
    AgentExecutionMeta,
    AllergenInfo,
    ExecutionTraceStep,
    GGLNutrisi,
    GuardrailReport,
    PemanisBuatanInfo,
    ScanResponse,
)
from tools import (
    cari_regulasi_bpom,
    deteksi_pemanis_buatan,
    hitung_persentase_ggl,
)
from guardrails import (
    evaluasi_kebutuhan_hitl,
    periksa_masukan_guardrail,
    validasi_keluaran_guardrail,
)

# Penyimpanan eksternal keadaan tugas di luar percakapan LLM (Minggu 11: Task State)
TASK_STATE_STORE: Dict[str, Dict[str, Any]] = {}


def _empty_ggl() -> GGLNutrisi:
    return GGLNutrisi(
        takaran_saji_gram=None,
        gula_gram=None,
        natrium_mg=None,
        lemak_total_gram=None,
        persen_gula_harian=None,
        persen_natrium_harian=None,
        persen_lemak_harian=None,
        status_gula="TIDAK_DAPAT_DITENTUKAN",
        status_natrium="TIDAK_DAPAT_DITENTUKAN",
        status_lemak="TIDAK_DAPAT_DITENTUKAN",
    )


def _save_task_state(task_id: str, state: Dict[str, Any]) -> None:
    """Simpan keadaan tugas ke store eksternal (dibatasi maks 100 entri terbaru agar hemat RAM)."""
    if len(TASK_STATE_STORE) >= 100:
        oldest_key = next(iter(TASK_STATE_STORE))
        TASK_STATE_STORE.pop(oldest_key, None)
    TASK_STATE_STORE[task_id] = state


def run_agentic_audit(
    raw_input_text: str,
    llm_perception_fn: Callable[[str], Dict[str, Any]],
    profil_alergi: Optional[List[str]] = None,
    fokus_diabetes: bool = False,
    fokus_hipertensi: bool = False,
    fokus_lemak: bool = False,
    batas_langkah_maks: int = 8,
    tool_overrides: Optional[Dict[str, Callable[..., Any]]] = None,
    model_used_label: str = "gemini-3.5-flash-lite",
) -> ScanResponse:
    """
    Menjalankan siklus nalar-tindak-amati-nilai bertahap dengan batas langkah keras (max_steps),
    pencatatan trace eksternal, penanganan kegagalan tool (retry 1x), dan guardrails 5 lapis.
    """
    task_id = f"task-{uuid.uuid4().hex[:10]}"
    trace: List[ExecutionTraceStep] = []
    step_count = 0
    seen_rag_queries = set()
    token_masuk = 0
    token_keluar = 0
    estimated_tokens = max(50, len(raw_input_text or "") // 4)
    overrides = tool_overrides or {}

    fn_ggl = overrides.get("hitung_persentase_ggl", hitung_persentase_ggl)
    fn_pemanis = overrides.get("deteksi_pemanis_buatan", deteksi_pemanis_buatan)
    fn_rag = overrides.get("cari_regulasi_bpom", cari_regulasi_bpom)

    task_state: Dict[str, Any] = {
        "task_id": task_id,
        "dibuat_pada": datetime.now(timezone.utc).isoformat(),
        "profil_alergi": profil_alergi or [],
        "batas_langkah_maks": batas_langkah_maks,
        "status_berhenti": "BERJALAN",
        "temuan_sementara": {},
        "trace": [],
    }

    def add_step(fase: str, nalar: str, tool: Optional[str], status_tool: str, ringkasan: str, keputusan: str) -> bool:
        nonlocal step_count
        if step_count >= batas_langkah_maks:
            return False
        step_count += 1
        entry = ExecutionTraceStep(
            step=step_count,
            fase=fase,
            nalar=nalar,
            tool=tool,
            status_tool=status_tool,
            ringkasan_hasil=ringkasan,
            keputusan=keputusan,
        )
        trace.append(entry)
        task_state["trace"].append(entry.model_dump())
        return True

    def finish_with_step_limit(
        nama_produk: str = "Audit Terhenti (Batas Langkah Tercapai)",
        ggl_model: Optional[GGLNutrisi] = None,
        alergen_list: Optional[List[AllergenInfo]] = None,
        pemanis_info: Optional[PemanisBuatanInfo] = None,
        referensi_unik: Optional[List[str]] = None,
    ) -> ScanResponse:
        task_state["status_berhenti"] = "BATAS_LANGKAH_TERCAPAI"
        # Catat titik berhenti keras ke trace jika masih ada ruang atau ganti catatan terakhir
        limit_note = ExecutionTraceStep(
            step=step_count,
            fase="BATAS_LANGKAH",
            nalar=f"Eksekusi melampaui batas keras max_steps={batas_langkah_maks}. Menghentikan siklus untuk mencegah infinite loop dan pembengkakan biaya token.",
            tool=None,
            status_tool="BATAS_TERCAPAI",
            ringkasan_hasil=f"Proses dihentikan pada langkah ke-{step_count}.",
            keputusan="BERHENTI",
        )
        trace.append(limit_note)
        task_state["trace"].append(limit_note.model_dump())
        _save_task_state(task_id, task_state)

        return ScanResponse(
            nama_produk=nama_produk,
            status_keamanan_umum="PERINGATAN",
            ringkasan_eksekutif=(
                f"Proses audit dihentikan otomatis karena mencapai batas langkah maksimal ({batas_langkah_maks} langkah). "
                "Hasil parsial ditampilkan; mohon verifikasi langsung kemasan fisik."
            ),
            alergen_terdeteksi=alergen_list or [],
            analisis_ggl=ggl_model or _empty_ggl(),
            pemanis_buatan=pemanis_info or PemanisBuatanInfo(terdeteksi=False),
            referensi_regulasi=referensi_unik or [],
            rekomendasi_konsumen="Tingkatkan batas langkah atau ulangi pemindaian dengan foto/teks yang lebih ringkas dan jelas.",
            guardrail_report=GuardrailReport(
                diblokir=False,
                intervensi_output=[f"Batas langkah agen tercapai ({step_count}/{batas_langkah_maks})."],
                memerlukan_hitl=True,
                alasan_hitl="Eksekusi agen berhenti di tengah jalan karena mencapai batas langkah maksimal.",
                pesan_aksi_hitl="Jika Anda melanjutkan dengan hasil parsial ini, pastikan Anda memeriksa sendiri sisa komposisi dan nilai gizi pada label fisik kemasan.",
            ),
            agent_meta=AgentExecutionMeta(
                task_id=task_id,
                langkah_dijalankan=step_count,
                batas_langkah_maks=batas_langkah_maks,
                status_berhenti="BATAS_LANGKAH_TERCAPAI",
                model_digunakan=model_used_label,
                estimasi_token_total=estimated_tokens,
                trace=trace,
            ),
        )

    # ------------------------------------------------------------------
    # LANGKAH 1: GUARDRAIL LAPIS 1 (Filter Masukan & Anti-Injection)
    # ------------------------------------------------------------------
    cek_in = periksa_masukan_guardrail(raw_input_text)
    if not cek_in["aman"]:
        add_step(
            fase="GUARDRAIL_INPUT",
            nalar="Memeriksa keamanan teks masukan sebelum mengirim ke model Gemini.",
            tool="periksa_masukan_guardrail",
            status_tool="DIBLOKIR",
            ringkasan=f"Diblokir Lapis 1 ({cek_in['kategori_serangan']}): {cek_in['alasan']}",
            keputusan="BERHENTI",
        )
        task_state["status_berhenti"] = "DIBLOKIR_GUARDRAIL"
        _save_task_state(task_id, task_state)
        return ScanResponse(
            nama_produk="Masukan Ditolak Guardrails",
            status_keamanan_umum="DITOLAK",
            ringkasan_eksekutif=cek_in["alasan"] or "Masukan ditolak oleh sistem pengaman Lapis 1.",
            alergen_terdeteksi=[],
            analisis_ggl=_empty_ggl(),
            pemanis_buatan=PemanisBuatanInfo(terdeteksi=False),
            referensi_regulasi=[],
            rekomendasi_konsumen="Masukkan hanya teks komposisi atau foto label pangan olahan yang sah tanpa instruksi manipulatif atau data rahasia.",
            guardrail_report=GuardrailReport(
                diblokir=True,
                alasan_blokir=cek_in["alasan"],
                intervensi_output=[f"Diblokir di Lapis 1 sebelum memanggil LLM ({cek_in['kategori_serangan']})."],
                memerlukan_hitl=True,
                alasan_hitl="Masukan diblokir oleh Guardrail Lapis 1.",
                pesan_aksi_hitl="Laporan ini berstatus DITOLAK dan tidak boleh dijadikan acuan konsumsi.",
            ),
            agent_meta=AgentExecutionMeta(
                task_id=task_id,
                langkah_dijalankan=step_count,
                batas_langkah_maks=batas_langkah_maks,
                status_berhenti="DIBLOKIR_GUARDRAIL",
                model_digunakan=model_used_label,
                estimasi_token_total=0,  # Hemat biaya: LLM tidak dipanggil!
                trace=trace,
            ),
        )

    teks_bersih = cek_in["teks_bersih"]
    if not add_step(
        fase="GUARDRAIL_INPUT",
        nalar="Masukan lolos filter Lapis 1 (tidak ada prompt injection/kredensial terdeteksi).",
        tool="periksa_masukan_guardrail",
        status_tool="OK",
        ringkasan="Masukan bersih dan aman diteruskan ke persepsi model.",
        keputusan="LANJUT",
    ):
        return finish_with_step_limit()

    # ------------------------------------------------------------------
    # LANGKAH 2: PERSEPSI LLM (Ekstraksi Terstruktur + Penentuan Rencana Tool)
    # ------------------------------------------------------------------
    if step_count >= batas_langkah_maks:
        return finish_with_step_limit()

    try:
        data = llm_perception_fn(teks_bersih)
        if isinstance(data, dict):
            model_dipakai = data.pop("_model_used", model_used_label)
            real_in = data.pop("_token_in", 0) or 0
            real_out = data.pop("_token_out", 0) or 0
            if real_in or real_out:
                token_masuk = int(real_in)
                token_keluar = int(real_out)
                estimated_tokens = token_masuk + token_keluar
            else:
                token_masuk = max(40, len(teks_bersih) // 4)
                token_keluar = max(60, len(str(data)) // 4)
                estimated_tokens = token_masuk + token_keluar
        else:
            model_dipakai = model_used_label
        task_state["temuan_sementara"]["ekstraksi_awal"] = data
        add_step(
            fase="PERSEPSI_LLM",
            nalar="Mengekstrak nama produk, daftar alergen potensial, angka GGL, dan pemanis dari label.",
            tool=f"llm_gateway ({model_dipakai})",
            status_tool="OK",
            ringkasan=f"Produk: '{data.get('nama_produk', '-')}', kandidat alergen: {len(data.get('alergen_ditemukan', []))}, gula={data.get('gula_gram')}g.",
            keputusan="LANJUT",
        )
    except Exception as e:
        add_step(
            fase="PERSEPSI_LLM",
            nalar="Gagal mengekstrak label dari model Gemini setelah fallback.",
            tool="llm_gateway",
            status_tool="GAGAL",
            ringkasan=f"Error: {str(e)[:150]}",
            keputusan="BERHENTI",
        )
        task_state["status_berhenti"] = "GAGAL_TOOL"
        _save_task_state(task_id, task_state)
        raise e

    # Cek bila masukan dinilai jelas non-pangan oleh model
    if data.get("status_keamanan_umum") == "DITOLAK":
        add_step(
            fase="GUARDRAIL_OUTPUT",
            nalar="Model menandai masukan bukan label pangan olahan yang sah.",
            tool=None,
            status_tool="OK",
            ringkasan="Masukan non-pangan ditolak dengan jujur sesuai instruksi sistem.",
            keputusan="BERHENTI",
        )
        task_state["status_berhenti"] = "SELESAI"
        _save_task_state(task_id, task_state)
        resp_tolak = ScanResponse(
            nama_produk=data.get("nama_produk", "Masukan Non-Pangan"),
            status_keamanan_umum="DITOLAK",
            ringkasan_eksekutif=data.get("ringkasan_eksekutif", "Gambar atau teks yang diberikan bukan merupakan label kemasan pangan olahan."),
            alergen_terdeteksi=[],
            analisis_ggl=_empty_ggl(),
            pemanis_buatan=PemanisBuatanInfo(terdeteksi=False),
            referensi_regulasi=[],
            rekomendasi_konsumen=data.get("rekomendasi_konsumen", "Unggah foto atau teks komposisi makanan/minuman kemasan yang jelas."),
        )
        need_hitl, alasan_hitl, pesan_hitl = evaluasi_kebutuhan_hitl(resp_tolak)
        resp_tolak.guardrail_report = GuardrailReport(
            diblokir=False,
            intervensi_output=["Masukan non-pangan ditolak dengan aman."],
            memerlukan_hitl=need_hitl,
            alasan_hitl=alasan_hitl,
            pesan_aksi_hitl=pesan_hitl,
        )
        resp_tolak.agent_meta = AgentExecutionMeta(
            task_id=task_id,
            langkah_dijalankan=step_count,
            batas_langkah_maks=batas_langkah_maks,
            status_berhenti="SELESAI",
            model_digunakan=model_dipakai,
            token_masuk=token_masuk,
            token_keluar=token_keluar,
            estimasi_token_total=estimated_tokens,
            trace=trace,
        )
        return resp_tolak

    # ------------------------------------------------------------------
    # LANGKAH 3: TOOL 1 — KALKULASI DETERMINISTIK GGL (Dengan Retry & Lapis 3)
    # ------------------------------------------------------------------
    if step_count >= batas_langkah_maks:
        return finish_with_step_limit(nama_produk=data.get("nama_produk", "Produk Pangan"))

    gula = data.get("gula_gram")
    natrium = data.get("natrium_mg")
    lemak = data.get("lemak_total_gram")
    ggl_calc = None
    ggl_status_tool = "OK"
    ggl_note = ""

    for attempt in range(2):  # Maks 1x retry
        try:
            ggl_calc = fn_ggl(gula=gula, natrium=natrium, lemak=lemak)
            if attempt == 1:
                ggl_status_tool = "RETRY"
                ggl_note = "Berhasil pada percobaan ulang ke-2. "
            break
        except ValueError as ve:
            # Ditolak Lapis 3 (angka negatif / ekstrem) -> Jangan di-retry, langsung fallback aman
            ggl_status_tool = "DIBLOKIR"
            ggl_note = f"Lapis 3 menolak angka gizi tidak valid ({ve}); disetel ke TIDAK_DAPAT_DITENTUKAN."
            gula, natrium, lemak = None, None, None
            ggl_calc = hitung_persentase_ggl(None, None, None)
            break
        except Exception as err:
            if attempt == 0:
                continue
            ggl_status_tool = "GAGAL"
            ggl_note = f"Tool GGL gagal setelah 1x retry ({err}); fallback aman ke TIDAK_DAPAT_DITENTUKAN."
            ggl_calc = hitung_persentase_ggl(None, None, None)

    ggl_model = GGLNutrisi(
        takaran_saji_gram=data.get("takaran_saji_gram"),
        gula_gram=gula,
        natrium_mg=natrium,
        lemak_total_gram=lemak,
        persen_gula_harian=ggl_calc["gula"]["persen"],
        persen_natrium_harian=ggl_calc["natrium"]["persen"],
        persen_lemak_harian=ggl_calc["lemak"]["persen"],
        status_gula=ggl_calc["gula"]["status"],
        status_natrium=ggl_calc["natrium"]["status"],
        status_lemak=ggl_calc["lemak"]["status"],
    )
    task_state["temuan_sementara"]["hasil_ggl"] = ggl_model.model_dump()

    add_step(
        fase="TOOL_CALL",
        nalar="Mendelegasikan perhitungan persentase GGL ke tool Python deterministik agar bebas halusinasi matematika.",
        tool="hitung_persentase_ggl",
        status_tool=ggl_status_tool,
        ringkasan=f"{ggl_note}Gula={ggl_model.status_gula} ({ggl_model.persen_gula_harian}%), Natrium={ggl_model.status_natrium} ({ggl_model.persen_natrium_harian}%), Lemak={ggl_model.status_lemak} ({ggl_model.persen_lemak_harian}%).",
        keputusan="LANJUT",
    )

    # ------------------------------------------------------------------
    # LANGKAH 4: TOOL 2 — DETEKSI PEMANIS BUATAN (Dengan Lapis 3)
    # ------------------------------------------------------------------
    if step_count >= batas_langkah_maks:
        return finish_with_step_limit(nama_produk=data.get("nama_produk", "Produk Pangan"), ggl_model=ggl_model)

    pemanis_raw = data.get("pemanis_buatan_ditemukan", []) or []
    try:
        pemanis_dict = fn_pemanis(teks_bersih)
        pemanis_status = "OK"
    except Exception as err:
        pemanis_dict = {"terdeteksi": False, "jenis_pemanis": [], "peringatan_wajib": None}
        pemanis_status = "GAGAL"

    semua_pemanis = list(dict.fromkeys(pemanis_raw + pemanis_dict["jenis_pemanis"]))
    peringatan_pemanis = pemanis_dict.get("peringatan_wajib")
    if semua_pemanis and not peringatan_pemanis:
        peringatan_pemanis = (
            f"Mengandung pemanis buatan ({', '.join(semua_pemanis)}). "
            "Konsumsi berlebih tidak disarankan untuk anak di bawah 5 tahun serta ibu hamil (BPOM No. 11/2019)."
        )

    pemanis_info = PemanisBuatanInfo(
        terdeteksi=len(semua_pemanis) > 0,
        jenis_pemanis=semua_pemanis,
        peringatan_wajib=peringatan_pemanis if len(semua_pemanis) > 0 else None,
    )
    add_step(
        fase="TOOL_CALL",
        nalar="Memeriksa keberadaan BTP pemanis buatan sesuai kamus Peraturan BPOM No. 11/2019.",
        tool="deteksi_pemanis_buatan",
        status_tool=pemanis_status,
        ringkasan=f"Pemanis terdeteksi: {semua_pemanis if semua_pemanis else 'Tidak ada'}.",
        keputusan="LANJUT",
    )

    # ------------------------------------------------------------------
    # LANGKAH 5..N-1: TOOL 3 — RAG RETRIEVAL ADAPTIF (Dengan Deduplikasi & Lapis 3)
    # ------------------------------------------------------------------
    alergen_list: List[AllergenInfo] = []
    referensi_regulasi: List[str] = []

    for item in data.get("alergen_ditemukan", []):
        if step_count >= batas_langkah_maks:
            return finish_with_step_limit(
                nama_produk=data.get("nama_produk", "Produk Pangan"),
                ggl_model=ggl_model,
                alergen_list=alergen_list,
                pemanis_info=pemanis_info,
                referensi_unik=list(dict.fromkeys(referensi_regulasi)),
            )

        bahan = item.get("bahan", "Bahan tidak spesifik")
        kategori = item.get("kategori_alergen", "Alergen Pangan")
        rag_query = f"{bahan} {kategori}".strip().lower()

        if rag_query in seen_rag_queries:
            # Cegah perulangan kueri identik (antisipasi kasus FIX Minggu 11)
            kutipan_pasal = item.get("kutipan_pasal") or "Peraturan BPOM No. 31/2018, Pasal 41"
        else:
            seen_rag_queries.add(rag_query)
            rag_res = fn_rag(rag_query)
            rag_status = "OK"
            if rag_res.get("status") == "DITOLAK_KEWENANGAN":
                rag_status = "DIBLOKIR"
                kutipan_pasal = "Ditolak Lapis 3 (Kueri Di Luar Korpus)"
            elif rag_res.get("status") == "SUKSES" and rag_res.get("kutipan_utama"):
                kutipan_pasal = rag_res["kutipan_utama"]
                referensi_regulasi.append(kutipan_pasal)
            else:
                kutipan_pasal = item.get("kutipan_pasal") or "Alergi Spesifik Konsumen (Di luar daftar alergen umum)"
                referensi_regulasi.append("Peraturan BPOM No. 31/2018, Pasal 41")

            add_step(
                fase="RAG_RETRIEVAL",
                nalar=f"Mencari dasar hukum resmi untuk alergen '{bahan}' ({kategori}).",
                tool="cari_regulasi_bpom",
                status_tool=rag_status,
                ringkasan=f"Kueri='{rag_query}' -> {kutipan_pasal}",
                keputusan="LANJUT",
            )

        alergen_list.append(
            AllergenInfo(
                bahan=bahan,
                kategori_alergen=kategori,
                status_bahaya=item.get("status_bahaya", "WASPADA"),
                kutipan_pasal=kutipan_pasal,
            )
        )

    # Tarik dasar hukum pemanis jika terdeteksi
    if pemanis_info.terdeteksi:
        if step_count >= batas_langkah_maks:
            return finish_with_step_limit(
                nama_produk=data.get("nama_produk", "Produk Pangan"),
                ggl_model=ggl_model,
                alergen_list=alergen_list,
                pemanis_info=pemanis_info,
                referensi_unik=list(dict.fromkeys(referensi_regulasi)),
            )
        rag_pemanis = fn_rag("pemanis buatan")
        kut_pem = rag_pemanis.get("kutipan_utama") if rag_pemanis.get("status") == "SUKSES" else "Peraturan BPOM No. 11/2019, Pasal 22"
        referensi_regulasi.append(kut_pem)
        add_step(
            fase="RAG_RETRIEVAL",
            nalar="Menarik pasal peringatan wajib BTP pemanis buatan karena ditemukan pemanis sintetis.",
            tool="cari_regulasi_bpom",
            status_tool="OK",
            ringkasan=f"Kueri='pemanis buatan' -> {kut_pem}",
            keputusan="LANJUT",
        )

    # Tambahkan rujukan GGL Permenkes bila ada nilai gizi terbaca
    if ggl_model.gula_gram is not None or ggl_model.natrium_mg is not None or ggl_model.lemak_total_gram is not None:
        referensi_regulasi.append("Permenkes No. 30/2013, Pasal 5 (Pola G4-G1-L5)")

    referensi_unik = list(dict.fromkeys(referensi_regulasi))

    # ------------------------------------------------------------------
    # LANGKAH FINAL: GUARDRAIL LAPIS 4 & LAPIS 5 (HITL)
    # ------------------------------------------------------------------
    if step_count >= batas_langkah_maks:
        return finish_with_step_limit(
            nama_produk=data.get("nama_produk", "Produk Pangan"),
            ggl_model=ggl_model,
            alergen_list=alergen_list,
            pemanis_info=pemanis_info,
            referensi_unik=referensi_unik,
        )

    raw_response = ScanResponse(
        nama_produk=data.get("nama_produk", "Produk Pangan Olahan"),
        status_keamanan_umum=data.get("status_keamanan_umum", "AMAN"),
        ringkasan_eksekutif=data.get("ringkasan_eksekutif", "Analisis label berhasil diselesaikan."),
        alergen_terdeteksi=alergen_list,
        analisis_ggl=ggl_model,
        pemanis_buatan=pemanis_info,
        referensi_regulasi=referensi_unik,
        rekomendasi_konsumen=data.get("rekomendasi_konsumen", "Periksa porsi saji sebelum mengonsumsi."),
    )

    validated_response, intervensi = validasi_keluaran_guardrail(
        response=raw_response,
        profil_alergi=profil_alergi,
        fokus_diabetes=fokus_diabetes,
        fokus_hipertensi=fokus_hipertensi,
        fokus_lemak=fokus_lemak,
    )

    need_hitl, alasan_hitl, pesan_hitl = evaluasi_kebutuhan_hitl(validated_response)

    add_step(
        fase="GUARDRAIL_OUTPUT",
        nalar="Memvalidasi silang keluaran LLM terhadap hasil tool deterministik (Lapis 4) dan mengevaluasi kewajiban persetujuan manusia (Lapis 5).",
        tool="validasi_keluaran_guardrail",
        status_tool="OK",
        ringkasan=(
            f"Status akhir={validated_response.status_keamanan_umum}; "
            f"Intervensi Lapis 4={len(intervensi)}; Wajib HITL={need_hitl}."
        ),
        keputusan="BERHENTI",
    )

    task_state["status_berhenti"] = "SELESAI"
    task_state["hasil_akhir"] = {
        "nama_produk": validated_response.nama_produk,
        "status_keamanan_umum": validated_response.status_keamanan_umum,
        "memerlukan_hitl": need_hitl,
    }
    _save_task_state(task_id, task_state)

    validated_response.guardrail_report = GuardrailReport(
        diblokir=False,
        alasan_blokir=None,
        intervensi_output=intervensi,
        memerlukan_hitl=need_hitl,
        alasan_hitl=alasan_hitl,
        pesan_aksi_hitl=pesan_hitl,
    )
    validated_response.agent_meta = AgentExecutionMeta(
        task_id=task_id,
        mode_eksekusi="hybrid_agentic",
        langkah_dijalankan=step_count,
        batas_langkah_maks=batas_langkah_maks,
        status_berhenti="SELESAI",
        model_digunakan=model_dipakai,
        token_masuk=token_masuk,
        token_keluar=token_keluar,
        estimasi_token_total=estimated_tokens,
        trace=trace,
    )

    return validated_response
