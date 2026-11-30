# BUKTI PENGUJIAN SISTEM — AlerGizi

Folder ini menyimpan bukti nyata keluaran terminal, hasil eksekusi suite pengujian otomatis, dan verifikasi sistem berjalan sesuai ketentuan pengumpulan mata kuliah **Kapita Selekta: AI Engineering**.

## Daftar Berkas Bukti Tersedia

| Berkas | Cakupan Pembuktian | Keterangan |
|---|---|---|
| [`hasil-test-fase2-dan-3.txt`](hasil-test-fase2-dan-3.txt) | Keluaran terminal pengujian otomatis **Fase 2** (`test_rag_and_tools.py`) & **Fase 3** (`test_agent_and_guardrails.py`) | Membuktikan 3 tools K=7, RAG 36 chunks, Guardrails 5 lapis, Lapis 3 kewenangan tool, Anti-Override Lapis 4, HITL Lapis 5, dan batas `max_steps` + retry berjalan 100% PASS. |
| [`cek-frontend-typecheck.txt`](cek-frontend-typecheck.txt) | Keluaran terminal `svelte-check` & `vite build` | Membuktikan integrasi UI Trace Blok D & HITL berjalan tanpa error maupun warning TypeScript. |
| [`hasil-evaluasi-13-kasus.txt`](hasil-evaluasi-13-kasus.txt) | Keluaran evaluasi live 13 kasus uji **Blok E** (`run_evaluasi_blok_e.py`) terhadap `gemini-3.5-flash-lite` | Membuktikan metrik biner nyata Pass 1 (`12/13`), Pass 2 Variance (`13/13`), dan Pass 3 Mode Hemat (`13/13`, hemat **61,9%** token). |
