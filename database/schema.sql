CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    monthly_fee REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS guardians (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    relationship TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT NOT NULL,
    response_rate INTEGER NOT NULL DEFAULT 85
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    course_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    risk_score INTEGER NOT NULL DEFAULT 10,
    risk_level TEXT NOT NULL DEFAULT 'VERDE',
    risk_factors TEXT NOT NULL DEFAULT 'Sin alertas relevantes',
    points INTEGER NOT NULL DEFAULT 50,
    consecutive_on_time INTEGER NOT NULL DEFAULT 1,
    recognition_tier TEXT NOT NULL DEFAULT 'Base',
    FOREIGN KEY (course_id) REFERENCES courses(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL,
    month_label TEXT NOT NULL,
    due_date TEXT NOT NULL,
    amount REAL NOT NULL,
    paid_amount REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'PENDIENTE',
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_code TEXT UNIQUE NOT NULL,
    invoice_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    payment_method TEXT NOT NULL,
    reference_number TEXT NOT NULL,
    paid_at TEXT NOT NULL,
    on_time INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (invoice_id) REFERENCES invoices(id)
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    status TEXT NOT NULL,
    notes TEXT DEFAULT '',
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    severity TEXT NOT NULL,
    reason TEXT NOT NULL,
    portfolio_value REAL NOT NULL DEFAULT 0.0,
    recommended_action TEXT NOT NULL,
    responsible TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ABIERTA',
    created_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    title TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'MEDIA',
    responsible TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDIENTE',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_key TEXT UNIQUE NOT NULL,
    guardian_name TEXT NOT NULL,
    student_name TEXT NOT NULL,
    rule_triggered TEXT NOT NULL,
    balance_amount REAL NOT NULL DEFAULT 0.0,
    message TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'BANDEJA_INTERNA',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS incentives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    guardian_name TEXT NOT NULL,
    points_awarded INTEGER NOT NULL,
    tier TEXT NOT NULL,
    reason TEXT NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'APROBADO',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS n8n_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    workflow_name TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'DISPATCHED',
    detail TEXT NOT NULL DEFAULT 'Procesado en backend local',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_rules (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT NOT NULL
);
