# Calcolo cocktail — bozza

Pagina `/developer/cocktails`, menu Developer e collegamento dalla sua dashboard.
Accesso dev con peso live, pagina e POST `/developer/cocktails/calculate` non
configurabili dalle policy: la bozza non e' ancora rilasciata allo staff.
La destinazione concordata al rilascio e' Strumenti, con allineamento di menu,
ruoli e API secondo le regole del progetto.

## Uso

- Cerca/seleziona una delle quattro ricette: Negroni, Margarita, Americano, Spritz.
- Ricetta per un cocktail, preparazione in italiano e link alla fonte IBA.
- Scegli un numero intero di cocktail (1–100000) per il fabbisogno/spesa, oppure
  calcola le dosi coperte dagli ingredienti disponibili. In quest'ultimo caso
  si prende il minimo dei rapporti disponibilita/dose degli ingredienti inseriti,
  arrotondato per difetto; un ingrediente inserito a zero limita a zero.
- Vuoto significa disponibilita sconosciuta, considerata da acquistare nella
  spesa e assente nel conteggio coperto da tutti gli ingredienti dosati.
- Disponibilita in ml/cl/l, g/kg, pezzi, con conversione nella dimensione corretta;
  virgola o punto decimale, niente separatori delle migliaia. Massimo 6 decimali.
- Per q.b. si puo' specificare la dose manuale per cocktail nell'unita indicata
  (ml o g). Solo allora si puo' inserire la disponibilita e usarla come limite.
  Finche' non dosati, tali ingredienti restano evidenziati come da quantificare:
  il numero di dosi non certifica la copertura di ghiaccio/soda q.b.
- Le guarnizioni dosate sono fette o scorze gia' pronte, non frutti interi.
  Il sale facoltativo del Margarita e' indicato nelle istruzioni.
- Risultato: necessario, disponibile, mancante e avanzo dopo la quantita scelta.
  Nessuna equivalenza peso/volume o resa succo/frutto inventata; nessuno scarto,
  diluizione, arrotondamento a bottiglie/confezioni o gestione giacenze ERP.
- Stampa / Salva PDF usa il browser, con ricetta, fonte e tabella del risultato;
  controlli e navigazione vengono esclusi dal foglio.

## Catalogo e fonti

Ricettario iniziale locale versionato in `config/cocktail_recipes.json`, senza
nuove tabelle dati. Funziona senza chiamate a servizi di ricette. L'aggiunta o
la modifica delle ricette in questa prima bozza avviene nel file; non c'e' CRUD.
Le dosi q.b. non sono trasformate in valori numerici arbitrari.

Fonti verificate il 12/12/2026, dosi e metodi riformulati per la UI:

- https://iba-world.com/iba-cocktail/negroni/
- https://iba-world.com/iba-cocktail/margarita/
- https://iba-world.com/iba-cocktail/americano/
- https://iba-world.com/iba-cocktail/spritz/

Valutata https://www.thecocktaildb.com/api.php: API di base gratuita, chiave 1
per sviluppo/educazione; la documentazione distingue chiave di produzione per
pubblicazione appstore e funzionalita premium. Non integrata in questa bozza:
catalogo locale approvato e dosi numeriche controllate, senza credenziali,
dipendenze o import automatici da terzi.

## Attivazione e verifiche

Aggiornare il codice, eseguire `flask --app app db upgrade` fino alla head
`zl0a1b2c3d4e`, riavviare web. La migrazione inserisce solo la voce menu in modo
idempotente; non aggiorna ricette o giacenze operative. Service worker v35
esclude la pagina dalla cache, anche offline e tra utenti diversi.

Verifiche: `python -m unittest tests.test_cocktails`,
`node tests/test_cocktails.mjs`, `node tests/test_activity_service_worker.mjs`,
sintassi Python/JS, head Alembic e diff check. Test su DB SQLite isolato, nessuna
chiamata di stampa o mutazione di produzione. Verifica visiva nel browser,
resa su dispositivo e stampa fisica restano da eseguire dopo l'attivazione.
