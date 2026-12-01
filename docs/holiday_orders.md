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

Il riepilogo prodotti distingue totale dell'ordine, quantità nelle confezioni già preparate e quantità per le confezioni residue. Le disponibilità per l'ordine sono confermate dall'operatore, senza confronto automatico con le giacenze, prenotazioni, scarichi o creazione di ordini fornitore. I prodotti sono inseriti nelle composizioni manualmente.

## Disponibilità, mancanze e sostituzioni per pezzi

Alla prima approvazione i prodotti residui risultano «Da verificare». «Tutti i prodotti presenti» conferma in una volta le quantità residue, preservando le sostituzioni già registrate. Per gestire una mancanza, aprire il prodotto e registrare i pezzi che passano da uno stato all'altro: Disponibili, Da ordinare, In arrivo, Arrivati, Da sostituire, Sostituito con. È possibile anche riportare una quantità a Da verificare per rettificare una dichiarazione.

Per «Sostituito con» indicare descrizione del prodotto alternativo, codice facoltativo e numero di pezzi. Questo stato conferma che i pezzi alternativi sono fisicamente presenti, in sostituzione di altrettanti pezzi originali. Se il sostitutivo non è ancora disponibile, lasciare i pezzi in Da sostituire o In arrivo.

Esempio: servono 30 torroni gianduia. Registrare 5 Disponibili e 25 Da ordinare; spostare 20 da Da ordinare a In arrivo e 5 a Da sostituire. All'arrivo, passare 10 da In arrivo ad Arrivati e 10 a Sostituito con torrone al caffè. Passare i 5 Da sostituire a Sostituito con torrone bianco. Tutti i 30 pezzi sono coperti e il badge In attesa di prodotti scompare automaticamente.

Gli spostamenti conservano le quantità, sono serializzati dalla revisione della scheda e hanno uno storico con data e quantità. La preparazione richiede pezzi pronti sufficienti per la composizione selezionata: li consuma nella contabilità dell'ordine, conservando anche quali sostituzioni sono state impiegate. I contatori di preparazione non avanzano confermando la sola disponibilità. Le proposte approvate non vengono riscritte da questi passaggi operativi.

«Registra passaggio dei pezzi» mostra l'esito accanto al prodotto. Se ci sono modifiche alla scheda da salvare, dati mancanti o un errore del server, il messaggio viene portato in vista e i valori inseriti restano disponibili per riprovare. Dopo il salvataggio il prodotto rimane aperto con le quantità aggiornate. Per i pezzi già Da ordinare viene suggerito In arrivo; per quelli In arrivo viene suggerito Arrivati. È possibile scegliere un altro stato, purché diverso dalla sorgente.

Un'approvazione successiva riallinea le disponibilità al nuovo fabbisogno residuo: le eccedenze vengono rilasciate prima dagli stati pendenti, poi dai prodotti pronti non impiegati; gli aumenti richiedono una nuova verifica. Le confezioni già preparate e le sostituzioni usate restano nello storico.

## Destinazioni suddivise per pacchi

La precedente data generica è sostituita nell'editor da righe Consegne e ritiri. Ogni riga specifica numero pacchi, data consegna richiesta (anche da definire), luogo e modalità Consegna o Ritiro. Esempio: 20 ritirati in magazzino, 20 consegnati alla sede centrale, 20 alla succursale, con date distinte. Salvare le destinazioni con «Salva ordine».

Le destinazioni possono essere parziali durante la definizione dell'ordine; la scheda indica quanti pacchi restano da destinare. Non possono superare il numero dell'ordine conosciuto. Una nuova proposta che riduce il totale non è approvabile finché le destinazioni non sono state adeguate.

## Preparazione e consegna

«Aggiungi preparate» incrementa la composizione selezionata della proposta approvata. «Registra consegna» e «Registra ritiro» aggiornano la destinazione selezionata e il totale dell'ordine. I progressivi sono visibili anche sulla scheda in bacheca: ad esempio «Preparate 30 di 50», «Consegnate 10 di 50»; il totale consegnato include i ritiri.

La preparazione non può superare la quantità prevista per la composizione o i prodotti pronti. La consegna non può superare le confezioni preparate né quelle assegnate alla destinazione. Gli incrementi vengono registrati in `holiday_order_progress`, con riferimento alla destinazione per le consegne. Luogo, data e modalità di una destinazione con consegne registrate vengono conservati: per il residuo si possono aggiungere altre destinazioni. Questa fase espone incrementi positivi; una UI di rettifica degli avanzamenti non è ancora prevista.

