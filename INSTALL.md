# Guía de Instalación Paso a Paso — EDUFLUJO 360

## 1. Requisitos Previos (100% Gratuitos / Open Source)
- Python 3.10 o superior
- Navegador web moderno
- Opcional: **n8n Community Edition** (vía Docker o `npx n8n`) y un Bot gratuito de Telegram (`@BotFather`)

## 2. Instalación Local (Windows / macOS / Linux)
1. Clonar o descomprimir el repositorio `edutech26-t3-impulso-estrategico`.
2. Copiar `.env.example` a `.env` (opcional; el sistema trae valores por defecto seguros para demo local).
3. Instalar dependencias de Python:
   ```bash
   pip install -r requirements.txt
   ```
4. Inicializar o reiniciar la base de datos simulada (150 estudiantes, 120 representantes, 10 cursos):
   ```bash
   python scripts/seed_db.py
   ```
5. Levantar el servidor backend + frontend:
   ```bash
   python backend/app.py
   ```
6. Ingresar a `http://localhost:5000`.

## 3. Ejecución de n8n Community Edition e Importación de Workflows
1. Iniciar n8n localmente:
   ```bash
   npx n8n
   ```
   *(O con Docker: `docker run -it --rm -p 5678:5678 n8nio/n8n`)*
2. Abrir `http://localhost:5678`.
3. Ir a **Workflows → Add Workflow → Import from File** y cargar cada archivo de `/n8n`:
   - `01-cobranza-preventiva.json`
   - `02-alertas-tempranas.json`
   - `03-incentivos-puntualidad.json`
   - `04-reporte-liquidez.json`
   - `05-seguimiento-administrativo.json`
4. Configurar en n8n la variable `EDUFLUJO_API_URL=http://localhost:5000` (o `http://host.docker.internal:5000` si n8n corre en Docker) y opcionalmente la credencial de Telegram Bot.

## 4. Qué Funciona Sin Servicios Externos vs. Configuración Opcional
- **Funciona 100% offline / sin APIs externas:** Dashboard ejecutivo, CRUD de estudiantes/representantes/pensiones, cálculo de saldos, motor de cobranza con bandeja interna y deduplicación, detector de riesgo 0–100, sistema de incentivos, reportes, auditoría y los 3 escenarios del **Modo Demo Hackathon**.
- **Requiere configuración opcional:** Envío externo real a Telegram (requiere `TELEGRAM_BOT_TOKEN` y `TELEGRAM_DEFAULT_CHAT_ID`) y ejecución programada desde n8n Community Edition.
