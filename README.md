# EDUFLUJO 360 — Liquidez, Cobranza Preventiva y Retención Estudiantil

**Hackathon EdTech Eight Academy by n8n · Track T3** · **Equipo Impulso Estratégico** (Matteo, Miguel, Carlos, Alysson, David).  
> *«Cada pensión cuenta. Cada alerta importa. Cada estudiante permanece».*

---

## 1. Problema

Las instituciones educativas privadas en Ecuador enfrentan una gestión de cobranza y conciliación de pensiones altamente reactiva, fragmentada y manual:

* **Fricción operativa y carga manual:** El seguimiento de vencimientos, conciliación de pagos (totales, parciales o por transferencia) y cruce de información consumen decenas de horas administrativas y generan errores o duplicados.
* **Morosidad tardía y pérdida de liquidez:** Al actuar únicamente cuando las mensualidades ya están vencidas, se retrasa el flujo de caja institucional y se pierden oportunidades de prevención temprana.
* **Riesgo de deserción sin detección integral:** Los atrasos recurrentes en pensiones suelen coincidir con señales académicas o de asistencia (como inasistencias), pero los equipos de colecturía, administración y acompañamiento estudiantil (DECE) rara vez cuentan con un tablero unificado que priorice casos críticos con trazabilidad y criterio humano.

---

## 2. Usuario

**EDUFLUJO 360** está diseñado para los actores operativos y directivos del ecosistema educativo:

* **Colecturía y Administración Financiera:** Necesitan visibilidad en tiempo real de ingresos proyectados vs. cobrados, cartera pendiente y vencida, porcentaje de recuperación, registro ágil de pagos y reglas configurables de recordatorios y escalamiento.
* **Dirección y Toma de Decisiones:** Requieren un Centro de Decisiones con métricas ejecutivas, simulador de ahorro administrativo y reportes de liquidez para priorizar acciones y aprobar beneficios institucionales.
* **DECE y Seguimiento Académico/Administrativo:** Necesitan detectar tempranamente estudiantes en riesgo (`VERDE`, `AMARILLO`, `ROJO`), revisar factores explicables (cartera vencida, inasistencias, baja respuesta) y gestionar tareas de seguimiento con resolución supervisada.
* **Representantes Legales / Familias:** Reciben recordatorios preventivos respetuosos, confirmaciones claras de saldo y reconocimiento por cumplimiento puntual continuo.

---

## 3. Evidencia

El diseño y validación del MVP se respaldan en investigación de campo, datos de referencia y pruebas técnicas:

* **Investigación y contexto del Track T3:** Levantamiento de problemáticas y flujos de cobranza en instituciones educativas de Ecuador, análisis de conciliación y definición de roles del equipo (**Matteo**: MVP, orquestación y consolidación; **Miguel**: arquitectura de datos e integraciones n8n; **Carlos**: viabilidad económica, ROI e incentivos; **Alysson**: investigación UX, interfaz y visualización de impacto).
* **Dataset de referencia de la hackathon (`dataset-ficticio-colegio`):** Datos 100 % ficticios y anonimizados (`estudiantes.csv`, `asistencia.csv`, `notas.csv`, `pensiones.csv`, `horarios.csv`, `docentes.csv`) utilizados para validar cálculos de cartera, asistencia y riesgo sin exponer datos reales.
* **Pruebas y telemetría del sistema:** Suite de pruebas automatizadas (`tests/test_eduflujo.py`) que verifica creación de entidades, registro de pagos parciales/totales, cálculo de saldos, evaluación de riesgo, prevención de duplicados, recuperación de eventos y reinicio del modo demo (`DEMO / SIMULADOS`).

---

## 4. Arquitectura

La plataforma combina un backend en Python, persistencia dual (Supabase PostgreSQL en la nube y SQLite en local), automatización de flujos con **n8n** y un frontend web interactivo (con soporte para despliegue en **Netlify**):

```text
+-----------------------------------------------------------------------+
|                       FRONTEND WEB (HTML / JS)                      |
|  Dashboard · Estudiantes · Representantes · Pensiones · Cobranza      |
|  Alertas · Seguimiento · Incentivos · Reportes · Configuración        |
+-------------------+-----------------------------------+---------------+
                    |                                   |
     (Entorno local / servidor)             (Despliegue estático Netlify)
                    v                                   v
+-----------------------------------+   +-------------------------------+
|       BACKEND PYTHON (app.py)     |   |   SUPABASE REST API /         |
|  API REST · Reglas · Riesgo 0-100 |   |   RESPALDO LOCAL NAVEGADOR    |
|  Deduplicación · Auditoría        |   +---------------+---------------+
+---------+----------------+--------+                   |
          |                |                            |
          v                v                            |
+-------------------+  +-------------------+            |
| BASE DE DATOS     |  | WORKFLOWS n8n     |            |
| - Supabase (PG)   |  | - Cobranza (WF01) |            |
| - SQLite (local)  |  | - Riesgo (WF02)   |            |
+-------------------+  | - Incentivos(WF03)|<-----------+
                       | - Liquidez (WF04) |
                       | - Seguim. (WF05)  |
                       +-------------------+
```

### Estructura del Repositorio

* `backend/`: Servidor API (`app.py`) y conexión de base de datos (`db.py`) con soporte a `DATABASE_URL` (PostgreSQL/Supabase) y respaldo a SQLite.
* `database/`: Esquemas SQL (`schema.sql`, `supabase_schema.sql`) y base SQLite local (`eduflujo360.db`).
* `frontend/`: Interfaz web (`index.html`) con gráficos, filtros, simulador de ahorro y modo demo.
* `n8n/`: Definiciones JSON de los flujos automatizados de cobranza, alertas de riesgo, incentivos, reporte de liquidez y seguimiento.
* `scripts/`: Scripts de carga y generación de datos de prueba (`seed_db.py`, `load_dataset_csv.py`).
* `tests/`: Pruebas end-to-end del sistema (`test_eduflujo.py`).
* `docs/`: Documentación ampliada del problema, solución, arquitectura, investigación de campo, impacto, modelo de negocio y guía de demo.
