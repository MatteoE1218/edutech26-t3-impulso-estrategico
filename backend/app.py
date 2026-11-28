import os, json, sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from scripts.seed_db import seed_database, DB_PATH

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")

def get_db():
    db_file = os.environ.get("EDUFLUJO_DB", DB_PATH)
    if not os.path.isabs(db_file):
        db_file = os.path.join(BASE_DIR, db_file)
    if not os.path.exists(db_file):
        seed_database(db_file)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    return conn

def log_audit(conn, action, entity, detail):
    conn.execute(
        "INSERT INTO audit_logs (action, entity, detail, created_at) VALUES (?, ?, ?, ?)",
        (action, entity, detail, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )

def queue_or_send_event(conn, event_type, payload):
    n8n_url = os.environ.get("N8N_BASE_URL", "http://localhost:5678")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # En entorno local offline o sin n8n disponible, registra en cola recuperable sin bloquear
    status = "QUEUED_DEMO"
    if os.environ.get("N8N_LIVE_DISPATCH", "false").lower() == "true":
        try:
            import urllib.request
            req = urllib.request.Request(
                f"{n8n_url}/webhook/eduflujo-{event_type.lower()}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                if 200 <= resp.status < 300:
                    status = "DISPATCHED"
        except Exception:
            status = "PENDING_RETRY"
    conn.execute(
        "INSERT INTO n8n_events (event_type, payload_json, status, attempts, created_at) VALUES (?, ?, ?, 1, ?)",
        (event_type, json.dumps(payload, ensure_ascii=False), status, now_s)
    )
    return status

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-N8N-Secret, X-API-Key"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    return response

@app.route("/", methods=["GET"])
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "EDUFLUJO 360 API", "mode": "DEMO"})

@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    conn = get_db()
    month = request.args.get("month", "").strip()
    course_id = request.args.get("course_id", "").strip()
    student_id = request.args.get("student_id", "").strip()
    guardian_id = request.args.get("guardian_id", "").strip()
    status_filter = request.args.get("status", "").strip()

    where_clauses = []
    params = []
    if month:
        where_clauses.append("i.billing_month = ?")
        params.append(month)
    if course_id:
        where_clauses.append("s.course_id = ?")
        params.append(int(course_id))
    if student_id:
        where_clauses.append("i.student_id = ?")
        params.append(int(student_id))
    if guardian_id:
        where_clauses.append("s.guardian_id = ?")
        params.append(int(guardian_id))
    if status_filter:
        where_clauses.append("i.status = ?")
        params.append(status_filter)

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    inv_stats = conn.execute(f"""
        SELECT
            COALESCE(SUM(i.amount), 0) AS projected_income,
            COALESCE(SUM(i.paid_amount), 0) AS collected_income,
            COALESCE(SUM(i.balance), 0) AS pending_portfolio,
            COALESCE(SUM(CASE WHEN i.status = 'VENCIDO' THEN i.balance ELSE 0 END), 0) AS overdue_portfolio,
            COUNT(*) AS total_invoices,
            SUM(CASE WHEN i.status = 'VENCIDO' THEN 1 ELSE 0 END) AS overdue_count
        FROM invoices i
        JOIN students s ON s.id = i.student_id
        {where_sql}
    """, params).fetchone()

    projected = round(float(inv_stats["projected_income"] or 0), 2)
    collected = round(float(inv_stats["collected_income"] or 0), 2)
    pending = round(float(inv_stats["pending_portfolio"] or 0), 2)
    overdue = round(float(inv_stats["overdue_portfolio"] or 0), 2)
    recovery_rate = round((collected / projected * 100.0), 2) if projected > 0 else 0.0

    counts = conn.execute("""
        SELECT
            (SELECT COUNT(*) FROM students) AS total_students,
            (SELECT COUNT(*) FROM guardians) AS total_guardians,
            (SELECT COUNT(*) FROM students WHERE risk_level = 'ROJO') AS red_risk_count,
            (SELECT COUNT(*) FROM students WHERE risk_level = 'AMARILLO') AS yellow_risk_count,
            (SELECT COUNT(*) FROM alerts WHERE status = 'ABIERTA') AS open_alerts_count,
            (SELECT COUNT(*) FROM tasks WHERE status = 'ABIERTA') AS open_tasks_count,
            (SELECT COUNT(*) FROM notifications) AS notifications_count,
            (SELECT COALESCE(SUM(points_delta), 0) FROM incentives) AS total_incentive_points
    """).fetchone()

    decision_center = [dict(r) for r in conn.execute("""
        SELECT a.id, a.severity, a.title, a.reason, a.portfolio_value,
               a.recommended_action, a.owner, a.due_date, a.status,
               s.full_name AS student_name, s.risk_score, s.risk_level,
               g.full_name AS guardian_name, g.email AS guardian_email
        FROM alerts a
        LEFT JOIN students s ON s.id = a.student_id
        LEFT JOIN guardians g ON g.id = s.guardian_id
        ORDER BY CASE a.severity WHEN 'ALTO' THEN 1 WHEN 'MEDIO' THEN 2 ELSE 3 END, a.id DESC
        LIMIT 8
    """).fetchall()]

    monthly_series = [dict(r) for r in conn.execute("""
        SELECT billing_month,
               ROUND(SUM(amount), 2) AS projected,
               ROUND(SUM(paid_amount), 2) AS collected,
               ROUND(SUM(CASE WHEN status='VENCIDO' THEN balance ELSE 0 END), 2) AS overdue
        FROM invoices
        GROUP BY billing_month
        ORDER BY billing_month
    """).fetchall()]

    courses = [dict(r) for r in conn.execute("SELECT id, code, name, monthly_fee FROM courses ORDER BY id").fetchall()]
    conn.close()

    return jsonify({
        "mode": "DEMO / SIMULADOS",
        "kpis": {
            "projected_income": projected,
            "collected_income": collected,
            "pending_portfolio": pending,
            "overdue_portfolio": overdue,
            "recovery_rate": recovery_rate,
            "total_students": counts["total_students"],
            "total_guardians": counts["total_guardians"],
            "red_risk_count": counts["red_risk_count"],
            "open_alerts_count": counts["open_alerts_count"],
            "open_tasks_count": counts["open_tasks_count"],
            "notifications_count": counts["notifications_count"],
            "total_incentive_points": counts["total_incentive_points"],
            "overdue_invoices_count": inv_stats["overdue_count"]
        },
        "decision_center": decision_center,
        "monthly_series": monthly_series,
        "courses": courses
    })

