# EDUFLUJO 360 — Equipo Impulso Estratégico (Track T3)

> **«Cada pensión cuenta. Cada alerta importa. Cada estudiante permanece».**

Plataforma preventiva de gestión de cobranza de pensiones, detección temprana de riesgo estudiantil (0–100), incentivos por puntualidad y reportes de liquidez para instituciones educativas, integrada con **n8n** y persistencia en base de datos.

## 1. Problema Institucional y Alcance Negativo
Las instituciones educativas gestionan el cobro de pensiones y el seguimiento de cartera de forma reactiva y manual, con conciliaciones lentas, baja visibilidad de liquidez y desconexión entre retrasos de pago, inasistencias y señales tempranas de riesgo estudiantil. Cuando un atraso financiero coincide con inasistencias frecuentes o baja respuesta familiar, el riesgo de desvinculación estudiantil aumenta sin que la institución actúe a tiempo.

* **Alcance negativo:** El MVP no cubre contabilidad tributaria, nómina docente, pasarelas bancarias en producción ni sistemas ERP institucionales completos.

## 2. Usuario Objetivo
* **Dirección administrativa / rectorado:** Monitoreo de liquidez, proyección de recaudo, recuperación de cartera y toma de decisiones preventivas.
* **Colecturía y administración financiera:** Seguimiento de mensualidades, pagos totales o parciales, recordatorios preventivos sin duplicados y tareas administrativas priorizadas.
* **Equipo DECE / seguimiento estudiantil:** Detección de factores de riesgo (0–100) y coordinación de acompañamiento preventivo.
* **Representantes legales / familias:** Recordatorios claros y no punitivos, y reconocimientos por cumplimiento puntual.

## 3. Evidencia y Validación
* **Base simulada coherente (`DEMO / SIMULADOS`):** Entorno estructurado con **150 estudiantes**, **120 representantes**, **10 cursos**, **450 mensualidades** (3 meses), **1,500 registros de asistencia**, alertas, tareas, notificaciones, incentivos, reglas configurables y auditoría.
* **Escenarios y pruebas:** Escenarios controlados (**A**: recuperación de cartera con Familia Pérez, **B**: alerta temprana con Familia Gómez, **C**: fidelización con Familia Torres), reinicio del modo demo, deduplicación de notificaciones, simulación/recuperación de eventos y suite de 14 pruebas funcionales end-to-end.
* **Seguridad y buenas prácticas:** Datos 100% simulados, `.env.example` para variables de entorno, `.gitignore` para excluir archivos sensibles/locales y sin tokens ni secretos reales quemados en el repositorio.

## 4. Arquitectura Tecnológica
* **Frontend:** Interfaz web responsive (`frontend/index.html`) con 10 vistas operativas, gráficos interactivos, filtros, **Centro de Decisiones EduFlujo**, simulador editable de ahorro y **Modo Demo Hackathon**.
* **Backend:** API REST en Python (`backend/app.py`, puerto `8123` por defecto en `http://127.0.0.1:8123`) con reglas de negocio, cálculo de saldos y riesgo, deduplicación, manejo de errores, cola de eventos y persistencia en SQLite.
* **Base de Datos:** SQLite (`database/eduflujo360.db`, inicializable con `scripts/seed_db.py`) y documentación de datos en `data/README.md`.
* **Automatización:** Workflows exportados en `n8n/*.json` listos para **n8n Community Edition**, con manejo de errores y notificaciones configurables.

### Estructura del Repositorio
```text
├── README.md
├── AI_USAGE.md
├── PRIOR_WORK.md
├── LICENSE
├── .env.example
├── .gitignore
├── requirements.txt
├── backend/
├── database/
├── frontend/
├── n8n/
├── scripts/
├── tests/
├── docs/
└── data/
```

## 5. Ejecución Local
```powershell
pip install flask
$env:HOST="127.0.0.1"
$env:APP_PORT="8123"
$env:PYTHONPATH="."
python -m backend.app
```
Abre `http://127.0.0.1:8123` en tu navegador.
