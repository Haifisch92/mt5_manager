[Avviare il progetto fastapi]
	uv run uvicorn main:app --reload

[TODO modifiche da fare]


	2.	FastApi i template devono essere modificati dall index.html deve essere tolta la tab configuration e about ,
		il logo col num 5 in alto a sinistra deve essere cambiato , dal pulsante nuovo terminale i parametri che sevono essere passati devono diventare gli stessi della func create_mt nel file test.py , quindi user account_id, server_name e il file server.dat , sulle mt create il pulsante start deve aprire un pop up che permette di scrivere il json che deve essere passato alla func start_mt , un template base deve essere precaricato.

	3.	Riorganizzazione del progetto, a parte le func delle api le altre funzioni dovranno essere in una classe o in file di
		utility e importate nel progetto fast api.

	4.	Fare l' api get status che fornisce un immagine dello status di tutte le mt di modo che la licenza win è in scadenza 
		si puo buttare giu tutta la vm e ricrearla con la stessa config di prima senza passare però dati sensibili, da testare la libreria Metatrader5 per prendere i valori di equity balance e log , altrimenti i log stanno nella apposita cartella



<a id="readme-top"></a>

<!-- PROJECT LOGO -->
<br />
<div align="center">
  <h3 align="center">MT5 MANAGER</h3>
  <p align="center">Metatrader REST API manager</p>
</div>



<!-- TABLE OF CONTENTS -->
<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#roadmap">TODO</a></li>
    <li><a href="#contact">Contact</a></li>
  </ol>
</details>



<!-- ABOUT THE PROJECT -->
## About The Project

MetaTrader 5 Multi-Instance FastAPI Manager
A lightweight REST API built with FastAPI to automate, control, and monitor multiple MetaTrader 5 terminals on Windows Virtual Machines.
Key Features:
-	Multi-Instance Control: Launch and manage up to 20 MT5 platforms simultaneously per Windows VM.
-	Automated Setup: Start terminals pre-configured with specific charts, custom indicators, and Expert Advisors (EAs).
-	Live Telemetry: Monitor real-time account data across all instances, including Balance, Equity, and Floating Profit/Loss.
-	History Tracking: Retrieve complete trade history and past positions per platform via standard JSON endpoints.
-	High Performance: Asynchronous FastAPI backend, offering low latency and easy integration with external dashboards or bots.

An all-in-one REST gateway designed to streamline MT5 fleet deployment and centralize multi-account trading metrics
<p align="right">(<a href="#readme-top">back to top</a>)</p>



### Built With

* [![Python][Python.com]][Python-url]

<p align="right">(<a href="#readme-top">back to top</a>)</p>



<!-- GETTING STARTED -->

## Getting Started

This is an example of how you may give instructions on setting up your project locally.
To get a local copy up and running follow these simple example steps.

### Prerequisites

This project use uv packets manager, install with curl
   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
or with wget
   ```sh
   wget -qO- https://astral.sh/uv/install.sh | sh
   ```

### Installation

_Once uv is installed on your computer, it will handle the dependencies and the virtual environment automatically._

1. Clone the repo
   ```sh
   git clone https://github.com/Haifisch92/console-trader.git
   ```
2. Start project and create virtual environment
   ```sh
   uv run uvicorn main:app --reload
   ```

<p align="right">(<a href="#mt5_manager">back to top</a>)</p>



<!-- Todo -->
## TODO

- [ ] schedulare un worker che faccia l update dei dati delle MT (FastApi - main.py)
- [ ] get dei log storico posizioni, posizioni aperte e storico candele (FastApi - main.py)
- [ ] status vm o backup , deve cancellare le password dal dizionario e aggiungere i vm day left (FastApi - main.py)
- [ ] pagina per gestire il riavvio tramite backup chiedendo nuovamente le password delle istanze (FastApi -main.py)
- [ ] da edit config non si devono vedere le password (FastApi - main.py)
- [ ] pagina web di log del manager ??? (FastApi - main.py)
- [ ] create e start vm in backgroud così non blocca il sito ??? (FastApi - main.py)


- [ ] testare la create_profile e la nuova modifica su inputs degli indicatori (manager.py)
- [ ] ultimare la funzione per prendere lo storico dati e i log context.py)
- [ ] fare una funzione per salvare in mt_instances lo storico candele relative ai grafici della mt (context.py)
- [ ] sistemare il logging (context.py)
- [ ] criptare le password della mt ??? (manager.py)


<p align="right">(<a href="#readme-top">back to top</a>)</p>


<!-- CONTACT -->
## Contact

Aiello Gabriel - [Twitter](https://twitter.com/haifisch_92) - devgabriel92@gmail.com

<p align="right">(<a href="#readme-top">back to top</a>)</p>



<!-- MARKDOWN LINKS & IMAGES -->
<!-- https://www.markdownguide.org/basic-syntax/#reference-style-links -->

[Python.com]: https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=white
[Python-url]: https://www.python.org/ 

