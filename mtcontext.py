import json 
import configparser
import copy
import csv
from pathlib import Path
import MetaTrader5 as mt5
import subprocess
import base64
from datetime import datetime
from typing import Any
import logging

class MTcontext:
	def __init__(self):
		self._logger = logging.getLogger(f"MTmanager")

	def getcsv_expertdata(self, datapath : str, datadict: dict[str, Any]):
		"""
		Read csv file line by line and save content into dict
		"""
		directory = Path(datapath)

		for csvfile in directory.glob("*.csv"):
			print(csvfile)
			datadict[csvfile.name] = []
			array = datadict[csvfile.name]
			with open(csvfile, mode = "r", encoding = "utf-8") as file:
				reader = csv.reader(file)
				for line in reader:
					array.append(line)

	def createcsv_expertdata(self, datapath : str, datadict: dict[str, Any]):
		"""
		Create csv file reading row stored in array, if file 
		already exist, will overwrite
		"""
		directory = Path(datapath)

		for csvfile in list(datadict.keys()):
			filepath = directory / csvfile
			array = datadict.get(csvfile)

			with open(filepath, mode = "w", encoding = "utf-8") as file:
				writer = csv.writer(file)
				for line in array:
					writer.writerow(line)


	def sanitized_instances(self):
		"""
		Sanitize mt_instances from useless and sensitive data.
		"""
		data = copy.deepcopy(self.mt_instances)

		for user, instances in data.items():
			for uid, inst in instances.items():
				inst.pop("path")
				inst.pop("process")
				inst["config"]["common"].pop("password")
				inst.pop("logs")
				inst.pop("history")
				inst.pop("positions")
				inst.pop("balance")
				inst.pop("equity")
				inst.pop("profit")
				inst.pop("margin")

		return data

	def save_instances(self):
		"""
		Save mt_instances dictionary to file for persistence.
		"""
		filename = "instances.json"
		data = self.sanitized_instances()

		with open(filename, "w", encoding="utf-8") as file:
			json.dump(data, file, indent=4)
		
		self._logger.info(f"salvate istanze su {filename}")

		return

	def load_instances(self, mt_instances: dict):
		"""
		Load mt_instances from json file.
		"""
		filename = "instances.json"

		with open(filename, "r") as file:
			jsondata = json.load(file)

		self._logger.info("start load instance in memory from file")

		for user, instances in jsondata.items():
			if user not in mt_instances:
				mt_instances[user] = {}

			for instance_uid, instance in instances.items():
				if instance_uid not in mt_instances[user]:
					mt_instances[user][instance_uid] = instances
				else:
					self._logger.info(f"instanza {instance_uid} relativa all user {user}, gia presente in memoria non la sovvrascrivo")

		self._logger.info("finisch to load instances on memory")

		return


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

		path = Path(f"{mt_path}/MQL5/Files/config.ini")
		path.parent.mkdir(parents = True, exist_ok = True)

		with open(path, "w") as configfile:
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

			c = data["profile"]["charts"][i]
			symbol = c.get("symbol", "EURUSD")
			time_frame = c.get("time_frame", "D1")

			expert_name = c.get("expert_name", "")
			load_expert = bool(expert_name)
			expert_path = c.get("expert_path", "")

			# expertmode	maschera di bit 1 (consenti algotrade) 2 (importa dll) 32 (consenti webrequest)
			# puoi sommare quindi 33 (1 + 32) algotrade + webrequest
			# fonte gpt da verificare !!!
			expert_mode = c.get("expert_mode", 1)
			expert_input = c.get("expert_input", [])

			indicator_path = c.get("indicator_path", "")
			load_indicator = bool(indicator_path)
			indicator_name = c.get("indicator_name", "")
			indicator_input = c.get("indicator_input", [])
			indicator_graph = c.get("indicator_graph", [])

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
		try:
			result = subprocess.run(
				["powershell", "-Command", ps_command],
				capture_output=True,
				text=True,
				check=False,
			)

			if result.stdout.strip():
				data = json.loads(result.stdout)
				if isinstance(data, list):
					data = data[0] if data else {}
				minutes_remaining = data.get("GracePeriodRemaining", 0)
				days_remaining = minutes_remaining // 1440  # 1440 minuti in un giorno
		except Exception as e:
			self._logger.warning(f"Errore recupero vm_dayleft: {e}")
		
		return days_remaining

	def mt_accountinfo(self, login, password, server, path: str | None = None) -> dict:
		info = {}

		init_ok = mt5.initialize(path=path, portable=True) if path else mt5.initialize()
		if not init_ok:
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return info

		mt5.login(login=login, password=password, server=server)

		account_info = mt5.account_info()

		if account_info is not None:
			info["balance"] = account_info.balance
			info["equity"] = account_info.equity
			info["margin"] = account_info.margin_free
			info["profit"] = getattr(account_info, "profit", 0.0)
	    
		else:
			self._logger.info(f"mt info, error on get account info error code: {mt5.last_error()}")
		mt5.shutdown()
		return info	

	def mt_history(self, login, password, server, path: str | None = None) -> dict:
		data = {}

		init_ok = mt5.initialize(path=path, portable=True) if path else mt5.initialize()
		if not init_ok:
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return data

		mt5.login(login=login, password=password, server=server)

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

		mt5.shutdown()
		return data

	def mt_positions(self, login, password, server, path: str | None = None) -> dict:
		data = {}
		data["positions"] = {}
		data["orders"] = {}

		init_ok = mt5.initialize(path=path, portable=True) if path else mt5.initialize()
		if not init_ok:
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return data

		mt5.login(login=login, password=password, server=server)

		positions = mt5.positions_get()

		if positions is None:
		    self._logger.info(f"errore nel recupero delle posizioni: {mt5.last_error()}")
		elif len(positions) == 0:
		    self._logger.info("nessuna posizione aperta al momento.")
		else:
		    pos_types = {0: "Buy", 1: "Sell"}
		    for pos in positions:
		        pos_type_str = pos_types.get(pos.type, str(pos.type))
		        data["positions"][pos.ticket] = pos._asdict()

		orders = mt5.orders_get()

		if orders is None:
		    self._logger.info(f"errore nel recupero degli ordini pendenti: {mt5.last_error()}")
		elif len(orders) == 0:
		    self._logger.info("nessun ordine pendente attivo.")
		else:
		    order_types = {
		        2: "Buy Limit",
		        3: "Sell Limit",
		        4: "Buy Stop",
		        5: "Sell Stop",
		        6: "Buy Stop Limit",
		        7: "Sell Stop Limit"
		    }

		    for order in orders:
		        order_type_str = order_types.get(order.type, f"Tipo {order.type}")
		        data["orders"][order.ticket] = order._asdict()

		mt5.shutdown()
		return data

	def mt_logs(self, login, password, server, path: str | None = None) -> dict:

		init_ok = mt5.initialize(path=path, portable=True) if path else mt5.initialize()
		if not init_ok:
			self._logger.info(f"mt info, init failed error code: {mt5.last_error()}")
			return {}

		mt5.login(login=login, password=password, server=server)

		def leggi_tutti_i_log(directory_path: Path, etichetta: str) -> dict:
		    """Scansiona e legge tutti i file .log nella cartella usando pathlib."""
		    if not directory_path.exists():
		        return {}

		    logs_contenuto = {}
		    for file_path in directory_path.glob("*.log"):
		        try:
		            testo = file_path.read_text(encoding="utf-16", errors="ignore")
		            logs_contenuto[file_path.name] = testo.splitlines()
		        except Exception:
		            try:
		                testo = file_path.read_text(encoding="utf-8", errors="ignore")
		                logs_contenuto[file_path.name] = testo.splitlines()
		            except Exception as e:
		                self._logger.warning(f"Errore lettura log {file_path.name}: {e}")

		    return logs_contenuto

		term_info = mt5.terminal_info()
		if not term_info:
			mt5.shutdown()
			return {}

		data_path = Path(term_info.data_path)
		terminal_logs_dir = data_path / "logs"
		mql5_logs_dir = data_path / "MQL5" / "logs"

		log_terminale = leggi_tutti_i_log(terminal_logs_dir, "Terminal Logs")
		log_mql5 = leggi_tutti_i_log(mql5_logs_dir, "MQL5 / EA Logs")

		mt5.shutdown()
		return log_mql5