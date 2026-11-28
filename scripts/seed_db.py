import os
import sqlite3
from datetime import datetime

DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "..", "database", "eduflujo360.db"))
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "schema.sql")


def seed_database(db_path=DB_PATH, reset=True):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    if reset and os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        cur.executescript(f.read())

    now = datetime(2026, 11, 28, 12, 0, 0).strftime("%Y-%m-%d %H:%M:%S")

    courses = [
        ("1EGB", "1.o Basico", 80.0),
        ("2EGB", "2.o Basico", 80.0),
        ("3EGB", "3.o Basico", 85.0),
        ("4EGB", "4.o Basico", 85.0),
        ("5EGB", "5.o Basico", 90.0),
        ("6EGB", "6.o Basico", 90.0),
        ("7EGB", "7.o Basico", 95.0),
        ("8EGB", "8.o Basico", 95.0),
        ("9EGB", "9.o Basico", 100.0),
        ("10EGB", "10.o Basico", 100.0),
    ]
    cur.executemany("INSERT INTO courses (code, name, monthly_fee) VALUES (?, ?, ?)", courses)

    last_names = [
        "Perez", "Gomez", "Torres", "Mendoza", "Reyes", "Vargas", "Castro", "Rojas",
        "Morales", "Ortiz", "Silva", "Nunez", "Vega", "Herrera", "Flores", "Ramos",
        "Guerrero", "Medina", "Aguilar", "Delgado", "Paredes", "Cevallos", "Zambrano", "Salazar"
    ]
    first_names = [
        "Andres", "Valentina", "Mateo", "Camila", "Sofia", "Lucas", "Isabella", "Gabriel",
        "Emilia", "Sebastian", "Martina", "Diego", "Lucia", "Samuel", "Mia", "Joaquin"
    ]

    guardians = [
        ("REP-001", "Familia Perez (Carlos Perez)", "Padre/Madre", "+593 99 100 0001", "perez.demo@eduflujo.local", 75),
        ("REP-002", "Familia Gomez (Diana Gomez)", "Madre", "+593 99 100 0002", "gomez.demo@eduflujo.local", 35),
        ("REP-003", "Familia Torres (Luis Torres)", "Padre", "+593 99 100 0003", "torres.demo@eduflujo.local", 98),
    ]

    for i in range(4, 121):
        code = f"REP-{i:03d}"
        fn = first_names[i % len(first_names)]
        ln = last_names[(i * 3) % len(last_names)]
        resp = 95 if i <= 25 else (45 if i <= 35 else 82)
        guardians.append((code, f"{fn} {ln}", "Representante Legal", f"+593 99 {100 + (i % 89):03d} {1000 + i:04d}", f"rep{i}@eduflujo.local", resp))

    cur.executemany(
        "INSERT INTO guardians (code, full_name, relationship, phone, email, response_rate) VALUES (?, ?, ?, ?, ?, ?)",
        guardians
    )

    students = [
        ("EST-001", "Mateo Perez", 2, 1, 58, "AMARILLO", "2 mensualidades vencidas ($160) + 1 proxima a vencer", 60, 1, "Base"),
        ("EST-002", "Sofia Gomez", 4, 2, 86, "ROJO", "2 mensualidades vencidas + 5 ausencias + baja respuesta", 20, 0, "Base"),
        ("EST-003", "Lucas Torres", 6, 3, 5, "VERDE", "Pagos puntuales consecutivos", 150, 3, "Impulso Plata"),
    ]

    for s in range(4, 151):
        code = f"EST-{s:03d}"
        fn = first_names[(s * 5) % len(first_names)]
        ln = last_names[(s * 7) % len(last_names)]
        course_id = ((s - 1) % 10) + 1
        guardian_id = ((s - 1) % 120) + 1

        if s <= 18:
            risk_score = 72 if s <= 8 else 64
            risk_level = "ROJO"
            risk_factors = "Atraso en pensiones y ausencias acumuladas"
            points = 40
            consec = 0
            tier = "Base"
        elif s <= 43:
            risk_score = 42
            risk_level = "AMARILLO"
            risk_factors = "Saldo pendiente o respuesta parcial"
            points = 80
            consec = 1
            tier = "Base"
        else:
            risk_score = 12
            risk_level = "VERDE"
            risk_factors = "Al dia en pensiones y asistencia estable"
            points = 150 if s <= 65 else 100
            consec = 3 if s <= 65 else 2
            tier = "Impulso Plata" if s <= 65 else "Base"

        students.append((code, f"{fn} {ln}", course_id, guardian_id, risk_score, risk_level, risk_factors, points, consec, tier))

    cur.executemany(
        "INSERT INTO students (code, full_name, course_id, guardian_id, risk_score, risk_level, risk_factors, points, consecutive_on_time, recognition_tier) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        students
    )

    course_fees = {i + 1: c[2] for i, c in enumerate(courses)}
    cur.execute("SELECT id, code, course_id FROM students")
    all_students = cur.fetchall()

    invoices = []
    payments = []
    inv_counter = 1
    pay_counter = 1

    months = [
        ("2026-09", "2026-09-05"),
        ("2026-10", "2026-10-05"),
        ("2026-11", "2026-12-01"),
    ]

    for sid, scode, cid in all_students:
        fee = course_fees[cid]
        if scode == "EST-001":
            rows = [
                (f"PEN-{inv_counter:04d}", sid, "2026-09", "2026-09-05", 80.0, 0.0, "VENCIDO"),
                (f"PEN-{inv_counter+1:04d}", sid, "2026-10", "2026-10-05", 80.0, 0.0, "VENCIDO"),
                (f"PEN-{inv_counter+2:04d}", sid, "2026-11", "2026-12-01", 80.0, 0.0, "PENDIENTE"),
            ]
            invoices.extend(rows)
            inv_counter += 3
            continue

        if scode == "EST-002":
            rows = [
                (f"PEN-{inv_counter:04d}", sid, "2026-09", "2026-09-05", 85.0, 0.0, "VENCIDO"),
                (f"PEN-{inv_counter+1:04d}", sid, "2026-10", "2026-10-05", 85.0, 0.0, "VENCIDO"),
                (f"PEN-{inv_counter+2:04d}", sid, "2026-11", "2026-12-01", 85.0, 0.0, "PENDIENTE"),
            ]
            invoices.extend(rows)
            inv_counter += 3
            continue

        if scode == "EST-003":
            rows = [
                (f"PEN-{inv_counter:04d}", sid, "2026-09", "2026-09-05", 90.0, 90.0, "PAGADO"),
                (f"PEN-{inv_counter+1:04d}", sid, "2026-10", "2026-10-05", 90.0, 90.0, "PAGADO"),
                (f"PEN-{inv_counter+2:04d}", sid, "2026-11", "2026-12-01", 90.0, 0.0, "PENDIENTE"),
            ]
            invoices.extend(rows)
            payments.append((f"REC-{pay_counter:04d}", inv_counter, 90.0, "Transferencia", f"REF-T-{pay_counter:04d}", "2026-09-03", 1))
            pay_counter += 1
            payments.append((f"REC-{pay_counter:04d}", inv_counter + 1, 90.0, "Transferencia", f"REF-T-{pay_counter:04d}", "2026-10-02", 1))
            pay_counter += 1
            inv_counter += 3
            continue

        for idx, (m_label, due) in enumerate(months):
            icode = f"PEN-{inv_counter:04d}"
            inv_counter += 1
            if sid <= 22 and idx < 2:
                invoices.append((icode, sid, m_label, due, fee, 0.0, "VENCIDO"))
            elif sid <= 35 and idx == 1:
                half = round(fee * 0.5, 2)
                invoices.append((icode, sid, m_label, due, fee, half, "PARCIAL"))
                payments.append((f"REC-{pay_counter:04d}", inv_counter - 1, half, "Efectivo", f"REF-P-{pay_counter:04d}", "2026-10-08", 0))
                pay_counter += 1
            elif idx < 2:
                invoices.append((icode, sid, m_label, due, fee, fee, "PAGADO"))
                payments.append((f"REC-{pay_counter:04d}", inv_counter - 1, fee, "Transferencia", f"REF-P-{pay_counter:04d}", f"{m_label}-03", 1))
                pay_counter += 1
            else:
                if sid % 3 == 0:
                    invoices.append((icode, sid, m_label, due, fee, fee, "PAGADO"))
                    payments.append((f"REC-{pay_counter:04d}", inv_counter - 1, fee, "Tarjeta", f"REF-P-{pay_counter:04d}", "2026-11-20", 1))
                    pay_counter += 1
                else:
                    invoices.append((icode, sid, m_label, due, fee, 0.0, "PENDIENTE"))

    cur.executemany(
        "INSERT INTO invoices (code, student_id, month_label, due_date, amount, paid_amount, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
        invoices
    )
    cur.executemany(
        "INSERT INTO payments (receipt_code, invoice_id, amount, payment_method, reference_number, paid_at, on_time) VALUES (?, ?, ?, ?, ?, ?, ?)",
        payments
    )

    attendance_rows = []
    for d in range(1, 6):
        attendance_rows.append((2, f"2026-11-{d:02d}", "AUSENTE", "Inasistencia registrada en control diario"))
    for sid, scode, _ in all_students:
        if sid == 2:
            continue
        if sid <= 12:
            for d in range(1, 5):
                attendance_rows.append((sid, f"2026-11-{d:02d}", "AUSENTE", "Ausencia recurrente"))
        else:
            attendance_rows.append((sid, "2026-11-02", "PRESENTE", "Asistencia regular"))

    cur.executemany(
        "INSERT INTO attendance (student_id, date, status, notes) VALUES (?, ?, ?, ?)",
        attendance_rows
    )

    alerts_rows = [
        (2, "ROJO", "2 mensualidades vencidas + 5 ausencias + baja respuesta de representante", 170.0, "Asignar seguimiento DECE y contacto directo en 24h", "Equipo DECE", "2026-11-29", "ABIERTA", now),
        (1, "AMARILLO", "2 mensualidades vencidas ($160) y 1 cuota proxima a vencer", 160.0, "Enviar recordatorio preventivo y acordar plan de pago", "Colecturia", "2026-11-30", "ABIERTA", now),
        (4, "ROJO", "Cartera vencida acumulada e inasistencias repetidas", 160.0, "Priorizar llamada de coordinacion academica y financiera", "Coordinacion", "2026-11-29", "ABIERTA", now),
    ]
    cur.executemany(
        "INSERT INTO alerts (student_id, severity, reason, portfolio_value, recommended_action, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        alerts_rows
    )

    tasks_rows = [
        (2, "Seguimiento DECE - Sofia Gomez (riesgo alto y 5 ausencias)", "ALTA", "Equipo DECE", "2026-11-29", "PENDIENTE", now),
        (1, "Gestion preventiva de cartera - Mateo Perez ($160 vencidos)", "ALTA", "Colecturia", "2026-11-30", "PENDIENTE", now),
        (5, "Verificar conciliacion de abonos parciales de octubre", "MEDIA", "Contabilidad", "2026-12-01", "PENDIENTE", now),
    ]
    cur.executemany(
        "INSERT INTO tasks (student_id, title, priority, responsible, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        tasks_rows
    )

    cur.executemany(
        "INSERT INTO notifications (dedup_key, guardian_name, student_name, rule_triggered, balance_amount, message, channel, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("SEED-NOTIF-001", "Familia Perez (Carlos Perez)", "Mateo Perez", "PREVENTIVO_3D", 160.0, "Recordatorio preventivo EDUFLUJO 360: saldo vencido $160.00 y cuota proxima por vencer.", "BANDEJA_INTERNA", now),
            ("SEED-NOTIF-002", "Familia Gomez (Diana Gomez)", "Sofia Gomez", "RIESGO_ALTO_DECE", 170.0, "Alerta de seguimiento EDUFLUJO 360 para Sofia Gomez: se requiere contacto preventivo.", "BANDEJA_INTERNA", now),
        ]
    )

    cur.executemany(
        "INSERT INTO incentives (student_id, guardian_name, points_awarded, tier, reason, approval_status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (3, "Familia Torres (Luis Torres)", 150, "Impulso Plata", "3 pagos puntuales consecutivos registrados", "APROBADO", now),
        ]
    )

    cur.executemany(
        "INSERT INTO n8n_events (event_id, workflow_name, event_type, payload_json, status, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            ("EVT-SEED-001", "01_cobranza_preventiva", "COLLECTIONS_CHECK", "{}", "DISPATCHED", "Sincronizado con base local SQLite", now),
            ("EVT-SEED-002", "02_detector_riesgo", "RISK_EVALUATION", "{}", "DISPATCHED", "Alerta ROJO registrada y asignada a DECE", now),
        ]
    )

    cur.executemany(
        "INSERT INTO audit_logs (action, entity, detail, created_at) VALUES (?, ?, ?, ?)",
        [
            ("SEED_INIT", "DATABASE", "Base simulada inicializada con 150 estudiantes, 120 representantes y 10 cursos", now),
        ]
    )

    rules = [
        ("REMINDER_DAYS_BEFORE", "3", "Dias previos al vencimiento para recordatorio preventivo"),
        ("ESCALATION_OVERDUE_DAYS", "7", "Dias de mora para tarea administrativa prioritaria"),
        ("POINTS_ON_TIME", "50", "Puntos otorgados por pago puntual"),
        ("N8N_WEBHOOK_SECRET", "eduflujo-local-secret-2026", "Secreto local para integracion con n8n"),
    ]
    cur.executemany("INSERT INTO system_rules (key, value, description) VALUES (?, ?, ?)", rules)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed_database(reset=True)
    print("Base de datos EDUFLUJO 360 inicializada correctamente.")
