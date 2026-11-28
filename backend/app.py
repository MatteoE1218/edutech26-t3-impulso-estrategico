import os
import json
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "database", "eduflujo360.db"))
APP_PORT = int(os.environ.get("APP_PORT", "8123"))

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-N8N-Secret, X-API-Key"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return response


@app.route("/<path:path>", methods=["OPTIONS"])
def options_handler(path):
    return ("", 204)


def get_db():
    if not os.path.exists(DB_PATH):
        from scripts.seed_db import seed_database
        seed_database(db_path=DB_PATH, reset=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def log_audit(conn, action, entity, detail):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO audit_logs (action, entity, detail, created_at) VALUES (?, ?, ?, ?)",
        (action, entity, detail, now),
    )


def recalculate_student_risk(conn, student_id):
    st = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not st:
        return None
    guard = conn.execute("SELECT * FROM guardians WHERE id = ?", (st["guardian_id"],)).fetchone()
    invs = conn.execute("SELECT * FROM invoices WHERE student_id = ?", (student_id,)).fetchall()
    absences = conn.execute(
        "SELECT COUNT(*) AS cnt FROM attendance WHERE student_id = ? AND status = 'AUSENTE'",
        (student_id,),
    ).fetchone()["cnt"]

    overdue_count = sum(1 for i in invs if (i["amount"] - i["paid_amount"]) > 0 and i["status"] == "VENCIDO")
    pending_balance = sum(max(0.0, i["amount"] - i["paid_amount"]) for i in invs)

    debt_pts = min(50, overdue_count * 25 + (10 if pending_balance > 0 and overdue_count == 0 else 0))
    att_pts = min(30, absences * 6)
    resp_rate = guard["response_rate"] if guard else 80
    resp_pts = 10 if resp_rate < 50 else (5 if resp_rate < 75 else 0)
    act_pts = 10 if (overdue_count >= 2 and absences >= 3) else 0

    score = min(100, int(debt_pts + att_pts + resp_pts + act_pts))
    level = "ROJO" if score >= 60 else ("AMARILLO" if score >= 30 else "VERDE")

    factors = []
    if overdue_count > 0:
        factors.append(f"{overdue_count} mensualidad(es) vencida(s) (${pending_balance:.2f})")
    if absences > 0:
        factors.append(f"{absences} ausencia(s) registradas")
    if resp_rate < 60:
        factors.append(f"baja respuesta ({resp_rate}%)")
    if not factors:
        factors.append("Cumplimiento estable dentro de parametros")
    factors_text = " + ".join(factors)

    conn.execute(
        "UPDATE students SET risk_score = ?, risk_level = ?, risk_factors = ? WHERE id = ?",
        (score, level, factors_text, student_id),
    )
    return {
        "student_id": student_id,
        "student_name": st["full_name"],
        "risk_score": score,
        "risk_level": level,
        "risk_factors": factors_text,
        "pending_balance": round(pending_balance, 2),
        "absences": absences,
    }


@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "eduflujo-360-backend", "port": APP_PORT, "timestamp": datetime.now().isoformat()})


