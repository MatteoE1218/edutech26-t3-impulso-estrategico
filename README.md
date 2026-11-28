# EDUFLUJO 360 — Equipo Impulso Estratégico (Track T3)

Plataforma preventiva de gestión de cobranza de pensiones, detección temprana de riesgo estudiantil (0–100), incentivos por puntualidad y reportes de liquidez para instituciones educativas, integrada con **n8n** y persistencia en base de datos.

## 1. Problema
Las instituciones educativas gestionan el cobro de pensiones y el seguimiento de cartera de forma reactiva y manual, con conciliaciones lentas, baja visibilidad de liquidez y desconexión entre retrasos de pago, inasistencias y señales tempranas de riesgo estudiantil.

* **Alcance negativo:** El MVP no cubre contabilidad tributaria, nómina docente, pasarelas bancarias en producción ni sistemas ERP institucionales completos.

## 2. Usuario Objetivo
* **Dirección administrativa:** Monitoreo de liquidez, proyección de recaudo, recuperación de cartera y toma de decisiones.
* **Colecturía y finanzas:** Seguimiento de mensualidades, pagos, recordatorios preventivos y tareas administrativas.
* **Equipo DECE / seguimiento:** Detección de factores de riesgo y coordinación de seguimiento preventivo.
* **Representantes legales:** Recordatorios claros y no punitivos, y reconocimientos por cumplimiento puntual.

## 3. Evidencia y Validación
* **Base simulada:** Entorno estructurado con 150 estudiantes, 120 representantes, 10 cursos y registros de mensualidades, pagos, asistencias, alertas, tareas, incentivos y eventos.
* **Escenarios y pruebas:** Escenarios controlados (**A**: recuperación de cartera con Familia Pérez, **B**: alerta temprana con Familia Gómez, **C**: fidelización con Familia Torres), reinicio de demo, control de duplicados, simulación/recuperación de eventos y pruebas del flujo principal.

## 4. Arquitectura
* **Frontend:** Interfaz web responsive con panel de indicadores, Centro de Decisiones, vistas operativas y Modo Demo.
* **Backend:** API REST en Python (puerto `8123` por defecto, `http://127.0.0.1:8123`) con reglas de negocio, cálculo de saldos/riesgo, trazabilidad de eventos y persistencia en SQLite.
* **Automatización:** Cinco workflows exportados en `n8n/*.json` (`01_cobranza_preventiva.json` a `05_seguimiento.json`) con manejo de errores y notificaciones configurables (sin tokens ni secretos reales en el repositorio).

### Estructura del Repositorio
```text
├── README.md
├── AI_USAGE.md
├── PRIOR_WORK.md
├── LICENSE
├── .env.example
├── .gitignore
├── backend/
├── database/
├── frontend/
├── n8n/
├── scripts/
├── tests/
├── docs/
└── data/
```

## 5. Ejecución Rápida
```powershell
$env:APP_PORT="8123"
python scripts\seed_db.py
python backendpp.py
```
Abre `http://127.0.0.1:8123` en tu navegador. Si usas n8n en `http://localhost:5678`, importa los workflows de `n8n/*.json` y configura tus credenciales de forma local.
