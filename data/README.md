# data/README.md — Datos Simulados y Gobernanza de Información

## Origen y Carácter Ficticio
Todos los registros generados por `scripts/seed_db.py` y almacenados en SQLite son **100% ficticios y simulados (`DEMO / SIMULADOS`)** para fines de demostración y evaluación en la Hackathon EdTech 2026. No contienen información personal real de estudiantes, representantes ni instituciones.

## Estructura, Campos y Relaciones
- `courses`: 10 cursos con código, nombre, nivel y cuota mensual.
- `guardians`: 120 representantes vinculados a estudiantes, con tasas de respuesta/actividad, puntos, racha puntual y categoría.
- `students`: 150 estudiantes vinculados a `courses` y `guardians`, con puntaje de riesgo (`0–100`), nivel (`VERDE`, `AMARILLO`, `ROJO`) y factores explicativos.
- `invoices` y `payments`: 3 meses de mensualidades (450 registros) y pagos asociados con estados `PAGADO`, `PENDIENTE`, `VENCIDO` y `PARCIAL`.
- `attendance`, `alerts`, `tasks`, `notifications`, `incentives`, `n8n_events`, `field_interviews`, `system_rules`, `audit_logs`.

## Perfiles Incluidos en la Simulación
Incluye 15+ familias con pagos atrasados, 10+ familias con ausencias recurrentes, 20+ familias con pagos puntuales, 5+ familias con riesgo alto y los casos controlados de los escenarios A (Familia Pérez), B (Familia Gómez) y C (Familia Torres).

## Carga y Reinicio del Entorno DEMO
- Inicializar o reiniciar: `python scripts/seed_db.py` o mediante `POST /api/demo/reset` / botón **Reiniciar** en el **MODO DEMO HACKATHON**.
- No se almacena información personal real ni secretos en este repositorio.
