import subprocess
import logging
from pathlib import Path
import json
import time
from typing import BinaryIO
from context import MTcontext

class MTmanager(MTcontext):
	mt_instances = {}

	def __init__(self, user : str, mt_srcpath : str, mt_dstpath : str | None = None,
		expert_srcpath : str | None = None, indicator_srcpath : str | None = None):

		self.user = user
		# metatrader directory app source file and destination copy
		# for starting project
		self.mt_srcpath = mt_srcpath
		self.mt_dstpath = mt_dstpath if mt_dstpath != None else mt_srcpath
		self.expert_srcpath = expert_srcpath
		self.indicator_srcpath = indicator_srcpath
		self.logger = logging.getLogger(f"MTmanager.{self.user}")

		if not self.user in self.mt_instances:
			self.mt_instances[self.user] = {}

	def set_config(self, account_id : int, config_data : dict) -> int:

		if self.user in self.mt_instances and f"{self.user}.{account_id}" in self.mt_instances[self.user]:
			self.mt_instances[self.user][f"{self.user}.{account_id}"]["config"] = config_data
			self.logger.info(f"config for {self.user}.{account_id} set correctly")
			return 0

		self.logger.info(f"error on set config for {self.user}.{account_id}")
		return -1

	def create_mt(self, account_id: int, broker_name: str, broker_data: BinaryIO | None = None) -> int:

		if not f"{self.user}.{account_id}" in self.mt_instances[self.user]:
			self.mt_instances[self.user][f"{self.user}.{account_id}"] = {
		        "path": self.mt_dstpath,
		        "config": {}, 
		        "running": False,
		        "pid": None,
		        "balance": "-",
		        "profit": "-",
		        "equity": "-",
		        "margin": "-"	
			}

		self.logger.info(f"metatrader {self.user}:{account_id} setup in progress...")
		destination_terminalpath = f"{self.mt_dstpath}/{self.user}.{account_id}"
		source_terminalpath = self.mt_srcpath
	    
		if broker_name == "FTMO":
			source_terminalpath += "/FTMO Global Markets MT5 Terminal"
		else:
			source_terminalpath += "/MetaTrader 5"

		if not Path(destination_terminalpath).exists():
			cmd = f"Copy-Item -Path '{source_terminalpath}' -Destination '{destination_terminalpath}' -Recurse"
			output = subprocess.run(
				["powershell", "-Command", cmd],
				capture_output = True,
				text = True
			)
			if output.returncode != 0:
				self.logger.error(output.stderr)
				return -1

		# start and stop metatrader to create missing folders for future process
		self.logger.info(f"first time metatrader {self.user}.{account_id} startup in progress...")
		cmd = f"(Start-Process -FilePath '{destination_terminalpath}/terminal64.exe' -ArgumentList '/portable' -PassThru).id"
		output = subprocess.run(
			["powershell", "-Command", cmd],
			capture_output = True,
			text = True
		)
		if output.returncode != 0:
			self.logger.error(output.stderr)
			return -1
	    
		pid_mt = output.stdout.strip()
		self.logger.info(f"process metatrader: {pid_mt}")
		time.sleep(10)

		if not pid_mt:
			self.logger.info("error on get pid metatrader")
			return -1
	    
		self.logger.info(f"close metatrader {self.user}.{account_id} ...")
		cmd = f"Stop-Process -Id {pid_mt}"
		output = subprocess.run(
			["powershell", "-Command", cmd],
			capture_output = True,
			text = True
		)
		if output.returncode != 0:
			self.logger.error(output.stderr)
			return -1

		time.sleep(5)

		# copy indicators and experts on new metatrader app
		if self.expert_srcpath != None:
			self.logger.info(f"copy experts on new metatrader {self.user}.{account_id}")
			destination = f"{self.mt_dstpath}/{self.user}.{account_id}/MQL5/Experts"
			self.move_contents(self.expert_srcpath, destination)
		else:
			self.logger.info(f"can not copy experts on new metatrader {self.user}.{account_id}, missing experts source path")


		if self.indicator_srcpath != None:
			self.logger.info(f"copy indicators on new metatrader {self.user}.{account_id}")
			destination = f"{self.mt_dstpath}/{self.user}.{account_id}/MQL5/Indicators"
			self.move_contents(self.indicator_srcpath, destination)
		else:
			self.logger.info(f"can not copy indicators on new metatrader {self.user}.{account_id}, missing indicators source path")
	    
		self.logger.info(f"create metatrader {self.user}.{account_id} complete succesfully")
		return 0

	def start_mt(self, account_id: int) -> int:

		terminalpath = f"{self.mt_dstpath}/{self.user}.{account_id}"
		mtconfig = self.mt_instances[self.user][f"{self.user}.{account_id}"]["config"]
		self.create_mtconfig(terminalpath, mtconfig)
		self.create_mtprofile(terminalpath, mtconfig)

		self.logger.info(f"start metatrader {self.user}.{account_id}")
		config_path = terminalpath.replace("/", "\\")
		cmd = f"(Start-Process -FilePath '{terminalpath}/terminal64.exe' -ArgumentList '/portable /config:{config_path}\\config.ini' -PassThru).id"

		output = subprocess.run(
			["powershell", "-Command", cmd],
			capture_output = True,
			text = True
		)

		
		time.sleep(30)
		# delete config.ini file from metatrader app
		del_config = subprocess.run(
			["powershell", "-Command", f"Remove-Item -Path '{terminalpath}/config.ini' -Force"],
			capture_output = True,
			text = True
		)
		if del_config.returncode != 0:
			self.logger.error(del_config.stderr)

		if output.returncode != 0:
			self.logger.error(output.stderr)
			return -1	
	    
		pid_mt = output.stdout.strip()
		self.logger.info(f"running metatrader, pid: {pid_mt}")
		return 0

	def stop_mt(self, pid: int) -> int:
	    
	    cmd = f"Stop-Process -Id {pid}"
	    output = subprocess.run(
	        ["powershell", "-Command", cmd],
	        capture_output = True,
	        text = True
	    )
	    if output.returncode != 0:
	        self.logger.error(output.stderr)
	        return -1
	    return 0

	def delete_mt(self, account_id: int) -> int:
	    self.logger.info(f"delete metatrader {self.user}.{account_id} instace...")
	    folder_path = f"{self.mt_dstpath}/{self.user}.{account_id}"
	    cmd = f"Remove-Item -Path '{folder_path}' -Recurse -Force -ErrorAction Stop"

	    subprocess.run(
	            ["powershell", "-Command", cmd],
	            capture_output=True,
	            text=True,
	            check=True,
	        )
	    if output.returncode != 0:
	        self.logger.error(output.stderr)
	        return -1
	    return 0

	def move_contents(self, source_path: str, target_path: str):
	    cmd = f"""
	    if (-not (Test-Path -Path '{target_path}')) {{
	        New-Item -ItemType Directory -Path '{target_path}' | Out-Null
	    }}
	    Copy-Item -Path '{source_path}' -Destination '{target_path}' -Recurse -Force
	    """

	    subprocess.run(
	        ["powershell", "-Command", cmd],
	        capture_output=True,
	        text=True,
	        check=True,
	    )

if __name__ == "__main__":
	base_logger = logging.getLogger("MTmanager")
	base_logger.setLevel(logging.DEBUG)
	file_handler = logging.FileHandler("manager.log")
	file_handler.setFormatter(
			logging.Formatter('%(asctime)s [%(name)s] %(levelname)s : %(message)s')
		)
	base_logger.addHandler(file_handler)

	with open("config.json", "r") as file:
		data = json.load(file)

	my_metatrader = MTmanager("gabriel", "C:/Terminal", "C:/Terminal", "C:/TerminalExperts", "C:/TerminalIndicators")
	my_metatrader.create_mt(511208232, "FTMO")
	my_metatrader.set_config(511208232, data)
	my_metatrader.start_mt(511208232)