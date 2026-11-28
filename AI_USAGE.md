# AI_USAGE.md — Uso de Inteligencia Artificial en EDUFLUJO 360

## Herramientas y Modelos Utilizados
- Asistente conversacional / de ingeniería utilizado durante la sesión de desarrollo para arquitectura, código, workflows JSON de n8n y documentación. (No se declaran herramientas externas que no hayan sido empleadas).

## Alcance del Uso Asistido por IA
- **Código asistido por IA:** Estructura del esquema SQLite (`database/schema.sql`), generador de datos simulados (`scripts/seed_db.py`), API REST (`backend/app.py`), interfaz (`frontend/index.html`) y pruebas (`tests/test_eduflujo.py`).
- **Automatizaciones generadas/revisadas:** Los 5 workflows en `n8n/*.json` alineados con los endpoints del backend, manejo de errores, deduplicación y credenciales configurables.
- **Documentación:** Redacción de archivos en raíz, `data/README.md` y `docs/*.md`.

## Decisiones Determinísticas, Pruebas Humanas y Riesgos
- **Reglas determinísticas:** Saldos, cobranza, índice de riesgo (0–100) e incentivos se calculan mediante reglas explícitas sin depender de APIs de IA pagadas.
- **Pruebas humanas y automatizadas:** Verificación de endpoints, persistencia, escenarios demo y reinicio de datos.
- **Riesgos y mitigación:** Uso exclusivo de datos ficticios (`DEMO`), ausencia de secretos reales y supervisión humana obligatoria en alertas, escalamientos e incentivos.
