import json 
import configparser


with open("config.json", "r") as file:
	data = json.load(file)

print(data)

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

with open("config.ini", "w") as configfile:
	config.write(configfile)


