import os
import sys
import json
import threading
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from scripts.seed_db import seed_database
from backend.app import EduFlujoHandler


def run_all_tests():
    seed_database()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), EduFlujoHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"

    def call_api(method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json", "X-N8N-Secret": "eduflujo-local-secret-2026"}
        req = urllib.request.Request(url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    results = []

    # 1. Crear estudiante
    s, d = call_api("POST", "/api/students", {"full_name": "Estudiante Test 16", "national_id": "1788888801", "course_id": 1, "guardian_id": 1})
    assert s == 201
    st_id = d["id"]
    results.append("1. Crear estudiante: OK")

    # 2. Crear representante
    s, d = call_api("POST", "/api/guardians", {"full_name": "Representante Test 16", "national_id": "1788888802", "email": "t16@demo.edu.ec", "phone": "0998888802"})
    assert s == 201
    results.append("2. Crear representante: OK")

    # 3. Crear mensualidad
    s, d = call_api("POST", "/api/invoices", {"student_id": st_id, "billing_month": "2026-12", "concept": "Pensión Test 16", "amount": 120.0, "due_date": "2026-12-10"})
    assert s == 201
    inv_id = d["id"]
    results.append("3. Crear mensualidad: OK")

    # 4 & 5. Registrar pago y calcular saldo
    s, d = call_api("POST", "/api/payments", {"invoice_id": inv_id, "amount": 50.0, "payment_method": "Transferencia", "reference_number": "REF-T16-1", "paid_at": "2026-11-27"})
    assert s == 201 and d["invoice"]["balance"] == 70.0
    results.append("4. Registrar pago: OK")
    results.append("5. Calcular saldo ($70.00): OK")

    # 6. Identificar deuda vencida
    s, d = call_api("GET", "/api/invoices?status=VENCIDO")
    assert s == 200 and len(d) > 0
    results.append("6. Identificar deuda vencida: OK")

    # 7, 8, 9, 10. Enviar evento / ejecutar cobranza (Escenario A) -> genera notificación y tarea
    s, d = call_api("POST", "/api/demo/scenario/A")
    assert s == 200 and d["details"]["event"]["event_id"].startswith("EVT-")
    assert d["details"]["notifications_sent"] >= 1 and d["details"]["tasks_created"] >= 1
    results.append("7. Enviar evento: OK")
    results.append("8. Ejecutar n8n / flujo cobranza: OK")
    results.append("9. Generar notificación: OK")
    results.append("10. Crear tarea: OK")

    # 11. Calcular riesgo (Escenario B)
    s, d = call_api("POST", "/api/demo/scenario/B")
    assert s == 200 and d["details"]["risk_score"] >= 60 and d["details"]["risk_level"] == "ROJO"
    results.append("11. Calcular riesgo (ROJO): OK")

    # 12. Registrar incentivo (Escenario C)
    s, d = call_api("POST", "/api/demo/scenario/C")
    assert s == 200 and d["details"]["points_awarded"] == 50
    results.append("12. Registrar incentivo (+50 pts): OK")

    # 13. Actualizar dashboard
    s, d = call_api("GET", "/api/dashboard")
    assert s == 200 and d["kpis"]["collected_income"] > 0
    results.append("13. Actualizar dashboard: OK")

    # 14. Evitar duplicados (re-ejecutar Escenario A en misma fecha o pago duplicado)
    s, d = call_api("POST", "/api/demo/scenario/A")
    assert s == 200 and d["details"]["duplicates_prevented"] >= 1
    results.append("14. Evitar duplicados: OK")

    # 15. Recuperar eventos fallidos
    s, d = call_api("POST", "/api/events/simulate-failure", {"workflow_target": "eduflujo-cobranza"})
    assert s == 201 and d["status"] == "FAILED"
    s2, d2 = call_api("POST", "/api/events/recover", {})
    assert s2 == 200 and d2["recovered_count"] >= 1
    results.append("15. Recuperar eventos fallidos: OK")

    # 16. Reiniciar DEMO
    s, d = call_api("POST", "/api/demo/reset")
    assert s == 200
    results.append("16. Reiniciar DEMO: OK")

    srv.shutdown()
    for r in results:
        print(r)
    return results


if __name__ == "__main__":
    run_all_tests()
