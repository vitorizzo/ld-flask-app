# Cronologia delle tre bacheche

Dal 4 dicembre 2026 il pulsante **Cronologia** è nel footer della scheda, vicino alle azioni di chiusura e salvataggio, nelle bacheche Fornitori, Ordini clienti (`/kiosk`) e Pacchi aziendali. Fornitori conserva il registro `SupplierCardEvent` già introdotto; le altre due bacheche usano `BoardCardEvent`, separato per ambito `customer` e `holiday`.

La modale mostra operatore, data/ora Europe/Rome, azione e dettagli prima/dopo, dal più recente, 50 eventi per pagina. Si apre dopo la chiusura della scheda e torna alla stessa scheda senza resettarne i dati non salvati. Lo storico proposte dei pacchi resta una funzione distinta. Le richieste obsolete vengono scartate, gli errori consentono il retry e testi/nomi sono sottoposti a escaping.

## Ordini clienti

La bacheca legge `SlackOrder`, non la sola riga della Plancia. `tools/customer_order_history.py`, registrato importando `SlackProcessor`, osserva insert/update/delete ORM su `SlackOrder` e le aggiunte di note/testo/allegati in `SlackOrderEvent`. La registrazione avviene sulla stessa connessione e nella stessa transazione dell'operazione; un rollback annulla anche la cronologia. Copre i percorsi applicativi che scrivono queste entità: Kiosk, Plancia, ordini Horeca, PWA e integrazione Slack. Le scritture SQL dirette esterne all'ORM non sono intercettate.

Si conservano cliente/associazione, giro, testo, stato (codice e nome), consegna, documento, anomalie, chiusura/evasione e metadati dei materiali. Le copie di eventi già rappresentati da un cambio di campi non vengono aggiunte come seconda voce equivalente. URL privati Slack, token e IP non vengono copiati dal payload degli eventi. Nessun binario viene duplicato. Operatori LDApp: ID e nome fotografati; Slack: ID effettivo dell'autore dell'evento, se disponibile, altrimenti `Integrazione Slack`. Per le modifiche messaggio viene usato `edited.user`, non il precedente autore del testo. Le operazioni senza richiesta web sono indicate come `Sistema`; nessuna attribuzione inventata.

Per una scheda raggruppata, Cronologia comprende tutti gli ordini del gruppo, identificati nella lista. GET `/kiosk/api/order-history?ids=1,2&page=1`: policy `staff`, massimo 100 ID per richiesta, validazione completa e 404 per ID sconosciuti. Anche la cronologia di un ordine eliminato rimane consultabile per ID; non è introdotta una lista UI degli eliminati.

## Pacchi aziendali

`routes/holiday_orders.py` registra salvataggi dei contenuti delle sezioni e dei dati generali, associazione cliente, colonna e configurazione colonna, archivio/ripristino, destinazioni, proposte e composizioni, approvazioni, quantità/tipi di pacco, preparazione/consegna e disponibilità/sostituzioni prodotto. Gli snapshot prima/dopo sono copie indipendenti, senza mutare i dati operativi. I comandi di workflow conservano i lock e le revisioni esistenti.

Il dispatch distingue **Destinazione inserita in Plancia** dalla successiva **Consegna pubblicata in Bacheca**. Se Slack fallisce dopo il collegamento in Plancia, viene registrato soltanto il passaggio realmente salvato; la pubblicazione riuscita aggiunge il secondo evento. I retry di destinazioni già pubblicate non aggiungono eventi.

GET `/holiday-orders/api/board/cards/<id>/history?page=1`: policy `office`. Non vengono ricostruite azioni antecedenti all'attivazione, né trasformato il vecchio storico proposte in un audit di operatori ignoti. `BoardCardEvent` non ha cascade dalla scheda o dall'account: mantiene titolo, ID storico e autore.

## Attivazione e verifiche

Aggiornare il codice e applicare `flask --app app db upgrade` fino a `ze3f4a5b6c7d`, successiva a `zd2e3f4a5b6c`. La migrazione usa `supplier_migration_compat`: creazione nuova, riuso con validazione di tabelle create da `create_all`, indice e nessun backfill ambiguo. Il downgrade elimina il nuovo registro. Nessuna nuova dipendenza.

Riavviare web e worker che gestiscono gli ordini/Slack dopo l'upgrade. Non eseguiti deploy, migrazioni operative o messaggi Slack reali durante l'implementazione. Asset nuovi `history2`; il service worker v31 esclude entrambe le API di cronologia dalla cache, anche offline, senza forzare reload o attivazioni durante l'uso.

Verifiche: 127 test Python fornitori/pacchi/Kiosk/allegati/cronologia; 18 suite Node, incluse le 13 festività, viewer condiviso, modali clienti, regressioni cronologia e ricerca fornitori, cache PWA. Controllati actor, diff, rollback/no-op, retention dopo eliminazione, gruppi/paginazione/permessi, dispatch fallito/riuscito/idempotente, migrazione nuovo/create_all/repeat/incompatibile/offline/downgrade. AST/Jinja, singola head Alembic e log `board_card_history.log`/`main.log` verificati. QA visiva browser/dispositivo non eseguita.
