import subprocess
import shutil
import asyncio
import logging
from pathlib import Path
import json
import base64
import time
import contextvars
from context import MTcontext

# ContextVars to ensure concurrent async tasks don't overwrite each other's user and account
_var_user = contextvars.ContextVar("manager_user", default=None)
_var_account = contextvars.ContextVar("manager_account", default=None)


class MTmanager(MTcontext):
	mt_instances = {}

	def __init__(self, terminal_src: str, terminal_dst: str | None = None,
		expert_path: str | None = None, indicator_path: str | None = None):

		# metatrader directory app source file and destination copy
		# for starting project
		self.terminal_src = terminal_src
		self.terminal_dst = terminal_dst if terminal_dst is not None else terminal_src
		self.expert_path = expert_path
		self.indicator_path = indicator_path

		self._user = None
		self._account_id = None

		super().__init__()

	@property
	def user(self) -> str | None:
		ctx_val = _var_user.get()
		return ctx_val if ctx_val is not None else self._user

	@user.setter
	def user(self, user: str):
		self._user = user
		_var_user.set(user)

		if user not in self.mt_instances:
			self._logger.info(f"create user {user}")
			self.mt_instances[user] = {}

		self._logger = logging.getLogger(f"MTmanager.{user}")

		if not self._logger.handlers:
			file_handler = logging.FileHandler("manager.log")
			file_handler.setFormatter(
				logging.Formatter('%(asctime)s [%(name)s] %(levelname)s : %(message)s')
			)
			self._logger.addHandler(file_handler)
			self._logger.setLevel(logging.DEBUG)

	@property
	def account(self):
		ctx_val = _var_account.get()
		return ctx_val if ctx_val is not None else self._account_id

	@account.setter
	def account(self, account_id: int):
		self._account_id = account_id
		_var_account.set(account_id)

	def _resolve_context(self, user: str | None = None, account_id: int | str | None = None):
		"""Resolve user and account from direct arguments or current context."""
		u = user if user is not None else self.user
		a = account_id if account_id is not None else self.account
		return u, a

	def set_config(self, config_data: dict) -> int:
		"""
		Add metatrader configuration to the mt_instances dictionary,
		including login parameters, required charts, expert advisor
		and indicator.
		"""
		u = self.user
		a = self.account
		if u is None or a is None:
			self._logger.error("error on set config user and account must be set before set metatrader config")
			return -1

		unique_id = f"{u}.{a}"

		if u not in self.mt_instances:
			self.mt_instances[u] = {}
		if unique_id not in self.mt_instances[u]:
			self.mt_instances[u][unique_id] = {
				"path": self.terminal_dst,
				"config": {},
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

		self.mt_instances[u][unique_id]["config"] = config_data
		self._logger.info(f"config for {unique_id} set correctly")

		return 0

	async def create_mt(self, broker_name: str | None = None) -> int:
		"""
		Create a metatrader instance for a specific account by copying it 
		from the standard metatrader folder. Launches it in portable mode
		to keep all files in the same directory.
		"""
		u = self.user
		a = self.account
		if u is None or a is None:
			self._logger.error("error on create_mt user and account must be set before create metatrader")
			return -1

		if u not in self.mt_instances:
			self.mt_instances[u] = {}

		unique_id = f"{u}.{a}"

		if unique_id in self.mt_instances[u]:
			self._logger.warning(f"account {unique_id} already exists in mt_instances, updating...")

		self.mt_instances[u][unique_id] = {
			"path": self.terminal_dst,
			"config": self.mt_instances[u].get(unique_id, {}).get("config", {}),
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
		if self.expert_path is not None:
			self._logger.info(f"copy experts on new metatrader {unique_id}")
			destination = f"{self.terminal_dst}/{unique_id}/MQL5/Experts"
			await self.copy_contents(self.expert_path, destination)
		else:
			self._logger.info(f"can not copy experts on new metatrader {unique_id}, missing experts source path")

		if self.indicator_path is not None:
			self._logger.info(f"copy indicators on new metatrader {unique_id}")
			destination = f"{self.terminal_dst}/{unique_id}/MQL5/Indicators"
			await self.copy_contents(self.indicator_path, destination)
		else:
			self._logger.info(f"can not copy indicators on new metatrader {unique_id}, missing indicators source path")

		self._logger.info(f"create metatrader {unique_id} complete successfully")
		return 0

	async def start_mt(self) -> int:
		"""
		Create the .ini file with metatrader startup parameters
		and .chr files with charts parameters, then launch metatrader 
		and save PID in dictionary mt_instances.
		"""
		u = self.user
		a = self.account
		if u is None or a is None:
			self._logger.error("error on start_mt user and account must be set before start metatrader")
			return -1

		unique_id = f"{u}.{a}"
		if u not in self.mt_instances or unique_id not in self.mt_instances[u]:
			self._logger.error(f"error on start_mt {unique_id} not configured in mt_instances")
			return -1

		terminalpath = f"{self.terminal_dst}/{unique_id}"
		mtconfig = self.mt_instances[u][unique_id].get("config", {})

		if mtconfig:
			self.create_mtconfig(terminalpath, mtconfig)
			self.create_mtprofile(terminalpath, mtconfig)

			servers_dat = mtconfig.get("common", {}).get("servers_dat", "")
			if servers_dat:
				self.create_serversdat(servers_dat, f"{terminalpath}/Config")

		self._logger.info(f"start metatrader {unique_id}")

		mt_path = Path(terminalpath) / "terminal64.exe"
		config_path = Path(terminalpath) / "config.ini"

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
				self.mt_instances[u][unique_id]["process"] = start_process
				self.mt_instances[u][unique_id]["pid"] = pid_mt
				self.mt_instances[u][unique_id]["running"] = True
				self._logger.info(f"running metatrader, pid: {pid_mt}")
			else:
				self._logger.error("errore avvio metatrader...")
				return -1
		except Exception as e:
			self._logger.error(f"errore nello start mt : {e}")
			return -1
		"""
		if mtconfig:
			await asyncio.sleep(0.5)
			try:
				target = Path(f"{terminalpath}/config.ini")
				if target.is_file():
					await asyncio.to_thread(target.unlink)
					self._logger.info("config.ini eliminato correttamente")
			except Exception as e:
				self._logger.error(f"errore nell eliminare il config.ini : {e}")
		"""
		return 0

	async def stop_mt(self) -> int:
		"""
		Close metatrader instance for a specific account
		and update data in dictionary mt_instances.
		"""
		u = self.user
		a = self.account
		if u is None or a is None:
			self._logger.error("error on stop_mt user and account must be set before stop metatrader")
			return -1

		unique_id = f"{u}.{a}"
		if u not in self.mt_instances or unique_id not in self.mt_instances[u]:
			self._logger.warning(f"stop_mt: {unique_id} not found in mt_instances")
			return 0

		inst = self.mt_instances[u][unique_id]
		pid_mt = inst.get("pid")
		process = inst.get("process")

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
				self._logger.warning(f"Avviso terminazione PID {pid_mt}: {e}")

		# update account status
		inst["process"] = None
		inst["pid"] = None
		inst["running"] = False
		self._logger.info(f"Terminale {unique_id} fermato")

		return 0

	async def delete_mt(self) -> int:
		"""
		Delete metatrader app for this account and
		clear dictionary mt_instances from this instance only.
		"""
		u = self.user
		a = self.account
		if u is None or a is None:
			self._logger.error("error on delete_mt user and account must be set before delete metatrader")
			return -1

		unique_id = f"{u}.{a}"
		await self.stop_mt()

		self._logger.info(f"delete metatrader {unique_id} instance...")
		folder_path = f"{self.terminal_dst}/{unique_id}"

		await self.del_contents(folder_path)

		# clear only this unique_id instance
		if u in self.mt_instances and unique_id in self.mt_instances[u]:
			del self.mt_instances[u][unique_id]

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

	def update_instances(self):
		for user in list(self.mt_instances.keys()):
			for unique_id in list(self.mt_instances[user].keys()):
				mt_data = self.mt_instances[user][unique_id]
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

					self.mt_instances[user][unique_id]["balance"] = mt_info.get("balance", "-")
					self.mt_instances[user][unique_id]["equity"] = mt_info.get("equity", "-")
					self.mt_instances[user][unique_id]["margin"] = mt_info.get("margin", "-")
					self.mt_instances[user][unique_id]["profit"] = mt_info.get("profit", "-")


if __name__ == "__main__":
	with open("config.json", "r") as file:
		data = json.load(file)

	async def main():
		manager = MTmanager(terminal_src="C:/Terminal", expert_path="C:/TerminalExperts", indicator_path="C:/TerminalIndicators")
		manager.user = "gabriel"
		manager.account = 37411221
		await manager.create_mt()
		manager.set_config(data)

		await manager.start_mt()
		await asyncio.sleep(15)

		await manager.stop_mt()
		await asyncio.sleep(15)

	asyncio.run(main())