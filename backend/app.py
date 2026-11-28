import os
import sys
import json
import sqlite3
import urllib.request
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db import get_db_connection, adapt_sql, is_postgres, SQLITE_PATH
from scripts.seed_db import seed_database, calculate_risk

FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
APP_ENV = os.environ.get("APP_ENV", "development")
APP_PORT = int(os.environ.get("APP_PORT", os.environ.get("PORT", "5000")))
N8N_BASE_URL = os.environ.get("N8N_BASE_URL", "http://localhost:5678")
N8N_WEBHOOK_SECRET = os.environ.get("N8N_WEBHOOK_SECRET", "eduflujo-local-secret-2026")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() == "true"


class DBWrapper:
    def __init__(self):
        self.conn, self.kind, self.cursor_factory = get_db_connection()

    def execute(self, sql, params=()):
        q = adapt_sql(sql, self.kind)
        if self.kind == "postgres":
            cur = self.conn.cursor(cursor_factory=self.cursor_factory)
            cur.execute(q, params)
            return cur
        return self.conn.execute(q, params)

    def insert_returning_id(self, sql, params=()):
        if self.kind == "postgres":
            cur = self.execute(sql + " RETURNING id", params)
            row = cur.fetchone()
            return row["id"]
        cur = self.execute(sql, params)
        return cur.lastrowid

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()


def ensure_db():
    if not is_postgres() and not os.path.exists(SQLITE_PATH):
        seed_database()


def get_db():
    ensure_db()
    return DBWrapper()


def parse_json_col(val):
    if isinstance(val, (list, dict)):
        return val
    if not val:
        return []
    return json.loads(val)


def log_audit(db, actor, action, entity, details=""):
    db.execute(
        "INSERT INTO audit_logs (actor, action, entity, details) VALUES (?, ?, ?, ?)",
        (actor, action, entity, details)
    )


