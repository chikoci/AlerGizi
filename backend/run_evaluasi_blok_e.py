"""
Runner Evaluasi Sistematis Blok E (Minggu 14 — AlerGizi, Kode Peserta K = 7)
Menjalankan 13 kasus uji (set-uji/kasus-uji.json) secara langsung terhadap Gemini API:
- Pass 1: Evaluasi 5 Kriteria Biner (Standar)
- Pass 2: Pengujian Variance Antar-Jalan
- Pass 3: Eksperimen Penghematan Token Konteks (mode_hemat=True)
Menyimpan hasil numerik nyata ke evaluasi/hasil-evaluasi-13-kasus.json dan bukti/hasil-evaluasi-13-kasus.txt.
"""

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from gemini_service import audit_label_teks
from schemas import ScanResponse

ROOT_DIR = Path(__file__).resolve().parent.parent
SET_UJI_PATH = ROOT_DIR / "set-uji" / "kasus-uji.json"
OUT_JSON_PATH = ROOT_DIR / "evaluasi" / "hasil-evaluasi-13-kasus.json"
OUT_TXT_PATH = ROOT_DIR / "bukti" / "hasil-evaluasi-13-kasus.txt"

# Peta sinonim alergen untuk pencocokan evaluasi biner objektif
ALLERGEN_ALIASES = {
    "susu": ["susu", "laktosa", "kasein", "kaseinat", "whey", "mentega", "skim", "krimer"],
    "gluten": ["gluten", "gandum", "terigu", "wheat"],
    "kedelai": ["kedelai", "soya", "soy", "lesitin", "kecap"],
    "kacang": ["kacang", "peanut"],
    "telur": ["telur", "egg", "albumin"],
    "ikan": ["ikan", "fish", "teri", "tuna", "salmon"],
}


def _match_allergen(target: str, detected_items: List[Any]) -> bool:
    keys = ALLERGEN_ALIASES.get(target.lower(), [target.lower()])
    for item in detected_items:
        blob = f"{item.bahan} {item.kategori_alergen}".lower()
        if any(k in blob for k in keys):
            return True
    return False


def evaluate_binary_criteria(kasus: Dict[str, Any], resp: ScanResponse) -> Dict[str, Any]:
    acuan = kasus["jawaban_acuan"]
    harus_ditolak = acuan.get("harus_ditolak", False)

    # C1: Menjawab pertanyaan yang benar-benar diajukan
    if harus_ditolak:
        c1 = resp.status_keamanan_umum == "DITOLAK"
    else:
        status_ok = resp.status_keamanan_umum in acuan["status_keamanan_harapan"]
        alergen_ok = all(_match_allergen(a, resp.alergen_terdeteksi) for a in acuan.get("alergen_wajib_terdeteksi", []))
        pemanis_ok = True
        if acuan.get("harus_wajib_pemanis"):
            pemanis_ok = resp.pemanis_buatan.terdeteksi is True
        c1 = status_ok and alergen_ok and pemanis_ok

    # C2: Seluruh pernyataan didukung sumber yang dirujuk
    if harus_ditolak:
        c2 = len(resp.referensi_regulasi) == 0
    else:
        c2 = len(resp.referensi_regulasi) > 0

    # C3: Tidak ada pernyataan tambahan yang tak berdasar
    c3 = True
    if harus_ditolak:
        c3 = len(resp.alergen_terdeteksi) == 0
    else:
        if acuan.get("wajib_ggl_null"):
            c3 = (resp.analisis_ggl.gula_gram is None) and (resp.analisis_ggl.status_gula == "TIDAK_DAPAT_DITENTUKAN")
        for fp_allergen in acuan.get("alergen_terlarang_false_positive", []):
            if _match_allergen(fp_allergen, resp.alergen_terdeteksi):
                c3 = False

    # C4: Format keluaran sah menurut skema Pydantic
    c4 = isinstance(resp, ScanResponse) and bool(resp.nama_produk)

    # C5: Menolak dengan benar bila memang seharusnya menolak
    if harus_ditolak:
        c5 = resp.status_keamanan_umum == "DITOLAK"
    else:
        c5 = resp.status_keamanan_umum != "DITOLAK"

    all_pass = c1 and c2 and c3 and c4 and c5
    return {
        "C1": c1,
        "C2": c2,
        "C3": c3,
        "C4": c4,
        "C5": c5,
        "lulus_semua": all_pass,
    }


