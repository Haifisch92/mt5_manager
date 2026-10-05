import subprocess
import shutil
import asyncio
import logging
from pathlib import Path
import json
import base64
import time
from context import MTcontext

class MTmanager(MTcontext):
	mt_instances = {}

	def __init__(self, terminal_src : str, terminal_dst : str | None = None,
		expert_path : str | None = None, indicator_path : str | None = None):

		# metatrader directory app source file and destination copy
		# for starting project
		self.terminal_src = terminal_src
		self.terminal_dst = terminal_dst if terminal_dst != None else terminal_src
		self.expert_path = expert_path
		self.indicator_path = indicator_path

		self._user = None
		self._account_id = None

		super().__init__()

	@property
	def user(self) -> str:
		return self._user
	
	@user.setter
	def user(self, user : str):

		self._user = user

		if not user in self.mt_instances:
			self._logger.info(f"create user {self._user}")
			self.mt_instances[self._user] = {}
		
		self._logger = logging.getLogger(f"MTmanager.{self._user}")

		if not self._logger.handlers :
			file_handler = logging.FileHandler("manager.log")
			file_handler.setFormatter(
					logging.Formatter('%(asctime)s [%(name)s] %(levelname)s : %(message)s')
				)
			self._logger.addHandler(file_handler)
			self._logger.setLevel(logging.DEBUG)

	@property
	def account(self):
		return self._account_id
	
	@account.setter
	def account(self, account_id : int):
		self._account_id = account_id


	def set_config(self, config_data : dict) -> int:
		"""
		Add metatrader configuration to the mt_instaces dictionary,
		including login parameters, required charts, expert advisor
		and indicator.
		"""
		if self._user == None or self._account_id == None:
			self._logger.error(f"error on set config user and account must be set before set metatrader config")

		unique_id = f"{self._user}.{self._account_id}"

		if not self._user in self.mt_instances and not unique_id in self.mt_instances[self._user]:
			self._logger.info(f"error on set config for {unique_id}")
			return -1			


		self.mt_instances[self._user][unique_id]["config"] = config_data
		self._logger.info(f"config for {unique_id} set correctly")
		
		return 0



	async def create_mt(self, broker_name: str | None = None) -> int:
		"""
		Create a metatrader instace for a specific account by copying it 
		from the standard metatrader folde. Launches it in portable mode
		to keep all files in the same directory. Optionally accept server.dat file
		as a third parameter, to allow connection to various broker.
		"""
		if self._user == None or self._account_id == None:
			self._logger.error(f"error on create_mt user and account must be set before create metatrader")

		unique_id = f"{self._user}.{self._account_id}"

		if unique_id in self.mt_instances[self._user]:
			self._logger.error(f"error account {unique_id} already exist in mt_instances")

		self.mt_instances[self._user][unique_id] = {
		        "path": self.terminal_dst,
		        "config": {}, 
		        "logs" : {},
		        "history" : {},
		        "positions" : {}, 
		        "running": False,
		        "process": None,
		        "pid": None,
		        "balance": "-",
		        "equity": "-",
		        "margin": "-"	
			}

		self._logger.info(f"metatrader {unique_id} setup in progress...")
		destination_terminalpath = f"{self.terminal_dst}/{unique_id}"
		source_terminalpath = self.terminal_src
	    
		if broker_name == "FTMO":
			source_terminalpath += "/FTMO Global Markets MT5 Terminal"
		else:
			source_terminalpath += "/MetaTrader 5"

		await self.copy_contents(source_terminalpath, destination_terminalpath)

		# start and stop metatrader to create missing folders for future process
		self._logger.info(f"first time metatrader {unique_id} startup in progress...")
		await self.start_mt()
		await self.stop_mt()

		# copy indicators and experts on new metatrader app
		if self.expert_path != None:
			self._logger.info(f"copy experts on new metatrader {unique_id}")
			destination = f"{self.terminal_dst}/{unique_id}/MQL5/Experts"
			await self.copy_contents(self.expert_path, destination)
		else:
			self._logger.info(f"can not copy experts on new metatrader {unique_id}, missing experts source path")


		if self.indicator_path != None:
			self._logger.info(f"copy indicators on new metatrader {unique_id}")
			destination = f"{self.terminal_dst}/{unique_id}/MQL5/Indicators"
			await self.copy_contents(self.indicator_path, destination)
		else:
			self._logger.info(f"can not copy indicators on new metatrader {unique_id}, missing indicators source path")
	    
		self._logger.info(f"create metatrader {unique_id} complete succesfully")
		return 0

	async def start_mt(self) -> int:
		"""
		Create the .ini file with metatrader startup parameters
		and .chr files with charts parameters, then launch metatrader 
		and save PID in dictionary mt_instaces.
		"""
		if self._user == None or self._account_id == None:
			self._logger.error(f"error on start_mt user and account must be set before start metatrader")

		unique_id = f"{self._user}.{self._account_id}"
		terminalpath = f"{self.terminal_dst}/{unique_id}"
		mtconfig = self.mt_instances[self.user][unique_id]["config"]		

		if mtconfig:
			self.create_mtconfig(terminalpath, mtconfig)
			self.create_mtprofile(terminalpath, mtconfig)

			servers_dat = mtconfig["common"]["servers_dat"]
			# server.dat is file for metatrader to manage connection with different broker ip
			if servers_dat != "":
				self.create_serversdat(servers_dat, f"{terminalpath}/Config")

		self._logger.info(f"start metatrader {unique_id}")

		mt_path = Path(terminalpath) / "terminal64.exe"
		config_path = Path(terminalpath) / "config.ini"

		try:
			# lo std err e std out li buttiamo su devnull sulle pipe
			# un processo continuo come metatrader manderebbe in deadlock 
			# da valutare se scrivere direttamente su file .log
			start_process = await asyncio.create_subprocess_exec( 
				str(mt_path), 
				"/portable", 
				f"/config:{config_path}", 
				stdout = asyncio.subprocess.DEVNULL, 
				stderr = asyncio.subprocess.DEVNULL 
			)

			await asyncio.sleep(0.5)

			if start_process.returncode is None:
				pid_mt = start_process.pid
				# update mt_instace data
				self.mt_instances[self._user][unique_id]["process"] = start_process
				self.mt_instances[self._user][unique_id]["pid"] = pid_mt
				self.mt_instances[self._user][unique_id]["running"] = True
				self._logger.info(f"running metatrader, pid: {pid_mt}")
			else:
				# se il processo da un return code allora la mt si è chiusa
				self._logger.error("errore avvio metatrader...")
				return -1
		except Exception as e:
			self._logger.error(f"errore nello start mt : {e}")
			return -1

		if mtconfig:
			# delete config.ini file from metatrader app
			await asyncio.sleep(0.5)
			try:
				target = Path(f"{terminalpath}/config.ini")
				if target.is_file():
					await asyncio.to_thread(target.unlink)
					self._logger.info("config.ini eliminato correttamente")
			except Exception as e:
				self._logger.error(f"errore nell eliminare il config.ini : {e}")

		return 0

	async def stop_mt(self) -> int:
		"""
		Close metatrader instace for a specific account
		and update data in dictionary mt_instances
		"""
		if self._user == None or self._account_id == None:
			self.logger.error(f"error on stop_mt user and account must be set before stop metatrader")

		unique_id = f"{self._user}.{self._account_id}"
		pid_mt = self.mt_instances[self._user][unique_id]["pid"]
		process = self.mt_instances[self._user][unique_id]["process"]

		if not process:
			self._logger.error(f"error on stop_mt no process found on mt_instances dict")
			return -1

		if process and process.returncode is None:
			# chiusura normale processo
			process.terminate()
			try:
				await asyncio.wait_for(process.wait(), timeout = 4.0)	
			except asyncio.TimeoutError:
				#chiusura forzata
				process.kill()
				await process.wait()	


		"""
		if not pid_mt:
			self._logger.error(f"error on stop_mt not pid set on mt_instaces dict")

		cmd = f"Stop-Process -Id {pid_mt}"
		stop_process = subprocess.Popen(
			["powershell", "-Command", cmd],
			stdout = subprocess.PIPE,
			stderr = subprocess.PIPE,
			text = True
		)

		stdout, stderr = stop_process.communicate()
		if stop_process.returncode != 0:
			self._logger.error(stderr)
			return -1
		"""

		# update account status
		self.mt_instances[self._user][unique_id]["process"] = None
		self.mt_instances[self._user][unique_id]["pid"] = None
		self.mt_instances[self._user][unique_id]["running"] = False

		return 0

	async def delete_mt(self) -> int:
		"""
		Delete metatrader app for this account and
		clear dictionary mt_instances from this instace.
		"""
		if self._user == None or self._account_id == None:
			self._logger.error(f"error on delete_mt user and account must be set before delete metatrader")

		unique_id = f"{self._user}.{self._account_id}"

		self._logger.info(f"delete metatrader {unique_id} instace...")
		folder_path = f"{self.terminal_dst}/{unique_id}"

		await self.del_contents(folder_path)

		# clear mt_instaces
		del self.mt_instances[self._user]

		return 0


	async def del_contents(self, path : str):
		"""
		Delete files from path.
		"""
		try:
			await asyncio.to_thread(shutil.rmtree, path)

			self._logger.info(f"contenuto {path} rimosso con successo")
		except Exception as e:
			self._logger.error(f"errore durante la rimozione {path} errore: {e}")	

	async def copy_contents(self, source_path: str, target_path: str):
		"""
		Copy files recursively from source to destination.
		"""
		try:
			await asyncio.to_thread(shutil.copytree, source_path, target_path, dirs_exist_ok=True)
			self._logger.info(f"contenuto copiato da {source_path} a {target_path}")
		except Exception as e:
			self._logger.error(f"errore durante la copia: {e}")

	def update_instances(self):

		for user in self.mt_instances:
			for unique_id in self.mt_instances[user]:
				mt_data = self.mt_instances[user][unique_id]
				account = mt_data["config"]["common"]["login"]
				password = mt_data["config"]["common"]["password"]
				server = mt_data["config"]["common"]["server"]

				#print(self.mt_positions(account, password, server))

				# update data only if metatrader is running
				if mt_data["running"] == True:

					mt_info = self.mt_accountinfo(account, password, server)

					if not mt_info:
						continue
					# update mt instaces values
					self.mt_instances[user][unique_id]["balance"] = mt_info["balance"]
					self.mt_instances[user][unique_id]["equity"] = mt_info["equity"]
					self.mt_instances[user][unique_id]["margin"] = mt_info["margin"]



if __name__ == "__main__":

	with open("config.json", "r") as file:
		data = json.load(file)

	"""
	with open("servers.dat", "rb") as file:
		binary_data = file.read()
		base64_data = base64.b64encode(binary_data).decode("utf-8")

	config_payload = {
		"servers_dat" : base64_data
	}
	with open("servers.json", "w", encoding = "utf-8") as file:
		json.dump(config_payload, file, indent = 4)
	"""

	#account_id = int(data["common"]["login"])
	async def main():
		manager = MTmanager(terminal_src = "C:/Terminal", expert_path = "C:/TerminalExperts", indicator_path = "C:/TerminalIndicators")
		manager.user = "gabriel"
		manager.account = 37411221
		await manager.create_mt()
		manager.set_config(data)

		await manager.start_mt()
		await asyncio.sleep(15)

		#manager.update_instances()
		#print(manager.mt_instances)
		await manager.stop_mt()
		await asyncio.sleep(15)
		#manager.delete_mt()

	asyncio.run(main())