# Ordini festività

La bacheca `/holiday-orders/board` gestisce più ordini distinti per lo stesso cliente. Titolo, cliente e festività identificano il lavoro; ogni scheda conserva i propri prototipi, proposte e avanzamenti. Cliente e recapito sono attualmente campi testuali.

## Prototipi e proposte

1. Creare e salvare la scheda ordine.
2. Aprire «Nuovo prototipo / proposta», indicare il numero totale delle confezioni e il budget per confezione. Per esempio: 50 confezioni da 70 euro.
3. Definire una o più composizioni: nome, numero di confezioni, prodotti e quantità per singola confezione. Codice prodotto facoltativo; descrizione obbligatoria per le righe inserite.
4. Salvare la versione. «Crea nuova versione da questa» consente di cambiare numero, budget e prodotti mantenendo lo storico.
5. Quando il cliente approva una proposta, usare «Registra approvazione cliente». Il prototipo non è approvabile: deve diventare una proposta. L'operatore registra l'approvazione ricevuta; non viene inviato un messaggio al cliente.

Le versioni salvate non vengono riscritte. L'approvazione sostituisce la precedente versione approvata e supera le altre bozze; solo la proposta approvata alimenta la preparazione e il fabbisogno.

## Mancanze e variazioni

Da un ordine approvato si crea una variazione. Le composizioni della nuova versione coprono soltanto le confezioni non ancora preparate. Il numero totale indicato resta quello dell'ordine, comprese le confezioni già preparate.

Esempio: 50 ordinate, 30 preparate e 10 consegnate. Una variazione può dividere le 20 residue in 10 confezioni originali e 10 con un prodotto sostitutivo. I prodotti utilizzati nelle prime 30 restano nel fabbisogno storico. Dopo l'approvazione, il fabbisogno residuo segue le due nuove composizioni.

Se nel frattempo la preparazione avanza, una bozza costruita sulle vecchie quantità residue non è approvabile: occorre crearne una nuova con le quantità aggiornate. Una bozza non modifica l'ordine approvato.

Il riepilogo prodotti distingue totale dell'ordine, quantità nelle confezioni già preparate e quantità per le confezioni residue. È un fabbisogno calcolato, non una disponibilità di magazzino. Questa fase non confronta automaticamente le giacenze, non effettua prenotazioni o scarichi e non crea ordini fornitore. I prodotti sono inseriti nelle composizioni manualmente.

## Preparazione e consegna

«Aggiungi preparate» incrementa la composizione selezionata della proposta approvata. «Aggiungi consegnate» incrementa il totale consegnato. I progressivi sono visibili anche sulla scheda in bacheca: ad esempio «Preparate 30 di 50», «Consegnate 10 di 50».

La preparazione non può superare la quantità prevista per la composizione; la consegna non può superare le confezioni preparate. Gli incrementi vengono registrati in `holiday_order_progress`. Questa fase espone incrementi positivi; una UI di rettifica degli avanzamenti non è ancora prevista.

Le colonne della bacheca restano spostabili manualmente; l'approvazione o gli incrementi non cambiano automaticamente la colonna. Le schede archiviate devono essere ripristinate prima di aggiungere versioni o avanzamenti.

## Colonne e sezioni della scheda

«Configura colonne» permette di creare, rinominare, riordinare ed eliminare colonne vuote. Le cancellazioni vengono applicate solo con «Salva colonne». Una colonna con ordini, anche archiviati, non è eliminabile; deve restare almeno una colonna. Le modifiche concorrenti della configurazione vengono rilevate prima del salvataggio.

La migrazione `z7c8d9e0f1a2` aggiunge «In definizione» come prima colonna e «Annullati» come ultima colonna finale, conservando le colonne e gli ordini precedenti. Se una di queste colonne era già stata aggiunta manualmente, non viene duplicata. Gli ordini si spostano nelle colonne con i comandi già presenti; lo spostamento in «Annullati» non cancella la scheda o lo storico.

Le schede hanno cinque sezioni: In attesa di prodotti, Completati, In lavorazione, Fatturazione e Consegna. I pulsanti all'interno della scheda aprono l'editor formattato condiviso con la bacheca fornitori. Applicare il testo, poi salvare la scheda. Le sezioni con informazioni mostrano un badge in bacheca con anteprima su hover/focus/tocco; i testi sono inclusi nella ricerca. Svuotare e salvare una sezione rimuove il relativo badge.

Queste sezioni contengono informazioni inserite dall'operatore; non aggiornano automaticamente contatori, fatture, disponibilità o stati delle colonne. Una proposta o un avanzamento non si possono salvare mentre ci sono modifiche alle sezioni non ancora salvate nella scheda.

## Implementazione e attivazione

- `HolidayOrderProposal`: versione con quantità totale, budget decimale, composizioni JSON, stato, base già preparata e preparate per composizione.
- `HolidayOrderCard.delivered_count`: progressivo consegne.
- `tools/holiday_orders.py`: validazioni, approvazione, progressivi e fabbisogno.
- `POST /holiday-orders/api/board/cards/<id>/workflow`: `proposal`, `approve`, `progress`. Accesso office, revisione obbligatoria e lock sulla scheda per serializzare le operazioni.
- Migrazione `z6b7c8d9e0f1` dopo `z5a6b7c8d9e0`. Aggiornare il codice, eseguire `flask db upgrade`, riavviare web. Gli ordini preesistenti restano presenti con consegnate zero e senza proposte.
- Verifiche: `python -B -m unittest discover -s tests -p test_holiday_orders.py` e `node tests/test_holiday_workflow.mjs`.
- Per colonne e sezioni: `node tests/test_holiday_columns.mjs` e `node tests/test_holiday_sections.mjs`. Attivazione dell'estensione con `flask db upgrade` fino a `z7c8d9e0f1a2` e riavvio web. Il downgrade di questa estensione elimina le sezioni ma conserva le colonne aggiunte, per non perdere ordini o personalizzazioni.