@app.route("/api/dashboard", methods=["GET"])
def get_dashboard():
    conn = get_db()
    course_filter = request.args.get("course_id", "")
    status_filter = request.args.get("status", "")
    search_q = (request.args.get("q", "") or "").strip().lower()

    total_students = conn.execute("SELECT COUNT(*) AS c FROM students").fetchone()["c"]
    total_guardians = conn.execute("SELECT COUNT(*) AS c FROM guardians").fetchone()["c"]

    inv_rows = conn.execute("""
        SELECT i.*, s.full_name AS student_name, s.code AS student_code, s.course_id,
               s.risk_score, s.risk_level, c.name AS course_name, g.full_name AS guardian_name
        FROM invoices i
        JOIN students s ON i.student_id = s.id
        JOIN courses c ON s.course_id = c.id
        JOIN guardians g ON s.guardian_id = g.id
    """).fetchall()

    billed = sum(r["amount"] for r in inv_rows)
    collected = sum(r["paid_amount"] for r in inv_rows)
    pending_total = sum(max(0.0, r["amount"] - r["paid_amount"]) for r in inv_rows)
    overdue_total = sum(max(0.0, r["amount"] - r["paid_amount"]) for r in inv_rows if r["status"] == "VENCIDO")
    upcoming_count = sum(1 for r in inv_rows if r["status"] == "PENDIENTE")
    recovery_rate = round((collected / billed * 100.0), 1) if billed > 0 else 0.0

    open_alerts = conn.execute("SELECT COUNT(*) AS c FROM alerts WHERE status = 'ABIERTA'").fetchone()["c"]
    open_tasks = conn.execute("SELECT COUNT(*) AS c FROM tasks WHERE status = 'PENDIENTE'").fetchone()["c"]

    courses = conn.execute("SELECT * FROM courses ORDER BY id").fetchall()
    course_summary = []
    for c in courses:
        c_invs = [r for r in inv_rows if r["course_id"] == c["id"]]
        paid_c = sum(1 for r in c_invs if r["status"] == "PAGADO")
        pend_c = sum(1 for r in c_invs if r["status"] in ("PENDIENTE", "PARCIAL"))
        over_c = sum(1 for r in c_invs if r["status"] == "VENCIDO")
        debt_c = sum(max(0.0, r["amount"] - r["paid_amount"]) for r in c_invs)
        course_summary.append({
            "id": c["id"],
            "code": c["code"],
            "name": c["name"],
            "monthly_fee": c["monthly_fee"],
            "paid": paid_c,
            "pending": pend_c,
            "overdue": over_c,
            "debt_amount": round(debt_c, 2),
        })

    filtered_invs = []
    for r in inv_rows:
        if course_filter and str(r["course_id"]) != str(course_filter):
            continue
        if status_filter and r["status"] != status_filter:
            continue
        if search_q and (search_q not in r["student_name"].lower() and search_q not in r["guardian_name"].lower() and search_q not in r["code"].lower()):
            continue
        filtered_invs.append({
            "id": r["id"],
            "code": r["code"],
            "student_id": r["student_id"],
            "student_name": r["student_name"],
            "guardian_name": r["guardian_name"],
            "course_name": r["course_name"],
            "month_label": r["month_label"],
            "due_date": r["due_date"],
            "amount": r["amount"],
            "paid_amount": r["paid_amount"],
            "balance": round(max(0.0, r["amount"] - r["paid_amount"]), 2),
            "status": r["status"],
            "risk_level": r["risk_level"],
        })

    alerts = [dict(a) for a in conn.execute("""
        SELECT a.*, s.full_name AS student_name, g.full_name AS guardian_name
        FROM alerts a
        JOIN students s ON a.student_id = s.id
        JOIN guardians g ON s.guardian_id = g.id
        ORDER BY a.id DESC LIMIT 25
    """).fetchall()]

    tasks = [dict(t) for t in conn.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 25").fetchall()]
    notifications = [dict(n) for n in conn.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 25").fetchall()]
    incentives = [dict(inc) for inc in conn.execute("SELECT * FROM incentives ORDER BY id DESC LIMIT 25").fetchall()]
    events = [dict(ev) for ev in conn.execute("SELECT * FROM n8n_events ORDER BY id DESC LIMIT 30").fetchall()]
    audits = [dict(au) for au in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 25").fetchall()]

    students_list = [dict(st) for st in conn.execute("""
        SELECT s.*, c.name AS course_name, g.full_name AS guardian_name, g.phone AS guardian_phone, g.response_rate
        FROM students s
        JOIN courses c ON s.course_id = c.id
        JOIN guardians g ON s.guardian_id = g.id
        ORDER BY s.risk_score DESC, s.id ASC LIMIT 60
    """).fetchall()]

    conn.close()
    return jsonify({
        "kpis": {
            "total_students": total_students,
            "total_guardians": total_guardians,
            "collected_income": round(collected, 2),
            "projected_income": round(billed, 2),
            "pending_portfolio": round(pending_total, 2),
            "overdue_portfolio": round(overdue_total, 2),
            "recovery_rate": recovery_rate,
            "upcoming_invoices": upcoming_count,
            "open_alerts": open_alerts,
            "open_tasks": open_tasks,
        },
        "course_summary": course_summary,
        "invoices": filtered_invs[:80],
        "alerts": alerts,
        "tasks": tasks,
        "notifications": notifications,
        "incentives": incentives,
        "events": events,
        "audit_logs": audits,
        "students": students_list,
    })


@app.route("/api/invoices", methods=["GET", "POST"])
def handle_invoices():
    conn = get_db()
    if request.method == "GET":
        rows = [dict(r) for r in conn.execute("""
            SELECT i.*, s.full_name AS student_name, g.full_name AS guardian_name
            FROM invoices i
            JOIN students s ON i.student_id = s.id
            JOIN guardians g ON s.guardian_id = g.id
            ORDER BY i.id DESC LIMIT 100
        """).fetchall()]
        conn.close()
        return jsonify({"invoices": rows, "count": len(rows)})

    data = request.get_json(force=True) or {}
    student_id = int(data.get("student_id", 1))
    month_label = data.get("month_label", "2026-12")
    due_date = data.get("due_date", "2026-12-05")
    amount = float(data.get("amount", 85.0))
    status = data.get("status", "PENDIENTE")

    cnt = conn.execute("SELECT COUNT(*) AS c FROM invoices").fetchone()["c"] + 1
    code = f"PEN-{cnt:04d}"
    conn.execute(
        "INSERT INTO invoices (code, student_id, month_label, due_date, amount, paid_amount, status) VALUES (?, ?, ?, ?, ?, 0.0, ?)",
        (code, student_id, month_label, due_date, amount, status),
    )
    recalculate_student_risk(conn, student_id)
    log_audit(conn, "CREATE_INVOICE", "INVOICES", f"Creada {code} por ${amount:.2f} para estudiante #{student_id}")
    conn.commit()
    inv = dict(conn.execute("SELECT * FROM invoices WHERE code = ?", (code,)).fetchone())
    conn.close()
    return jsonify({"status": "ok", "invoice": inv}), 201


@app.route("/api/payments", methods=["POST"])
def register_payment():
    data = request.get_json(force=True) or {}
    invoice_id = int(data.get("invoice_id", 1))
    amount = float(data.get("amount", 0.0))
    payment_method = data.get("payment_method", "Transferencia")
    reference_number = data.get("reference_number", f"REF-{int(datetime.now().timestamp())}")
    paid_at = data.get("paid_at", datetime.now().strftime("%Y-%m-%d"))
    on_time = 1 if data.get("on_time", True) else 0

    conn = get_db()
    inv = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not inv:
        conn.close()
        return jsonify({"error": "Mensualidad no encontrada"}), 404

    dup = conn.execute(
        "SELECT id FROM payments WHERE invoice_id = ? AND reference_number = ?",
        (invoice_id, reference_number),
    ).fetchone()
    if dup:
        conn.close()
        return jsonify({"error": "Referencia duplicada para esta mensualidad"}), 409

    rec_cnt = conn.execute("SELECT COUNT(*) AS c FROM payments").fetchone()["c"] + 1
    receipt_code = f"REC-{rec_cnt:04d}"
    conn.execute(
        "INSERT INTO payments (receipt_code, invoice_id, amount, payment_method, reference_number, paid_at, on_time) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (receipt_code, invoice_id, amount, payment_method, reference_number, paid_at, on_time),
    )

    new_paid = round(inv["paid_amount"] + amount, 2)
    balance = round(max(0.0, inv["amount"] - new_paid), 2)
    new_status = "PAGADO" if balance <= 0.009 else "PARCIAL"
    conn.execute(
        "UPDATE invoices SET paid_amount = ?, status = ? WHERE id = ?",
        (new_paid, new_status, invoice_id),
    )

    st = conn.execute("SELECT * FROM students WHERE id = ?", (inv["student_id"],)).fetchone()
    guard = conn.execute("SELECT * FROM guardians WHERE id = ?", (st["guardian_id"],)).fetchone()

    points_awarded = 0
    new_points = st["points"]
    new_consec = st["consecutive_on_time"]
    new_tier = st["recognition_tier"]
    if on_time:
        points_awarded = 50
        new_points = st["points"] + points_awarded
        new_consec = st["consecutive_on_time"] + 1
        if new_consec >= 6:
            new_tier = "Beneficio Institucional (Pendiente Aprobacion)"
        elif new_consec >= 3:
            new_tier = "Impulso Plata"
        conn.execute(
            "UPDATE students SET points = ?, consecutive_on_time = ?, recognition_tier = ? WHERE id = ?",
            (new_points, new_consec, new_tier, st["id"]),
        )
        conn.execute(
            "INSERT INTO incentives (student_id, guardian_name, points_awarded, tier, reason, approval_status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                st["id"],
                guard["full_name"] if guard else "Representante",
                points_awarded,
                new_tier,
                f"Pago puntual registrado ({receipt_code})",
                "PENDIENTE_APROBACION" if new_consec >= 6 else "APROBADO",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )

    risk_info = recalculate_student_risk(conn, st["id"])
    log_audit(conn, "REGISTER_PAYMENT", "PAYMENTS", f"Pago {receipt_code} por ${amount:.2f} en {inv['code']}")
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "receipt_code": receipt_code,
        "invoice_id": invoice_id,
        "new_paid_amount": new_paid,
        "balance": balance,
        "invoice_status": new_status,
        "is_on_time": bool(on_time),
        "incentive": {
            "guardian": guard["full_name"] if guard else "Representante",
            "points_awarded": points_awarded,
            "total_points": new_points,
            "tier": new_tier,
        },
        "risk": risk_info,
    })


@app.route("/api/collections/run", methods=["POST"])
def run_collections():
    data = request.get_json(silent=True) or {}
    ref_date = data.get("reference_date", "2026-11-28")
    conn = get_db()

    overdue_invs = conn.execute("""
        SELECT i.*, s.full_name AS student_name, s.id AS student_id, g.full_name AS guardian_name
        FROM invoices i
        JOIN students s ON i.student_id = s.id
        JOIN guardians g ON s.guardian_id = g.id
        WHERE (i.amount - i.paid_amount) > 0 AND i.status IN ('VENCIDO', 'PARCIAL')
    """).fetchall()

    sent = 0
    dups = 0
    tasks_created = 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    by_student = {}
    for r in overdue_invs:
        by_student.setdefault(r["student_id"], []).append(r)

    for sid, rows in by_student.items():
        balance = round(sum(max(0.0, x["amount"] - x["paid_amount"]) for x in rows), 2)
        dedup_key = f"COB-{ref_date}-STU-{sid}"
        exists = conn.execute("SELECT id FROM notifications WHERE dedup_key = ?", (dedup_key,)).fetchone()
        if exists:
            dups += 1
            continue

        st_name = rows[0]["student_name"]
        gd_name = rows[0]["guardian_name"]
        msg = f"Recordatorio preventivo EDUFLUJO 360: {st_name} ({gd_name}) registra saldo pendiente de ${balance:.2f}."
        conn.execute(
            "INSERT INTO notifications (dedup_key, guardian_name, student_name, rule_triggered, balance_amount, message, channel, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (dedup_key, gd_name, st_name, "COBRANZA_PREVENTIVA", balance, msg, "BANDEJA_INTERNA", now_str),
        )
        sent += 1

        existing_task = conn.execute(
            "SELECT id FROM tasks WHERE student_id = ? AND status = 'PENDIENTE' AND title LIKE 'Cobranza preventiva%'",
            (sid,),
        ).fetchone()
        if not existing_task:
            conn.execute(
                "INSERT INTO tasks (student_id, title, priority, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sid, f"Cobranza preventiva - {st_name} (${balance:.2f})", "ALTA", "Colecturia", "2026-11-30", "PENDIENTE", now_str),
            )
            tasks_created += 1

    ev_id = f"EVT-{int(datetime.now().timestamp() * 1000)}"
    conn.execute(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ev_id, "01_cobranza_preventiva", "COLLECTIONS_RUN", json.dumps({"reference_date": ref_date, "sent": sent}), "DISPATCHED", f"{sent} recordatorios emitidos, {dups} duplicados evitados", now_str),
    )
    log_audit(conn, "RUN_COLLECTIONS", "COLLECTIONS", f"Ejecucion {ref_date}: {sent} notificaciones, {tasks_created} tareas, {dups} duplicados evitados")
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "event_id": ev_id,
        "notifications_sent": sent,
        "tasks_created": tasks_created,
        "duplicates_prevented": dups,
    })


