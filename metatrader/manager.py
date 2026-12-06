import subprocess
import shutil
import asyncio
import logging
from pathlib import Path
import json
import base64
import time
from .mtcontext import MTcontext


class MTmanager(MTcontext):
	def __init__(self, terminal_src: str, terminal_dst: str | None = None, files_path: str | None = None):

		# metatrader directory app source file and destination copy
		# for starting project
		self.mt_instances = {}
		self.terminal_src = terminal_src
		self.terminal_dst = terminal_dst if terminal_dst is not None else terminal_src
		self.files_path = files_path

		super().__init__()
		self._logger = logging.getLogger(f"MTmanager")

		if not self._logger.handlers:
			file_handler = logging.FileHandler("manager.log")
			file_handler.setFormatter(
				logging.Formatter('%(asctime)s [%(name)s] %(levelname)s : %(message)s')
			)
			self._logger.addHandler(file_handler)
			self._logger.setLevel(logging.DEBUG)


	def set_config(self, user: str, account_id: int, config_data: dict) -> int:
		"""
		Add metatrader configuration to the mt_instances dictionary,
		including login parameters, required charts, expert advisor
		and indicator.
		"""
		unique_id = f"{user}.{account_id}"

		if not user in self.mt_instances:
			self.mt_instances[user] = {}

		if not unique_id in self.mt_instances[user]:
			self.mt_instances[user][unique_id] = {
				"name" : "",
				"path": self.terminal_dst,
				"config": {},
				"expert_csvdata": {},
				"logs": {},
				"history": {},
				"positions": {},
				"running": False,
				"process": None,
				"pid": None,
				"balance": "-",
				"equity": "-",
				"margin": "-",
				"profit": "-"
			}
						


		self.mt_instances[user][unique_id]["config"] = config_data
		self._logger.info(f"config for {unique_id} set correctly")
		
		return 0

	async def create_mt(self, user: str, account_id: int, broker_name: str | None = None) -> int:
		"""
		Create a metatrader instance for a specific account by copying it 
		from the standard metatrader folder. Launches it in portable mode
		to keep all files in the same directory.
		"""

		unique_id = f"{user}.{account_id}"

		if not user in self.mt_instances:
			self.mt_instances[user] = {}

		if unique_id in self.mt_instances[user]:
			self._logger.error(f"account: {unique_id} already exist in mt_instances, overwrite it")

		self.mt_instances[user][unique_id] = {
				"name" : "",
		        "path": self.terminal_dst,
		        "config": {}, 
		        "expert_csvdata": {},
		        "logs" : {},
		        "history" : {},
		        "positions" : {}, 
		        "running": False,
		        "process": None,
		        "pid": None,
		        "balance": "-",
		        "equity": "-",
		        "margin": "-",
		        "profit": "-"	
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
		await self.start_mt(user, account_id)
		await self.stop_mt(user, account_id)

		# copy indicators and experts on new metatrader app
		if self.files_path != None:
			self._logger.info(f"copy files on new metatrader {unique_id}")
			destination = f"{self.terminal_dst}/{unique_id}/MQL5"
			await self.copy_contents(self.files_path, destination)
		else:
			self._logger.info(f"can not copy files on new metatrader {unique_id}, missing files source path")


		self._logger.info(f"create metatrader {unique_id} complete succesfully")
		return 0

	async def start_mt(self, user: str, account_id: int) -> int:
		"""
		Create the .ini file with metatrader startup parameters
		and .chr files with charts parameters, then launch metatrader 
		and save PID in dictionary mt_instances.
		"""

		unique_id = f"{user}.{account_id}"
		if user not in self.mt_instances or unique_id not in self.mt_instances[user]:
			self._logger.error(f"error on start_mt {unique_id} not configured in mt_instances")
			return -1

		terminalpath = f"{self.terminal_dst}/{unique_id}"
		mtconfig = self.mt_instances[user][unique_id]["config"]

		if mtconfig:
			self.create_mtconfig(terminalpath, mtconfig)
			self.create_mtprofile(terminalpath, mtconfig)

			servers_dat = mtconfig["common"]["servers_dat"]
			# server.dat is file for metatrader to manage connection with different broker ip
			if servers_dat != "":
				self.create_serversdat(servers_dat, f"{terminalpath}/Config")

		# create csv file expert data from array
		datatict = self.mt_instances[user][unique_id]["expert_csvdata"]
		self.createcsv_expertdata(terminalpath, datatict)

		self._logger.info(f"start metatrader {unique_id}")

		mt_path = Path(terminalpath) / "terminal64.exe"
		config_path = Path(terminalpath) / "MQL5" / "Files" / "config.ini"

		try:
			start_process = await asyncio.create_subprocess_exec(
				str(mt_path),
				"/portable",
				f"/config:{config_path}",
				stdout=asyncio.subprocess.DEVNULL,
				stderr=asyncio.subprocess.DEVNULL
			)

			await asyncio.sleep(0.5)

			if start_process.returncode is None:
				pid_mt = start_process.pid
				self.mt_instances[user][unique_id]["process"] = start_process
				self.mt_instances[user][unique_id]["pid"] = pid_mt
				self.mt_instances[user][unique_id]["running"] = True
				self._logger.info(f"running metatrader, pid: {pid_mt}")
			else:
				self._logger.error(f"errore avvio {unique_id} metatrader...")
				return -1
		except Exception as e:
			self._logger.error(f"errore nello start {unique_id} mt : {e}")

		return 0

	async def stop_mt(self, user: str, account_id: int) -> int:
		"""
		Close metatrader instance for a specific account
		and update data in dictionary mt_instances.
		"""

		unique_id = f"{user}.{account_id}"
		if user not in self.mt_instances or unique_id not in self.mt_instances[user]:
			self._logger.warning(f"stop_mt: {unique_id} not found in mt_instances")
			return 0

		instance = self.mt_instances[user][unique_id]
		pid_mt = instance.get("pid")
		process = instance.get("process")

		# Se il processo è attivo come subprocess asyncio
		if process and process.returncode is None:
			process.terminate()
			try:
				await asyncio.wait_for(process.wait(), timeout=4.0)
			except asyncio.TimeoutError:
				process.kill()
				await process.wait()

		# Se process è None (es. dopo riavvio del server) ma pid_mt esiste
		elif pid_mt:
			self._logger.info(f"Terminazione fallback via PID {pid_mt} per {unique_id}...")
			try:
				await asyncio.to_thread(
					subprocess.run,
					["taskkill", "/F", "/PID", str(pid_mt)],
					capture_output=True,
					text=True
				)
			except Exception as e:
				self._logger.warning(f"Avviso terminazione {unique_id} PID {pid_mt}: {e}")

		# update account status
		instance["process"] = None
		instance["pid"] = None
		instance["running"] = False

		self._logger.info(f"Terminale {unique_id} fermato")

		# retrive expert data from csv
		terminalpath = f"{self.terminal_dst}/{unique_id}"
		datatict = self.mt_instances[user][unique_id].setdefault("expert_csvdata", {})
		self.getcsv_expertdata(terminalpath, datatict)

		return 0

	async def delete_mt(self, user: str, account_id: int) -> int:
		"""
		Delete metatrader app for this account and
		clear dictionary mt_instances from this instance only.
		"""

		unique_id = f"{user}.{account_id}"
		await self.stop_mt(user, account_id)

		self._logger.info(f"delete metatrader {unique_id} instance...")
		folder_path = f"{self.terminal_dst}/{unique_id}"

		await self.del_contents(folder_path)

		# clear only this unique_id instance
		if user in self.mt_instances and unique_id in self.mt_instances[user]:
			del self.mt_instances[user][unique_id]

		return 0

	async def del_contents(self, path: str):
		"""
		Delete files from path non-blockingly.
		"""
		try:
			target = Path(path)
			if target.exists():
				await asyncio.to_thread(shutil.rmtree, path, ignore_errors=True)
				self._logger.info(f"contenuto {path} rimosso con successo")
		except Exception as e:
			self._logger.error(f"errore durante la rimozione {path} errore: {e}")

	async def copy_contents(self, source_path: str, target_path: str):
		"""
		Copy files recursively from source to destination non-blockingly.
		"""
		try:
			await asyncio.to_thread(shutil.copytree, source_path, target_path, dirs_exist_ok=True)
			self._logger.info(f"contenuto copiato da {source_path} a {target_path}")
		except Exception as e:
			self._logger.error(f"errore durante la copia: {e}")

	async def clear_instances(
		self,
		instance_ids: list[str] | None = None,
		clear_all: bool = False,
		delete_files: bool = False
	) -> dict:
		"""
		Remove selected MT5 instances (or all instances if clear_all=True) from
		mt_instances and persist the updated state to instances.json.
		Always stops any active/running MT5 processes before removing them.
		Optionally deletes the corresponding instance folders on disk while
		never touching base template directories.
		"""
		PROTECTED_DIR_NAMES = {"MetaTrader 5", "FTMO Global Markets MT5 Terminal"}

		targets: list[tuple[str, str, str]] = []
		seen_uids: set[str] = set()
		not_found: list[str] = []

		if clear_all:
			for user, user_instances in list(self.mt_instances.items()):
				if not isinstance(user_instances, dict):
					continue
				for unique_id in list(user_instances.keys()):
					if unique_id in seen_uids:
						continue
					seen_uids.add(unique_id)
					acc_part = unique_id[len(user) + 1:] if unique_id.startswith(f"{user}.") else unique_id.split(".", 1)[-1]
					targets.append((user, acc_part, unique_id))
		else:
			for raw_id in (instance_ids or []):
				term_str = str(raw_id).strip()
				if not term_str or term_str in seen_uids:
					continue

				matched = None
				for user, user_instances in list(self.mt_instances.items()):
					if not isinstance(user_instances, dict):
						continue
					if term_str in user_instances:
						acc_part = term_str[len(user) + 1:] if term_str.startswith(f"{user}.") else term_str.split(".", 1)[-1]
						matched = (user, acc_part, term_str)
						break

				if matched:
					seen_uids.add(matched[2])
					targets.append(matched)
				else:
					not_found.append(term_str)

		removed_ids: list[str] = []
		stopped_count = 0
		deleted_folders_count = 0

		base_dst = Path(self.terminal_dst).resolve()

		for user, acc_part, unique_id in targets:
			inst = self.mt_instances.get(user, {}).get(unique_id)
			if inst is None:
				continue

			# Always stop running/active MT5 processes before removing state
			if inst.get("running") or inst.get("pid") or inst.get("process"):
				await self.stop_mt(user, acc_part)
				stopped_count += 1

			# Optionally delete only this specific instance folder on disk
			if delete_files:
				is_safe_name = (
					bool(unique_id)
					and unique_id not in PROTECTED_DIR_NAMES
					and "/" not in unique_id
					and "\\" not in unique_id
					and ".." not in unique_id
				)
				if is_safe_name:
					folder_path = Path(self.terminal_dst) / unique_id
					try:
						resolved_folder = folder_path.resolve()
						if resolved_folder.parent == base_dst and folder_path.exists():
							await self.del_contents(str(folder_path))
							deleted_folders_count += 1
					except Exception as e:
						self._logger.error(f"Errore controllo/rimozione cartella {folder_path}: {e}")
				else:
					self._logger.warning(f"Saltata eliminazione cartella per nome non sicuro: {unique_id}")

			if user in self.mt_instances and unique_id in self.mt_instances[user]:
				del self.mt_instances[user][unique_id]
				removed_ids.append(unique_id)

			if user in self.mt_instances and not self.mt_instances[user]:
				del self.mt_instances[user]

		if clear_all:
			self.mt_instances.clear()

		if clear_all or removed_ids:
			self.save_instances()
		self._logger.info(
			f"Pulizia istanze completata: clear_all={clear_all}, delete_files={delete_files}, "
			f"rimosse={len(removed_ids)}, fermate={stopped_count}, cartelle_eliminate={deleted_folders_count}"
		)

		return {
			"removed_ids": removed_ids,
			"removed_count": len(removed_ids),
			"stopped_count": stopped_count,
			"deleted_folders_count": deleted_folders_count,
			"not_found": not_found,
			"clear_all": clear_all,
			"delete_files": delete_files
		}

	def update_instances(self):
		for user in list(self.mt_instances.keys()):
			user_instances = self.mt_instances.get(user)
			if not isinstance(user_instances, dict):
				continue
			for unique_id in list(user_instances.keys()):
				mt_data = self.mt_instances.get(user, {}).get(unique_id)
				if not mt_data:
					continue
				common = mt_data.get("config", {}).get("common", {})
				account = common.get("login")
				password = common.get("password")
				server = common.get("server")

				if not account or not password or not server:
					continue

				if mt_data.get("running") is True:
					term_path = f"{self.terminal_dst}/{unique_id}/terminal64.exe"
					mt_info = self.mt_accountinfo(account, password, server, path=term_path)

					if not mt_info:
						continue

					current_inst = self.mt_instances.get(user, {}).get(unique_id)
					if not current_inst:
						continue

					current_inst["balance"] = mt_info.get("balance", "-")
					current_inst["equity"] = mt_info.get("equity", "-")
					current_inst["margin"] = mt_info.get("margin", "-")
					current_inst["profit"] = mt_info.get("profit", "-")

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

	def load_instances(self):
		"""
		Load mt_instances from json file.
		"""
		filename = "instances.json"

		with open(filename, "r") as file:
			jsondata = json.load(file)

		self._logger.info("start load instance in memory from file")

		for user, instances in jsondata.items():
			if user not in self.mt_instances:
				self.mt_instances[user] = {}

			for instance_uid, instance in instances.items():
				if instance_uid not in self.mt_instances[user]:
					self.mt_instances[user][instance_uid] = instance
				else:
					self._logger.info(f"instanza {instance_uid} relativa all user {user}, gia presente in memoria non la sovvrascrivo")

		self._logger.info("finisch to load instances on memory")

		return

if __name__ == "__main__":
	with open("config.json", "r") as file:
		jsondata = json.load(file)

	async def main():
		manager = MTmanager(terminal_src="C:/Terminal", files_path="C:/TerminalFiles")
		user = "gabriel"
		account = 67209391

		#await manager.create_mt(user, account)
		#manager.set_config(user, account, jsondata)

		manager.load_instances()
		print(manager.mt_instances)

		#await manager.start_mt(user, account)
		#await asyncio.sleep(15)

		#await manager.stop_mt(user, account)
		#await asyncio.sleep(15)

	asyncio.run(main())