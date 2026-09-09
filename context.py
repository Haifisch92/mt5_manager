import json 
import configparser
from pathlib import Path
import MetaTrader5 as mt5
import subprocess

class MTcontext:
	def __init__(self):
		pass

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
	def create_mtprofile(mt_path : str, data : dict) -> None:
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

	def licenseday_left(self) -> int:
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

	def mt_info(self, login, password, server) -> int:
		# 1. Inizializza la connessione a MetaTrader 5
		if not mt5.initialize():
			print("Inizializzazione fallita, codice errore:", mt5.last_error())
			return -1

		mt5.login(login=login, password=password, server=server)

		account_info = mt5.account_info()

		if account_info is not None:
			balance = account_info.balance
	    
			print(f"Account: {account_info.login}")
			print(f"Saldo (Balance): {balance}")
			print(f"Equity: {account_info.equity}")
			print(f"Margine Libero: {account_info.margin_free}")
		else:
			print("Impossibile recuperare le info dell'account, codice errore:", mt5.last_error())

		mt5.shutdown()
		return 0

if __name__ == "__main__":

	with open("config.json", "r") as file:
		data = json.load(file)

	path ="C:\\Terminal\\FTMO Global Markets MT5 Terminal"
	#create_mtprofile(path, data)
	#create_mtconfig(path, data)

	mt_info(data["common"]["login"], data["common"]["password"], data["common"]["server"])