@app.route("/api/risk/evaluate", methods=["POST"])
def evaluate_risk():
    data = request.get_json(silent=True) or {}
    student_id = int(data.get("student_id", 2))
    extra_absences = int(data.get("add_absences", 0))
    conn = get_db()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for _ in range(max(0, extra_absences)):
        conn.execute(
            "INSERT INTO attendance (student_id, date, status, notes) VALUES (?, ?, 'AUSENTE', 'Registrada desde evaluacion de riesgo')",
            (student_id, datetime.now().strftime("%Y-%m-%d")),
        )

    res = recalculate_student_risk(conn, student_id)
    if not res:
        conn.close()
        return jsonify({"error": "Estudiante no encontrado"}), 404

    alert_created = False
    task_created = False
    if res["risk_level"] == "ROJO":
        conn.execute(
            "INSERT INTO alerts (student_id, severity, reason, portfolio_value, recommended_action, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                student_id,
                "ROJO",
                res["risk_factors"],
                res["pending_balance"],
                "Intervencion conjunta DECE y seguimiento financiero",
                "Equipo DECE",
                "2026-11-29",
                "ABIERTA",
                now_str,
            ),
        )
        alert_created = True
        conn.execute(
            "INSERT INTO tasks (student_id, title, priority, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (student_id, f"Seguimiento DECE urgente - {res['student_name']} (Riesgo {res['risk_score']}/100)", "ALTA", "Equipo DECE", "2026-11-29", "PENDIENTE", now_str),
        )
        task_created = True

    ev_id = f"EVT-{int(datetime.now().timestamp() * 1000)}"
    conn.execute(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ev_id, "02_detector_riesgo", "RISK_EVALUATED", json.dumps(res), "DISPATCHED", f"Riesgo {res['risk_level']} ({res['risk_score']}/100)", now_str),
    )
    log_audit(conn, "EVALUATE_RISK", "RISK", f"{res['student_name']} -> {res['risk_level']} ({res['risk_score']}/100)")
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "event_id": ev_id,
        "alert_created": alert_created,
        "task_created": task_created,
        **res,
    })


