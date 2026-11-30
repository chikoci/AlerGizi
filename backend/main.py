import json
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from schemas import ScanResponse, ScanTextRequest
from gemini_service import audit_label_teks, audit_label_gambar
from tools import cari_regulasi_bpom, DAFTAR_TOOLS_ALERGIZI, rag_engine
from agent_orchestrator import TASK_STATE_STORE
from guardrails import MATRIKS_KEWENANGAN_TOOLS

app = FastAPI(
    title="AlerGizi API",
    description="API audit keamanan pangan, deteksi alergen, dan analisis GGL",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "AlerGizi",
        "version": "1.0.0",
        "supported_models": ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"],
        "rag_status": {
            "total_chunks_loaded": len(rag_engine.chunks),
            "dokumen_acuan_count": 8
        },
        "total_tools": len(DAFTAR_TOOLS_ALERGIZI)
    }


@app.get("/api/tools")
def list_tools():
    """Mengembalikan daftar 3 tools resmi AlerGizi (Kode Peserta K=7)"""
    return {
        "kode_peserta": "K=7",
        "formula_tools": "2 + (7 mod 2) = 3 tools",
        "tools": [
            {
                "nama": t["nama"],
                "tipe": t["tipe"],
                "deskripsi": t["deskripsi"]
            } for t in DAFTAR_TOOLS_ALERGIZI
        ]
    }


@app.get("/api/rag/search")
def search_rag(q: str, top_k: int = 3):
    """Endpoint pencarian langsung ke mesin RAG 8 regulasi pangan BPOM/Kemenkes"""
    return cari_regulasi_bpom(kata_kunci=q, top_k=top_k)


@app.get("/api/guardrails")
def list_guardrails():
    """Mengembalikan matriks kewenangan 3 tools & ringkasan 5 lapis guardrails"""
    return {
        "lapis_guardrails": [
            "Lapis 1: Filter Masukan (Prompt Injection, Panjang Maks, Kredensial)",
            "Lapis 2: Instruksi Sistem & Pemisah Tag <label_komposisi>",
            "Lapis 3: Kewenangan Teknis Tool di Kode Python (Terkuat)",
            "Lapis 4: Verifikasi Silang Keluaran Deterministik & Anti-Leak",
            "Lapis 5: Persetujuan Sadar Manusia (Human-in-the-Loop / HITL)",
        ],
        "matriks_kewenangan_tools": MATRIKS_KEWENANGAN_TOOLS,
    }


@app.get("/api/tasks/{task_id}")
def get_task_state(task_id: str):
    """Menginspeksi keadaan tugas & jejak eksekusi agen (tersimpan di luar percakapan)"""
    if task_id not in TASK_STATE_STORE:
        raise HTTPException(status_code=404, detail=f"Task ID '{task_id}' tidak ditemukan di penyimpanan tugas.")
    return TASK_STATE_STORE[task_id]


@app.post("/api/scan-text", response_model=ScanResponse)
async def scan_text_endpoint(payload: ScanTextRequest):
    try:
        return audit_label_teks(
            teks_komposisi=payload.komposisi_teks,
            profil_alergi=payload.profil_alergi,
            fokus_diabetes=payload.fokus_diabetes,
            fokus_hipertensi=payload.fokus_hipertensi,
            fokus_lemak=payload.fokus_lemak,
            batas_langkah_maks=payload.batas_langkah_maks
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal memproses teks: {str(e)}")


@app.post("/api/scan-image", response_model=ScanResponse)
async def scan_image_endpoint(
    file: UploadFile = File(...),
    profil_alergi: Optional[str] = Form(default="[]"),
    fokus_diabetes: bool = Form(default=False),
    fokus_hipertensi: bool = Form(default=False),
    fokus_lemak: bool = Form(default=False),
    batas_langkah_maks: int = Form(default=8)
):
    try:
        if not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Format file harus berupa gambar.")

        image_bytes = await file.read()
        
        try:
            alergi_list = json.loads(profil_alergi) if profil_alergi else []
        except Exception:
            alergi_list = []

        return audit_label_gambar(
            image_bytes=image_bytes,
            mime_type=file.content_type,
            profil_alergi=alergi_list,
            fokus_diabetes=fokus_diabetes,
            fokus_hipertensi=fokus_hipertensi,
            fokus_lemak=fokus_lemak,
            batas_langkah_maks=batas_langkah_maks
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal memproses gambar: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
