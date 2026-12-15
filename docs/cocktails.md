# Calcolo cocktail — bozza

## Ricettario, valori base e prodotti (2026-12-15)

I risultati online si aprono con **Anteprima**, senza scrivere nel DB. L'anteprima
si puo' usare per calcolo, abbinamenti temporanei e stampa; solo **Salva nel
ricettario** conserva la ricetta. Il server firma la ricetta per un'ora: non si
accettano ricette arbitrarie inviate dal browser. Ricette omonime IBA e online
possono essere conservate distintamente; il selettore mostra fonte e ID provider.

**Elimina dal ricettario**, con conferma esplicita, elimina una ricetta importata
e il suo piano prodotti. Per le quattro ricette del file iniziale registra invece
un'esclusione persistente: non ricompaiono alla riapertura, il file versionato non
viene riscritto. L'eliminazione non vieta una futura scelta esplicita di una
ricetta online omonima e non tocca anagrafiche prodotti o giacenze.

L'ingranaggio apre la modale **Valori base**. Le regole associano nomi/sinonimi a
una dose ml/g/pezzi e completano solo dosi non quantificate. Ghiaccio e soda sono
proposti come regole vuote: non si presumono quantita corrette per tutti i drink.
Si possono aggiungere fino a 30 regole. Un'opzione aggiunge il ghiaccio quando
manca dall'elenco, solo se la regola e' configurata. Le dosi sono modificabili
anche nella singola preparazione; valori personalizzati hanno priorita.
Modale montata nel body, submit e handler ripristinati su shown/hidden, chiusura
bloccata durante salvataggio, validazione e conflitti di revisione visibili.

Ogni ingrediente puo' essere abbinato a uno o piu' prodotti reali di Articoli,
cercati per nome/codice/barcode, senza vincoli di marca. Esempi: Aperol, Select,
P31, Limoncello o Elderflower sul componente liquore; un prosecco specifico,
soda/tonica e ghiaccio nei rispettivi ingredienti. Per un solo prodotto quota
100%; per miscele fino a 10 prodotti, quote positive con somma esatta 100%.
La disponibilita indicata sull'ingrediente e' ripartita nelle stesse quote.

Il **contenuto di una confezione** deve essere indicato in ml/cl/l, g/kg o pezzi:
Articoli non ha un campo strutturato di volume/peso, quindi non viene dedotto dal
nome, da ppc o cpp. Il formato deve rappresentare l'unita a cui si riferisce il
costo/prezzo. Fonte importo: costo ERP o listino fra quelli autorizzati dal motore
prezzi centrale, oppure importo manuale. Costo, prezzo1, prezzo3 e manuale possono
avere basi IVA diverse: usare fonti coerenti per confrontare i totali.

**Salva dosi e abbinamenti** conserva il piano condiviso del cocktail, senza
salvare le disponibilita momentanee. Richiede una ricetta gia' nel ricettario.
I formati/quote/importi manuali si conservano; gli importi ERP vengono riletti al
calcolo. Una dose non modificata rispetto al riferimento non viene fissata nel
piano, cosi' segue i futuri valori base. Le modifiche non salvate restano nella
pagina, separate dalle ricette originali.

Il risultato distingue:

- **Costo consumato**: somma di quantita necessaria / contenuto confezione * importo.
- **Costo per cocktail**: stessa proporzione sulle dosi della singola preparazione.
- **Spesa confezioni mancanti**: quantita da acquistare dopo le disponibilita,
  arrotondata per eccesso a confezioni intere, moltiplicata per l'importo.

Lo stesso prodotto usato in piu' ingredienti viene aggregato prima dell'arrotondamento
alle confezioni; formati o prezzi incompatibili per uno stesso prodotto sono
rifiutati. Calcoli Decimal, arrotondamento monetario solo sui risultati. Un dato
mancante non diventa costo zero: totali completi null e segnalazione **Stima
incompleta**, con soli subtotali noti e motivi. Zero esplicitamente inserito come
prezzo resta zero. La stampa riporta ingredienti, prodotti/quote, costi e spesa;
non viene creato alcun ordine o movimento di magazzino.

Persistenza nella tabella gia' esistente AppPreference:
`cocktails.defaults`, `cocktails.plan.<recipe_id>`, `cocktails.hidden.<seed_id>`;
revisioni e lock per impostazioni/piani, rollback su errori. Nessuna nuova tabella.
Endpoint aggiuntivi, sempre dev non configurabile e no-store: GET `/preview`,
DELETE `/recipes/<id>`, GET/POST `/defaults`, POST `/plan`, GET `/products`.
Asset cocktails4 e modulo UI `cocktail_planner.js`.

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
Le ricette e i calcoli restano disponibili anche senza foto. Asset cocktails4;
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
- Apri Anteprima sul risultato desiderato. Il salvataggio nel ricettario e'
  una seconda azione esplicita; le prossime aperture ritrovano solo le ricette
  salvate. Lo stesso ID non viene duplicato; ricette diverse con lo stesso nome
  conservano ID e fonte distinti, senza sovrascrivere le quattro IBA iniziali.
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
  diluizione o gestione giacenze ERP. Le confezioni sono calcolate solo dopo un
  abbinamento con contenuto esplicito, come descritto sopra.
- Stampa / Salva PDF usa il browser, con ricetta, fonte e tabella del risultato;
  controlli e navigazione vengono esclusi dal foglio.

## Catalogo e fonti

Ricettario iniziale locale versionato in `config/cocktail_recipes.json`; archivio
scaricato nel DB esistente `AppPreference`, una ricetta JSON per chiave
`cocktails.recipe.<provider_id>`, come i template condivisi gia' esistenti.
Nessuna nuova tabella/migrazione. L'archivio non usa la cache di processo, quindi
web worker e aperture successive vedono le nuove ricette. Sono disponibili
salvataggio esplicito ed eliminazione, senza un editor completo di nuove ricette
da zero. Le dosi q.b. non diventano quantita arbitrarie.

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

GET `/developer/cocktails/online?q=...` cerca senza scrivere; GET `/preview`
carica una ricetta e firma l'anteprima. POST `/download` salva la scelta con
`provider_id` e `preview_token`; resta compatibile con le richieste precedenti
che fornivano solo l'ID. Stessi guard dev della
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

Verifiche: `python -m unittest tests.test_cocktails tests.test_cocktail_catalog tests.test_cocktail_planning`
(28 test), `node tests/test_cocktails.mjs`, `node tests/test_cocktail_planner.mjs`,
`node tests/test_activity_service_worker.mjs`,
sintassi Python/JS, head Alembic e diff check. Test su DB SQLite isolato, nessuna
chiamata di stampa o mutazione di produzione. Verificata anche la ricerca live
read-only Mojito: 4 risultati, prima ricetta normalizzata con 5 ingredienti.
Fixture browser reale predisposta in `.codex_tmp/test_cocktail_planning_ui.py`:
Edge headless non ha restituito risultati DOM in questa sessione, anche fuori
sandbox. Verifica visiva nel browser, resa su dispositivo e stampa fisica restano
da eseguire dopo l'attivazione; i test automatici del client coprono lifecycle
modale, scelte esplicite, abbinamenti e stati d'errore.
