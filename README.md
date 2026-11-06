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


<!-- Windows iso -->
## Create windows iso 
- Una iso windows autoinstallante deve avere tutti quei processi di definizione partizionamento tipo di installazione, configurazione user e password, configurazione rete ecc ecc. in un file xml chiamato autonatted.xml questo file può essere generato attraverso un tool ufficiale windows chiamato:  Windows System Image Manager.
- La iso deve essere aperta come file (basta inserire la chiavetta con la iso e windows dovrebbe automaticamente mostrare i file in esso contenuti) alla radice della cartella dell installazione di windows va copiato il file autonatted.xml generato prima, dentro la cartella sources creare una cartella chiamata $OEM$ nella quale bisogna creare un ulteriore cartella chiamata $1 , tutti i file presenti qua dentro verrano poi copiati dentro C:\ a installazione completata, compresi eventuali script di post install
- Creare la iso con ImgBurn (scaricabile gratuitamente dal web), selezionare create iso from folder, selezionare la sorgente della cartella e la destinazione dove verrà creata la iso... nel riquadro di destra selezionare Advanced > Bootable Disk attivare la spunta make image bootable , in boot image selezionare efisys_noprompt.bin per avvio automatico altrimenti efisys.bin [/efi/.. EFI] oppure etfsboot.com [/boot/.. Legacy] a seconda del tipo di firmware BIOS o UEFI, Platform ID UEFI oppure 80x86 sempre a seconda dell architettura UEFI o Legacy, infine selezionare i sector to load 1 4 o 8 a seconda dell installazione io con win server 2022 ho usato 1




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
   uv run uvicorn main:app 
   ```

<p align="right">(<a href="#mt5_manager">back to top</a>)</p>



<!-- Todo -->
## TODO

- [x] il config json da compilazione automatica da problemi , serve ? lo togliamo ?
> Lorenzo: non riesco a riprodurre il problema, per ora sembra funzionare tutto correttamente
- [x] eliminare il config da expert post avvio
- [x] controllare errori terminale
- [x] se chiudo la mt a mano viene riavviata automaticamente (non deve è la lib mt5 python che la avvia), un worker controlla lo stato dei processi iterando su mt_dict process.returncode is None significa che il processo è attivo altrimenti è chiuso...predisporre la selezione di due opzioni 1 riavvio forzato 2 viene controllato lo stato e la ui viene aggiornata e la mt resta spenta.... nel caso ci sia il riavvio forzato fa la chiamata a mt5 lib per prendere i valori di balance, se invece la mt sta spenta aggiorna la ui il dict mt_instaces, apre tutti i file CSV (path/MQL5/Files/.csv)  e copia il contenuto in mt_instances 
> Lorenzo: i csv vengono salvati alla chiusura da interfaccia e alla chiusura fuori daìl'interfaccia, va bene?
- [x] togliere dalle card delle metatrader l icona server.dat e l icona del PID
- [x] controllare i valori in eccesso su instances.json
- [ ] testare la create_profile e la nuova modifica su inputs degli indicatori (manager.py) 
> Lorenzo: da chiarire cosa significa questo
- [ ] criptare le password della mt ??? (manager.py)
- [x] update del manager per evitare concurrency delle variabili user e account
- [x] get_terminal_positions e get_terminal_history richiamano il manager mentre get_terminal_logs no è da rivedere e rivedere pure la funzione log del manager che chiama inutilmente la lib python metatrader.... la funzione get_terminal_candles è da rivedere si aspetta delle candele che non arriveranno mai è cmq utile info di stato poichè mostra gli expert e gli indicatori attaccati ai grafici, quindi rinominare i nomi e togliere logiche che non servono (telemetry.py / context.py)
- [x] dove si imposta il sottotitolo nella home page ? cmq è TraderHub
- [x] perche nell instances.json sono rimasti i valori di balance ecc servono all app per avviarsi ?
- [x] mt_instances path viene usato da fast api ? altrimenti si puo rimuovere
- [x] serve predisposizione uid lato frontend o basta eventualmente editare i routers per modifiche ?
- [x] fare load instances da main.py lifespan 
- [x] spostare tutto il state.py in worker.py e rinominarlo utility.py
- [x] gestione placehoder vm day left e sanitized_instances (/api/status/terminals)
- [x] rimuovere config json e setting json e test suite
- [x] card terminali se edito il nome dice errore di rete durante il salvataggio del nome
- [x] update_worker_loop cerca nell mt_instances la policy di chiusura (ma non deve esserci li dentro) dare controllata che non venga scritto li dentro



<p align="right">(<a href="#readme-top">back to top</a>)</p>


<!-- CONTACT -->
## Contact

Aiello Gabriel - [Twitter](https://twitter.com/haifisch_92) - devgabriel92@gmail.com

<p align="right">(<a href="#readme-top">back to top</a>)</p>



<!-- MARKDOWN LINKS & IMAGES -->
<!-- https://www.markdownguide.org/basic-syntax/#reference-style-links -->

[Python.com]: https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=white
[Python-url]: https://www.python.org/ 

