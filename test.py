import subprocess
import json
import time
from typing import TextIO, BinaryIO


def move_contents(source_path: str, target_path: str):
    cmd = f"""
    if (-not (Test-Path -Path '{target_path}')) {{
        New-Item -ItemType Directory -Path '{target_path}' | Out-Null
    }}
    Move-Item -Path '{source_path}\\*' -Destination '{target_path}' -Force
    """

    subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output=True,
        text=True,
        check=True,
    )

def stop_mt(pid: int) -> int:
    
    cmd = f"Stop-Process -Id {pid}"
    output = subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output = True,
        text = True
    )
    if output.returncode != 0:
        print(output.stderr)
        return -1
    return 0

def delete_mt(user: str, account_id: int) -> int:
    print(f"[*] Cancellazione della metatrader {user}-{account_id} in corso...")
    folder_path = f"C:\\Terminal\\{user}-{account_id}"
    cmd = f"Remove-Item -Path '{folder_path}' -Recurse -Force -ErrorAction Stop"

    subprocess.run(
            ["powershell", "-Command", cmd],
            capture_output=True,
            text=True,
            check=True,
        )
    if output.returncode != 0:
        print(output.stderr)
        return -1
    return 0

def start_mt(user: str, account_id: int, set_file: BinaryIO | None = None, config_file: TextIO | None = None) -> int:
    
    terminalpath = f"C:\\Terminal\\{user}-{account_id}"
    print(f"[*] Avvio della metatrader {user}-{account_id} in corso...")
    cmd = f"(Start-Process -FilePath '{terminalpath}\\terminal64.exe' -ArgumentList '/portable' -PassThru).id"
    output = subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output = True,
        text = True
    )
    if output.returncode != 0:
        print(output.stderr)
        return -1
    
    pid_mt = output.stdout.strip()
    print("\tprocesso metatrader: ", pid_mt)
    return 0

def create_mt(user: str, account_id: int, broker_name: str) -> str:

    print(f"[1] Copia della metatrader {user}-{account_id} in corso...")
    destination_terminalpath = f"C:\\Terminal\\{user}-{account_id}"
    source_terminalpath = ""
    
    if broker_name == "FTMO":
        source_terminalpath = r"C:\Terminal\FTMO Global Markets MT5 Terminal"
    else:
        source_terminalpath = r"C:\Terminal\MetaTrader 5"
        
    cmd = f"Copy-Item -Path '{source_terminalpath}' -Destination '{destination_terminalpath}' -Recurse"
    output = subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output = True,
        text = True
    )
    if output.returncode != 0:
        print(output.stderr)
        return f"errore: {output.stderr}"

    print(f"[2] Primo avvio della metatrader {user}-{account_id} in corso...")
    cmd = f"(Start-Process -FilePath '{destination_terminalpath}\\terminal64.exe' -ArgumentList '/portable' -PassThru).id"
    output = subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output = True,
        text = True
    )
    if output.returncode != 0:
        print(output.stderr)
        return f"errore: {output.stderr}"
    
    pid_mt = output.stdout.strip()
    print("\tprocesso metatrader: ", pid_mt)
    time.sleep(10)

    if not pid_mt:
        return "errore pid metatrader"
        
    print(f"[3] Chiudo la metatrader {user}-{account_id} ...")
    cmd = f"Stop-Process -Id {pid_mt}"
    output = subprocess.run(
        ["powershell", "-Command", cmd],
        capture_output = True,
        text = True
    )
    if output.returncode != 0:
        print(output.stderr)
        return f"errore: {output.stderr}"


    time.sleep(5)
    
    print(f"[4] Copia degli Expert e indicatori nella nuova MT")
    
    source = r"C:\TerminalExperts"
    destination = f"C:\\Terminal\\{user}-{account_id}\\MQL5\\Experts"
    move_contents(source, destination)

    source = r"C:\TerminalIndicators"
    destination = f"C:\\Terminal\\{user}-{account_id}\\MQL5\\Indicators"
    move_contents(source, destination)
    
    return "ok"




def licenseday_left() -> int:
    days_remaining = -1

    ps_command = """
    Get-CimInstance SoftwareLicensingProduct | 
        Where-Object { $_.PartialProductKey -and $_.Name -like "*Windows*" } | 
        Select-Object Name, LicenseStatus, GracePeriodRemaining | 
        ConvertTo-Json
    """

    result = subprocess.run(
        ["powershell", "-Command", ps_command],
        capture_output=True,
        text=True,
        check=True,
    )

    if result.stdout.strip():
        data = json.loads(result.stdout)

        minutes_remaining = data["GracePeriodRemaining"]
        days_remaining = minutes_remaining // 1440  # 1440 minuti in un giorno
        print(f"Giorni rimanenti: {days_remaining} giorni")

    return days_remaining

create_mt("gabriel", 1112456, "")








