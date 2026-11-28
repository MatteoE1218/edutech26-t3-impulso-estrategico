# EDUFLUJO 360 — Sistema Inteligente de Liquidez, Cobranza Preventiva y Retención Estudiantil

> **«Cada pensión cuenta. Cada alerta importa. Cada estudiante permanece».**

**Hackathon EdTech 2026 — T3: Soluciones comerciales y administrativas para instituciones educativas**  
Repositorio: `edutech26-t3-impulso-estrategico`

## Descripción y Propuesta de Valor
**EDUFLUJO 360** es una plataforma ejecutable (EdTech / FinTech / Automatización administrativa) que conecta la gestión de pensiones, la cobranza preventiva escalonada, la detección temprana de riesgo estudiantil y el sistema de incentivos por puntualidad. No se limita a registrar pagos: detecta situaciones, identifica prioridades, activa automatizaciones en **n8n Community Edition** y asigna responsables con supervisión humana.

## Problema Que Resuelve y Usuario Objetivo
- **Usuario principal:** Responsable administrativo-financiero de una institución educativa privada pequeña o mediana (apoyado por dirección y acompañamiento estudiantil).
- **Problema específico:** Control manual de pensiones y atrasos mediante herramientas dispersas, baja visibilidad de la liquidez real vs. proyectada, tareas repetitivas de recordatorio/seguimiento y falta de cruce temprano entre atrasos financieros y ausencias estudiantiles.

## Funcionalidades Principales
1. **Dashboard Financiero Ejecutivo:** 10 indicadores calculados dinámicamente desde SQLite, filtros por mes, curso, estudiante, representante y estado de pago, gráficos y **Centro de Decisiones EduFlujo**.
2. **Gestión de Pensiones:** Registro de estudiantes, representantes y mensualidades; pagos totales o parciales; estados `PAGADO`, `PENDIENTE`, `VENCIDO` y `PARCIAL`; fórmulas automáticas y prevención de pagos duplicados.
3. **Cobranza Inteligente:** Reglas configurables (3 días antes, día del vencimiento, +3 días, +7 días con tarea prioritaria y +15 días con escalamiento administrativo), trazabilidad y deduplicación.
4. **Detector Inteligente de Riesgo (0–100):** Cruza atrasos, ausencias, falta de respuesta y falta de actividad (50 / 30 / 10 / 10 pts) clasificando en `VERDE` (0–29), `AMARILLO` (30–59) y `ROJO` (60–100), generando alerta, tarea, responsable, fecha límite y registro de resultado.
5. **Incentivos y Reportes:** Puntos por pago puntual (+50 pts), reconocimiento a los 3 pagos consecutivos y beneficio institucional configurable a los 6 pagos consecutivos (sujeto a aprobación institucional), reporte de liquidez, bitácora de auditoría y simulador editable de ahorro administrativo.
6. **Modo Demo Hackathon:** Botón visible **MODO DEMO HACKATHON** con **Escenario A** (Familia Pérez), **Escenario B** (Familia Gómez), **Escenario C** (Familia Torres) y botón de **Reinicio**.

## Arquitectura y Tecnologías
- **Frontend:** Interfaz web responsive (`frontend/index.html`) con 10 vistas del menú, gráficos (Chart.js) y Centro de Decisiones.
- **Backend:** API REST en Python (`backend/app.py`) con persistencia en SQLite (`database/eduflujo360.db`) y registro de eventos/recuperación para n8n (`n8n_events`).
- **Automatización:** 5 workflows en `/n8n/*.json` para **n8n Community Edition** + bandeja interna obligatoria y Telegram Bot opcional.

## Requisitos de Instalación y Ejecución
- **Requisitos:** Python 3.10+ y navegador web. Opcional: **n8n Community Edition** y Bot gratuito de Telegram.
- **Instalación paso a paso:**
  1. Copiar `.env.example` a `.env` si se desea personalizar variables.
  2. Inicializar base de datos simulada:
     ```bash
     python scripts/seed_db.py
     ```
  3. Ejecutar servidor:
     ```bash
     python backend/app.py
     ```
  4. Abrir `http://localhost:5000`.

## Configuración de n8n e Importación de Workflows
1. Iniciar n8n Community Edition (`npx n8n`).
2. Importar desde `/n8n/`: `01_cobranza_preventiva.json`, `02_detector_riesgo.json`, `03_incentivos.json`, `04_reporte_liquidez.json` y `05_seguimiento.json`.
3. Configurar variables de entorno (`N8N_BASE_URL`, `N8N_WEBHOOK_SECRET`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) y credenciales opcionales de Telegram.

## Variables de Entorno
Ver `.env.example` (`APP_ENV`, `APP_PORT`, `DATABASE_URL`, `N8N_BASE_URL`, `N8N_WEBHOOK_SECRET`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `DEMO_MODE`).

## Pruebas, Limitaciones y Licencia
- **Pruebas:** Ejecutar `python tests/test_eduflujo.py` para validar las 16 pruebas funcionales/automatizadas.
- **Limitaciones conocidas:** Los datos cargados son 100% simulados (`DEMO`); no incluye contabilidad tributaria, nómina docente, matrícula académica integral, pasarelas bancarias ni ERP completo; el envío externo a Telegram requiere token/chat ID configurados.
- **Licencia:** MIT (`LICENSE`).

## Integrantes y Contribuciones
- **Matteo:** Construcción del MVP, backend/frontend, orquestación y consolidación del repositorio.
- **Miguel:** Factibilidad técnica, arquitectura de datos e integraciones/workflows n8n.
- **Carlos:** Estudio de mercado, viabilidad económica, modelo de impacto/ROI e incentivos.
- **Alysson:** Estudio de usuario, diseño UX/UI y visualización de indicadores.
