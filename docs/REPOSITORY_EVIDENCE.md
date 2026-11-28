# REPOSITORY_EVIDENCE.md — Evidencia del Repositorio

- **Repositorio:** `edutech26-t3-impulso-estrategico` (cuenta de referencia indicada: `miguelvega65` / equipo Impulso Estratégico).
- **Estructura:** Incluye raíz (`README.md`, `AI_USAGE.md`, `LICENSE`, `PRIOR_WORK.md`, `.env.example`, `.gitignore`), `docs/` (9 documentos), `n8n/` (5 workflows `.json`), `data/README.md`, `frontend/`, `backend/`, `database/`, `tests/` y `scripts/`.
- **Workflows exportados:** `01_cobranza_preventiva.json`, `02_detector_riesgo.json`, `03_incentivos.json`, `04_reporte_liquidez.json`, `05_seguimiento.json`.
- **Pruebas:** Ejecutar `python tests/test_eduflujo.py` para comprobar las 16 pruebas funcionales sobre SQLite y el servidor HTTP.
- **Reproducción:** Ejecutar `python scripts/seed_db.py` y luego `python backend/app.py`.
