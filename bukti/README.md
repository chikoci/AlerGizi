# BUKTI PENGUJIAN SISTEM — AlerGizi

Folder ini menyimpan bukti nyata keluaran terminal, hasil eksekusi suite pengujian otomatis, dan verifikasi sistem berjalan sesuai ketentuan pengumpulan mata kuliah **Kapita Selekta: AI Engineering**.

## Daftar Berkas Bukti Tersedia

| Berkas | Cakupan Pembuktian | Keterangan |
|---|---|---|
| [`hasil-test-fase2-dan-3.txt`](hasil-test-fase2-dan-3.txt) | Keluaran terminal pengujian otomatis **Fase 2** (`test_rag_and_tools.py`) & **Fase 3** (`test_agent_and_guardrails.py`) | Membuktikan 3 tools K=7, RAG 36 chunks, Guardrails 5 lapis, Lapis 3 kewenangan tool, Anti-Override Lapis 4, HITL Lapis 5, dan batas `max_steps` + retry berjalan 100% PASS. |
| [`cek-frontend-typecheck.txt`](cek-frontend-typecheck.txt) | Keluaran terminal `svelte-check` & `vite build` | Membuktikan integrasi UI Trace Blok D & HITL berjalan tanpa error maupun warning TypeScript. |

> *Catatan: Untuk tangkapan layar antarmuka web (browser) saat demo 13 kasus uji dan bukti evaluasi akhir akan ditambahkan pada tahap Fase 4 (Minggu 14–16).*
