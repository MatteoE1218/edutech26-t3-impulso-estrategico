# EDUFLUJO 360 — Track T3 (Hackathon EdTech 2026)

> **«Cada pensión cuenta. Cada alerta importa. Cada estudiante permanece».**

Plataforma inteligente EdTech / FinTech que conecta la gestión financiera institucional, la cobranza preventiva y el acompañamiento estudiantil para mejorar la liquidez, anticiparse a riesgos financieros y prevenir la desvinculación estudiantil.

## Diferenciador: De Reactiva a Preventiva
No somos un sistema que solamente registra pagos. **EDUFLUJO 360** detecta situaciones, identifica prioridades mediante reglas determinísticas auditables, activa procesos automáticos en **n8n Community Edition** y asigna responsables para actuar oportunamente a través del **Centro de Decisiones EduFlujo**.

## Estimación de Impacto Operativo y Económico (Track T3)
- **Proceso manual tradicional (institución de 150 estudiantes):** Revisión manual de estados de cuenta, envío individual de cobros y cruce manual de ausencias toma ~18 horas/semana (72 horas/mes de colecturía y DECE).
- **Proceso automatizado con EDUFLUJO 360 + n8n:** Recordatorios preventivos escalonados, cálculo automático de saldos/riesgos y generación de tareas priorizadas reduce el trabajo operativo repetitivo a ~4.5 horas/semana (**ahorro del 75% en tiempo administrativo**, equivalente a **54 horas/mes liberadas** para acompañamiento real y mejora temprana en recuperación de cartera).

## Arquitectura y Estructura del Repositorio (`edutech26-t3-impulso-estrategico`)
- `/backend`: API REST en Python / Flask (`app.py`) con lógica financiera, cobranza, detector de riesgo (0–100), incentivos y endpoints para n8n.
- `/frontend`: Dashboard SaaS responsive (`index.html`) con 10 vistas operativas, gráficos interactivos y **Modo Demo Hackathon**.
- `/database`: Esquema relacional (`schema.sql`) y base de datos SQLite simulada (`eduflujo360.db`).
- `/n8n`: Los 5 workflows obligatorios exportados en formato `.json` listos para importar en n8n Community Edition.
- `/scripts`: Generador y reiniciador determinístico de datos simulados (`seed_db.py`).
- `/docs`: Manuales de usuario, guion de pitch de 3 minutos y estructura de presentación de 5 diapositivas.

## Inicio Rápido
```bash
pip install -r requirements.txt
python scripts/seed_db.py
python backend/app.py
```
Abrir en el navegador: `http://localhost:5000`
