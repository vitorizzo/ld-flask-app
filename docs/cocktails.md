# Calcolo cocktail — bozza

## Foto del cocktail (2026-12-15)

La scheda mostra la foto indicativa fornita da TheCocktailDB, con testo alternativo
e attribuzione distinta dalla fonte della ricetta (le dosi IBA restano IBA).
Le nuove importazioni conservano `image_url` dal campo `strDrinkThumb` nel JSON
archiviato. Per le ricette gia' salvate prive di immagine si effettua un lookup
per ID; per le quattro iniziali una ricerca per nome esatto (Spritz ammette anche
il nome Aperol Spritz). Non si sceglie una foto da una corrispondenza parziale.

GET `/developer/cocktails/photo?recipe_id=...`, con gli stessi guard dev e no-store,
restituisce solo metadata da un cocktail presente in archivio. Questa lettura
non scrive dati e non cambia ricette/dosi. Le immagini sono riferimenti HTTPS al
percorso `/images/media/drink/` del provider; URL esterni e schemi diversi sono
rifiutati. Non vengono scaricati binari sul server. L'immagine viene caricata dal
browser senza Referer ed e' inclusa nella stampa, con dimensione massima di 40 mm.

Client con stato caricamento, cache metadata per pagina, abort/generazione per
cambi di selezione e fallback per foto assente, errore immagine o servizio offline.
Le ricette e i calcoli restano disponibili anche senza foto. Asset cocktails3;
nessuna nuova migrazione o dipendenza, basta aggiornare codice e riavviare web.
Test Python su normalizzazione/URL e recupero di foto locali/archiviate/nuove,
permessi e assenza di match; test Node su load/error, alt, cache e risposte obsolete.
Resa visiva e stampa fisica da verificare su dispositivo dopo attivazione.

Pagina `/developer/cocktails`, menu Developer e collegamento dalla sua dashboard.
Accesso dev con peso live, pagina e POST `/developer/cocktails/calculate` non
configurabili dalle policy: la bozza non e' ancora rilasciata allo staff.
La destinazione concordata al rilascio e' Strumenti, con allineamento di menu,
ruoli e API secondo le regole del progetto.

## Uso

- Cerca/seleziona una delle ricette in archivio. Il catalogo iniziale comprende
  Negroni, Margarita, Americano, Spritz. Se non ci sono corrispondenze locali,
  dopo 500 ms parte la ricerca su TheCocktailDB; Cerca anche online consente di
  cercare anche quando sono presenti risultati locali e di riprovare un errore.
- Scegli Scarica sul risultato desiderato: il server recupera la ricetta per ID
  dal fornitore e la salva nel DB. Non si importa un risultato senza selezione.
  Le prossime aperture la ritrovano nell'archivio condiviso; scaricare di nuovo
  lo stesso ID non effettua una nuova chiamata ne' crea duplicati. Un nome gia'
  presente conserva la ricetta esistente, incluse le quattro IBA iniziali.
- Ricetta per un cocktail, preparazione in italiano e link alla fonte IBA.
- Scegli un numero intero di cocktail (1–100000) per il fabbisogno/spesa, oppure
  calcola le dosi coperte dagli ingredienti disponibili. In quest'ultimo caso
  si prende il minimo dei rapporti disponibilita/dose degli ingredienti inseriti,
  arrotondato per difetto; un ingrediente inserito a zero limita a zero.
- Vuoto significa disponibilita sconosciuta, considerata da acquistare nella
  spesa e assente nel conteggio coperto da tutti gli ingredienti dosati.
- Disponibilita in ml/cl/l, g/kg, pezzi, con conversione nella dimensione corretta;
  virgola o punto decimale, niente separatori delle migliaia. Massimo 6 decimali.
- Per q.b. e misure non riconosciute si puo' specificare la dose manuale per
  cocktail scegliendo ml, g o pezzi. Solo allora si puo' inserire la disponibilita
  e usarla come limite. Cambiare l'unita della dose pulisce la disponibilita
  precedente per evitare di interpretare litri come grammi.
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

Ricettario iniziale locale versionato in `config/cocktail_recipes.json`; archivio
scaricato nel DB esistente `AppPreference`, una ricetta JSON per chiave
`cocktails.recipe.<provider_id>`, come i template condivisi gia' esistenti.
Nessuna nuova tabella/migrazione. L'archivio non usa la cache di processo, quindi
web worker e aperture successive vedono le nuove ricette. Non c'e' ancora CRUD
manuale delle ricette. Le dosi q.b. non diventano quantita arbitrarie.

Fonti verificate il 12/12/2026, dosi e metodi riformulati per la UI:

- https://iba-world.com/iba-cocktail/negroni/
- https://iba-world.com/iba-cocktail/margarita/
- https://iba-world.com/iba-cocktail/americano/
- https://iba-world.com/iba-cocktail/spritz/

Integrata https://www.thecocktaildb.com/api.php: API di base gratuita, chiave 1
per sviluppo/educazione; la documentazione distingue chiave di produzione per
pubblicazione appstore e funzionalita premium. La chiave si configura in
Impostazioni > Preferenze, categoria Cocktail, conservata come segreto; default
di sviluppo 1 per la bozza dev. Nessuna chiave viene inviata al browser o loggata.

GET `/developer/cocktails/online?q=...` cerca senza scrivere; POST `/download`
riceve soltanto `provider_id`, rilegge la fonte e salva. Stessi guard dev della
pagina e del calcolo, no-store. Chiamate HTTPS a host fisso, timeout 3/10 secondi,
redirect disabilitati e risposta limitata a 1 MiB. Errori remoti 502, archivio
non disponibile 503 e rollback. Doppio download concorrente dello stesso ID
gestito dal vincolo univoco delle preferenze. Client con debounce, abort,
generazione per risposte obsolete, cache ricerche limitata alla pagina e blocco
dei comandi di selezione durante il download, errori e retry espliciti.

Si conserva la misura originale per ogni ingrediente. Riconosciuti decimali,
frazioni semplici/miste e alcune frazioni Unicode; conversioni ml/cl/l, g/kg,
pezzi/foglie/fette e oz (oncia fluida USA), tsp/tbsp da 5/15 ml. Queste convenzioni
sono dichiarate nelle note della ricetta, visibili anche in stampa; quantita
normalizzate a 6 decimali. Misure come splash/pinch, intervalli o testo non
riconosciuto richiedono dose e unita manuali. Nessuna resa frutto/succo dedotta.
Preparazione italiana quando fornita, altrimenti originale inglese; fonte
TheCocktailDB distinta da IBA. Ghiaccio/guarnizioni nelle istruzioni possono non
essere presenti fra gli ingredienti della fonte: verificare prima della spesa.

## Attivazione e verifiche

Aggiornare il codice, eseguire `flask --app app db upgrade` fino alla head
`zl0a1b2c3d4e`, riavviare web. La migrazione inserisce solo la voce menu in modo
idempotente; non aggiorna ricette o giacenze operative. Service worker v35
esclude la pagina dalla cache, anche offline e tra utenti diversi.

Verifiche: `python -m unittest tests.test_cocktails`,
`python -m unittest tests.test_cocktail_catalog`, `node tests/test_cocktails.mjs`,
`node tests/test_activity_service_worker.mjs`,
sintassi Python/JS, head Alembic e diff check. Test su DB SQLite isolato, nessuna
chiamata di stampa o mutazione di produzione. Verificata anche la ricerca live
read-only Mojito: 4 risultati, prima ricetta normalizzata con 5 ingredienti.
Verifica visiva nel browser,
resa su dispositivo e stampa fisica restano da eseguire dopo l'attivazione.
