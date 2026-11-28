# ARCHITECTURE.md — Arquitectura, Componentes, API, Base de Datos y n8n

## Componentes
- **Frontend (`frontend/index.html`):** Dashboard web responsive con 10 vistas del menú, gráficos, Centro de Decisiones, simulador de ahorro, registro de entrevistas y Modo Demo Hackathon.
- **Backend (`backend/app.py`):** API REST en Python (`ThreadingHTTPServer` + `sqlite3`) con validación de entradas, verificación de cabecera/secreto, bitácora (`audit_logs`) y cola persistente de eventos (`n8n_events`).
- **Base de Datos (`database/schema.sql`):** Tablas para cursos, representantes, estudiantes, mensualidades, pagos, asistencia, alertas, tareas, notificaciones, incentivos, eventos n8n, entrevistas de campo, reglas y auditoría.
- **Automatización (`n8n/*.json`):** 5 workflows exportables para n8n Community Edition + bandeja interna obligatoria y Telegram Bot opcional.

## Endpoints Clave
- `GET /api/dashboard`, `GET /api/students`, `POST /api/students`, `GET /api/guardians`, `POST /api/guardians`
- `GET /api/invoices`, `POST /api/invoices`, `GET /api/payments`, `POST /api/payments`
- `POST /api/collections/run`, `GET /api/notifications`, `POST /api/risk/evaluate`, `POST /api/attendance`
- `GET/PATCH /api/alerts`, `GET/PATCH /api/tasks`, `GET/POST /api/incentives`, `POST /api/reports/liquidity`, `POST /api/tasks/overdue-followups`
- `GET /api/events/pending`, `POST /api/events/simulate-failure`, `POST /api/events/recover`
- `POST /api/demo/scenario/A|B|C`, `POST /api/demo/reset`
