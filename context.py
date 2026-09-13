import json 
import configparser
from pathlib import Path
import MetaTrader5 as mt5
import subprocess
import base64
from datetime import datetime

class MTcontext:
	def __init__(self, logger):
		self._logger = logging.getLogger(f"MTmanager.Default")

	def create_serversdat(self, serversdat_base64 : str, path_dst : str) -> int:
		"""
		Create a binary file named servers.dat from a base64
		encoded string
		"""
		servers_byte = base64.b64decode(serversdat_base64)
		with open(f"{path_dst}/servers.dat", "wb") as file:
			file.write(servers_byte)

		return 0


	def create_mtconfig(self, mt_path : str, data : dict) -> None:
		"""
		Create a config.ini file to launch metatrader
		platform with the specified parameters.
		"""
		config = configparser.ConfigParser()
		config.optionxform = str

		config["Common"] = {
			"Login" : data["common"]["login"],
			"Password" : data["common"]["password"],
			"Server" : data["common"]["server"]
		}

		config["Charts"] = {
			"ProfileLast" : "TerminalSet",
			"MaxBars" : "50000",
			"SaveDeleted" : "1"
		}

		config["Experts"] = {
			"AllowLiveTrading" : data["expert"]["allow_live_trading"],
			"AllowDllImport" : data["expert"]["allow_dll"],
			"Enabled" : data["expert"]["enabled"]
		}

		with open(f"{mt_path}\\config.ini", "w") as configfile:
			config.write(configfile, space_around_delimiters=False)

	def create_mtprofile(self, mt_path : str, data : dict) -> None:
		"""
		Create a profile to define how many charts
		metatrader should open, along with their properties,
		expert advisor or indicators.
		"""
		TIMEFRAMES = {
			"M1" : ["period_type=0","period_size=1"], "M5" : ["period_type=0","period_size=5"], 
			"M15" : ["period_type=0","period_size=15"], "M30" : ["period_type=0","period_size=30"], 
			"H1" : ["period_type=1","period_size=1"], "H4" : ["period_type=1","period_size=4"], 
			"D1" : ["period_type=1","period_size=24"], "W1" : ["period_type=2","period_size=1"], 
			"MN1" : ["period_type=3","period_size=1"]
		}

		chart_number = len(data["profile"]["charts"])
		chart_name = []
	

		for i in range(chart_number):

			symbol = data["profile"]["charts"][i]["symbol"]
			time_frame = data["profile"]["charts"][i]["time_frame"]

			load_expert = data["profile"]["charts"][i]["expert_name"] != ""
			expert_name = load_expert = data["profile"]["charts"][i]["expert_name"]
			expert_path = load_expert = data["profile"]["charts"][i]["expert_path"]

			# expertmode	maschera di bit 1 (consenti algotrade) 2 (importa dll) 32 (consenti webrequest)
			# puoi sommare quindi 33 (1 + 32) algotrade + webrequest
			# fonte gpt da verificare !!!
			expert_mode = load_expert = data["profile"]["charts"][i]["expert_mode"]
			expert_input = load_expert = data["profile"]["charts"][i]["expert_input"]

			load_indicator = data["profile"]["charts"][i]["indicator_path"] != ""
			indicator_name = data["profile"]["charts"][i]["indicator_name"]
			indicator_path = data["profile"]["charts"][i]["indicator_path"]
			indicator_input = data["profile"]["charts"][i]["indicator_input"]
			indicator_graph = data["profile"]["charts"][i]["indicator_graph"]

			scale = 4 		# zoom (0-5)
			autoscroll = 1 	# autoscroll attivo
			shift = 1 		# spostamento grafico dal bordo destro
			grid = 0 		# mostra griglia
			volumes = 0 	# 0-nessuno 1-volumi tick 2-volumi reali

			lines = ["<chart>"]
			lines.append(f"symbol={symbol}")
			lines += TIMEFRAMES[time_frame]
			lines.append(f"scale={scale}")
			lines.append(f"scroll={autoscroll}")
			lines.append(f"shift={shift}")
			lines.append(f"grid={grid}")
			lines.append(f"volume={volumes}")
			lines.append("background_color=0")
			lines.append("foreground_color=16777215")
			lines.append("barup_color=16748574")
			lines.append("bardown_color=255")
			lines.append("bullcandle_color=16748574")
			lines.append("bearcandle_color=255")

			# blocco expert
			if load_expert:
				lines.append("<expert>")
				lines.append(f"name={expert_name}")
				lines.append(f"path={expert_path}")
				lines.append(f"expertmode={expert_mode}")
				if expert_input:
					lines.append("<inputs>")
					for inp in expert_input:
						lines.append(inp)
					lines.append("</inputs>")
				lines.append("</expert>")

			# blocco finestra e indicatori
			lines.append("<window>")
			lines.append(f"height=100")
			lines.append("<indicator>")
			lines.append(f"name=Main")
			lines.append("</indicator>")

			if load_indicator:
				lines.append("<indicator>")
				lines.append(f"name={indicator_name}")
				lines.append(f"path={indicator_path}")
				if indicator_input:
					lines.append("<inputs>")
					for inp in indicator_input:
						lines.append(inp)
					lines.append("</inputs>")
				if indicator_graph:
					for graph in indicator_graph:
						lines.append("<graph>")
						lines += graph
						lines.append("</graph>")
				lines.append("</indicator>")

			lines.append("</window>")
			lines.append("</chart>")

			# genero i numeri minori di 10 come 01 02 03...
			# aggiungo 1 a i per avere i file con indice che parte da 1 invece che da 0
			n = f"0{i + 1}" if i + 1 < 10 else i + 1 
			file_name = f"chart{n}.chr"
			dir_path = f"{mt_path}\\MQL5\\Profiles\\Charts\\TerminalSet" 
			# create directory if not exist
			create_path = Path(dir_path)
			create_path.mkdir(parents = True, exist_ok = True)

			with open(f"{dir_path}\\{file_name}", "w", encoding="utf-16") as chartconf:
				chartconf.write("\n".join(lines))
		
			chart_name.append(file_name)

	def vm_dayleft(self) -> int:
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
		
		return days_remaining

	def mt_info(self, login, password, server) -> dict:
		data = {}

		if not mt5.initialize():
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return data

		mt5.login(login=login, password=password, server=server)

		account_info = mt5.account_info()

		if account_info is not None:
			data["balance"] = account_info.balance
			data["equity"] = account_info.equity
			data["margin"] = account_info.margin_free
	    
		else:
			self._logger.info(f"mt info, error on get account info error code: {mt5.last_error()}")
		mt5.shutdown()
		return data		

	def mt_logs(self, login, password, server) -> dict:
		data = {}

		if not mt5.initialize():
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return data

		mt5.login(login=login, password=password, server=server)

		account_info = mt5.account_info()

		if account_info is not None:
			data["balance"] = account_info.balance
			data["equity"] = account_info.equity
			data["margin"] = account_info.margin_free
	    
		else:
			self._logger.info(f"mt info, error on get account info error code: {mt5.last_error()}")


		date_from = datetime(2010, 1, 1)
		date_to = datetime.now()

		deals = mt5.history_deals_get(date_from, date_to)
		positions = {}
		if deals:
		    for deal in deals:
		        # Salta i movimenti di saldo (depositi/prelievi)
		        if not deal.symbol:
		            continue

		        pos_id = deal.position_id
		        if pos_id not in positions:
		            positions[pos_id] = {'in': None, 'out': None}

		        if deal.entry == mt5.DEAL_ENTRY_IN:
		            positions[pos_id]['in'] = deal._asdict()

		        elif deal.entry in (mt5.DEAL_ENTRY_OUT, mt5.DEAL_ENTRY_OUT_BY):
		            positions[pos_id]['out'] = deal._asdict()

		data["history"] = positions





		# ---------------------------------------------------------
		# 1. POSIZIONI APERTE (Trade a mercato)
		# ---------------------------------------------------------
		positions = mt5.positions_get()

		if positions is None:
		    print("Errore nel recupero delle posizioni:", mt5.last_error())
		elif len(positions) == 0:
		    print("Nessuna posizione aperta al momento.")
		else:
		    print(f"=== POSIZIONI APERTE ({len(positions)}) ===")
		    pos_types = {0: "Buy", 1: "Sell"}

		    print(f"{'Ticket':<10} | {'Simbolo':<8} | {'Tipo':<6} | {'Volume':<8} | {'P. Apertura':<12} | {'P. Attuale':<12} | {'Profitto'}")
		    print("-" * 80)

		    for pos in positions:
		        pos_type_str = pos_types.get(pos.type, str(pos.type))
		        print(f"{pos.ticket:<10} | {pos.symbol:<8} | {pos_type_str:<6} | {pos.volume:<8} | {pos.price_open:<12.5f} | {pos.price_current:<12.5f} | {pos.profit:.2f}")

		print("\n" + "=" * 80 + "\n")

		# ---------------------------------------------------------
		# 2. ORDINI PENDENTI (Non ancora eseguiti)
		# ---------------------------------------------------------
		orders = mt5.orders_get()

		if orders is None:
		    print("Errore nel recupero degli ordini pendenti:", mt5.last_error())
		elif len(orders) == 0:
		    print("Nessun ordine pendente attivo.")
		else:
		    print(f"=== ORDINI PENDENTI ({len(orders)}) ===")
		    order_types = {
		        2: "Buy Limit",
		        3: "Sell Limit",
		        4: "Buy Stop",
		        5: "Sell Stop",
		        6: "Buy Stop Limit",
		        7: "Sell Stop Limit"
		    }

		    print(f"{'Ticket':<10} | {'Simbolo':<8} | {'Tipo':<15} | {'Volume':<8} | {'P. Ordine':<12} | {'P. Attuale':<12}")
		    print("-" * 80)

		    for order in orders:
		        order_type_str = order_types.get(order.type, f"Tipo {order.type}")
		        print(f"{order.ticket:<10} | {order.symbol:<8} | {order_type_str:<15} | {order.volume_initial:<8} | {order.price_open:<12.5f} | {order.price_current:<12.5f}")

		print()


		def leggi_tutti_i_log(directory_path: Path, etichetta: str) -> dict:
		    """Scansiona e legge tutti i file .log nella cartella usando pathlib."""
		    print(f"=== SCANSIONE CARTELLA: {etichetta} ===")
		    print(f"Percorso: {directory_path}\n")

		    # Verifica se la cartella esiste
		    if not directory_path.exists():
		        print("Attenzione: La cartella non esiste.\n")
		        return {}

		    logs_contenuto = {}

		    # Scansiona direttamente tutti i file che terminano con .log
		    for file_path in directory_path.glob("*.log"):
		        try:
		            # pathlib legge direttamente il file specificando l'encoding
		            testo = file_path.read_text(encoding="utf-16", errors="ignore")
		            righe = testo.splitlines()
		            
		            # file_path.name restituisce solo il nome del file (es. 20260913.log)
		            logs_contenuto[file_path.name] = righe
		            print(f" -> Letto file '{file_path.name}': {len(righe)} righe trovate.")
		            
		        except Exception as e:
		            print(f" -> Errore durante la lettura di '{file_path.name}': {e}")

		    print(f"Totale file letti per {etichetta}: {len(logs_contenuto)}\n")
		    return logs_contenuto


		# Convertiamo la stringa del percorso restituita da MT5 in un oggetto Path
		data_path = Path(mt5.terminal_info().data_path)
		print(data_path)
		# 2. Definizione dei percorsi tramite l'operatore / di pathlib
		terminal_logs_dir = data_path / "logs"
		mql5_logs_dir = data_path / "MQL5" / "logs"

		# 3. Lettura dei log
		log_terminale = leggi_tutti_i_log(terminal_logs_dir, "Terminal Logs")
		log_mql5 = leggi_tutti_i_log(mql5_logs_dir, "MQL5 / EA Logs")


		mt5.shutdown()
		return data