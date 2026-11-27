import sqlite3
import json
import random
from datetime import datetime, timedelta
import os

DB_PATH = os.environ.get("EDUFLUJO_DB", os.path.join(os.path.dirname(__file__), "..", "database", "eduflujo360.db"))
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "database", "schema.sql")

FIRST_NAMES = [
    "Sofía", "Mateo", "Valentina", "Sebastián", "Camila", "Nicolás", "Isabella", "Alejandro",
    "Luciana", "Daniel", "Martina", "Gabriel", "Emilia", "Samuel", "Victoria", "Diego",
    "Antonella", "Joaquín", "Renata", "Lucas", "Paula", "Tomás", "Elena", "Adrián",
    "Valeria", "Julián", "Sara", "Andrés", "Mariana", "Felipe"
]

LAST_NAMES = [
    "Pérez", "Gómez", "Torres", "Rodríguez", "López", "Martínez", "González", "Sánchez",
    "Ramírez", "Cruz", "Flores", "Reyes", "Morales", "Ortiz", "Gutiérrez", "Chávez",
    "Ramos", "Vargas", "Castillo", "Jiménez", "Moreno", "Romero", "Herrera", "Medina",
    "Aguilar", "Castro", "Ruiz", "Mendoza", "Salazar", "Almeida"
]

COURSES = [
    ("1EGB", "1.º EGB - Preparatoria", "Básica Elemental", 75.0),
    ("2EGB", "2.º EGB - Elemental A", "Básica Elemental", 75.0),
    ("3EGB", "3.º EGB - Elemental B", "Básica Elemental", 75.0),
    ("4EGB", "4.º EGB - Elemental C", "Básica Elemental", 80.0),
    ("5EGB", "5.º EGB - Media A", "Básica Media", 80.0),
    ("6EGB", "6.º EGB - Media B", "Básica Media", 80.0),
    ("7EGB", "7.º EGB - Media C", "Básica Media", 85.0),
    ("8EGB", "8.º EGB - Superior A", "Básica Superior", 85.0),
    ("9EGB", "9.º EGB - Superior B", "Básica Superior", 90.0),
    ("1BGU", "1.º BGU - Bachillerato", "Bachillerato", 95.0),
]

STAFF = ["Lic. Andrea Morales (Colecturía)", "Psic. Carlos Benítez (DECE)", "Mgs. Patricia León (Dirección)"]

def calculate_risk(overdue_count, total_debt, absences_count, response_rate, activity_score):
    # Ponderación: Deuda/atrasos 50 pts, Ausencias 30 pts, Falta respuesta 10 pts, Falta actividad 10 pts
    debt_pts = min(50, overdue_count * 20 + (10 if total_debt >= 150 else 0))
    abs_pts = min(30, absences_count * 6)
    resp_pts = round((1.0 - response_rate) * 10)
    act_pts = round((1.0 - activity_score) * 10)
    score = min(100, debt_pts + abs_pts + resp_pts + act_pts)
    factors = []
    if overdue_count > 0:
        factors.append(f"{overdue_count} mensualidad(es) vencida(s) (${total_debt:.2f})")
    if absences_count >= 3:
        factors.append(f"{absences_count} ausencias recientes registradas")
    if response_rate < 0.5:
        factors.append("Baja tasa de respuesta a recordatorios")
    if activity_score < 0.5:
        factors.append("Baja actividad en seguimiento institucional")
    if not factors:
        factors.append("Comportamiento financiero y académico estable")
    level = "ROJO" if score >= 60 else ("AMARILLO" if score >= 30 else "VERDE")
    return score, level, factors