@app.route("/api/reports/liquidity", methods=["POST"])
def liquidity_report():
    conn = get_db()
    invs = conn.execute("SELECT amount, paid_amount, status FROM invoices").fetchall()
    projected = sum(r["amount"] for r in invs)
    collected = sum(r["paid_amount"] for r in invs)
    overdue = sum(max(0.0, r["amount"] - r["paid_amount"]) for r in invs if r["status"] == "VENCIDO")
    recovery_rate = round((collected / projected * 100.0), 1) if projected > 0 else 0.0

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ev_id = f"EVT-{int(datetime.now().timestamp() * 1000)}"
    summary = {
        "collected_income": round(collected, 2),
        "projected_income": round(projected, 2),
        "overdue_portfolio": round(overdue, 2),
        "recovery_rate": recovery_rate,
    }
    conn.execute(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ev_id, "04_reporte_liquidez", "LIQUIDITY_REPORT", json.dumps(summary), "DISPATCHED", f"Cobrado ${collected:.2f} / Proyectado ${projected:.2f}", now_str),
    )
    log_audit(conn, "LIQUIDITY_REPORT", "REPORTS", f"Liquidez generada: recuperacion {recovery_rate}%")
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "event_id": ev_id, **summary})


@app.route("/api/tasks/overdue-followups", methods=["POST"])
def overdue_followups():
    conn = get_db()
    open_tasks = conn.execute("SELECT * FROM tasks WHERE status = 'PENDIENTE'").fetchall()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ev_id = f"EVT-{int(datetime.now().timestamp() * 1000)}"
    conn.execute(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ev_id, "05_seguimiento", "TASKS_FOLLOWUP", json.dumps({"open_tasks_count": len(open_tasks)}), "DISPATCHED", f"{len(open_tasks)} tareas abiertas priorizadas", now_str),
    )
    log_audit(conn, "TASKS_FOLLOWUP", "TASKS", f"Revisadas {len(open_tasks)} tareas abiertas")
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "event_id": ev_id, "open_tasks_count": len(open_tasks)})


