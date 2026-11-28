import os, sqlite3, random
from datetime import datetime, timedelta

DB_PATH = os.environ.get("EDUFLUJO_DB", os.path.join("database", "eduflujo360.db"))

def seed_database(db_path=DB_PATH):
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        monthly_fee REAL NOT NULL,
        level TEXT NOT NULL
    );
    CREATE TABLE guardians (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        national_id TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        response_rate REAL NOT NULL DEFAULT 0.85,
        points INTEGER NOT NULL DEFAULT 100,
        tier TEXT NOT NULL DEFAULT 'Estándar'
    );
    CREATE TABLE students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        national_id TEXT NOT NULL,
        course_id INTEGER NOT NULL,
        guardian_id INTEGER NOT NULL,
        risk_score INTEGER NOT NULL DEFAULT 15,
        risk_level TEXT NOT NULL DEFAULT 'VERDE',
        risk_factors TEXT NOT NULL DEFAULT 'Sin señales críticas',
        FOREIGN KEY (course_id) REFERENCES courses(id),
        FOREIGN KEY (guardian_id) REFERENCES guardians(id)
    );
    CREATE TABLE invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        student_id INTEGER NOT NULL,
        billing_month TEXT NOT NULL,
        concept TEXT NOT NULL,
        amount REAL NOT NULL,
        paid_amount REAL NOT NULL DEFAULT 0,
        balance REAL NOT NULL,
        due_date TEXT NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(id)
    );
    CREATE TABLE payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_code TEXT UNIQUE NOT NULL,
        invoice_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        payment_method TEXT NOT NULL,
        paid_at TEXT NOT NULL,
        on_time INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (invoice_id) REFERENCES invoices(id)
    );
    CREATE TABLE attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        reason TEXT DEFAULT '',
        FOREIGN KEY (student_id) REFERENCES students(id)
    );
    CREATE TABLE alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        severity TEXT NOT NULL,
        title TEXT NOT NULL,
        reason TEXT NOT NULL,
        portfolio_value REAL NOT NULL DEFAULT 0,
        recommended_action TEXT NOT NULL,
        owner TEXT NOT NULL DEFAULT 'Colecturía',
        due_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ABIERTA',
        created_at TEXT NOT NULL
    );
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        assignee TEXT NOT NULL,
        priority TEXT NOT NULL DEFAULT 'MEDIA',
        student_id INTEGER,
        due_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ABIERTA',
        created_at TEXT NOT NULL
    );
    CREATE TABLE notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel TEXT NOT NULL DEFAULT 'GMAIL_INTERNO',
        recipient TEXT NOT NULL,
        subject TEXT NOT NULL,
        message TEXT NOT NULL,
        dedup_key TEXT UNIQUE,
        status TEXT NOT NULL DEFAULT 'ENVIADO',
        created_at TEXT NOT NULL
    );
    CREATE TABLE incentives (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guardian_id INTEGER NOT NULL,
        points_delta INTEGER NOT NULL,
        reason TEXT NOT NULL,
        approval_status TEXT NOT NULL DEFAULT 'APROBADO',
        created_at TEXT NOT NULL
    );
    CREATE TABLE system_rules (
        rule_key TEXT PRIMARY KEY,
        rule_value TEXT NOT NULL,
        description TEXT NOT NULL
    );
    CREATE TABLE audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT NOT NULL,
        entity TEXT NOT NULL,
        detail TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE n8n_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'SENT',
        attempts INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    courses_data = [
        ("CUR-01", "8vo EGB A", 120.0, "Básica Superior"),
        ("CUR-02", "8vo EGB B", 120.0, "Básica Superior"),
        ("CUR-03", "9no EGB A", 130.0, "Básica Superior"),
        ("CUR-04", "9no EGB B", 130.0, "Básica Superior"),
        ("CUR-05", "10mo EGB A", 140.0, "Básica Superior"),
        ("CUR-06", "10mo EGB B", 140.0, "Básica Superior"),
        ("CUR-07", "1ro BGU Ciencias", 160.0, "Bachillerato"),
        ("CUR-08", "1ro BGU Informática", 160.0, "Bachillerato"),
        ("CUR-09", "2do BGU Ciencias", 170.0, "Bachillerato"),
        ("CUR-10", "3ro BGU General", 180.0, "Bachillerato"),
    ]
    cur.executemany("INSERT INTO courses (code, name, monthly_fee, level) VALUES (?, ?, ?, ?)", courses_data)

    now_str = "2026-11-28 09:00:00"
    special_guardians = [
        ("REP-001", "Carlos Pérez Mendoza", "1712345671", "carlos.perez.demo@gmail.com", "0991112201", 0.75, 110, "Estándar"),
        ("REP-002", "Lucía Gómez Andrade", "1712345672", "lucia.gomez.demo@gmail.com", "0991112202", 0.25, 60, "En Observación"),
        ("REP-003", "Sofía Torres Viteri", "1712345673", "sofia.torres.demo@gmail.com", "0991112203", 0.98, 150, "Aliado Puntual"),
    ]
    for idx, g in enumerate(special_guardians, start=1):
        cur.execute("INSERT INTO guardians (code, full_name, national_id, email, phone, response_rate, points, tier) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", g)

    first_names = ["Mateo", "Valentina", "Sebastián", "Camila", "Diego", "Isabella", "Andrés", "Martina", "Lucas", "Emilia", "Joaquín", "Antonella", "Nicolás", "Renata", "Tomás"]
    last_names = ["Alvarado", "Benítez", "Castro", "Delgado", "Espinoza", "Flores", "Guerrero", "Herrera", "Jaramillo", "Lozano", "Mendoza", "Navarro", "Ortega", "Paredes", "Quintero"]

    for i in range(4, 121):
        code = f"REP-{i:03d}"
        fname = f"{random.choice(first_names)} {random.choice(last_names)} [DEMO]"
        nid = f"17{20000000 + i}"
        email = f"familia{i}.demo@gmail.com"
        phone = f"098{1000000 + i}"
        resp = round(random.uniform(0.35, 0.99), 2)
        pts = random.choice([80, 120, 150, 180, 210])
        tier = "Platino" if pts >= 200 else ("Aliado Puntual" if pts >= 150 else "Estándar")
        cur.execute("INSERT INTO guardians (code, full_name, national_id, email, phone, response_rate, points, tier) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (code, fname, nid, email, phone, resp, pts, tier))

    special_students = [
        ("EST-001", "Mateo Pérez [DEMO]", "1750000001", 1, 1, 52, "AMARILLO", "2 mensualidades vencidas ($160) + 1 próxima a vencer"),
        ("EST-002", "Valeria Gómez [DEMO]", "1750000002", 3, 2, 78, "AMARILLO", "2 mensualidades vencidas + 5 ausencias + baja respuesta"),
        ("EST-003", "Gabriel Torres [DEMO]", "1750000003", 7, 3, 5, "VERDE", "Historial puntual continuo"),
    ]
    for s in special_students:
        cur.execute("INSERT INTO students (code, full_name, national_id, course_id, guardian_id, risk_score, risk_level, risk_factors) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", s)

    for s_idx in range(4, 151):
        code = f"EST-{s_idx:03d}"
        sname = f"{random.choice(first_names)} {random.choice(last_names)} [DEMO]"
        nid = f"17{50000000 + s_idx}"
        course_id = ((s_idx - 1) % 10) + 1
        guardian_id = ((s_idx - 1) % 120) + 1
        if s_idx <= 12:
            r_score, r_level, r_fac = random.randint(82, 95), "ROJO", "Mora acumulada + inasistencias recurrentes"
        elif s_idx <= 30:
            r_score, r_level, r_fac = random.randint(45, 68), "AMARILLO", "Seguimiento preventivo de cuota o asistencia"
        else:
            r_score, r_level, r_fac = random.randint(5, 25), "VERDE", "Cumplimiento regular"
        cur.execute("INSERT INTO students (code, full_name, national_id, course_id, guardian_id, risk_score, risk_level, risk_factors) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (code, sname, nid, course_id, guardian_id, r_score, r_level, r_fac))

    # Facturas especiales Familia Pérez (student_id=1): dos vencidas de $80 ($160) + una próxima a vencer de $80
    perez_invoices = [
        ("PEN-0001", 1, "2026-09", "Pensión Septiembre [DEMO]", 80.0, 0.0, 80.0, "2026-09-10", "VENCIDO"),
        ("PEN-0002", 1, "2026-10", "Pensión Octubre [DEMO]", 80.0, 0.0, 80.0, "2026-10-10", "VENCIDO"),
        ("PEN-0003", 1, "2026-11", "Pensión Noviembre [DEMO]", 80.0, 0.0, 80.0, "2026-12-02", "PENDIENTE"),
    ]
    for inv in perez_invoices:
        cur.execute("INSERT INTO invoices (code, student_id, billing_month, concept, amount, paid_amount, balance, due_date, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", inv)

    # Facturas especiales Familia Gómez (student_id=2): dos vencidas
    gomez_invoices = [
        ("PEN-0004", 2, "2026-09", "Pensión Septiembre [DEMO]", 130.0, 0.0, 130.0, "2026-09-10", "VENCIDO"),
        ("PEN-0005", 2, "2026-10", "Pensión Octubre [DEMO]", 130.0, 0.0, 130.0, "2026-10-10", "VENCIDO"),
        ("PEN-0006", 2, "2026-11", "Pensión Noviembre [DEMO]", 130.0, 130.0, 0.0, "2026-11-10", "PAGADO"),
    ]
    for inv in gomez_invoices:
        cur.execute("INSERT INTO invoices (code, student_id, billing_month, concept, amount, paid_amount, balance, due_date, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", inv)

    # Facturas especiales Familia Torres (student_id=3)
    torres_invoices = [
        ("PEN-0007", 3, "2026-09", "Pensión Septiembre [DEMO]", 160.0, 160.0, 0.0, "2026-09-10", "PAGADO"),
        ("PEN-0008", 3, "2026-10", "Pensión Octubre [DEMO]", 160.0, 160.0, 0.0, "2026-10-10", "PAGADO"),
        ("PEN-0009", 3, "2026-11", "Pensión Noviembre [DEMO]", 160.0, 0.0, 160.0, "2026-12-05", "PENDIENTE"),
    ]
    for inv in torres_invoices:
        cur.execute("INSERT INTO invoices (code, student_id, billing_month, concept, amount, paid_amount, balance, due_date, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", inv)

    inv_counter = 10
    rec_counter = 1
    for st_id in range(4, 151):
        fee = 120.0 + (((st_id - 1) % 10) * 8.0)
        for m_idx, month in enumerate(["2026-09", "2026-10", "2026-11"]):
            code = f"PEN-{inv_counter:04d}"
            inv_counter += 1
            due = f"{month}-10"
            if st_id <= 18 and m_idx < 2:
                status = "VENCIDO"
                paid = 0.0
                bal = fee
            elif st_id <= 30 and m_idx == 2:
                status = "PARCIAL"
                paid = round(fee * 0.4, 2)
                bal = round(fee - paid, 2)
            else:
                status = "PAGADO"
                paid = fee
                bal = 0.0
            cur.execute("INSERT INTO invoices (code, student_id, billing_month, concept, amount, paid_amount, balance, due_date, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (code, st_id, month, f"Pensión {month} [DEMO]", fee, paid, bal, due, status))
            if paid > 0:
                cur.execute("INSERT INTO payments (receipt_code, invoice_id, amount, payment_method, paid_at, on_time) VALUES (?, ?, ?, ?, ?, ?)",
                            (f"REC-{rec_counter:04d}", cur.lastrowid, paid, "Transferencia", f"{month}-05", 1))
                rec_counter += 1

    # 5 ausencias para Familia Gómez (student_id=2)
    for d in range(1, 6):
        cur.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (?, ?, ?, ?)",
                    (2, f"2026-11-0{d}", "AUSENTE", "Inasistencia sin justificación [DEMO]"))

    for st_id in range(1, 151):
        abs_target = 5 if st_id == 2 else (4 if st_id <= 12 else 1)
        for k in range(10):
            st_att = "AUSENTE" if k < abs_target else "PRESENTE"
            cur.execute("INSERT INTO attendance (student_id, date, status, reason) VALUES (?, ?, ?, ?)",
                        (st_id, f"2026-11-{10 + k:02d}", st_att, "DEMO"))

    cur.execute("INSERT INTO alerts (student_id, severity, title, reason, portfolio_value, recommended_action, owner, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (2, "ALTO", "Riesgo inicial en Valeria Gómez [DEMO]", "2 cuotas vencidas + inasistencias", 260.0, "Contactar representante y coordinar DECE", "DECE", "2026-12-01", "ABIERTA", now_str))

    cur.execute("INSERT INTO tasks (title, assignee, priority, student_id, due_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("Conciliar cartera inicial DEMO", "Colecturía", "MEDIA", 1, "2026-12-03", "ABIERTA", now_str))

    cur.execute("INSERT INTO notifications (channel, recipient, subject, message, dedup_key, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("GMAIL_INTERNO", "familia10.demo@gmail.com", "Recordatorio preventivo [DEMO]", "Recordatorio inicial simulado", "INIT-DEDUP-1", "ENVIADO", now_str))

    cur.execute("INSERT INTO incentives (guardian_id, points_delta, reason, approval_status, created_at) VALUES (?, ?, ?, ?, ?)",
                (3, 150, "Saldo inicial historial puntual [DEMO]", "APROBADO", now_str))

    rules = [
        ("reminder_days_before", "5", "Días de anticipación para recordatorio preventivo"),
        ("risk_red_threshold", "75", "Puntaje mínimo para clasificar riesgo ROJO"),
        ("on_time_points", "50", "Puntos otorgados por pago anticipado o puntual"),
    ]
    cur.executemany("INSERT INTO system_rules (rule_key, rule_value, description) VALUES (?, ?, ?)", rules)

    cur.execute("INSERT INTO audit_logs (action, entity, detail, created_at) VALUES (?, ?, ?, ?)",
                ("SEED_DEMO", "DATABASE", "Base simulada inicializada en modo DEMO", now_str))

    conn.commit()
    conn.close()
    print(f"Base DEMO creada en {db_path}")

if __name__ == "__main__":
    seed_database()
