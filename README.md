# EDUFLUJO 360 — Checkpoint 2 (Demo Minima Ejecutable)

## Inicio Rapido (Puerto 8123)
```powershell
set APP_PORT=8123
python scripts/seed_db.py
python backend/app.py
```
Abre `http://127.0.0.1:8123` en tu navegador.

## n8n Local
1. Inicia `npx n8n` (puerto `5678`).
2. Importa los 5 archivos de `n8n/*.json`.
3. Asocia tu credencial de Telegram Bot (con el token de `@BotFather`) y verifica `http://127.0.0.1:8123` en los nodos HTTP Request.
