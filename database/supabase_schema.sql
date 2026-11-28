-- ESQUEMA PARA SUPABASE (POSTGRESQL) - EDUFLUJO 360 (DEMO / SIMULADO)

CREATE TABLE IF NOT EXISTS courses (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    level TEXT NOT NULL,
    monthly_fee NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS guardians (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    national_id TEXT UNIQUE NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    telegram_chat_id TEXT,
    response_rate NUMERIC(4, 2) DEFAULT 1.00,
    activity_score NUMERIC(4, 2) DEFAULT 1.00,
    points INTEGER DEFAULT 0,
    consecutive_on_time INTEGER DEFAULT 0,
    recognition_tier TEXT DEFAULT 'ESTÁNDAR',
    is_demo INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    national_id TEXT UNIQUE NOT NULL,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    status TEXT DEFAULT 'ACTIVO',
    risk_score INTEGER DEFAULT 0,
    risk_level TEXT DEFAULT 'VERDE' CHECK (risk_level IN ('VERDE', 'AMARILLO', 'ROJO')),
    risk_factors JSONB DEFAULT '[]'::jsonb,
    is_demo INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS invoices (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    billing_month TEXT NOT NULL,
    concept TEXT NOT NULL,
    amount NUMERIC(10, 2) NOT NULL,
    paid_amount NUMERIC(10, 2) DEFAULT 0.00,
    balance NUMERIC(10, 2) NOT NULL,
    due_date DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PAGADO', 'PENDIENTE', 'VENCIDO', 'PARCIAL')),
    is_demo INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS payments (
    id SERIAL PRIMARY KEY,
    receipt_code TEXT UNIQUE NOT NULL,
    invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    amount NUMERIC(10, 2) NOT NULL,
    payment_method TEXT NOT NULL,
    reference_number TEXT,
    paid_at DATE NOT NULL,
    is_on_time INTEGER DEFAULT 1,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS attendance (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PRESENTE', 'AUSENTE', 'JUSTIFICADO', 'ATRASO')),
    reason TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('VERDE', 'AMARILLO', 'ROJO')),
    factors JSONB NOT NULL,
    portfolio_value NUMERIC(10, 2) DEFAULT 0.00,
    recommended_action TEXT NOT NULL,
    assigned_to TEXT NOT NULL,
    due_date DATE NOT NULL,
    status TEXT DEFAULT 'ABIERTA' CHECK (status IN ('ABIERTA', 'EN_GESTION', 'RESUELTA')),
    resolution_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    alert_id INTEGER REFERENCES alerts(id) ON DELETE SET NULL,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('BAJA', 'MEDIA', 'ALTA', 'CRITICA')),
    assigned_to TEXT NOT NULL,
    due_date DATE NOT NULL,
    status TEXT DEFAULT 'PENDIENTE' CHECK (status IN ('PENDIENTE', 'EN_PROGRESO', 'COMPLETADA', 'VENCIDA')),
    outcome TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    dedup_key TEXT UNIQUE NOT NULL,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    invoice_id INTEGER REFERENCES invoices(id) ON DELETE SET NULL,
    concept TEXT NOT NULL,
    pending_amount NUMERIC(10, 2) DEFAULT 0.00,
    channel TEXT NOT NULL,
    rule_code TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT DEFAULT 'ENVIADA',
    sent_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS incentives (
    id SERIAL PRIMARY KEY,
    guardian_id INTEGER NOT NULL REFERENCES guardians(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    points_awarded INTEGER NOT NULL,
    category TEXT NOT NULL,
    benefit_name TEXT,
    approval_status TEXT DEFAULT 'PENDIENTE_APROBACION' CHECK (approval_status IN ('PENDIENTE_APROBACION', 'APROBADO', 'OTORGADO')),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS n8n_events (
    id SERIAL PRIMARY KEY,
    event_id TEXT UNIQUE NOT NULL,
    workflow_target TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    status TEXT DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'DISPATCHED', 'FAILED', 'RECOVERED')),
    attempts INTEGER DEFAULT 0,
    last_error TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS field_interviews (
    id SERIAL PRIMARY KEY,
    institution TEXT NOT NULL,
    role_title TEXT NOT NULL,
    interview_date DATE NOT NULL,
    evidence_type TEXT DEFAULT 'HIPOTESIS_PENDIENTE_VALIDACION',
    identified_problem TEXT NOT NULL,
    current_method TEXT NOT NULL,
    time_spent TEXT NOT NULL,
    delay_frequency TEXT NOT NULL,
    main_difficulties TEXT NOT NULL,
    priority_need TEXT NOT NULL,
    observations TEXT,
    anonymized_consent INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS system_rules (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    details TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