def seed_database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        cur.executescript(f.read())

    # Reglas configurables
    rules = [
        ("reminder_days_before", "3", "Días antes del vencimiento para recordatorio preventivo"),
        ("reminder_days_after_1", "3", "Días después del vencimiento para primer recordatorio"),
        ("priority_task_days", "7", "Días de atraso para crear tarea prioritaria"),
        ("escalation_days", "15", "Días de atraso para escalar a dirección administrativa"),
        ("points_on_time", "50", "Puntos otorgados por pago puntual"),
        ("streak_special_recognition", "3", "Pagos consecutivos para reconocimiento especial"),
        ("streak_institutional_benefit", "6", "Pagos consecutivos para beneficio institucional"),
        ("annual_prepayment_discount_pct", "8", "Porcentaje de descuento referencial sujeto a aprobación por pago anual")
    ]
    cur.executemany("INSERT INTO system_rules VALUES (?, ?, ?)", rules)

    # 10 Cursos
    cur.executemany("INSERT INTO courses (code, name, level, monthly_fee) VALUES (?, ?, ?, ?)", COURSES)

    rng = random.Random(2026)
    today = datetime(2026, 11, 27)
    months = [
        ("2026-09", "Pensión Septiembre 2026", "2026-09-05"),
        ("2026-10", "Pensión Octubre 2026", "2026-10-05"),
        ("2026-11", "Pensión Noviembre 2026", "2026-11-30"),
    ]

    # 120 Representantes (primeros 3 son los escenarios demo clave)
    guardians_data = [
        ("REP-001", "Roberto Pérez Andrade (DEMO Escenario A)", "1710000001", "roberto.perez@demo.edu.ec", "0990000001", "", 0.65, 0.80, 0, 0, "ESTÁNDAR"),
        ("REP-002", "Lucía Gómez Cevallos (DEMO Escenario B)", "1710000002", "lucia.gomez@demo.edu.ec", "0990000002", "", 0.15, 0.25, 0, 0, "ESTÁNDAR"),
        ("REP-003", "Andrés Torres Villacís (DEMO Escenario C)", "1710000003", "andres.torres@demo.edu.ec", "0990000003", "", 1.00, 1.00, 150, 3, "DESTACADO"),
    ]

    for i in range(4, 121):
        fn = rng.choice(FIRST_NAMES)
        ln1 = rng.choice(LAST_NAMES)
        ln2 = rng.choice(LAST_NAMES)
        full_name = f"{fn} {ln1} {ln2} (DEMO)"
        ced = f"17{10000000 + i}"
        email = f"rep{i:03d}@demo.edu.ec"
        phone = f"099{1000000 + i}"
        # Perfiles variados
        if i <= 23:  # Familias puntuales
            resp, act, pts, streak, tier = 0.98, 0.95, 150, 3, "DESTACADO"
        elif i <= 38:  # Familias con atrasos
            resp, act, pts, streak, tier = round(rng.uniform(0.2, 0.6), 2), round(rng.uniform(0.3, 0.7), 2), 0, 0, "ESTÁNDAR"
        else:
            resp, act, pts, streak, tier = round(rng.uniform(0.6, 1.0), 2), round(rng.uniform(0.6, 1.0), 2), rng.choice([0, 50, 100]), rng.choice([0, 1, 2]), "ESTÁNDAR"
        guardians_data.append((f"REP-{i:03d}", full_name, ced, email, phone, "", resp, act, pts, streak, tier))

    cur.executemany("""
        INSERT INTO guardians (code, full_name, national_id, email, phone, telegram_chat_id, response_rate, activity_score, points, consecutive_on_time, recognition_tier)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, guardians_data)

    # 150 Estudiantes (primeros 3 vinculados a REP-001, REP-002, REP-003; resto repartido en los 120 representantes)
    students_seed = [
        ("EST-001", "Mateo Pérez Ríos (DEMO)", "1750000001", 4, 1),   # Curso 4EGB ($80) -> 2 vencidas = $160
        ("EST-002", "Valeria Gómez Paredes (DEMO)", "1750000002", 8, 2), # Curso 8EGB ($85) -> 2 vencidas + 5 ausencias
        ("EST-003", "Sofía Torres Molina (DEMO)", "1750000003", 6, 3),  # Curso 6EGB ($80) -> puntual
    ]
    for s_idx in range(4, 151):
        g_id = s_idx if s_idx <= 120 else rng.randint(4, 120)
        c_id = ((s_idx - 1) % 10) + 1
        fn = rng.choice(FIRST_NAMES)
        ln1 = rng.choice(LAST_NAMES)
        ln2 = rng.choice(LAST_NAMES)
        students_seed.append((f"EST-{s_idx:03d}", f"{fn} {ln1} {ln2} (DEMO)", f"175{1000000 + s_idx}", c_id, g_id))

    cur.executemany("""
        INSERT INTO students (code, full_name, national_id, course_id, guardian_id)
        VALUES (?, ?, ?, ?, ?)
    """, students_seed)

    # Obtener tarifas por curso y datos de representantes
    course_fees = dict(cur.execute("SELECT id, monthly_fee FROM courses").fetchall())
    guardian_info = {row[0]: row for row in cur.execute("SELECT id, response_rate, activity_score, full_name FROM guardians").fetchall()}

    inv_counter = 1
    pay_counter = 1
    alert_counter = 1
    task_counter = 1
    notif_counter = 1

    for st_id, st_code, st_name, st_ced, c_id, g_id in cur.execute("SELECT id, code, full_name, national_id, course_id, guardian_id FROM students").fetchall():
        fee = course_fees[c_id]
        _, resp_rate, act_score, g_name = guardian_info[g_id]

        # Definir perfil del estudiante
        if st_id == 1:
            # Escenario A: Familia Pérez -> 2 vencidas ($160) + 1 próxima a vencer
            statuses = ["VENCIDO", "VENCIDO", "PENDIENTE"]
            absences = 1
        elif st_id == 2:
            # Escenario B: Familia Gómez -> 2 vencidas + 5 ausencias
            statuses = ["VENCIDO", "VENCIDO", "PENDIENTE"]
            absences = 5
        elif st_id == 3:
            # Escenario C: Familia Torres -> 3 pagadas puntuales
            statuses = ["PAGADO", "PAGADO", "PAGADO"]
            absences = 0
        elif 4 <= st_id <= 18:
            # 15 familias con pagos atrasados
            statuses = ["VENCIDO", rng.choice(["VENCIDO", "PARCIAL"]), "PENDIENTE"]
            absences = rng.randint(1, 3)
        elif 19 <= st_id <= 28:
            # 10 familias con ausencias recurrentes (5 de ellas riesgo alto)
            if st_id <= 23:
                statuses = ["VENCIDO", "VENCIDO", "PENDIENTE"]
                absences = rng.randint(5, 7)
            else:
                statuses = ["PAGADO", "PARCIAL", "PENDIENTE"]
                absences = rng.randint(4, 6)
        elif 29 <= st_id <= 48:
            # 20 familias con pagos puntuales
            statuses = ["PAGADO", "PAGADO", "PAGADO"]
            absences = 0
        else:
            # Institución mixta realista
            statuses = [
                rng.choices(["PAGADO", "PARCIAL", "VENCIDO"], weights=[0.78, 0.12, 0.10])[0],
                rng.choices(["PAGADO", "PARCIAL", "VENCIDO"], weights=[0.72, 0.15, 0.13])[0],
                rng.choices(["PAGADO", "PENDIENTE", "PARCIAL"], weights=[0.45, 0.45, 0.10])[0],
            ]
            absences = rng.choices([0, 1, 2, 3], weights=[0.65, 0.20, 0.10, 0.05])[0]

        overdue_cnt = 0
        total_debt = 0.0

        for m_idx, (b_month, concept, due_dt) in enumerate(months):
            st_status = statuses[m_idx]
            if st_status == "PAGADO":
                paid = fee
                bal = 0.0
            elif st_status == "PARCIAL":
                paid = round(fee * 0.5, 2)
                bal = round(fee - paid, 2)
                total_debt += bal
            elif st_status == "VENCIDO":
                paid = 0.0
                bal = fee
                overdue_cnt += 1
                total_debt += bal
            else:  # PENDIENTE
                paid = 0.0
                bal = fee
                total_debt += bal

            inv_code = f"PEN-{inv_counter:04d}"
            cur.execute("""
                INSERT INTO invoices (code, student_id, guardian_id, billing_month, concept, amount, paid_amount, balance, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (inv_code, st_id, g_id, b_month, concept, fee, paid, bal, due_dt, st_status))
            inv_id = cur.lastrowid
            inv_counter += 1

            if paid > 0:
                cur.execute("""
                    INSERT INTO payments (receipt_code, invoice_id, student_id, guardian_id, amount, payment_method, reference_number, paid_at, is_on_time, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    f"REC-{pay_counter:04d}", inv_id, st_id, g_id, paid,
                    rng.choice(["Transferencia Bancaria", "Depósito", "Botón de Pago Web"]),
                    f"TRX-{rng.randint(100000, 999999)}",
                    due_dt, 1 if st_status == "PAGADO" else 0,
                    "Pago registrado en historial DEMO"
                ))
                pay_counter += 1

        # Asistencia (10 registros por estudiante en noviembre 2026)
        for d in range(1, 11):
            att_date = (datetime(2026, 11, 2) + timedelta(days=d + (d // 5) * 2)).strftime("%Y-%m-%d")
            if d <= absences:
                att_st = "AUSENTE"
                reason = "Inasistencia sin justificación reportada"
            else:
                att_st = "PRESENTE"
                reason = ""
            cur.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (?, ?, ?, ?)", (st_id, att_date, att_st, reason))

        # Calcular riesgo
        r_score, r_level, r_factors = calculate_risk(overdue_cnt, total_debt, absences, resp_rate, act_score)
        cur.execute("UPDATE students SET risk_score = ?, risk_level = ?, risk_factors = ? WHERE id = ?",
                    (r_score, r_level, json.dumps(r_factors, ensure_ascii=False), st_id))

        # Generar alertas y tareas para riesgos AMARILLO / ROJO
        if r_level in ("AMARILLO", "ROJO") and st_id != 2:  # st_id 2 se activa en Escenario B
            al_code = f"ALT-{alert_counter:03d}"
            rec_action = "Contacto personalizado y entrevista de acompañamiento DECE + Colecturía" if r_level == "ROJO" else "Recordatorio preventivo y seguimiento de asistencia"
            assignee = STAFF[1] if r_level == "ROJO" else STAFF[0]
            due_rev = (today + timedelta(days=2 if r_level == "ROJO" else 5)).strftime("%Y-%m-%d")
            cur.execute("""
                INSERT INTO alerts (code, student_id, guardian_id, risk_score, risk_level, factors, portfolio_value, recommended_action, assigned_to, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ABIERTA')
            """, (al_code, st_id, g_id, r_score, r_level, json.dumps(r_factors, ensure_ascii=False), total_debt, rec_action, assignee, due_rev))
            al_id = cur.lastrowid
            alert_counter += 1

            cur.execute("""
                INSERT INTO tasks (code, alert_id, student_id, guardian_id, title, description, priority, assigned_to, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDIENTE')
            """, (
                f"TSK-{task_counter:03d}", al_id, st_id, g_id,
                f"Seguimiento integral - {st_name}",
                f"Atender factores: {', '.join(r_factors)}",
                "CRITICA" if r_level == "ROJO" else "ALTA",
                assignee, due_rev
            ))
            task_counter += 1

        # Notificaciones iniciales para algunos vencidos
        if overdue_cnt > 0 and st_id not in (1, 2):
            cur.execute("""
                INSERT INTO notifications (dedup_key, guardian_id, student_id, concept, pending_amount, channel, rule_code, message, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ENVIADA')
            """, (
                f"INIT-{st_id}-2026-10", g_id, st_id, "Pensión Octubre 2026", fee,
                "Bandeja Interna / Telegram", "POST_3_DIAS",
                f"Estimado/a {g_name}, recordamos amablemente el saldo pendiente de ${fee:.2f} correspondiente a {st_name}."
            ))
            notif_counter += 1

        # Incentivos iniciales para puntuales
        if statuses == ["PAGADO", "PAGADO", "PAGADO"]:
            cur.execute("""
                INSERT INTO incentives (guardian_id, student_id, event_type, points_awarded, category, benefit_name, approval_status, notes)
                VALUES (?, ?, 'RACHA_3_PAGOS', 150, 'Reconocimiento Especial', 'Diploma Digital de Cumplimiento Puntual', 'APROBADO', '3 mensualidades consecutivas pagadas a tiempo')
            """, (g_id, st_id))

    cur.execute("INSERT INTO audit_logs (actor, action, entity, details) VALUES ('SYSTEM_SEED', 'INIT_DEMO_DB', 'database', 'Base de datos simulada inicializada con 150 estudiantes y 120 representantes')")

    conn.commit()
    conn.close()
    print(f"Base de datos creada en {DB_PATH}")

if __name__ == "__main__":
    seed_database()
