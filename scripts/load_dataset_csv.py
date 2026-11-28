import os
import sys
import csv
import sqlite3

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db import get_db_connection, adapt_sql


def import_csv_folder(csv_dir):
    if not os.path.isdir(csv_dir):
        print(f"Carpeta de CSV no encontrada: {csv_dir}")
        return

    conn, db_kind, cursor_factory = get_db_connection()
    cur = conn.cursor(cursor_factory=cursor_factory) if cursor_factory else conn.cursor()

    est_path = os.path.join(csv_dir, "estudiantes.csv")
    if os.path.exists(est_path):
        with open(est_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            count = 0
            for row in reader:
                code = (row.get("id") or row.get("codigo") or row.get("code") or f"CSV-EST-{count+1:03d}").strip()
                name = (row.get("nombre") or row.get("full_name") or f"Estudiante {count+1}").strip()
                ced = (row.get("cedula") or row.get("documento") or f"1790{count+1:06d}").strip()
                if db_kind == "postgres":
                    sql = adapt_sql(
                        "INSERT INTO students (code, full_name, national_id, course_id, guardian_id) VALUES (?, ?, ?, 1, 1) ON CONFLICT (code) DO NOTHING",
                        db_kind,
                    )
                else:
                    sql = "INSERT OR IGNORE INTO students (code, full_name, national_id, course_id, guardian_id) VALUES (?, ?, ?, 1, 1)"
                cur.execute(sql, (code, name, ced))
                count += 1
            print(f"Procesados {count} registros desde estudiantes.csv ({db_kind})")

    conn.commit()
    conn.close()


if __name__ == "__main__":
    target_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, "data", "dataset-ficticio-colegio")
    import_csv_folder(target_dir)
