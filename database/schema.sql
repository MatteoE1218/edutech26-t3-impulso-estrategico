-- ESQUEMA DE BASE DE DATOS EDUFLUJO 360 (SQLite)
-- Datos DEMO / SIMULADOS - Hackathon EdTech 2026 (Track T3)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    level TEXT NOT NULL,
    monthly_fee REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS guardians (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    national_id TEXT UNIQUE NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    telegram_chat_id TEXT,
    response_rate REAL DEFAULT 1.0,
    activity_score REAL DEFAULT 1.0,
    points INTEGER DEFAULT 0,
    consecutive_on_time INTEGER DEFAULT 0,
    recognition_tier TEXT DEFAULT 'ESTÁNDAR',
    is_demo INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    national_id TEXT UNIQUE NOT NULL,
    course_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    status TEXT DEFAULT 'ACTIVO',
    risk_score INTEGER DEFAULT 0,
    risk_level TEXT DEFAULT 'VERDE',
    risk_factors TEXT DEFAULT '[]',
    is_demo INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (course_id) REFERENCES courses(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    billing_month TEXT NOT NULL,
    concept TEXT NOT NULL,
    amount REAL NOT NULL,
    paid_amount REAL DEFAULT 0.0,
    balance REAL NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PAGADO','PENDIENTE','VENCIDO','PARCIAL')),
    is_demo INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_code TEXT UNIQUE NOT NULL,
    invoice_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    payment_method TEXT NOT NULL,
    reference_number TEXT,
    paid_at TEXT NOT NULL,
    is_on_time INTEGER DEFAULT 1,
    notes TEXT,
    FOREIGN KEY (invoice_id) REFERENCES invoices(id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PRESENTE','AUSENTE','JUSTIFICADO','ATRASO')),
    reason TEXT,
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL CHECK(risk_level IN ('VERDE','AMARILLO','ROJO')),
    factors TEXT NOT NULL,
    portfolio_value REAL DEFAULT 0.0,
    recommended_action TEXT NOT NULL,
    assigned_to TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT DEFAULT 'ABIERTA' CHECK(status IN ('ABIERTA','EN_GESTION','RESUELTA')),
    resolution_notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL,
    alert_id INTEGER,
    student_id INTEGER NOT NULL,
    guardian_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK(priority IN ('BAJA','MEDIA','ALTA','CRITICA')),
    assigned_to TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT DEFAULT 'PENDIENTE' CHECK(status IN ('PENDIENTE','EN_PROGRESO','COMPLETADA','VENCIDA')),
    outcome TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (alert_id) REFERENCES alerts(id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (guardian_id) REFERENCES guardians(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_key TEXT UNIQUE NOT NULL,
    guardian_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    invoice_id INTEGER,
    concept TEXT NOT NULL,
    pending_amount REAL DEFAULT 0.0,
    channel TEXT NOT NULL,
    rule_code TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT DEFAULT 'ENVIADA',
    sent_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (guardian_id) REFERENCES guardians(id),
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS incentives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guardian_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    points_awarded INTEGER NOT NULL,
    category TEXT NOT NULL,
    benefit_name TEXT,
    approval_status TEXT DEFAULT 'PENDIENTE_APROBACION' CHECK(approval_status IN ('PENDIENTE_APROBACION','APROBADO','OTORGADO')),
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (guardian_id) REFERENCES guardians(id),
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS n8n_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    workflow_target TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT DEFAULT 'PENDING' CHECK(status IN ('PENDING','DISPATCHED','FAILED','RECOVERED')),
    attempts INTEGER DEFAULT 0,
    last_error TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS field_interviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    institution TEXT NOT NULL,
    role_title TEXT NOT NULL,
    interview_date TEXT NOT NULL,
    evidence_type TEXT DEFAULT 'HIPOTESIS_PENDIENTE_VALIDACION',
    identified_problem TEXT NOT NULL,
    current_method TEXT NOT NULL,
    time_spent TEXT NOT NULL,
    delay_frequency TEXT NOT NULL,
    main_difficulties TEXT NOT NULL,
    priority_need TEXT NOT NULL,
    observations TEXT,
    anonymized_consent INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS system_rules (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    details TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
