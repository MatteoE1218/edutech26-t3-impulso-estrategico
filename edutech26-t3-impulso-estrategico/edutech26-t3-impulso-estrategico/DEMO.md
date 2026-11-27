# Guía de Demostración para Jurado — EDUFLUJO 360

1. Iniciar la aplicación (`python backend/app.py`) y abrir `http://localhost:5000`.
2. Hacer clic en el botón superior verde **⚡ MODO DEMO HACKATHON**.
3. Ejecutar en orden los tres escenarios reales sobre la base SQLite:
   - **Escenario A — Recuperación de Cartera (Familia Pérez):** Detecta 2 pensiones vencidas ($160) y 1 próxima a vencer; envía recordatorios preventivos sin duplicados y crea tarea administrativa.
   - **Escenario B — Alerta Temprana (Familia Gómez):** Cruza 2 vencidas + 5 ausencias + baja respuesta; calcula riesgo ROJO, explica factores y asigna seguimiento al DECE.
   - **Escenario C — Fidelización (Familia Torres):** Registra pago anticipado puntual, asigna +50 puntos y actualiza categoría de reconocimiento.
4. Verificar en el **Dashboard Ejecutivo** y **Centro de Decisiones EduFlujo** cómo cambian en vivo los KPIs, gráficos, alertas y tareas.
5. Pulsar **↺ Reiniciar Estado Inicial Demo** antes de la siguiente presentación.