def queue_n8n_event(db, workflow_target, event_type, payload, force_fail=False):
    ev_id = f"EVT-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    payload_str = json.dumps(payload, ensure_ascii=False)
    status = "PENDING"
    last_error = ""

    if force_fail:
        status = "FAILED"
        last_error = "Simulación de fallo de conexión con n8n (evento persistido para recuperación)"
    else:
        try:
            webhook_url = f"{N8N_BASE_URL.rstrip('/')}/webhook/{workflow_target}"
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps({"event_id": ev_id, "event_type": event_type, "data": payload}, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-N8N-Secret": N8N_WEBHOOK_SECRET},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if 200 <= resp.status < 300:
                    status = "DISPATCHED"
                else:
                    last_error = f"HTTP {resp.status}"
        except Exception as exc:
            last_error = f"n8n local no activo; evento encolado ({str(exc)[:45]})"

    db.execute("""
        INSERT INTO n8n_events (event_id, workflow_target, event_type, payload_json, status, attempts, last_error)
        VALUES (?, ?, ?, ?, ?, 1, ?)
    """, (ev_id, workflow_target, event_type, payload_str, status, last_error))
    return {"event_id": ev_id, "workflow_target": workflow_target, "status": status, "note": last_error}


def send_telegram_if_configured(chat_id, text):
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if not TELEGRAM_BOT_TOKEN or not target_chat:
        return {"sent": False, "channel": "Bandeja Interna"}
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = urllib.parse.urlencode({"chat_id": target_chat, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=3) as resp:
            return {"sent": resp.status == 200, "channel": "Telegram Bot + Bandeja Interna"}
    except Exception:
        return {"sent": False, "channel": "Bandeja Interna"}


def apply_on_time_incentive(db, guardian_id, student_id, concept):
    rules = {r["key"]: r["value"] for r in db.execute("SELECT key, value FROM system_rules").fetchall()}
    pts = int(rules.get("points_on_time", 50))
    streak_3 = int(rules.get("streak_special_recognition", 3))
    streak_6 = int(rules.get("streak_institutional_benefit", 6))

    g = db.execute("SELECT * FROM guardians WHERE id = ?", (guardian_id,)).fetchone()
    if not g:
        return None
    new_points = int(g["points"]) + pts
    new_streak = int(g["consecutive_on_time"]) + 1
    tier = g["recognition_tier"]
    category = "Pago Puntual"
    benefit = "Acumulación de puntos por cumplimiento puntual"
    approval = "APROBADO"

    if new_streak >= streak_6:
        tier = "EMBAJADOR INSTITUCIONAL"
        category = "Beneficio Institucional Configurable"
        benefit = "Beneficio institucional sujeto a aprobación de Dirección"
        approval = "PENDIENTE_APROBACION"
    elif new_streak >= streak_3:
        tier = "DESTACADO"
        category = "Reconocimiento Especial"
        benefit = "Reconocimiento Especial por 3 Pagos Puntuales Consecutivos"

    db.execute("UPDATE guardians SET points = ?, consecutive_on_time = ?, recognition_tier = ? WHERE id = ?",
               (new_points, new_streak, tier, guardian_id))
    db.execute("""
        INSERT INTO incentives (guardian_id, student_id, event_type, points_awarded, category, benefit_name, approval_status, notes)
        VALUES (?, ?, 'PAGO_PUNTUAL', ?, ?, ?, ?, ?)
    """, (guardian_id, student_id, pts, category, benefit, approval, f"Cumplimiento en {concept} (Racha: {new_streak})"))

    return {
        "guardian": g["full_name"],
        "points_awarded": pts,
        "total_points": new_points,
        "consecutive_on_time": new_streak,
        "tier": tier,
        "benefit": benefit,
        "approval_status": approval
    }


def recalculate_student_risk(db, student_id, create_alert_if_needed=True):
    st = db.execute("""
        SELECT s.*, g.response_rate, g.activity_score, g.full_name as guardian_name
        FROM students s JOIN guardians g ON s.guardian_id = g.id
        WHERE s.id = ?
    """, (student_id,)).fetchone()
    if not st:
        return None

    inv_stats = db.execute("""
        SELECT
            COUNT(CASE WHEN status IN ('VENCIDO','PARCIAL') THEN 1 END) as overdue_count,
            COALESCE(SUM(CASE WHEN status != 'PAGADO' THEN balance ELSE 0 END), 0) as total_debt
        FROM invoices WHERE student_id = ?
    """, (student_id,)).fetchone()

    abs_row = db.execute("SELECT COUNT(*) as cnt FROM attendance WHERE student_id = ? AND status = 'AUSENTE'", (student_id,)).fetchone()
    abs_count = int(abs_row["cnt"])

    score, level, factors = calculate_risk(
        int(inv_stats["overdue_count"]), float(inv_stats["total_debt"]), abs_count,
        float(st["response_rate"]), float(st["activity_score"])
    )
    db.execute("UPDATE students SET risk_score = ?, risk_level = ?, risk_factors = ? WHERE id = ?",
               (score, level, json.dumps(factors, ensure_ascii=False), student_id))

    alert_created = None
    task_created = None
    if create_alert_if_needed and level in ("AMARILLO", "ROJO"):
        open_al = db.execute("SELECT id, code FROM alerts WHERE student_id = ? AND status != 'RESUELTA'", (student_id,)).fetchone()
        if not open_al:
            mx_al = db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM alerts").fetchone()["nxt"]
            al_code = f"ALT-{int(mx_al):03d}"
            assignee = "Psic. Carlos Benítez (DECE)" if level == "ROJO" else "Lic. Andrea Morales (Colecturía)"
            rec_action = "Priorizar contacto personalizado, entrevista de acompañamiento DECE + Colecturía y plan de apoyo." if level == "ROJO" else "Realizar seguimiento preventivo de asistencia y acuerdo de pago."
            due_rev = (datetime.now() + timedelta(days=2 if level == "ROJO" else 5)).strftime("%Y-%m-%d")
            al_id = db.insert_returning_id("""
                INSERT INTO alerts (code, student_id, guardian_id, risk_score, risk_level, factors, portfolio_value, recommended_action, assigned_to, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ABIERTA')
            """, (al_code, student_id, st["guardian_id"], score, level, json.dumps(factors, ensure_ascii=False), round(float(inv_stats["total_debt"]), 2), rec_action, assignee, due_rev))

            mx_tk = db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM tasks").fetchone()["nxt"]
            tk_code = f"TSK-{int(mx_tk):03d}"
            db.execute("""
                INSERT INTO tasks (code, alert_id, student_id, guardian_id, title, description, priority, assigned_to, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE')
            """, (
                tk_code, al_id, student_id, st["guardian_id"],
                f"Acompañamiento Preventivo - {st['full_name']}",
                f"Factores: {', '.join(factors)}. {rec_action}",
                "CRITICA" if level == "ROJO" else "ALTA",
                assignee, due_rev
            ))
            alert_created = al_code
            task_created = tk_code

    return {
        "student_id": student_id,
        "student_name": st["full_name"],
        "risk_score": score,
        "risk_level": level,
        "factors": factors,
        "portfolio_value": round(float(inv_stats["total_debt"]), 2),
        "alert_created": alert_created,
        "task_created": task_created
    }


def execute_collections(db, ref_date_str="2026-11-27", target_guardian_id=None):
    ref_date = datetime.strptime(ref_date_str, "%Y-%m-%d")
    rules = {r["key"]: r["value"] for r in db.execute("SELECT key, value FROM system_rules").fetchall()}
    d_before = int(rules.get("reminder_days_before", 3))
    d_task = int(rules.get("priority_task_days", 7))
    d_escalate = int(rules.get("escalation_days", 15))

    sql = """
        SELECT i.*, s.full_name as student_name, g.full_name as guardian_name, g.telegram_chat_id
        FROM invoices i
        JOIN students s ON i.student_id = s.id
        JOIN guardians g ON i.guardian_id = g.id
        WHERE i.status IN ('PENDIENTE', 'VENCIDO', 'PARCIAL')
    """
    params = []
    if target_guardian_id:
        sql += " AND i.guardian_id = ?"
        params.append(int(target_guardian_id))

    invoices = db.execute(sql, tuple(params)).fetchall()
    generated_notifications = []
    generated_tasks = []
    skipped_duplicates = 0

    for inv in invoices:
        due_dt = datetime.strptime(str(inv["due_date"])[:10], "%Y-%m-%d")
        delta_days = (ref_date - due_dt).days
        bal = float(inv["balance"])

        rule_code = None
        msg = None
        create_task = False
        priority = "MEDIA"
        assignee = "Lic. Andrea Morales (Colecturía)"

        if -d_before <= delta_days < 0:
            rule_code = "PREV_3_DIAS"
            msg = f"Recordatorio preventivo privado: {inv['concept']} de {inv['student_name']} por ${bal:.2f} vence el {inv['due_date']}."
        elif delta_days == 0:
            rule_code = "DIA_VENCIMIENTO"
            msg = f"Aviso de vencimiento hoy ({inv['due_date']}): {inv['concept']} de {inv['student_name']} por ${bal:.2f}."
        elif 1 <= delta_days < d_task:
            rule_code = "POST_3_DIAS"
            msg = f"Seguimiento respetuoso de pago pendiente: {inv['concept']} ({inv['student_name']}) registra saldo de ${bal:.2f}."
        elif d_task <= delta_days < d_escalate:
            rule_code = "TAREA_7_DIAS"
            msg = f"Seguimiento prioritario: {inv['concept']} ({inv['student_name']}) presenta {delta_days} días de atraso (saldo ${bal:.2f})."
            create_task = True
            priority = "ALTA"
        elif delta_days >= d_escalate:
            rule_code = "ESCALAMIENTO_15_DIAS"
            msg = f"Escalamiento administrativo para acompañamiento: {inv['concept']} ({inv['student_name']}) registra {delta_days} días (saldo ${bal:.2f})."
            create_task = True
            priority = "CRITICA"
            assignee = "Mgs. Patricia León (Dirección)"

        if not rule_code:
            continue

        dedup_key = f"{inv['id']}-{rule_code}-{ref_date_str}"
        exists = db.execute("SELECT id FROM notifications WHERE dedup_key = ?", (dedup_key,)).fetchone()
        if exists:
            skipped_duplicates += 1
            continue

        tg = send_telegram_if_configured(inv["telegram_chat_id"], msg)
        notif_id = db.insert_returning_id("""
            INSERT INTO notifications (dedup_key, guardian_id, student_id, invoice_id, concept, pending_amount, channel, rule_code, message, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ENVIADA')
        """, (dedup_key, inv["guardian_id"], inv["student_id"], inv["id"], inv["concept"], bal, tg["channel"], rule_code, msg))
        generated_notifications.append({
            "id": notif_id,
            "guardian": inv["guardian_name"],
            "student": inv["student_name"],
            "concept": inv["concept"],
            "pending_amount": bal,
            "rule_code": rule_code,
            "channel": tg["channel"]
        })

        if create_task:
            t_next = db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM tasks").fetchone()["nxt"]
            t_code = f"TSK-{int(t_next):03d}"
            db.execute("""
                INSERT INTO tasks (code, student_id, guardian_id, title, description, priority, assigned_to, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE')
            """, (
                t_code, inv["student_id"], inv["guardian_id"],
                f"Cobranza {rule_code} - {inv['student_name']}",
                f"Seguimiento administrativo a {inv['guardian_name']} por ${bal:.2f} ({inv['concept']}).",
                priority, assignee, (ref_date + timedelta(days=2)).strftime("%Y-%m-%d")
            ))
            generated_tasks.append({"code": t_code, "student": inv["student_name"], "priority": priority, "assigned_to": assignee})

    event_info = queue_n8n_event(db, "eduflujo-cobranza", "COBRANZA_EJECUTADA", {
        "reference_date": ref_date_str,
        "notifications_sent": len(generated_notifications),
        "tasks_created": len(generated_tasks),
        "duplicates_prevented": skipped_duplicates
    })
    log_audit(db, "N8N_WORKFLOW_01", "RUN_COLLECTIONS", "invoices", f"Env: {len(generated_notifications)}, Tareas: {len(generated_tasks)}, DupEvitados: {skipped_duplicates}")
    return {
        "event": event_info,
        "reference_date": ref_date_str,
        "notifications_sent": len(generated_notifications),
        "tasks_created": len(generated_tasks),
        "duplicates_prevented": skipped_duplicates,
        "notifications": generated_notifications,
        "tasks": generated_tasks
    }


def serialize_row(r):
    d = dict(r)
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat()
        elif type(v).__name__ == "Decimal":
            d[k] = float(v)
    return d


class EduFlujoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json(self, payload, status=200):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def check_auth(self):
        provided = self.headers.get("X-API-Key", "")
        secret_hdr = self.headers.get("X-N8N-Secret", "")
        origin = self.headers.get("Origin", "")
        referer = self.headers.get("Referer", "")
        if provided == N8N_WEBHOOK_SECRET or secret_hdr == N8N_WEBHOOK_SECRET or "localhost" in origin or "127.0.0.1" in origin or "localhost" in referer or "127.0.0.1" in referer or not origin:
            return True
        return False

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, X-N8N-Secret")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        if path in ("/", "/index.html"):
            with open(os.path.join(FRONTEND_DIR, "index.html"), "rb") as f:
                html = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/health":
            self.send_json({"status": "ok", "product": "EDUFLUJO 360", "db_backend": "supabase-postgres" if is_postgres() else "sqlite", "timestamp": datetime.now().isoformat()})
            return

        db = get_db()
        try:
            if path == "/api/dashboard":
                where_clauses, params = [], []
                if qs.get("month"):
                    where_clauses.append("i.billing_month = ?")
                    params.append(qs["month"])
                if qs.get("course_id"):
                    where_clauses.append("s.course_id = ?")
                    params.append(int(qs["course_id"]))
                if qs.get("student_id"):
                    where_clauses.append("i.student_id = ?")
                    params.append(int(qs["student_id"]))
                if qs.get("guardian_id"):
                    where_clauses.append("i.guardian_id = ?")
                    params.append(int(qs["guardian_id"]))
                if qs.get("status"):
                    where_clauses.append("i.status = ?")
                    params.append(qs["status"])

                where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
                totals = serialize_row(db.execute(f"""
                    SELECT
                        COUNT(DISTINCT s.id) as total_students,
                        COUNT(DISTINCT g.id) as total_guardians,
                        COALESCE(SUM(i.amount), 0) as total_billed,
                        COALESCE(SUM(i.paid_amount), 0) as total_collected,
                        COALESCE(SUM(CASE WHEN i.status IN ('PENDIENTE','PARCIAL','VENCIDO') THEN i.balance ELSE 0 END), 0) as pending_portfolio,
                        COALESCE(SUM(CASE WHEN i.status = 'VENCIDO' THEN i.balance ELSE 0 END), 0) as overdue_portfolio,
                        COUNT(CASE WHEN i.status = 'PENDIENTE' THEN 1 END) as upcoming_invoices
                    FROM invoices i
                    JOIN students s ON i.student_id = s.id
                    JOIN guardians g ON i.guardian_id = g.id
                    {where_sql}
                """, tuple(params)).fetchone())

                total_billed = round(float(totals["total_billed"]), 2)
                total_collected = round(float(totals["total_collected"]), 2)
                pending_portfolio = round(float(totals["pending_portfolio"]), 2)
                overdue_portfolio = round(float(totals["overdue_portfolio"]), 2)
                recovery_rate = round((total_collected / total_billed * 100), 2) if total_billed > 0 else 0.0

                inst_counts = serialize_row(db.execute("""
                    SELECT
                        (SELECT COUNT(*) FROM students) as all_students,
                        (SELECT COUNT(*) FROM guardians) as all_guardians,
                        (SELECT COUNT(*) FROM alerts WHERE status != 'RESUELTA') as open_alerts,
                        (SELECT COUNT(*) FROM tasks WHERE status IN ('PENDIENTE','EN_PROGRESO','VENCIDA')) as pending_tasks
                """).fetchone())

                monthly_series = [serialize_row(r) for r in db.execute("""
                    SELECT billing_month, ROUND(SUM(amount), 2) as projected,
                           ROUND(SUM(paid_amount), 2) as collected,
                           ROUND(SUM(CASE WHEN status = 'VENCIDO' THEN balance ELSE 0 END), 2) as overdue
                    FROM invoices GROUP BY billing_month ORDER BY billing_month
                """).fetchall()]

                risk_dist = [serialize_row(r) for r in db.execute("SELECT risk_level, COUNT(*) as count FROM students GROUP BY risk_level").fetchall()]

                decision_alerts = []
                for r in db.execute("""
                    SELECT a.*, s.full_name as student_name, s.code as student_code, c.name as course_name, g.full_name as guardian_name
                    FROM alerts a
                    JOIN students s ON a.student_id = s.id
                    JOIN courses c ON s.course_id = c.id
                    JOIN guardians g ON a.guardian_id = g.id
                    WHERE a.status != 'RESUELTA'
                    ORDER BY a.risk_score DESC, a.portfolio_value DESC LIMIT 12
                """).fetchall():
                    d = serialize_row(r)
                    d["factors"] = parse_json_col(d["factors"])
                    decision_alerts.append(d)

                combo_count = int(db.execute("""
                    SELECT COUNT(DISTINCT s.id) as cnt
                    FROM students s
                    JOIN invoices i ON i.student_id = s.id
                    WHERE i.status = 'VENCIDO'
                      AND (SELECT COUNT(*) FROM attendance a WHERE a.student_id = s.id AND a.status = 'AUSENTE') >= 3
                """).fetchone()["cnt"])

                recommendations = []
                if combo_count > 0:
                    recommendations.append(
                        f"Se identificaron {combo_count} estudiantes con mensualidades atrasadas y ausencias recurrentes. Se recomienda priorizar el contacto personalizado y ofrecer acompañamiento administrativo."
                    )
                if overdue_portfolio > 0:
                    recommendations.append(
                        f"Cartera vencida registrada de ${overdue_portfolio:,.2f}. Se sugiere ejecutar WF01 de cobranza preventiva antes de escalar casos con 15+ días de atraso."
                    )
                if not recommendations:
                    recommendations.append("Sin alertas críticas activas. Mantener recordatorios preventivos 3 días antes del vencimiento.")

                self.send_json({
                    "kpis": {
                        "students_count": int(totals["total_students"] if where_clauses else inst_counts["all_students"]),
                        "guardians_count": int(totals["total_guardians"] if where_clauses else inst_counts["all_guardians"]),
                        "collected_income": total_collected,
                        "projected_income": total_billed,
                        "pending_portfolio": pending_portfolio,
                        "overdue_portfolio": overdue_portfolio,
                        "recovery_rate": recovery_rate,
                        "upcoming_invoices": int(totals["upcoming_invoices"]),
                        "open_alerts": int(inst_counts["open_alerts"]),
                        "pending_tasks": int(inst_counts["pending_tasks"])
                    },
                    "monthly_series": monthly_series,
                    "risk_distribution": risk_dist,
                    "decision_center": {"recommendations": recommendations, "priority_alerts": decision_alerts}
                })
                return

            if path == "/api/courses":
                self.send_json([serialize_row(r) for r in db.execute("SELECT * FROM courses ORDER BY id").fetchall()])
                return

            if path == "/api/students":
                search = qs.get("q", "").strip().lower()
                risk_level = qs.get("risk_level", "").strip()
                sql = """
                    SELECT s.*, c.name as course_name, c.monthly_fee, g.full_name as guardian_name, g.phone as guardian_phone,
                           COALESCE((SELECT SUM(balance) FROM invoices WHERE student_id = s.id AND status != 'PAGADO'), 0) as total_pending
                    FROM students s JOIN courses c ON s.course_id = c.id JOIN guardians g ON s.guardian_id = g.id WHERE 1=1
                """
                params = []
                if search:
                    sql += " AND (LOWER(s.full_name) LIKE ? OR LOWER(s.code) LIKE ? OR LOWER(g.full_name) LIKE ?)"
                    params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
                if risk_level:
                    sql += " AND s.risk_level = ?"
                    params.append(risk_level)
                sql += " ORDER BY s.risk_score DESC, s.id ASC"
                rows = []
                for r in db.execute(sql, tuple(params)).fetchall():
                    d = serialize_row(r)
                    d["risk_factors"] = parse_json_col(d["risk_factors"])
                    d["total_pending"] = round(float(d["total_pending"]), 2)
                    rows.append(d)
                self.send_json(rows)
                return

            if path == "/api/guardians":
                rows = [serialize_row(r) for r in db.execute("""
                    SELECT g.*, (SELECT COUNT(*) FROM students s WHERE s.guardian_id = g.id) as students_count,
                           COALESCE((SELECT SUM(balance) FROM invoices i WHERE i.guardian_id = g.id AND i.status != 'PAGADO'), 0) as total_balance
                    FROM guardians g ORDER BY g.id ASC
                """).fetchall()]
                for r in rows:
                    r["total_balance"] = round(float(r["total_balance"]), 2)
                self.send_json(rows)
                return

            if path == "/api/invoices":
                status = qs.get("status", "").strip()
                sql = """
                    SELECT i.*, s.full_name as student_name, s.code as student_code, c.name as course_name, g.full_name as guardian_name
                    FROM invoices i JOIN students s ON i.student_id = s.id JOIN courses c ON s.course_id = c.id JOIN guardians g ON i.guardian_id = g.id
                    WHERE 1=1
                """
                params = []
                if status:
                    sql += " AND i.status = ?"
                    params.append(status)
                sql += " ORDER BY CASE i.status WHEN 'VENCIDO' THEN 1 WHEN 'PARCIAL' THEN 2 WHEN 'PENDIENTE' THEN 3 ELSE 4 END, i.due_date ASC"
                self.send_json([serialize_row(r) for r in db.execute(sql, tuple(params)).fetchall()])
                return

            if path == "/api/notifications":
                self.send_json([serialize_row(r) for r in db.execute("""
                    SELECT n.*, g.full_name as guardian_name, s.full_name as student_name
                    FROM notifications n JOIN guardians g ON n.guardian_id = g.id JOIN students s ON n.student_id = s.id
                    ORDER BY n.id DESC LIMIT 100
                """).fetchall()])
                return

            if path == "/api/alerts":
                rows = []
                for r in db.execute("""
                    SELECT a.*, s.full_name as student_name, s.code as student_code, c.name as course_name, g.full_name as guardian_name
                    FROM alerts a JOIN students s ON a.student_id = s.id JOIN courses c ON s.course_id = c.id JOIN guardians g ON a.guardian_id = g.id
                    ORDER BY a.risk_score DESC, a.id DESC
                """).fetchall():
                    d = serialize_row(r)
                    d["factors"] = parse_json_col(d["factors"])
                    rows.append(d)
                self.send_json(rows)
                return

            if path == "/api/tasks":
                self.send_json([serialize_row(r) for r in db.execute("""
                    SELECT t.*, s.full_name as student_name, s.risk_level, s.risk_score, g.full_name as guardian_name
                    FROM tasks t JOIN students s ON t.student_id = s.id JOIN guardians g ON t.guardian_id = g.id
                    ORDER BY CASE t.priority WHEN 'CRITICA' THEN 1 WHEN 'ALTA' THEN 2 WHEN 'MEDIA' THEN 3 ELSE 4 END, t.due_date ASC
                """).fetchall()])
                return

            if path == "/api/incentives":
                items = [serialize_row(r) for r in db.execute("""
                    SELECT inc.*, g.full_name as guardian_name, g.points as total_points, g.consecutive_on_time, g.recognition_tier, s.full_name as student_name
                    FROM incentives inc JOIN guardians g ON inc.guardian_id = g.id JOIN students s ON inc.student_id = s.id
                    ORDER BY inc.id DESC LIMIT 100
                """).fetchall()]
                lb = [serialize_row(r) for r in db.execute("""
                    SELECT id, code, full_name, points, consecutive_on_time, recognition_tier
                    FROM guardians WHERE points > 0 ORDER BY points DESC, consecutive_on_time DESC LIMIT 15
                """).fetchall()]
                self.send_json({"history": items, "leaderboard": lb})
                return

            if path == "/api/events/pending":
                self.send_json([serialize_row(r) for r in db.execute("SELECT * FROM n8n_events ORDER BY id DESC LIMIT 50").fetchall()])
                return

            if path == "/api/interviews":
                self.send_json([serialize_row(r) for r in db.execute("SELECT * FROM field_interviews ORDER BY id DESC").fetchall()])
                return

            if path == "/api/reports/liquidity":
                row = serialize_row(db.execute("""
                    SELECT ROUND(SUM(amount), 2) as projected_income, ROUND(SUM(paid_amount), 2) as collected_income,
                           ROUND(SUM(CASE WHEN status != 'PAGADO' THEN balance ELSE 0 END), 2) as pending_portfolio,
                           ROUND(SUM(CASE WHEN status = 'VENCIDO' THEN balance ELSE 0 END), 2) as overdue_portfolio
                    FROM invoices
                """).fetchone())
                proj = float(row["projected_income"] or 0)
                coll = float(row["collected_income"] or 0)
                row["recovery_rate"] = round((coll / proj * 100), 2) if proj else 0.0
                self.send_json(row)
                return

            if path == "/api/rules":
                self.send_json([serialize_row(r) for r in db.execute("SELECT * FROM system_rules").fetchall()])
                return

            if path == "/api/audit":
                self.send_json([serialize_row(r) for r in db.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 50").fetchall()])
                return

            self.send_json({"error": "Ruta no encontrada"}, 404)
        finally:
            db.close()

    def do_POST(self):
        if not self.check_auth():
            self.send_json({"error": "No autorizado"}, 401)
            return

        path = urlparse(self.path).path
        data = self.read_json_body()

        if path == "/api/demo/reset":
            if not is_postgres():
                seed_database()
            self.send_json({"status": "ok", "message": "Entorno DEMO reiniciado al estado inicial."})
            return

        db = get_db()
        try:
            if path == "/api/students":
                full_name = (data.get("full_name") or "").strip()
                national_id = (data.get("national_id") or "").strip()
                course_id = data.get("course_id")
                guardian_id = data.get("guardian_id")
                if not full_name or not national_id or not course_id or not guardian_id:
                    self.send_json({"error": "Campos obligatorios faltantes"}, 400)
                    return
                next_num = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM students").fetchone()["nxt"])
                code = f"EST-{next_num:03d}"
                st_id = db.insert_returning_id("INSERT INTO students (code, full_name, national_id, course_id, guardian_id) VALUES (?, ?, ?, ?, ?)",
                                               (code, full_name, national_id, int(course_id), int(guardian_id)))
                log_audit(db, "ADMIN", "CREATE_STUDENT", code, full_name)
                db.commit()
                self.send_json(serialize_row(db.execute("SELECT * FROM students WHERE id = ?", (st_id,)).fetchone()), 201)
                return

            if path == "/api/guardians":
                full_name = (data.get("full_name") or "").strip()
                national_id = (data.get("national_id") or "").strip()
                email = (data.get("email") or "").strip()
                phone = (data.get("phone") or "").strip()
                if not full_name or not national_id or not email or not phone:
                    self.send_json({"error": "Campos obligatorios faltantes"}, 400)
                    return
                next_num = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM guardians").fetchone()["nxt"])
                code = f"REP-{next_num:03d}"
                gd_id = db.insert_returning_id("INSERT INTO guardians (code, full_name, national_id, email, phone) VALUES (?, ?, ?, ?, ?)",
                                               (code, full_name, national_id, email, phone))
                log_audit(db, "ADMIN", "CREATE_GUARDIAN", code, full_name)
                db.commit()
                self.send_json(serialize_row(db.execute("SELECT * FROM guardians WHERE id = ?", (gd_id,)).fetchone()), 201)
                return

            if path == "/api/invoices":
                student_id = int(data.get("student_id"))
                billing_month = data.get("billing_month", "").strip()
                concept = data.get("concept", "").strip()
                amount = float(data.get("amount", 0))
                due_date = data.get("due_date", "").strip()
                st = db.execute("SELECT guardian_id FROM students WHERE id = ?", (student_id,)).fetchone()
                if not st or amount <= 0:
                    self.send_json({"error": "Datos inválidos"}, 400)
                    return
                next_num = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM invoices").fetchone()["nxt"])
                code = f"PEN-{next_num:04d}"
                status = "VENCIDO" if due_date < "2026-11-27" else "PENDIENTE"
                inv_id = db.insert_returning_id("""
                    INSERT INTO invoices (code, student_id, guardian_id, billing_month, concept, amount, paid_amount, balance, due_date, status)
                    VALUES (?, ?, ?, ?, ?, ?, 0.0, ?, ?, ?)
                """, (code, student_id, st["guardian_id"], billing_month, concept, amount, amount, due_date, status))
                ev = queue_n8n_event(db, "eduflujo-cobranza", "INVOICE_CREATED", {"invoice_code": code, "student_id": student_id, "amount": amount, "due_date": due_date})
                log_audit(db, "ADMIN", "CREATE_INVOICE", code, f"{concept} - ${amount:.2f}")
                db.commit()
                res = serialize_row(db.execute("SELECT * FROM invoices WHERE id = ?", (inv_id,)).fetchone())
                res["event"] = ev
                self.send_json(res, 201)
                return

            if path == "/api/payments":
                invoice_id = int(data.get("invoice_id"))
                amount = float(data.get("amount", 0))
                method = data.get("payment_method", "Transferencia Bancaria")
                ref = (data.get("reference_number") or f"TRX-{datetime.now().strftime('%H%M%S')}").strip()
                paid_at = (data.get("paid_at") or "2026-11-27").strip()
                inv = db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
                if not inv or amount <= 0 or amount > float(inv["balance"]) + 0.01:
                    self.send_json({"error": "Monto inválido o factura inexistente"}, 400)
                    return

                dup_pay = db.execute("SELECT receipt_code FROM payments WHERE invoice_id = ? AND reference_number = ?", (invoice_id, ref)).fetchone()
                if dup_pay and not data.get("allow_duplicate"):
                    self.send_json({"error": f"Pago duplicado evitado: referencia {ref} ya registrada en {dup_pay['receipt_code']}"}, 409)
                    return

                new_paid = round(float(inv["paid_amount"]) + amount, 2)
                new_balance = round(max(0.0, float(inv["amount"]) - new_paid), 2)
                new_status = "PAGADO" if new_balance == 0 else "PARCIAL"
                is_on_time = 1 if (new_status == "PAGADO" and paid_at <= str(inv["due_date"])[:10]) else 0

                next_pay = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM payments").fetchone()["nxt"])
                receipt_code = f"REC-{next_pay:04d}"
                db.execute("""
                    INSERT INTO payments (receipt_code, invoice_id, student_id, guardian_id, amount, payment_method, reference_number, paid_at, is_on_time, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pago registrado en sistema')
                """, (receipt_code, inv["id"], inv["student_id"], inv["guardian_id"], amount, method, ref, paid_at, is_on_time))
                db.execute("UPDATE invoices SET paid_amount = ?, balance = ?, status = ? WHERE id = ?",
                           (new_paid, new_balance, new_status, inv["id"]))
                inc_res = apply_on_time_incentive(db, inv["guardian_id"], inv["student_id"], inv["concept"]) if is_on_time else None
                risk_res = recalculate_student_risk(db, inv["student_id"])
                ev = queue_n8n_event(db, "eduflujo-pago", "PAYMENT_REGISTERED", {"receipt_code": receipt_code, "invoice_code": inv["code"], "amount": amount, "is_on_time": bool(is_on_time)})
                log_audit(db, "COLECTURIA", "REGISTER_PAYMENT", receipt_code, f"{inv['code']} -> ${amount:.2f} ({new_status})")
                db.commit()
                self.send_json({
                    "event": ev,
                    "receipt_code": receipt_code,
                    "invoice": serialize_row(db.execute("SELECT * FROM invoices WHERE id = ?", (inv["id"],)).fetchone()),
                    "is_on_time": bool(is_on_time),
                    "incentive": inc_res,
                    "risk": risk_res
                }, 201)
                return

            if path == "/api/collections/run":
                res = execute_collections(db, data.get("reference_date") or "2026-11-27", data.get("guardian_id"))
                db.commit()
                self.send_json(res)
                return

            if path == "/api/risk/evaluate":
                if data.get("student_id"):
                    sid = int(data["student_id"])
                    res = recalculate_student_risk(db, sid, True)
                    ev = queue_n8n_event(db, "eduflujo-riesgo", "RISK_EVALUATED", res)
                    res["event"] = ev
                    log_audit(db, "N8N_WORKFLOW_02", "EVALUATE_RISK", f"EST-{sid:03d}", f"{res['risk_level']} ({res['risk_score']})")
                    db.commit()
                    self.send_json(res)
                    return
                items = []
                for r in db.execute("SELECT id FROM students").fetchall():
                    ev_r = recalculate_student_risk(db, r["id"], True)
                    if ev_r["risk_level"] in ("AMARILLO", "ROJO"):
                        items.append(ev_r)
                ev = queue_n8n_event(db, "eduflujo-riesgo", "BATCH_RISK_EVALUATED", {"alerts_count": len(items)})
                log_audit(db, "N8N_WORKFLOW_02", "EVALUATE_ALL_RISKS", "students", f"Alertas: {len(items)}")
                db.commit()
                self.send_json({"event": ev, "evaluated_alerts": len(items), "items": items[:25]})
                return

            if path == "/api/attendance":
                student_id = int(data.get("student_id"))
                status = (data.get("status") or "AUSENTE").upper()
                date_str = data.get("date") or "2026-11-27"
                db.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (?, ?, ?, ?)",
                           (student_id, date_str, status, data.get("reason", "")))
                risk_res = recalculate_student_risk(db, student_id, True)
                ev = queue_n8n_event(db, "eduflujo-riesgo", "ATTENDANCE_RECORDED", {"student_id": student_id, "status": status, "risk": risk_res})
                log_audit(db, "ACADEMICO", "RECORD_ATTENDANCE", f"EST-{student_id:03d}", status)
                db.commit()
                self.send_json({"status": "ok", "event": ev, "risk": risk_res}, 201)
                return

            if path == "/api/events/simulate-failure":
                ev = queue_n8n_event(db, data.get("workflow_target", "eduflujo-cobranza"), "SIMULATED_WEBHOOK_EVENT", data.get("payload", {"sample": True}), force_fail=True)
                log_audit(db, "QA_RECOVERY", "SIMULATE_EVENT_FAILURE", ev["event_id"], ev["note"])
                db.commit()
                self.send_json(ev, 201)
                return

            if path == "/api/events/recover":
                pending = db.execute("SELECT * FROM n8n_events WHERE status IN ('PENDING', 'FAILED')").fetchall()
                recovered_ids = []
                for p in pending:
                    db.execute("UPDATE n8n_events SET status = 'RECOVERED', attempts = attempts + 1 WHERE id = ?", (p["id"],))
                    recovered_ids.append(p["event_id"])
                log_audit(db, "N8N_RECOVERY", "RECOVER_PENDING_EVENTS", "n8n_events", f"Recuperados: {len(recovered_ids)}")
                db.commit()
                self.send_json({"recovered_count": len(recovered_ids), "recovered_events": recovered_ids})
                return

            if path == "/api/interviews":
                required = ["institution", "role_title", "interview_date", "identified_problem", "current_method", "time_spent", "delay_frequency", "main_difficulties", "priority_need"]
                for fld in required:
                    if not (data.get(fld) or "").strip():
                        self.send_json({"error": f"Campo requerido faltante: {fld}"}, 400)
                        return
                int_id = db.insert_returning_id("""
                    INSERT INTO field_interviews (institution, role_title, interview_date, evidence_type, identified_problem, current_method, time_spent, delay_frequency, main_difficulties, priority_need, observations, anonymized_consent)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    data["institution"].strip(), data["role_title"].strip(), data["interview_date"].strip(),
                    data.get("evidence_type", "ENTREVISTA_REGISTRADA"), data["identified_problem"].strip(),
                    data["current_method"].strip(), data["time_spent"].strip(), data["delay_frequency"].strip(),
                    data["main_difficulties"].strip(), data["priority_need"].strip(),
                    (data.get("observations") or "").strip(), 1 if data.get("anonymized_consent", True) else 0
                ))
                log_audit(db, "INVESTIGACION", "ADD_FIELD_INTERVIEW", f"INT-{int(int_id):03d}", data["institution"])
                db.commit()
                self.send_json({"id": int_id, "status": "ok"}, 201)
                return

            if path == "/api/incentives":
                db.execute("UPDATE incentives SET approval_status = ? WHERE id = ?",
                           (data.get("approval_status", "OTORGADO"), int(data["id"])))
                log_audit(db, "DIRECCION", "APPROVE_INCENTIVE", f"INC-{int(data['id']):03d}", data.get("approval_status", "OTORGADO"))
                db.commit()
                self.send_json({"status": "ok"})
                return

            if path == "/api/reports/liquidity":
                row = serialize_row(db.execute("""
                    SELECT ROUND(SUM(amount), 2) as projected_income, ROUND(SUM(paid_amount), 2) as collected_income,
                           ROUND(SUM(CASE WHEN status != 'PAGADO' THEN balance ELSE 0 END), 2) as pending_portfolio,
                           ROUND(SUM(CASE WHEN status = 'VENCIDO' THEN balance ELSE 0 END), 2) as overdue_portfolio
                    FROM invoices
                """).fetchone())
                proj = float(row["projected_income"] or 0)
                coll = float(row["collected_income"] or 0)
                row["recovery_rate"] = round((coll / proj * 100), 2) if proj else 0.0
                ev = queue_n8n_event(db, "eduflujo-liquidez", "LIQUIDITY_REPORT_GENERATED", row)
                row["event"] = ev
                log_audit(db, "N8N_WORKFLOW_04", "LIQUIDITY_REPORT", "finance", json.dumps(row))
                db.commit()
                self.send_json(row)
                return

            if path == "/api/tasks/overdue-followups":
                today_str = "2026-11-27"
                tasks = [serialize_row(r) for r in db.execute("""
                    SELECT t.*, s.full_name as student_name, s.risk_score, s.risk_level, g.full_name as guardian_name
                    FROM tasks t JOIN students s ON t.student_id = s.id JOIN guardians g ON t.guardian_id = g.id
                    WHERE t.status IN ('PENDIENTE', 'EN_PROGRESO', 'VENCIDA') ORDER BY s.risk_score DESC, t.due_date ASC
                """).fetchall()]
                for t in tasks:
                    if str(t["due_date"])[:10] < today_str and t["status"] != "VENCIDA":
                        db.execute("UPDATE tasks SET status = 'VENCIDA' WHERE id = ?", (t["id"],))
                ev = queue_n8n_event(db, "eduflujo-seguimiento", "FOLLOWUP_CHECK_COMPLETED", {"open_tasks_count": len(tasks)})
                log_audit(db, "N8N_WORKFLOW_05", "FOLLOWUP_CHECK", "tasks", f"Tareas revisadas: {len(tasks)}")
                db.commit()
                self.send_json({"event": ev, "checked_at": today_str, "open_tasks_count": len(tasks), "tasks": tasks})
                return

            if path.startswith("/api/demo/scenario/"):
                sc = path.split("/")[-1].upper()
                if sc == "A":
                    res = execute_collections(db, "2026-11-27", 1)
                    db.commit()
                    self.send_json({
                        "scenario": "A — COBRANZA (Familia Pérez)",
                        "summary": f"Deuda detectada ($160.00 en vencidas + próxima a vencer), evento {res['event']['event_id']} registrado, {res['notifications_sent']} recordatorio(s) generado(s) y {res['tasks_created']} tarea(s) creada(s).",
                        "details": res
                    })
                    return
                elif sc == "B":
                    risk_res = recalculate_student_risk(db, 2, True)
                    ev = queue_n8n_event(db, "eduflujo-riesgo", "SCENARIO_B_RISK", risk_res)
                    risk_res["event"] = ev
                    log_audit(db, "DEMO_HACKATHON", "SCENARIO_B", "EST-002", f"Riesgo {risk_res['risk_level']} ({risk_res['risk_score']} pts)")
                    db.commit()
                    self.send_json({
                        "scenario": "B — ALERTA TEMPRANA (Familia Gómez)",
                        "summary": f"Riesgo {risk_res['risk_level']} ({risk_res['risk_score']}/100 pts). Factores: {', '.join(risk_res['factors'])}. Alerta {risk_res['alert_created']} y tarea {risk_res['task_created']} registradas.",
                        "details": risk_res
                    })
                    return
                elif sc == "C":
                    next_inv = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM invoices").fetchone()["nxt"])
                    inv_code = f"PEN-{next_inv:04d}"
                    inv_id = db.insert_returning_id("""
                        INSERT INTO invoices (code, student_id, guardian_id, billing_month, concept, amount, paid_amount, balance, due_date, status)
                        VALUES (?, 3, 3, '2026-12', 'Pensión Diciembre 2026 (Puntual)', 80.0, 80.0, 0.0, '2026-12-05', 'PAGADO')
                    """, (inv_code,))
                    next_pay = int(db.execute("SELECT COALESCE(MAX(id), 0) + 1 as nxt FROM payments").fetchone()["nxt"])
                    rec_code = f"REC-{next_pay:04d}"
                    db.execute("""
                        INSERT INTO payments (receipt_code, invoice_id, student_id, guardian_id, amount, payment_method, reference_number, paid_at, is_on_time, notes)
                        VALUES (?, ?, 3, 3, 80.0, 'Transferencia Puntual', ?, '2026-11-27', 1, 'Pago puntual Escenario C')
                    """, (rec_code, inv_id, f"TRX-TORRES-{next_pay}"))
                    inc_res = apply_on_time_incentive(db, 3, 3, "Pensión Diciembre 2026 (Puntual)")
                    ev = queue_n8n_event(db, "eduflujo-pago", "SCENARIO_C_INCENTIVE", {"receipt_code": rec_code, "incentive": inc_res})
                    log_audit(db, "DEMO_HACKATHON", "SCENARIO_C", "REP-003", f"Pago {rec_code} + {inc_res['points_awarded']} pts")
                    db.commit()
                    self.send_json({
                        "scenario": "C — INCENTIVO (Familia Torres)",
                        "summary": f"Pago registrado ({rec_code}), +{inc_res['points_awarded']} puntos asignados (Total: {inc_res['total_points']} pts) y reconocimiento '{inc_res['tier']}' generado.",
                        "details": {"event": ev, **inc_res}
                    })
                    return

            self.send_json({"error": "Endpoint POST no válido"}, 404)
        finally:
            db.close()

    def do_PUT(self):
        path = urlparse(self.path).path
        data = self.read_json_body()
        if path == "/api/rules":
            db = get_db()
            for k, v in data.items():
                db.execute("UPDATE system_rules SET value = ? WHERE key = ?", (str(v), k))
            log_audit(db, "ADMIN", "UPDATE_RULES", "system_rules", json.dumps(data))
            db.commit()
            db.close()
            self.send_json({"status": "ok"})

    def do_PATCH(self):
        path = urlparse(self.path).path
        data = self.read_json_body()
        db = get_db()
        try:
            if path == "/api/alerts":
                db.execute("UPDATE alerts SET status = ?, resolution_notes = ? WHERE id = ?",
                           (data.get("status", "RESUELTA"), data.get("resolution_notes", ""), int(data["id"])))
                log_audit(db, "ADMIN", "UPDATE_ALERT", f"ALT-{int(data['id']):03d}", data.get("status", "RESUELTA"))
                db.commit()
                self.send_json({"status": "ok"})
                return
            if path == "/api/tasks":
                db.execute("UPDATE tasks SET status = ?, outcome = ? WHERE id = ?",
                           (data.get("status", "COMPLETADA"), data.get("outcome", ""), int(data["id"])))
                log_audit(db, "STAFF", "UPDATE_TASK", f"TSK-{int(data['id']):03d}", data.get("status", "COMPLETADA"))
                db.commit()
                self.send_json({"status": "ok"})
                return
        finally:
            db.close()


def run_server(port=APP_PORT):
    ensure_db()
    server = ThreadingHTTPServer(("0.0.0.0", port), EduFlujoHandler)
    mode = "Supabase (PostgreSQL)" if is_postgres() else "SQLite Local"
    print(f"EDUFLUJO 360 ejecutándose en http://localhost:{port} | Base de datos: {mode}")
    server.serve_forever()


if __name__ == "__main__":
    run_server(APP_PORT)
