[Avviare il progetto fastapi]
	uv run uvicorn main:app --reload

[TODO modifiche da fare]
	1.	il file test.py contiene le func del progetto
		alla start vanno tolti i parametri set_file e config_file
		al loro posto va passato mt_config che è un json o dict, all inizio della start
		deve essere aggiunta la parte di codice per creare il config.ini e il chart profile,
		alla fine della start devono essere aggiunti o modificati i parametri al dict mt_instaces (main.py)

		la create mt deve avere un ulteriore parametro che consiste nel prendere il file server.dat delle 
		metatrader, e a fine funzione aggiungere la nuova mt nel dict mt_instances

	2.	FastApi i template devono essere modificati dall index.html deve essere tolta la tab configuration e about ,
		il logo col num 5 in alto a sinistra deve essere cambiato , dal pulsante nuovo terminale i parametri che sevono essere passati devono diventare gli stessi della func create_mt nel file test.py , quindi user account_id, server_name e il file server.dat , sulle mt create il pulsante start deve aprire un pop up che permette di scrivere il json che deve essere passato alla func start_mt , un template base deve essere precaricato.

	3.	Riorganizzazione del progetto, a parte le func delle api le altre funzioni dovranno essere in una classe o in file di
		utility e importate nel progetto fast api.

	4.	Fare l' api get status che fornisce un immagine dello status di tutte le mt di modo che la licenza win è in scadenza 
		si puo buttare giu tutta la vm e ricrearla con la stessa config di prima senza passare però dati sensibili, da testare la libreria Metatrader5 per prendere i valori di equity balance e log , altrimenti i log stanno nella apposita cartella