@app.route("/api/events/simulate-failure", methods=["POST"])
def simulate_failure():
    conn = get_db()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ev_id = f"EVT-FAIL-{int(datetime.now().timestamp() * 1000)}"
    conn.execute(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ev_id, "01_cobranza_preventiva", "SIMULATED_FAILURE", "{}", "FAILED", "Fallo simulado en cola para prueba de recuperacion", now_str),
    )
    log_audit(conn, "SIMULATE_FAILURE", "EVENTS", f"Evento {ev_id} marcado como FAILED")
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "event_id": ev_id})


@app.route("/api/events/recover", methods=["POST"])
def recover_events():
    conn = get_db()
    failed = conn.execute("SELECT * FROM n8n_events WHERE status = 'FAILED'").fetchall()
    count = len(failed)
    conn.execute(
        "UPDATE n8n_events SET status = 'RECOVERED', detail = 'Recuperado y reencolado sin perdida de datos' WHERE status = 'FAILED'"
    )
    log_audit(conn, "RECOVER_EVENTS", "EVENTS", f"Recuperados {count} eventos fallidos")
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "recovered_count": count})


@app.route("/api/demo/scenario", methods=["POST"])
def run_demo_scenario():
    data = request.get_json(force=True) or {}
    scenario = (data.get("scenario") or "A").upper()
    conn = get_db()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if scenario == "A":
        conn.execute(
            "INSERT OR IGNORE INTO notifications (dedup_key, guardian_name, student_name, rule_triggered, balance_amount, message, channel, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f"DEMO-A-PEREZ-{datetime.now().strftime('%Y%m%d%H%M')}", "Familia Perez (Carlos Perez)", "Mateo Perez", "DEMO_ESCENARIO_A", 160.0, "Recordatorio preventivo Escenario A: 2 pensiones vencidas ($160) y 1 proxima a vencer.", "BANDEJA_INTERNA", now_str),
        )
        conn.execute(
            "INSERT INTO tasks (student_id, title, priority, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (1, "Escenario A - Acuerdo de pago Familia Perez ($160 vencidos)", "ALTA", "Colecturia", "2026-11-30", "PENDIENTE", now_str),
        )
        ev_id = f"EVT-DEMO-A-{int(datetime.now().timestamp() * 1000)}"
        conn.execute(
            "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ev_id, "01_cobranza_preventiva", "DEMO_SCENARIO_A", "{}", "DISPATCHED", "Escenario A ejecutado: recordatorio y tarea creados", now_str),
        )
        log_audit(conn, "DEMO_SCENARIO_A", "DEMO", "Ejecutado Escenario A — Recuperacion de Cartera (Familia Perez)")
        conn.commit()
        conn.close()
        return jsonify({"status": "ok", "scenario": "A", "event_id": ev_id, "summary": "Familia Perez: saldo vencido $160.00 identificado, recordatorio y tarea administrativa creados."})

    elif scenario == "B":
        conn.execute(
            "INSERT INTO attendance (student_id, date, status, notes) VALUES (?, ?, 'AUSENTE', 'Ausencia adicional Escenario B')",
            (2, "2026-11-28"),
        )
        risk_res = recalculate_student_risk(conn, 2)
        conn.execute(
            "INSERT INTO alerts (student_id, severity, reason, portfolio_value, recommended_action, responsible, due_date, status, created_at) VALUES (?, 'ROJO', ?, ?, ?, 'Equipo DECE', '2026-11-29', 'ABIERTA', ?)",
            (2, risk_res["risk_factors"], risk_res["pending_balance"], "Contactar a Familia Gomez y activar plan DECE", now_str),
        )
        conn.execute(
            "INSERT INTO tasks (student_id, title, priority, responsible, due_date, status, created_at) VALUES (?, ?, 'ALTA', 'Equipo DECE', '2026-11-29', 'PENDIENTE', ?)",
            (2, f"Escenario B - Seguimiento DECE Familia Gomez (Riesgo {risk_res['risk_score']}/100)", now_str),
        )
        ev_id = f"EVT-DEMO-B-{int(datetime.now().timestamp() * 1000)}"
        conn.execute(
            "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ev_id, "02_detector_riesgo", "DEMO_SCENARIO_B", json.dumps(risk_res), "DISPATCHED", f"Escenario B ejecutado: Riesgo {risk_res['risk_level']} ({risk_res['risk_score']}/100)", now_str),
        )
        log_audit(conn, "DEMO_SCENARIO_B", "DEMO", f"Ejecutado Escenario B — Alerta Temprana (Familia Gomez, riesgo {risk_res['risk_score']})")
        conn.commit()
        conn.close()
        return jsonify({"status": "ok", "scenario": "B", "event_id": ev_id, "risk": risk_res, "summary": f"Familia Gomez: riesgo {risk_res['risk_level']} ({risk_res['risk_score']}/100) — {risk_res['risk_factors']}."})

    else:
        inv = conn.execute("SELECT * FROM invoices WHERE student_id = 3 AND status = 'PENDIENTE' LIMIT 1").fetchone()
        if inv:
            conn.execute("UPDATE invoices SET paid_amount = amount, status = 'PAGADO' WHERE id = ?", (inv["id"],))
            conn.execute(
                "INSERT OR IGNORE INTO payments (receipt_code, invoice_id, amount, payment_method, reference_number, paid_at, on_time) VALUES (?, ?, ?, 'Transferencia Anticipada', ?, '2026-11-28', 1)",
                (f"REC-DEMO-C-{int(datetime.now().timestamp())}", inv["id"], inv["amount"], f"REF-DEMO-C-{int(datetime.now().timestamp())}"),
            )
        st = conn.execute("SELECT * FROM students WHERE id = 3").fetchone()
        new_pts = st["points"] + 50
        new_consec = st["consecutive_on_time"] + 1
        new_tier = "Beneficio Institucional (Pendiente Aprobacion)" if new_consec >= 6 else "Impulso Oro"
        conn.execute(
            "UPDATE students SET points = ?, consecutive_on_time = ?, recognition_tier = ? WHERE id = 3",
            (new_pts, new_consec, new_tier),
        )
        conn.execute(
            "INSERT INTO incentives (student_id, guardian_name, points_awarded, tier, reason, approval_status, created_at) VALUES (3, 'Familia Torres (Luis Torres)', 50, ?, 'Pago anticipado puntual — Escenario C', 'APROBADO', ?)",
            (new_tier, now_str),
        )
        ev_id = f"EVT-DEMO-C-{int(datetime.now().timestamp() * 1000)}"
        conn.execute(
            "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ev_id, "03_incentivos", "DEMO_SCENARIO_C", json.dumps({"points": new_pts, "tier": new_tier}), "DISPATCHED", f"Escenario C ejecutado: +50 pts ({new_pts} pts totales)", now_str),
        )
        log_audit(conn, "DEMO_SCENARIO_C", "DEMO", f"Ejecutado Escenario C — Fidelizacion (Familia Torres, {new_pts} pts)")
        conn.commit()
        conn.close()
        return jsonify({"status": "ok", "scenario": "C", "event_id": ev_id, "points": new_pts, "tier": new_tier, "summary": f"Familia Torres: pago anticipado registrado, +50 pts (total {new_pts} pts, nivel {new_tier})."})


@app.route("/api/demo/reset", methods=["POST"])
def reset_demo():
    from scripts.seed_db import seed_database
    seed_database(db_path=DB_PATH, reset=True)
    return jsonify({"status": "ok", "message": "Estado inicial de demostracion restaurado"})


if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        from scripts.seed_db import seed_database
        seed_database(db_path=DB_PATH, reset=True)
    print(f"EDUFLUJO 360 Backend corriendo en http://127.0.0.1:{APP_PORT}")
    app.run(host="127.0.0.1", port=APP_PORT, debug=False)