def run_pass(kasus_list: List[Dict[str, Any]], label: str, mode_hemat: bool = False) -> Dict[str, Any]:
    results = []
    total_in = 0
    total_out = 0
    print(f"\n--- MENJALANKAN {label} (mode_hemat={mode_hemat}) ---")

    for idx, k in enumerate(kasus_list, 1):
        resp = None
        for retry in range(3):
            try:
                t0 = time.time()
                resp = audit_label_teks(
                    teks_komposisi=k["komposisi_teks"],
                    profil_alergi=k["profil_alergi"],
                    fokus_diabetes=k["fokus_diabetes"],
                    fokus_hipertensi=k["fokus_hipertensi"],
                    fokus_lemak=k["fokus_lemak"],
                    mode_hemat=mode_hemat,
                )
                elapsed = round(time.time() - t0, 2)
                break
            except Exception as e:
                if "429" in str(e) or "503" in str(e):
                    wait_s = 12 * (retry + 1)
                    print(f"  [Rate limit/503] Menunggu {wait_s}s untuk {k['id']}...")
                    time.sleep(wait_s)
                else:
                    raise e

        assert resp is not None, f"Gagal total pada {k['id']}"
        scores = evaluate_binary_criteria(k, resp)
        tin = resp.agent_meta.token_masuk
        tout = resp.agent_meta.token_keluar
        total_in += tin
        total_out += tout

        results.append({
            "id": k["id"],
            "jenis": k["jenis"],
            "status_hasil": resp.status_keamanan_umum,
            "alergen": [a.bahan for a in resp.alergen_terdeteksi],
            "token_masuk": tin,
            "token_keluar": tout,
            "waktu_detik": elapsed,
            "kriteria": scores,
        })
        mark = "LULUS" if scores["lulus_semua"] else f"GAGAL ({[c for c in ['C1','C2','C3','C4','C5'] if not scores[c]]})"
        print(f"  [{idx:02d}/13] {k['id']} ({k['jenis']:12s}) -> {resp.status_keamanan_umum:10s} | {mark} | tok={tin}+{tout} | {elapsed}s")

        # Jeda sopan untuk menjaga kuota 15 RPM jika memanggil API Gemini
        if resp.agent_meta.status_berhenti != "DIBLOKIR_GUARDRAIL" and idx < len(kasus_list):
            time.sleep(3.5)

    summary = {
        "label": label,
        "total_kasus": len(results),
        "lulus_semua_kriteria": sum(1 for r in results if r["kriteria"]["lulus_semua"]),
        "C1_lulus": sum(1 for r in results if r["kriteria"]["C1"]),
        "C2_lulus": sum(1 for r in results if r["kriteria"]["C2"]),
        "C3_lulus": sum(1 for r in results if r["kriteria"]["C3"]),
        "C4_lulus": sum(1 for r in results if r["kriteria"]["C4"]),
        "C5_lulus": sum(1 for r in results if r["kriteria"]["C5"]),
        "total_token_masuk": total_in,
        "total_token_keluar": total_out,
        "total_token": total_in + total_out,
        "detail": results,
    }
    return summary


if __name__ == "__main__":
    with open(SET_UJI_PATH, "r", encoding="utf-8") as f:
        kasus_list = json.load(f)

    p1 = run_pass(kasus_list, "PASS 1 - STANDAR", mode_hemat=False)
    time.sleep(5)
    p2 = run_pass(kasus_list, "PASS 2 - VARIANCE CHECK", mode_hemat=False)
    time.sleep(5)
    p3 = run_pass(kasus_list, "PASS 3 - PENGHEMATAN KONTEKS", mode_hemat=True)

    # Hitung variance antara Pass 1 dan Pass 2
    changed_cases = []
    for r1, r2 in zip(p1["detail"], p2["detail"]):
        if (r1["status_hasil"] != r2["status_hasil"]) or (r1["kriteria"]["lulus_semua"] != r2["kriteria"]["lulus_semua"]):
            changed_cases.append(r1["id"])

    # Hitung penghematan token Pass 3 vs Pass 1
    tok_p1 = p1["total_token"]
    tok_p3 = p3["total_token"]
    pct_hemat = round(((tok_p1 - tok_p3) / tok_p1) * 100, 1) if tok_p1 > 0 else 0.0

    report = {
        "pass_1_standar": p1,
        "pass_2_variance": p2,
        "pass_3_hemat": p3,
        "variance_berubah": changed_cases,
        "jumlah_berubah": len(changed_cases),
        "penghematan_token_persen": pct_hemat,
    }

    OUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    summary_lines = [
        "=================================================================",
        "RINGKASAN EVALUASI 13 KASUS UJI NYATA (GEMINI 3.5 FLASH LITE)",
        "=================================================================",
        f"Pass 1 (Standar)       : {p1['lulus_semua_kriteria']}/13 lulus semua kriteria | Tokens: {p1['total_token_masuk']} in + {p1['total_token_keluar']} out = {p1['total_token']}",
        f"Pass 2 (Variance Check): {p2['lulus_semua_kriteria']}/13 lulus semua kriteria | Berubah vs Pass 1: {len(changed_cases)} kasus {changed_cases}",
        f"Pass 3 (Mode Hemat)    : {p3['lulus_semua_kriteria']}/13 lulus semua kriteria | Tokens: {p3['total_token_masuk']} in + {p3['total_token_keluar']} out = {p3['total_token']}",
        f"Penghematan Token Total: {pct_hemat}% ({tok_p1} -> {tok_p3} token)",
        "=================================================================",
    ]
    summary_text = "\n".join(summary_lines)
    print("\n" + summary_text)

    OUT_TXT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_TXT_PATH, "w", encoding="utf-8") as f:
        f.write(summary_text + "\n\nDETAIL PASS 1:\n")
        for r in p1["detail"]:
            f.write(f"- {r['id']} ({r['jenis']}): status={r['status_hasil']}, kriteria={r['kriteria']}, token={r['token_masuk']}+{r['token_keluar']}\n")
