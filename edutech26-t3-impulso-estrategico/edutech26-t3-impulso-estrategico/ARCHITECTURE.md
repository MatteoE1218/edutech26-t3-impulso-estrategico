# Arquitectura del Sistema — EDUFLUJO 360

## Componentes
1. **Frontend (`frontend/index.html`):** SPA ligera en HTML5 + Tailwind CSS + Chart.js con 10 vistas operativas y modal de demostración.
2. **Backend (`backend/app.py`):** API REST en Flask con validación de entradas, control de cabeceras `X-API-Key` para integraciones externas, bitácora de auditoría (`audit_logs`) y motor determinístico de reglas.
3. **Persistencia (`database/eduflujo360.db`):** SQLite con 12 tablas normalizadas (`courses`, `guardians`, `students`, `invoices`, `payments`, `attendance`, `alerts`, `tasks`, `notifications`, `incentives`, `system_rules`, `audit_logs`).
4. **Orquestación (`n8n/*.json`):** 5 flujos desacoplados conectados vía HTTP Request y Webhooks al backend.

## Endpoints Principales para n8n
- `GET /api/dashboard` — KPIs consolidados y Centro de Decisiones.
- `GET /api/invoices` — Listado de mensualidades y estados.
- `POST /api/payments` — Registro de pago total o parcial y evaluación de puntualidad.
- `POST /api/collections/run` — Ejecución del motor de cobranza con deduplicación.
- `POST /api/risk/evaluate` — Evaluación del índice de riesgo (0–100) y creación de alertas/tareas.
- `POST /api/reports/liquidity` — Generación y auditoría de reporte de liquidez.
- `POST /api/tasks/overdue-followups` — Priorización y seguimiento de tareas abiertas.
