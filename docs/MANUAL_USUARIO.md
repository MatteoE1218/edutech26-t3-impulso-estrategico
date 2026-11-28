# Manual de Uso — EDUFLUJO 360

## 1. Panel Financiero Ejecutivo y Centro de Decisiones
- Visualiza los 10 indicadores calculados en tiempo real desde SQLite y filtra por mes, curso, estudiante, representante o estado de pago.
- El **Centro de Decisiones EduFlujo** prioriza alertas activas, detalla los factores detectados, muestra el valor de cartera asociado, asigna responsables y propone acciones preventivas.

## 2. Gestión de Estudiantes, Representantes y Pensiones
- Registra estudiantes y representantes, asigna mensualidades y registra pagos totales o parciales.
- El saldo pendiente y el porcentaje de recuperación se actualizan automáticamente en la base de datos.

## 3. Cobranza Preventiva, Riesgo, Seguimiento e Incentivos
- **Cobranza:** Aplica reglas configurables de recordatorio y escalamiento con deduplicación para evitar envíos repetidos.
- **Riesgo (0–100):** Cruza atrasos, ausencias, falta de respuesta y falta de actividad para generar alertas y tareas de acompañamiento.
- **Incentivos:** Otorga puntos por pago puntual y gestiona reconocimientos/beneficios sujetos a aprobación institucional.

## 4. Workflows en `/n8n`
Los 5 archivos `.json` en `/n8n` (`01-cobranza-preventiva.json`, `02-alertas-tempranas.json`, `03-incentivos-puntualidad.json`, `04-reporte-liquidez.json`, `05-seguimiento-administrativo.json`) pueden importarse directamente en **n8n Community Edition** y apuntar a `EDUFLUJO_API_URL` (por defecto `http://localhost:5000`).
