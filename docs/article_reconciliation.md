# Articoli assenti da MatrixWS

La pagina Developer > Utility > Articoli non più in gestionale confronta gli articoli attivi dell'app con uno snapshot completo del catalogo MatrixWS. La lettura MatrixWS viene eseguita da Celery e il browser interroga lo stato del task: il web server non resta occupato per tutta la durata del batch. La scansione è in sola lettura: rifiuta risposte vuote, codici duplicati, righe non valide e snapshot molto più piccoli dell'archivio locale. Le scansioni e le azioni successive sono registrate con utente, data, codici e impronta dello snapshot; non vengono conservati payload o credenziali ERP.

Ogni azione richiede uno snapshot di meno di 30 minuti e ricontrolla che l'articolo sorgente sia assente e che la destinazione scelta sia presente in MatrixWS.

La ricerca della destinazione applica il filtro dei codici presenti nello snapshot direttamente alla query del database, prima del limite dei risultati. Le corrispondenze valide non vengono quindi nascoste da molti articoli locali simili ma assenti dal gestionale.
Selezionando una destinazione, il menu dei risultati viene chiuso esplicitamente e resta chiuso finché non si modifica di nuovo la ricerca.

La lista identifica separatamente codice articolo, descrizione e descrizione aggiuntiva. Per ogni riga indica che i dati provengono dall'anagrafica LDApp e che il codice non è stato restituito dal servizio MatrixWS 500004/1 nella scansione indicata. Quindi una riga non è una proposta recuperata da un catalogo esterno: è un articolo tuttora registrato nell'app.

- **Archivia** conserva anagrafica e storico, ma nasconde l'articolo dalle letture ORM ordinarie. Un'importazione MatrixWS che lo ritrova lo riattiva e aggiorna i dati.
- **Fondi** sposta i riferimenti usando la procedura di fusione già adottata dai conflitti d'importazione; descrizione e prezzi del codice di destinazione restano quelli del gestionale. Vincoli o collisioni interrompono l'intera transazione.
- **Cancella definitivamente** mostra prima i riferimenti individuati nel database. Blocca la cancellazione se restano vincoli non nullable senza una gestione sicura; altrimenti scollega riferimenti nullable e lascia agire le regole di cascata del database. L'audit della cancellazione resta conservato.

La migrazione `zm1a2b3c4d5e` aggiunge i campi di archivio, le tabelle di scansione/audit e la voce Utility nel menu Developer. Prima di usare la funzione occorre applicare `flask db upgrade` e aggiornare/riavviare web e Celery worker. Questa implementazione non avvia scansioni o modifiche sui dati di produzione.
