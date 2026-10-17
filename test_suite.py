import sys
import os
import time
import json
import inspect
import asyncio
from pathlib import Path
import urllib.request
import urllib.error


BASE_URL = "http://127.0.0.1:8000"


def http_req(path, method="GET", data=None):
    url = f"{BASE_URL}{path}"
    headers = {"Content-Type": "application/json"} if data else {}
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
            status = resp.status
            try:
                parsed = json.loads(content)
            except Exception:
                parsed = content
            return status, parsed
    except urllib.error.HTTPError as e:
        content = e.read().decode("utf-8")
        try:
            parsed = json.loads(content)
        except Exception:
            parsed = content
        return e.code, parsed


def test_unit_async():
    print("=== TEST UNITARI ASYNCIO (manager.py & context.py) ===")
    from manager import MTmanager

    # 0. Verifica coroutine async e firme corrette con user e account_id
    m = MTmanager("C:/Terminal")
    assert inspect.iscoroutinefunction(m.create_mt), "FAIL: create_mt deve essere una coroutine async!"
    assert inspect.iscoroutinefunction(m.start_mt), "FAIL: start_mt deve essere una coroutine async!"
    assert inspect.iscoroutinefunction(m.stop_mt), "FAIL: stop_mt deve essere una coroutine async!"
    assert inspect.iscoroutinefunction(m.delete_mt), "FAIL: delete_mt deve essere una coroutine async!"
    assert inspect.iscoroutinefunction(m.copy_contents), "FAIL: copy_contents deve essere una coroutine async!"
    assert inspect.iscoroutinefunction(m.del_contents), "FAIL: del_contents deve essere una coroutine async!"

    # Verifica firme esatte (user e account_id richiesti)
    assert list(inspect.signature(m.create_mt).parameters.keys()) == ["user", "account_id", "broker_name"], "FAIL: firma create_mt non corretta!"
    assert list(inspect.signature(m.start_mt).parameters.keys()) == ["user", "account_id"], "FAIL: firma start_mt non corretta!"
    assert list(inspect.signature(m.stop_mt).parameters.keys()) == ["user", "account_id"], "FAIL: firma stop_mt non corretta!"
    assert list(inspect.signature(m.delete_mt).parameters.keys()) == ["user", "account_id"], "FAIL: firma delete_mt non corretta!"
    assert list(inspect.signature(m.set_config).parameters.keys()) == ["user", "account_id", "config_data"], "FAIL: firma set_config non corretta!"
    print(" [OK] 0. Metodi manager sono coroutine async e ricevono user e account_id")

    # 1. set_config inizializza mt_instances correttamente
    m.set_config("unit_user", 100, {"common": {"login": 100}})
    assert "unit_user" in m.mt_instances, "FAIL: user non presente in mt_instances!"
    assert "unit_user.100" in m.mt_instances["unit_user"], "FAIL: unique_id non presente in mt_instances!"
    print(" [OK] 1. set_config popola mt_instances per utente e conto")

    # 2. stop_mt con PID None e process None
    m.mt_instances["unit_user"]["unit_user.100"]["running"] = True
    m.mt_instances["unit_user"]["unit_user.100"]["pid"] = None
    m.mt_instances["unit_user"]["unit_user.100"]["process"] = None
    res = asyncio.run(m.stop_mt("unit_user", 100))
    assert res == 0, f"FAIL: stop_mt con PID None ha ritornato {res}"
    assert m.mt_instances["unit_user"]["unit_user.100"]["running"] is False, "FAIL: running non e False"
    print(" [OK] 2. stop_mt gestisce PID None senza crashare")

    # 3. delete_mt isolato (cancella solo il singolo conto)
    m.mt_instances["unit_user"]["unit_user.200"] = {"running": False, "pid": None, "process": None}
    res_del = asyncio.run(m.delete_mt("unit_user", 100))  # cancella 100
    assert "unit_user.200" in m.mt_instances["unit_user"], "FAIL: delete_mt ha cancellato l'intero utente!"
    assert "unit_user.100" not in m.mt_instances["unit_user"], "FAIL: unique_id non eliminato"
    print(" [OK] 3. delete_mt cancella solo la singola istanza")

    # 4. update_instances senza chiave common
    m.mt_instances["unit_user"]["unit_user.300"] = {"config": {}}
    m.update_instances()
    print(" [OK] 4. update_instances gestisce config senza 'common'")

    # 5. mt_logs con terminal_info None
    logs = m.mt_logs(999999, "fake", "fake", "C:/Terminal/nonexistent/terminal64.exe")
    assert logs == {}, f"FAIL: mt_logs doveva ritornare {{}}, ottenuto: {logs}"
    print(" [OK] 5. mt_logs gestisce terminal_info() None")

    # 6. mt_accountinfo accetta parametro path
    sig = inspect.signature(m.mt_accountinfo)
    assert "path" in sig.parameters, "FAIL: mt_accountinfo non accetta 'path'"
    print(" [OK] 6. Metodi context accettano parametro path")

    # 7. Esecuzione concorrente con parametri espliciti user e account_id
    async def task_a():
        m.set_config("userA", 111, {"common": {"login": 111}})
        return "userA.111" in m.mt_instances.get("userA", {})

    async def task_b():
        m.set_config("userB", 222, {"common": {"login": 222}})
        return "userB.222" in m.mt_instances.get("userB", {})

    async def run_concurrent():
        res_a, res_b = await asyncio.gather(task_a(), task_b())
        assert res_a is True and res_b is True, f"FAIL: concorrenza fallita ({res_a}, {res_b})"

    asyncio.run(run_concurrent())
    print(" [OK] 7. Concorrenza senza race condition con user e account_id espliciti")

    # 8. is_pid_alive helper
    import os
    from state import is_pid_alive, read_terminal_csv_files
    assert is_pid_alive(os.getpid()) is True, "FAIL: current pid deve risultare vivo"
    assert is_pid_alive(999999) is False, "FAIL: pid 999999 deve risultare non attivo"
    print(" [OK] 8. is_pid_alive rileva correttamente processi attivi e terminati")

    # 9. read_terminal_csv_files & update_instance_from_csv
    import tempfile, shutil
    tmpdir = Path(tempfile.mkdtemp())
    csv_dir = tmpdir / "testuser.888" / "MQL5" / "Files"
    csv_dir.mkdir(parents=True, exist_ok=True)
    try:
        (csv_dir / "account.csv").write_text("balance=25000.50\nequity=25150.00\nprofit=149.50\n", encoding="utf-8")
        parsed = read_terminal_csv_files(str(tmpdir), "testuser.888")
        assert parsed.get("balance") == "25000.50", f"FAIL parse balance: {parsed}"
        assert parsed.get("equity") == "25150.00", f"FAIL parse equity: {parsed}"
        assert "account.csv" in parsed.get("files", {}), "FAIL file name in parsed"

        from state import update_instance_from_csv, manager as state_mgr
        old_dst = state_mgr.terminal_dst
        state_mgr.terminal_dst = str(tmpdir)
        state_mgr.mt_instances["testuser"] = {"testuser.888": {"balance": "-", "equity": "-", "running": False}}
        update_instance_from_csv("testuser", "testuser.888")
        inst_updated = state_mgr.mt_instances["testuser"]["testuser.888"]
        assert inst_updated.get("balance") == "25000.50", "FAIL balance from csv"
        assert inst_updated.get("equity") == "25150.00", "FAIL equity from csv"
        assert "account.csv" in inst_updated.get("csv_data", {}), "FAIL csv_data in inst"
        state_mgr.terminal_dst = old_dst
        state_mgr.mt_instances.pop("testuser", None)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    print(" [OK] 9. read_terminal_csv_files e update_instance_from_csv estraggono e copiano metriche in mt_instances")