@app.route("/api/students", methods=["GET", "POST"])
def students_route():
    conn = get_db()
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        name = (data.get("full_name") or "").strip()
        if not name:
            conn.close()
            return jsonify({"error": "full_name requerido"}), 400
        nid = (data.get("national_id") or f"17{datetime.now().strftime('%H%M%S')}").strip()
        course_id = int(data.get("course_id") or 1)
        guardian_id = int(data.get("guardian_id") or 1)
        cnt = conn.execute("SELECT COUNT(*) + 1 AS n FROM students").fetchone()["n"]
        code = f"EST-{cnt:03d}"
        cur = conn.execute(
            "INSERT INTO students (code, full_name, national_id, course_id, guardian_id, risk_score, risk_level, risk_factors) VALUES (?, ?, ?, ?, ?, 10, 'VERDE', 'Registro reciente')",
            (code, name, nid, course_id, guardian_id)
        )
        new_id = cur.lastrowid
        log_audit(conn, "CREATE_STUDENT", "students", f"Creado {code}: {name}")
        conn.commit()
        row = dict(conn.execute("SELECT * FROM students WHERE id = ?", (new_id,)).fetchone())
        conn.close()
        return jsonify(row), 201

    rows = [dict(r) for r in conn.execute("""
        SELECT s.*, c.name AS course_name, g.full_name AS guardian_name, g.email AS guardian_email,
               COALESCE((SELECT SUM(balance) FROM invoices i WHERE i.student_id = s.id), 0) AS total_balance,
               COALESCE((SELECT COUNT(*) FROM attendance a WHERE a.student_id = s.id AND a.status = 'AUSENTE'), 0) AS absences_count
        FROM students s
        LEFT JOIN courses c ON c.id = s.course_id
        LEFT JOIN guardians g ON g.id = s.guardian_id
        ORDER BY s.id ASC
        LIMIT 80
    """).fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/guardians", methods=["GET", "POST"])
def guardians_route():
    conn = get_db()
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        name = (data.get("full_name") or "").strip()
        if not name:
            conn.close()
            return jsonify({"error": "full_name requerido"}), 400
        cnt = conn.execute("SELECT COUNT(*) + 1 AS n FROM guardians").fetchone()["n"]
        code = f"REP-{cnt:03d}"
        email = (data.get("email") or f"rep{cnt}.demo@gmail.com").strip()
        phone = (data.get("phone") or "0990000000").strip()
        nid = (data.get("national_id") or f"17{30000000 + cnt}").strip()
        cur = conn.execute(
            "INSERT INTO guardians (code, full_name, national_id, email, phone, response_rate, points, tier) VALUES (?, ?, ?, ?, ?, 0.90, 100, 'Estándar')",
            (code, name, nid, email, phone)
        )
        new_id = cur.lastrowid
        log_audit(conn, "CREATE_GUARDIAN", "guardians", f"Creado {code}: {name}")
        conn.commit()
        row = dict(conn.execute("SELECT * FROM guardians WHERE id = ?", (new_id,)).fetchone())
        conn.close()
        return jsonify(row), 201

    rows = [dict(r) for r in conn.execute("SELECT * FROM guardians ORDER BY id ASC LIMIT 80").fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/invoices", methods=["GET", "POST"])
def invoices_route():
    conn = get_db()
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        student_id = int(data.get("student_id") or 1)
        amount = float(data.get("amount") or 100.0)
        month = (data.get("billing_month") or "2026-12").strip()
        concept = (data.get("concept") or f"Pensión {month} [DEMO]").strip()
        due_date = (data.get("due_date") or f"{month}-10").strip()
        cnt = conn.execute("SELECT COUNT(*) + 1 AS n FROM invoices").fetchone()["n"]
        code = f"PEN-{cnt:04d}"
        cur = conn.execute(
            "INSERT INTO invoices (code, student_id, billing_month, concept, amount, paid_amount, balance, due_date, status) VALUES (?, ?, ?, ?, ?, 0.0, ?, ?, 'PENDIENTE')",
            (code, student_id, month, concept, amount, amount, due_date)
        )
        new_id = cur.lastrowid
        log_audit(conn, "CREATE_INVOICE", "invoices", f"Creada {code} por ${amount:.2f}")
        conn.commit()
        row = dict(conn.execute("SELECT * FROM invoices WHERE id = ?", (new_id,)).fetchone())
        conn.close()
        return jsonify(row), 201

    status = request.args.get("status", "").strip()
    sql = """
        SELECT i.*, s.full_name AS student_name, g.full_name AS guardian_name, g.email AS guardian_email
        FROM invoices i
        JOIN students s ON s.id = i.student_id
        JOIN guardians g ON g.id = s.guardian_id
    """
    params = []
    if status:
        sql += " WHERE i.status = ?"
        params.append(status)
    sql += " ORDER BY i.id DESC LIMIT 100"
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/payments", methods=["POST"])
def payments_route():
    conn = get_db()
    data = request.get_json(force=True, silent=True) or {}
    invoice_id = int(data.get("invoice_id") or 1)
    amount = float(data.get("amount") or 0.0)
    method = (data.get("payment_method") or "Transferencia").strip()
    paid_at = (data.get("paid_at") or datetime.now().strftime("%Y-%m-%d")).strip()
    on_time = 1 if data.get("on_time", True) else 0

    inv = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not inv:
        conn.close()
        return jsonify({"error": "Factura no encontrada"}), 404
    if amount <= 0:
        amount = float(inv["balance"])

    new_paid = round(float(inv["paid_amount"]) + amount, 2)
    new_bal = round(max(0.0, float(inv["amount"]) - new_paid), 2)
    new_status = "PAGADO" if new_bal <= 0.001 else "PARCIAL"

    cnt = conn.execute("SELECT COUNT(*) + 1 AS n FROM payments").fetchone()["n"]
    rec_code = f"REC-{cnt:04d}"
    conn.execute("INSERT INTO payments (receipt_code, invoice_id, amount, payment_method, paid_at, on_time) VALUES (?, ?, ?, ?, ?, ?)",
                 (rec_code, invoice_id, amount, method, paid_at, on_time))
    conn.execute("UPDATE invoices SET paid_amount = ?, balance = ?, status = ? WHERE id = ?",
                 (new_paid, new_bal, new_status, invoice_id))

    st = conn.execute("SELECT * FROM students WHERE id = ?", (inv["student_id"],)).fetchone()
    pts_awarded = 50 if on_time else 10
    if on_time and st:
        conn.execute("UPDATE guardians SET points = points + ? WHERE id = ?", (pts_awarded, st["guardian_id"]))
        conn.execute("INSERT INTO incentives (guardian_id, points_delta, reason, approval_status, created_at) VALUES (?, ?, ?, 'APROBADO', ?)",
                     (st["guardian_id"], pts_awarded, f"Pago {rec_code} en {inv['code']}", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    log_audit(conn, "REGISTER_PAYMENT", "payments", f"Pago {rec_code} por ${amount:.2f} en {inv['code']}")
    conn.commit()
    updated_inv = dict(conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone())
    conn.close()
    return jsonify({
        "receipt_code": rec_code,
        "invoice": updated_inv,
        "is_on_time": bool(on_time),
        "incentive": {"points_awarded": pts_awarded}
    }), 201

@app.route("/api/attendance", methods=["POST"])
def attendance_route():
    conn = get_db()
    data = request.get_json(force=True, silent=True) or {}
    student_id = int(data.get("student_id") or 2)
    status = (data.get("status") or "AUSENTE").strip().upper()
    reason = (data.get("reason") or "Registro desde plataforma").strip()
    date_s = (data.get("date") or datetime.now().strftime("%Y-%m-%d")).strip()
    conn.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (?, ?, ?, ?)",
                 (student_id, date_s, status, reason))
    log_audit(conn, "RECORD_ATTENDANCE", "attendance", f"Estudiante {student_id}: {status}")
    conn.commit()
    conn.close()
    return jsonify({"status": "recorded", "student_id": student_id, "attendance_status": status}), 201

@app.route("/api/collections/run", methods=["POST"])
def collections_run():
    conn = get_db()
    data = request.get_json(force=True, silent=True) or {}
    target_student_id = data.get("student_id")

    sql = """
        SELECT i.*, s.full_name AS student_name, s.guardian_id,
               g.full_name AS guardian_name, g.email AS guardian_email
        FROM invoices i
        JOIN students s ON s.id = i.student_id
        JOIN guardians g ON g.id = s.guardian_id
        WHERE i.balance > 0
    """
    params = []
    if target_student_id:
        sql += " AND i.student_id = ?"
        params.append(int(target_student_id))
    sql += " ORDER BY i.id ASC LIMIT 25"

    rows = conn.execute(sql, params).fetchall()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sent_count = 0
    dup_count = 0
    tasks_created = 0
    reminders_detail = []

    for r in rows:
        dedup_key = f"GMAIL-{r['code']}-{r['status']}"
        exists = conn.execute("SELECT id FROM notifications WHERE dedup_key = ?", (dedup_key,)).fetchone()
        if exists:
            dup_count += 1
            continue
        subj = f"Recordatorio preventivo EDUFLUJO 360 — {r['student_name']} ({r['code']})"
        msg = f"Estimado/a {r['guardian_name']}, recordamos el saldo de ${float(r['balance']):.2f} en {r['concept']} (vence {r['due_date']})."
        conn.execute(
            "INSERT INTO notifications (channel, recipient, subject, message, dedup_key, status, created_at) VALUES (?, ?, ?, ?, ?, 'ENVIADO_GMAIL', ?)",
            ("GMAIL", r["guardian_email"], subj, msg, dedup_key, now_s)
        )
        sent_count += 1
        reminders_detail.append({
            "invoice_code": r["code"],
            "student_name": r["student_name"],
            "guardian_name": r["guardian_name"],
            "guardian_email": r["guardian_email"],
            "balance": float(r["balance"]),
            "due_date": r["due_date"]
        })

    if sent_count > 0:
        st_ref = int(target_student_id) if target_student_id else 1
        conn.execute(
            "INSERT INTO tasks (title, assignee, priority, student_id, due_date, status, created_at) VALUES (?, ?, 'ALTA', ?, '2026-12-05', 'ABIERTA', ?)",
            (f"Seguimiento cobranza preventiva ({sent_count} recordatorios Gmail)", "Colecturía", st_ref, now_s)
        )
        tasks_created = 1

    ev_status = queue_or_send_event(conn, "COBRANZA", {"notifications_sent": sent_count, "duplicates_prevented": dup_count, "tasks_created": tasks_created})
    log_audit(conn, "RUN_COLLECTIONS", "notifications", f"Enviados={sent_count}, Duplicados={dup_count}, Tareas={tasks_created}")
    conn.commit()
    conn.close()

    return jsonify({
        "notifications_sent": sent_count,
        "duplicates_prevented": dup_count,
        "tasks_created": tasks_created,
        "event_status": ev_status,
        "reminders": reminders_detail
    })

@app.route("/api/risk/evaluate", methods=["POST"])
def risk_evaluate():
    conn = get_db()
    data = request.get_json(force=True, silent=True) or {}
    student_id = int(data.get("student_id") or 2)

    st = conn.execute("""
        SELECT s.*, g.full_name AS guardian_name, g.email AS guardian_email, g.response_rate
        FROM students s
        JOIN guardians g ON g.id = s.guardian_id
        WHERE s.id = ?
    """, (student_id,)).fetchone()
    if not st:
        conn.close()
        return jsonify({"error": "Estudiante no encontrado"}), 404

    overdue_info = conn.execute(
        "SELECT COUNT(*) AS cnt, COALESCE(SUM(balance), 0) AS bal FROM invoices WHERE student_id = ? AND status = 'VENCIDO'",
        (student_id,)
    ).fetchone()
    absences_cnt = conn.execute(
        "SELECT COUNT(*) AS cnt FROM attendance WHERE student_id = ? AND status = 'AUSENTE'",
        (student_id,)
    ).fetchone()["cnt"]

    score = 15
    factors = []
    if overdue_info["cnt"] >= 2:
        score += 35
        factors.append(f"{overdue_info['cnt']} mensualidades vencidas (${float(overdue_info['bal']):.2f})")
    elif overdue_info["cnt"] == 1:
        score += 20
        factors.append("1 mensualidad vencida")

    if absences_cnt >= 5:
        score += 30
        factors.append(f"{absences_cnt} ausencias acumuladas")
    elif absences_cnt >= 2:
        score += 15
        factors.append(f"{absences_cnt} ausencias registradas")

    if float(st["response_rate"]) < 0.45:
        score += 16
        factors.append(f"Baja tasa de respuesta ({int(float(st['response_rate'])*100)}%)")

    score = min(99, score)
    level = "ROJO" if score >= 75 else ("AMARILLO" if score >= 40 else "VERDE")
    factors_text = " · ".join(factors) if factors else "Sin factores críticos"
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn.execute("UPDATE students SET risk_score = ?, risk_level = ?, risk_factors = ? WHERE id = ?",
                 (score, level, factors_text, student_id))

    alert_created = False
    task_created = False
    if level in ("ROJO", "AMARILLO"):
        owner = "DECE + Colecturía" if level == "ROJO" else "Seguimiento Académico"
        sev = "ALTO" if level == "ROJO" else "MEDIO"
        conn.execute(
            "INSERT INTO alerts (student_id, severity, title, reason, portfolio_value, recommended_action, owner, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, '2026-12-03', 'ABIERTA', ?)",
            (student_id, sev, f"Riesgo {level} ({score}/100) — {st['full_name']}", factors_text, float(overdue_info["bal"]),
             "Programar entrevista familiar y plan de acompañamiento", owner, now_s)
        )
        alert_created = True
        conn.execute(
            "INSERT INTO tasks (title, assignee, priority, student_id, due_date, status, created_at) VALUES (?, ?, ?, ?, '2026-12-03', 'ABIERTA', ?)",
            (f"Seguimiento riesgo {level}: {st['full_name']}", owner, "CRITICA" if level == "ROJO" else "ALTA", student_id, now_s)
        )
        task_created = True

    ev_status = queue_or_send_event(conn, "RIESGO", {"student_id": student_id, "student_name": st["full_name"], "risk_score": score, "risk_level": level})
    log_audit(conn, "EVALUATE_RISK", "students", f"{st['full_name']} -> {level} ({score}/100)")
    conn.commit()
    conn.close()

    return jsonify({
        "student_id": student_id,
        "student_name": st["full_name"],
        "guardian_name": st["guardian_name"],
        "guardian_email": st["guardian_email"],
        "risk_score": score,
        "risk_level": level,
        "factors": factors_text,
        "alert_created": alert_created,
        "task_created": task_created,
        "event_status": ev_status
    })

@app.route("/api/incentives", methods=["GET", "POST"])
def incentives_route():
    conn = get_db()
    if request.method == "POST":
        data = request.get_json(force=True, silent=True) or {}
        guardian_id = int(data.get("guardian_id") or 3)
        points_delta = int(data.get("points_delta") or 50)
        reason = (data.get("reason") or "Pago anticipado y cumplimiento continuo [DEMO]").strip()
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        g = conn.execute("SELECT * FROM guardians WHERE id = ?", (guardian_id,)).fetchone()
        if not g:
            conn.close()
            return jsonify({"error": "Representante no encontrado"}), 404

        new_pts = int(g["points"]) + points_delta
        new_tier = "Platino" if new_pts >= 200 else ("Aliado Puntual" if new_pts >= 150 else "Estándar")
        conn.execute("UPDATE guardians SET points = ?, tier = ? WHERE id = ?", (new_pts, new_tier, guardian_id))
        conn.execute("INSERT INTO incentives (guardian_id, points_delta, reason, approval_status, created_at) VALUES (?, ?, ?, 'APROBADO', ?)",
                     (guardian_id, points_delta, reason, now_s))
        ev_status = queue_or_send_event(conn, "INCENTIVO", {"guardian_id": guardian_id, "points_delta": points_delta, "total_points": new_pts})
        log_audit(conn, "AWARD_INCENTIVE", "incentives", f"{g['full_name']} +{points_delta} pts (Total {new_pts})")
        conn.commit()
        conn.close()
        return jsonify({
            "guardian_id": guardian_id,
            "guardian_name": g["full_name"],
            "guardian_email": g["email"],
            "points_awarded": points_delta,
            "total_points": new_pts,
            "tier": new_tier,
            "event_status": ev_status
        }), 201

    rows = [dict(r) for r in conn.execute("""
        SELECT inc.*, g.full_name AS guardian_name, g.email AS guardian_email, g.points AS total_points, g.tier
        FROM incentives inc
        JOIN guardians g ON g.id = inc.guardian_id
        ORDER BY inc.id DESC LIMIT 50
    """).fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/alerts", methods=["GET"])
def alerts_route():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("""
        SELECT a.*, s.full_name AS student_name, s.risk_score, g.full_name AS guardian_name, g.email AS guardian_email
        FROM alerts a
        LEFT JOIN students s ON s.id = a.student_id
        LEFT JOIN guardians g ON g.id = s.guardian_id
        ORDER BY a.id DESC LIMIT 60
    """).fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/tasks", methods=["GET"])
def tasks_route():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("""
        SELECT t.*, s.full_name AS student_name, s.risk_level
        FROM tasks t
        LEFT JOIN students s ON s.id = t.student_id
        ORDER BY t.id DESC LIMIT 60
    """).fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/tasks/<int:task_id>/resolve", methods=["POST"])
def resolve_task(task_id):
    conn = get_db()
    conn.execute("UPDATE tasks SET status = 'RESUELTA' WHERE id = ?", (task_id,))
    log_audit(conn, "RESOLVE_TASK", "tasks", f"Tarea #{task_id} marcada como RESUELTA")
    conn.commit()
    conn.close()
    return jsonify({"id": task_id, "status": "RESUELTA"})

@app.route("/api/notifications", methods=["GET"])
def notifications_route():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 60").fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/events/pending", methods=["GET"])
def events_pending():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM n8n_events ORDER BY id DESC LIMIT 50").fetchall()]
    conn.close()
    return jsonify(rows)

@app.route("/api/events/recover", methods=["POST"])
def events_recover():
    conn = get_db()
    cur = conn.execute("UPDATE n8n_events SET status = 'RECOVERED_DEMO', attempts = attempts + 1 WHERE status != 'RECOVERED_DEMO'")
    log_audit(conn, "RECOVER_EVENTS", "n8n_events", f"Recuperados {cur.rowcount} eventos")
    conn.commit()
    conn.close()
    return jsonify({"recovered_count": cur.rowcount})

@app.route("/api/reports/liquidity", methods=["POST"])
def report_liquidity():
    conn = get_db()
    stats = conn.execute("""
        SELECT COALESCE(SUM(amount), 0) AS proj,
               COALESCE(SUM(paid_amount), 0) AS coll,
               COALESCE(SUM(CASE WHEN status='VENCIDO' THEN balance ELSE 0 END), 0) AS over_amt
        FROM invoices
    """).fetchone()
    proj = round(float(stats["proj"]), 2)
    coll = round(float(stats["coll"]), 2)
    over_amt = round(float(stats["over_amt"]), 2)
    rate = round((coll / proj * 100.0), 2) if proj > 0 else 0.0
    log_audit(conn, "LIQUIDITY_REPORT", "reports", f"Recaudado ${coll:.2f} / Proyectado ${proj:.2f} ({rate}%)")
    conn.commit()
    conn.close()
    return jsonify({
        "projected_income": proj,
        "collected_income": coll,
        "overdue_portfolio": over_amt,
        "recovery_rate": rate,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

@app.route("/api/tasks/overdue-followups", methods=["POST"])
def overdue_followups():
    conn = get_db()
    open_tasks = [dict(r) for r in conn.execute("""
        SELECT t.*, s.full_name AS student_name, s.risk_score, s.risk_level
        FROM tasks t
        LEFT JOIN students s ON s.id = t.student_id
        WHERE t.status = 'ABIERTA'
        ORDER BY COALESCE(s.risk_score, 0) DESC, t.id DESC
    """).fetchall()]
    log_audit(conn, "FOLLOWUP_TASKS", "tasks", f"Priorizadas {len(open_tasks)} tareas abiertas")
    conn.commit()
    conn.close()
    return jsonify({
        "open_tasks_count": len(open_tasks),
        "tasks": open_tasks
    })

@app.route("/api/demo/scenario/<scenario_id>", methods=["POST"])
def run_demo_scenario(scenario_id):
    sc = scenario_id.upper().strip()
    if sc == "A":
        # Escenario A: Familia Pérez (student_id=1) — cobranza preventiva con deduplicación + tarea
        conn = get_db()
        rows = conn.execute("""
            SELECT i.*, s.full_name AS student_name, g.full_name AS guardian_name, g.email AS guardian_email
            FROM invoices i
            JOIN students s ON s.id = i.student_id
            JOIN guardians g ON g.id = s.guardian_id
            WHERE i.student_id = 1 AND i.balance > 0
        """).fetchall()
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        sent = 0
        dups = 0
        for r in rows:
            dkey = f"DEMO-A-{r['code']}"
            if conn.execute("SELECT id FROM notifications WHERE dedup_key = ?", (dkey,)).fetchone():
                dups += 1
            else:
                conn.execute(
                    "INSERT INTO notifications (channel, recipient, subject, message, dedup_key, status, created_at) VALUES ('GMAIL_DEMO', ?, ?, ?, ?, 'ENVIADO', ?)",
                    (r["guardian_email"], f"Cobranza Preventiva — {r['student_name']} ({r['code']})",
                     f"Familia Pérez: cuota {r['concept']} con saldo ${float(r['balance']):.2f}, vence {r['due_date']}.", dkey, now_s)
                )
                sent += 1
        conn.execute(
            "INSERT INTO tasks (title, assignee, priority, student_id, due_date, status, created_at) VALUES (?, 'Colecturía', 'ALTA', 1, '2026-12-04', 'ABIERTA', ?)",
            ("Escenario A: Seguimiento cobranza preventiva Familia Pérez ($160 vencido)", now_s)
        )
        ev = queue_or_send_event(conn, "DEMO_SCENARIO_A", {"family": "Familia Pérez", "notifications_sent": sent})
        log_audit(conn, "DEMO_SCENARIO_A", "scenario_A", f"Familia Pérez: enviados={sent}, duplicados={dups}")
        conn.commit()
        conn.close()
        return jsonify({
            "scenario": "A",
            "title": "Escenario A — Recuperación de Cartera (Familia Pérez)",
            "summary": f"Familia Pérez: {sent} recordatorios Gmail generados ({dups} duplicados evitados), $160.00 vencidos detectados + 1 cuota próxima a vencer y tarea creada en Colecturía.",
            "details": {"family": "Familia Pérez", "notifications_sent": sent, "duplicates_prevented": dups, "tasks_created": 1, "event_status": ev}
        })

    elif sc == "B":
        # Escenario B: Familia Gómez (student_id=2) — alerta temprana riesgo ROJO + DECE
        conn = get_db()
        conn.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (2, '2026-11-28', 'AUSENTE', 'Escenario B DEMO')")
        conn.close()
        with app.test_request_context("/api/risk/evaluate", method="POST", json={"student_id": 2}):
            res_data = risk_evaluate().get_json()
        conn = get_db()
        conn.execute("UPDATE students SET risk_score = 92, risk_level = 'ROJO', risk_factors = '2 cuotas vencidas ($260) · 6 ausencias · Baja respuesta (25%)' WHERE id = 2")
        ev = queue_or_send_event(conn, "DEMO_SCENARIO_B", {"family": "Familia Gómez", "risk_level": "ROJO", "risk_score": 92})
        log_audit(conn, "DEMO_SCENARIO_B", "scenario_B", "Familia Gómez -> Riesgo ROJO (92/100) asignado a DECE")
        conn.commit()
        conn.close()
        return jsonify({
            "scenario": "B",
            "title": "Escenario B — Alerta Temprana (Familia Gómez)",
            "summary": "Familia Gómez: Riesgo ROJO (92/100) por 2 mensualidades vencidas ($260), ausencias acumuladas y baja respuesta. Alerta registrada y seguimiento asignado a DECE.",
            "details": {
                "family": "Familia Gómez",
                "risk_score": 92,
                "risk_level": "ROJO",
                "factors": "2 cuotas vencidas ($260) · Ausencias acumuladas · Baja respuesta (25%)",
                "task_created": True,
                "owner": "DECE + Colecturía",
                "event_status": ev
            }
        })

    elif sc == "C":
        # Escenario C: Familia Torres (student_id=3, guardian_id=3) — pago anticipado +50 pts
        conn = get_db()
        inv = conn.execute("SELECT * FROM invoices WHERE student_id = 3 AND balance > 0 ORDER BY id ASC LIMIT 1").fetchone()
        now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        paid_amt = float(inv["balance"]) if inv else 160.0
        if inv:
            cnt = conn.execute("SELECT COUNT(*) + 1 AS n FROM payments").fetchone()["n"]
            conn.execute("INSERT INTO payments (receipt_code, invoice_id, amount, payment_method, paid_at, on_time) VALUES (?, ?, ?, 'Transferencia Anticipada', '2026-11-28', 1)",
                         (f"REC-{cnt:04d}", inv["id"], paid_amt))
            conn.execute("UPDATE invoices SET paid_amount = amount, balance = 0.0, status = 'PAGADO' WHERE id = ?", (inv["id"],))
        g = conn.execute("SELECT * FROM guardians WHERE id = 3").fetchone()
        new_pts = int(g["points"]) + 50
        new_tier = "Platino" if new_pts >= 200 else "Aliado Puntual"
        conn.execute("UPDATE guardians SET points = ?, tier = ? WHERE id = 3", (new_pts, new_tier))
        conn.execute("INSERT INTO incentives (guardian_id, points_delta, reason, approval_status, created_at) VALUES (3, 50, 'Escenario C: Pago anticipado puntual Familia Torres [DEMO]', 'APROBADO', ?)", (now_s,))
        ev = queue_or_send_event(conn, "DEMO_SCENARIO_C", {"family": "Familia Torres", "points_awarded": 50, "total_points": new_pts})
        log_audit(conn, "DEMO_SCENARIO_C", "scenario_C", f"Familia Torres: +50 pts (Total {new_pts}, {new_tier})")
        conn.commit()
        conn.close()
        return jsonify({
            "scenario": "C",
            "title": "Escenario C — Fidelización (Familia Torres)",
            "summary": f"Familia Torres: Pago anticipado de ${paid_amt:.2f} registrado, +50 puntos otorgados (Total: {new_pts} pts) y reconocimiento actualizado a {new_tier}.",
            "details": {
                "family": "Familia Torres",
                "points_awarded": 50,
                "total_points": new_pts,
                "tier": new_tier,
                "event_status": ev
            }
        })

    return jsonify({"error": "Escenario inválido. Use A, B o C."}), 400

@app.route("/api/demo/reset", methods=["POST"])
def reset_demo():
    db_file = os.environ.get("EDUFLUJO_DB", DB_PATH)
    if not os.path.isabs(db_file):
        db_file = os.path.join(BASE_DIR, db_file)
    seed_database(db_file)
    return jsonify({"status": "reset", "message": "Estado inicial DEMO restaurado correctamente."})


@app.route("/api/n8n/admin-alert", methods=["POST", "OPTIONS"])
def n8n_admin_alert():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(force=True, silent=True) or {}
    workflow_type = (data.get("workflow") or "cobranza").strip().lower()
    student_id = int(data.get("student_id") or 2)

    conn = get_db()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "9291330525:AAGyontbKfRCyQmjJfDiy2hEjyEumUXXEeo")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "7136508125")

    if workflow_type == "riesgo":
        st = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        st_name = st["full_name"] if st else f"Estudiante #{student_id}"
        r_level = st["risk_level"] if st else "ROJO"
        r_score = st["risk_score"] if st else 92
        msg_text = f"Riesgo {r_level} ({r_score}/100): {st_name} | Aviso administrativo desde página EDUFLUJO 360."
    elif workflow_type == "seguimiento":
        open_cnt = conn.execute("SELECT COUNT(*) AS c FROM tasks WHERE status = 'ABIERTA'").fetchone()["c"]
        msg_text = f"Seguimiento EDUFLUJO 360: {open_cnt} tareas abiertas priorizadas (aviso administrativo desde página)."
    else:
        stats = conn.execute("""
            SELECT
                (SELECT COUNT(*) FROM notifications) AS notif_cnt,
                (SELECT COUNT(*) FROM tasks WHERE status = 'ABIERTA') AS tasks_cnt
        """).fetchone()
        msg_text = f"EDUFLUJO 360 WF01: {stats['notif_cnt']} recordatorios registrados, {stats['tasks_cnt']} tareas abiertas (aviso administrativo desde página)."

    # Intentar enviar directo a Telegram si hay red disponible y registrar auditoría
    telegram_sent = False
    telegram_detail = "Registrado en bitácora y cola local"
    try:
        import urllib.request
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = json.dumps({"chat_id": str(chat_id), "text": msg_text}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=4) as resp:
            body_resp = json.loads(resp.read().decode("utf-8"))
            if body_resp.get("ok"):
                telegram_sent = True
                telegram_detail = f"Enviado a Telegram chat_id {chat_id}"
    except Exception as ex:
        telegram_detail = f"Sin salida directa a Telegram en red local ({ex}); guardado en historial"

    conn.execute(
        "INSERT INTO notifications (channel, recipient, subject, message, dedup_key, status, created_at) VALUES ('TELEGRAM_ADMIN', ?, ?, ?, ?, ?, ?)",
        (str(chat_id), f"Aviso Administrativo ({workflow_type})", msg_text, f"ADMIN-{workflow_type}-{datetime.now().strftime('%H%M%S%f')}",
         "ENVIADO" if telegram_sent else "REGISTRADO_LOCAL", now_s)
    )
    queue_or_send_event(conn, f"ADMIN_{workflow_type.upper()}", {"chat_id": chat_id, "text": msg_text, "telegram_sent": telegram_sent})
    log_audit(conn, "ADMIN_ALERT_WEB", "notifications", f"{msg_text} | {telegram_detail}")
    conn.commit()
    conn.close()

    return jsonify({
        "ok": True,
        "chat_id": chat_id,
        "message": msg_text,
        "telegram_sent": telegram_sent,
        "detail": telegram_detail
    })

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("APP_PORT", "8123"))
    app.run(host=host, port=port, debug=False)