Le colonne della bacheca restano spostabili manualmente; l'approvazione o gli incrementi non cambiano automaticamente la colonna. Le schede archiviate devono essere ripristinate prima di aggiungere versioni o avanzamenti.

## Colonne e sezioni della scheda

«Configura colonne» permette di creare, rinominare, riordinare ed eliminare colonne vuote. Le cancellazioni vengono applicate solo con «Salva colonne». Una colonna con ordini, anche archiviati, non è eliminabile; deve restare almeno una colonna. Le modifiche concorrenti della configurazione vengono rilevate prima del salvataggio.

La migrazione `z7c8d9e0f1a2` aggiunge «In definizione» come prima colonna e «Annullati» come ultima colonna finale, conservando le colonne e gli ordini precedenti. Se una di queste colonne era già stata aggiunta manualmente, non viene duplicata. Gli ordini si spostano nelle colonne con i comandi già presenti; lo spostamento in «Annullati» non cancella la scheda o lo storico.

Le schede hanno cinque sezioni: In attesa di prodotti, Completati, In lavorazione, Fatturazione e Consegna. I pulsanti all'interno della scheda aprono l'editor formattato condiviso con la bacheca fornitori. Applicare il testo, poi salvare la scheda. Le sezioni con informazioni mostrano un badge in bacheca con anteprima su hover/focus/tocco; i testi sono inclusi nella ricerca. Il badge In attesa di prodotti è calcolato sulle mancanze del fabbisogno approvato: compare anche per i pezzi non verificati e scompare quando le quantità sono coperte. Le note manuali della sezione vengono conservate anche quando il badge scompare.

Le note delle sezioni non aggiornano contatori, fatture o stati delle colonne. Il badge automatico delle mancanze usa un codice stabile di categoria, indipendente dal nome visualizzato. Le azioni del workflow richiedono di salvare prima eventuali modifiche a sezioni, destinazioni o dati della scheda.

## Implementazione e attivazione

- `HolidayOrderProposal`: versione con quantità totale, budget decimale, composizioni JSON, stato, base già preparata e preparate per composizione.
- `HolidayOrderCard.delivered_count`: progressivo consegne.
- `tools/holiday_orders.py`: validazioni, approvazione, progressivi e fabbisogno.
- `POST /holiday-orders/api/board/cards/<id>/workflow`: `proposal`, `approve`, `progress`. Accesso office, revisione obbligatoria e lock sulla scheda per serializzare le operazioni.
- Migrazione `z6b7c8d9e0f1` dopo `z5a6b7c8d9e0`. Aggiornare il codice, eseguire `flask db upgrade`, riavviare web. Gli ordini preesistenti restano presenti con consegnate zero e senza proposte.
- Verifiche: `python -B -m unittest discover -s tests -p test_holiday_orders.py` e `node tests/test_holiday_workflow.mjs`.
- Per colonne e sezioni: `node tests/test_holiday_columns.mjs` e `node tests/test_holiday_sections.mjs`. Attivazione dell'estensione con `flask db upgrade` fino a `z7c8d9e0f1a2` e riavvio web. Il downgrade di questa estensione elimina le sezioni ma conserva le colonne aggiunte, per non perdere ordini o personalizzazioni.
- `tools/holiday_fulfillment.py`: destinazioni, passaggi di pezzi, conferma disponibilità, consumo nelle confezioni e riallineamento dopo variazione. `static/js/holiday_fulfillment.js` espone editor destinazioni, schede prodotti e comandi operativi.
- Azioni workflow aggiunte: `supply` e `confirm_supplies`; per `progress` di consegna è obbligatorio `delivery_id`. Modelli `HolidayOrderDelivery`, `HolidayOrderSupply`, `HolidayOrderSupplyEvent`.
- Attivazione corrente: `flask db upgrade` fino a `z8d9e0f1a2b3` e riavvio web. La migrazione preserva contatori e date precedenti: le consegne pregresse diventano una destinazione «Da definire (consegne pregresse)», compilabile una volta; una vecchia data senza consegne resta visibile finché viene associata a quantità e luogo. Non viene inventata una disponibilità per i prodotti residui: l'operatore deve verificarli.
- Test aggiuntivo UI: `node tests/test_holiday_fulfillment.mjs`. Il downgrade rimuove le nuove allocazioni e il loro storico, mantenendo i dati dei precedenti contatori e della data legacy.