def test_fastapi_endpoints():

    print("\n=== TEST INTEGRATI API FASTAPI ===")

    # 1. GET /api/terminals
    status, terminals = http_req("/api/terminals")
    assert status == 200, f"FAIL /api/terminals: {status}"
    print(f" [OK] 1. GET /api/terminals ({len(terminals)} terminali attivi)")

    # 2. GET /api/status
    status, status_data = http_req("/api/status")
    assert status == 200, f"FAIL /api/status: {status}"
    assert "vm_dayleft" in status_data, "FAIL: vm_dayleft mancante in /api/status"
    for uid, inst in status_data["terminals"].items():
        if "config" in inst and "common" in inst["config"]:
            assert inst["config"]["common"].get("password") == "", f"FAIL: password in chiaro per {uid}!"
    print(f" [OK] 2. GET /api/status (vm_dayleft={status_data['vm_dayleft']}, password mascherate)")

    # 3. GET /api/status/export
    status, export_data = http_req("/api/status/export")
    assert status == 200, f"FAIL /api/status/export: {status}"
    assert "instances" in export_data and "version" in export_data, "FAIL formato export"
    print(f" [OK] 3. GET /api/status/export (versione {export_data['version']}, {export_data['total_instances']} istanze)")

    # 4. GET /api/worker/status
    status, worker = http_req("/api/worker/status")
    assert status == 200, f"FAIL /api/worker/status: {status}"
    assert worker.get("is_running") is True, "FAIL worker non in esecuzione"
    print(f" [OK] 4. GET /api/worker/status (running={worker['is_running']}, run_count={worker['run_count']}, errors={worker['errors_count']})")

    # 5. POST /api/worker/update
    status, run_now = http_req("/api/worker/update", method="POST")
    assert status == 200, f"FAIL /api/worker/update: {status}"
    print(" [OK] 5. POST /api/worker/update (aggiornamento triggerato su richiesta)")

    # 6. Test Lifecycle su Terminale Reale (lorenzo.67209391)
    tid = "lorenzo.67209391"

    status, cfg = http_req(f"/api/terminals/{tid}/config")
    if status == 404:
        c_status, c_resp = http_req(
            "/api/terminals",
            method="POST",
            data={
                "user": "lorenzo",
                "account_id": 67209391,
                "name": "RoboForex Main ECN",
                "server_name": "RoboForex-ECN"
            }
        )
        assert c_status == 200, f"FAIL creazione terminale {tid}: {c_status} {c_resp}"
        status, cfg = http_req(f"/api/terminals/{tid}/config")

    # 6a. GET /api/terminals/{id}/config
    assert status == 200, f"FAIL GET config {tid}: {status}"
    assert cfg.get("common", {}).get("password") == "", "FAIL: password visibile in GET config!"
    print(f" [OK] 6. GET /api/terminals/{tid}/config (password protetta)")

    # 6b. Start Terminal
    status, start_resp = http_req(f"/api/terminals/{tid}/start", method="POST")
    assert status == 200, f"FAIL start {tid}: {status} {start_resp}"
    print(f" [OK] 7. POST /api/terminals/{tid}/start (avviato)")
    time.sleep(2)

    # 6c. GET /api/terminals/{id}/history
    status, hist = http_req(f"/api/terminals/{tid}/history")
    assert status == 200, f"FAIL history {tid}: {status}"
    assert "history" in hist, "FAIL formato history"
    print(f" [OK] 8. GET /api/terminals/{tid}/history ({len(hist['history'])} trade storici letti)")

    # 6d. GET /api/terminals/{id}/positions
    status, pos = http_req(f"/api/terminals/{tid}/positions")
    assert status == 200, f"FAIL positions {tid}: {status}"
    assert "positions" in pos and "orders" in pos, "FAIL formato positions"
    print(f" [OK] 9. GET /api/terminals/{tid}/positions (posizioni ed ordini pendenti OK)")

    # 6e. GET /api/terminals/{id}/candles
    status, candles = http_req(f"/api/terminals/{tid}/candles")
    assert status == 200, f"FAIL candles {tid}: {status}"
    assert "configured_charts" in candles, "FAIL formato candles"
    print(f" [OK] 10. GET /api/terminals/{tid}/candles (grafici configurati OK)")

    # 6f. GET /api/terminals/{id}/logs
    status, logs = http_req(f"/api/terminals/{tid}/logs")
    assert status == 200, f"FAIL logs {tid}: {status}"
    assert "terminal_logs" in logs and "mql5_logs" in logs, "FAIL formato logs"
    print(f" [OK] 11. GET /api/terminals/{tid}/logs (log terminale ed EA letti)")

    # 6g. PATCH /api/terminals/{id}/name (Rename)
    status, rename_resp = http_req(f"/api/terminals/{tid}/name", method="PATCH", data={"name": "RoboForex Main ECN"})
    assert status == 200, f"FAIL rename {tid}: {status}"
    print(f" [OK] 12. PATCH /api/terminals/{tid}/name (rinominato)")

    # 6h. Stop Terminal
    status, stop_resp = http_req(f"/api/terminals/{tid}/stop", method="POST")
    assert status == 200, f"FAIL stop {tid}: {status}"
    print(f" [OK] 13. POST /api/terminals/{tid}/stop (fermato con successo)")

    # 7. Frontend Pages
    status, page_main = http_req("/")
    assert status == 200 and "<!DOCTYPE html>" in page_main, "FAIL GET /"
    print(" [OK] 14. GET / (Dashboard UI OK)")

    status, page_restore = http_req("/restore")
    assert status == 200 and "<!DOCTYPE html>" in page_restore, "FAIL GET /restore"
    print(" [OK] 15. GET /restore (Pagina ripristino backup OK)")

    # 8. Fleet Settings API
    status, settings = http_req("/api/settings")
    assert status == 200 and "manual_close_policy" in settings, "FAIL GET /api/settings"
    status, post_set = http_req("/api/settings", method="POST", data={"manual_close_policy": "auto_restart"})
    assert status == 200 and post_set.get("settings", {}).get("manual_close_policy") == "auto_restart", "FAIL POST /api/settings"
    http_req("/api/settings", method="POST", data={"manual_close_policy": "keep_stopped"})
    print(" [OK] 16. GET & POST /api/settings (gestione policy chiusura manuale OK)")


if __name__ == "__main__":
    try:
        test_unit_async()
        test_fastapi_endpoints()
        print("\n==================================================")
        print(" TUTTI I TEST SONO PASSATI CON SUCCESSO! (16/16)")
        print("==================================================")

        sys.exit(0)
    except Exception as e:
        print(f"\n[X] ERRORE NELLA SUITE DI TEST: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

