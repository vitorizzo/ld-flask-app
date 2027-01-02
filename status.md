## 2027-01-02 - Disposizione inserimento inventario

- Inserimento a tre colonne su desktop, con immagine, varianti e campi nel rapporto 25/25/50. Le varianti sono ordinate per quantità rilevata decrescente sotto il codice madre. Su mobile i campi seguono immagine e tabella.

## 2027-01-02 - Inserimento inventario da tastiera

- Invio sui campi quantità, pedane, colli e pezzi sciolti salva una volta e torna alla ricerca dopo la conferma. Gli errori sono indicati accanto ai campi con focus sul primo da correggere.

## 2027-01-02 - Quantità inventario

- Quantità smart in inserimento e modifica. Somme di pezzi, colli e pedane con x, X, × e *. Totale e confezioni si aggiornano in tempo reale. La formula completa resta nel movimento e nello storico, anche con confezioni diverse.

## 2027-01-02 - Filtro utente inventario

- Il dettaglio Movimenti permette di combinare utente, descrizione e codice. Mostra data e ora in ordine decrescente. L’utente è quello dell’ultimo salvataggio, con le modifiche precedenti nello Storico.

## 2027-01-02 - Gestione inventario

- Ricerca unica per testo, codice e barcode con scansione, selezione annata e paginazione. La selezione viene invalidata modificando la ricerca o cambiando inventario.
- Sistemati contrasto, avvisi, doppia apertura del dettaglio e ritorno dalle modali. La modifica carica identificativo e confezionamento del movimento corrente. La sostituzione di un import avviene dopo conferma nella stessa transazione del caricamento.
- Verificati in Chromium locale con risposte simulate due cicli sulle sette modali a 390 e 1366 px, ricerca e input lettore. Su SQLite temporaneo verificati ricerca e inserimento con rilettura. Fotocamera fisica e import di produzione non provati. Nessuna migrazione.

## 2026-12-30 - Link di pagamento Nexi collegati a clienti e contabilità

- Form generazione con ricerca cliente facoltativa, indipendente dal destinatario email; i link già emessi si possono associare successivamente. La home mostra tutti gli stati, associazione, stato contabile e ultimo controllo Nexi.
- Callback Nexi firma lo stato immediatamente; task Celery ogni cinque minuti riconcilia PayMail classico via ReportPaymail e XPay v2 via Order Status API. Esiti controllati per firma, ordine, importo e valuta; errori non sovrascrivono lo stato noto.
- Pagamento confermato apre una sola pratica nel reparto Pagamenti del Servizio clienti con badge ufficio. Pratiche senza cliente possono essere associate prima della registrazione. Il saldo gestionale non viene modificato automaticamente; casella pagamenti@ldenoteca.it non usata perché sono disponibili API di stato.
- Aggiunta migrazione `zn2b3c4d5e6f_payment_link_customers.py`, test mirati link e adattamento fixture regressione a ruoli live e task schedulati. Endpoint ReportPayMail verificato live: Nexi risponde OK e la firma è valida (0 link creati oggi). Deploy finale: revisione `55acc00`, DB `zn2b3c4d5e6f`, servizi web/worker/beat attivi, home HTTP 200.
- Dettagli funzionali e operativi in `docs/payment_links.md`.

## 2026-12-17 - Procedura deploy dopo push

- Regola permanente: dopo ogni push a `main` eseguire `/home/tecno/sincronizza-app.sh` via SSH e verificare i tre servizi (`ld-flask-app.service`, `celery-worker.service`, `celery-beat.service`) attivi e la home HTTP 200. Dettagli operativi in `new_chat_codex.md` e `project_map.md`.
- Se il push richiede una migration DB, Codex la verifica ed esegue direttamente sul server (`venv/bin/flask --app app.py db upgrade`) prima del riavvio finale; poi lancia lo script e controlla la revisione, i servizi e la home. Non è più richiesto all'utente il passaggio manuale per upgrade ordinari; procedure distruttive o non sicure vengono segnalate prima di procedere.
- Deploy eseguito: il server era già al commit `dd96233`; lo script ha completato pull, installazione/verifica dipendenze e riavvio. Tutti i servizi risultano `active`; `https://ldapp.ldenoteca.it` risponde HTTP 200. Lo script non applica migrazioni DB.

## 2026-12-15 - Correzione import articoli e gestione conflitti, cocktail sospesi

- Poleepo rimandato dall'utente. Diagnosi in docs/import_errors_20261215.md: 326 errori ripetuti dal09/12 per `.strip()` su `descrizione_aggiuntiva=None`; gli avvii fallivano prima di aggiornare articoli/prezzi/run. MatrixWS ha avuto errori temporanei separati. Nessun cambio a schedule, credenziali o import reali.
- Produzione letta via SSH, Redis solo GET/SCAN/HGETALL/ZRANGEBYSCORE, PostgreSQL transaction_read_only=on. Head 008f1c9. Causa dominante confermata: d55c8a6 usa .strip() su descrizione_aggiuntiva nel Counter per ricodifiche, ma il parser converte vuoto/null/spazi in None. Traceback linee1639/1640; altro punto analogo nel ciclo. Un solo campo facoltativo vuoto annulla tutto prima dei prezzi; rollback di articoli/run/conflitti.
- Ultimo successo articoli 09/12 16:46:03, primo crash 17:02:26 dopo commit16:56. Snapshot15/12 14:54 Europe/Rome: 326 errori None.strip +1 HTTP500 precedente, 57/57 avvii falliti nelle24h. DB12.412 articoli/8.050 prezzo3; ultima ImportRun persistita ancora CSV22/09, 4.097 pending legacy. Riproduzione SQLite con parser/import reali e Matrix/Redis simulati: null/vuoto/spazi falliscono, prezzo9 resta9/run0; campo valido passa/prezzo12,50/run1.
- Altri flussi distinti: dal9/12 giacenze371 successi/4 errori, barcode214/8, anagrafiche223/0, estratti317/0. Matrix diagnostica AlreadyLocked e502 TeamPortal con successi successivi. Poleepo ordini55 errori dal15/12 01:15 per credenziali rifiutate: causa separata da verificare con utente.
- Frequenze live revisione31: articoli/giacenze */15 6-22, barcode */30, anagrafiche0,30; enabled prevale sul vecchio flag imports_paused del documento. Scadenza articoli/giacenze240s; 11/12 task scaduti24h separati dai fallimenti, possibili collisioni da correlare. Parser locale: zero numerico prezzo3/costo/IVA diventaNone, stringa0 resta0; non causa dei crash ma da proteggere nei test.
- Piano in docs/import_errors_20261215.md: P0 normalizzazione articolo/null-safe senza cambiare cleaner globale, zero/assenti, test batch misti e rollback; mantenere prezzi/regole/audit e niente merge automatici. P1 misurare percorso migliaia conflitti mai raggiunto finora, verificare recupero con run persistita e idempotenza, code/sfalsamento solo su evidenze. P2 errori remoti Matrix e configurazione Poleepo separati.
- Corretto il parser articoli: campi opzionali null/vuoti sicuri, zeri numerici preservati. Il percorso conflitti ora usa cache per regole/conflitti per evitare query ripetute; descrizioni vuote non si abbinano erroneamente a NULL. Gestione conflitti offre istruzioni per campo, decisioni permanenti o singolo caso, mantieni separati per ricodifica oppure merge esplicito, revisione contro modifiche concorrenti e audit. Risoluzione non altera prezzi.
- Pulizia DB autorizzata ed eseguita: da 3.932 pending a 37 casi distinti (3.895 copie rimosse). Backup integrale dei record e piano salvati sul server in `.codex_tmp/conflict_dedup_20261215T142030051351Z`; audit 28 eventi di pulizia. Verifica successiva: 37 pending/37 unici, 0 copie, 165 risolti conservati, 7.722 regole immutate. Non modificati articoli/prezzi/import run. Nessun import avviato.
- MatrixWS: retry limitati alle letture risultato batch sullo stesso UUID per errori temporanei; avvio batch e errori permanenti non ripetuti. Nuove preferenze per numero/ritardo retry. Non cambia la pianificazione.
- Verifica codice: 28 test Python import/conflitti/MatrixWS passati; test Node UI conflitti e service worker passati. Profilo sintetico 12.000 articoli/4.000 conflitti: 5 SELECT per passata; non effettuata verifica Postgres locale. Codice non ancora distribuito; riavviare web e worker dopo deploy. Cocktail restano in pausa.

## 2026-12-15 - Leggibilita messaggi e fusione esplicita conflitti

- `templates/settings/import_conflicts.html` fissa contrasto per testo, campi, stato ed errori JSON, con colori distinti per errore/successo e cache JS `conflicts4`.
- `static/js/import_conflicts.js`: gli errori mostrano il messaggio API nel riquadro leggibile. La conferma Fusione avvisa quando le descrizioni divergono e dichiara che verranno conservati i valori correnti del nuovo codice.
- `tools/article_conflicts.py`: rimosso il blocco sulle descrizioni diverse in `merge_articles`; resta esplicita la decisione dell'utente e sono mantenuti i controlli packaging, etichette, FK e collisioni. Nessun dato operativo modificato in questa sessione. Test non eseguiti.

## 2026-12-15 - Reset conflitti pendenti e reimport articoli

- Produzione verificata al commit `7d427e6`; nessun import articoli attivo. I 77 pending iniziali (70 descrizioni, 7 ricodifiche) sono stati archiviati come `skipped`, non cancellati; 77 audit `RESET_PENDING` e backup record/azioni con checksum in `/home/tecno/ld-flask-app-working/.codex_tmp/article_conflict_reset_20261215T182814922249Z`. Storico risolto e regole preservati.
- Eseguita una singola importazione MatrixWS, ImportRun id 678: 12.128 righe, 12.126 invariate, 0 create/aggiornate, 2 saltate, 0 codici duplicati/invalidi. Prezzo3 restituito. Esito task success.
- Dalla coda azzerata sono ricomparsi esattamente **77 conflitti**: 70 descrittivi e 7 possibili ricodifiche. Quindi i 77 casi sono riproducibili dal feed/stato articoli attuale, non solo vecchie copie accumulate. Stato finale: 77 pending, 201 resolved storici, 85 skipped (8 precedenti + 77 archiviati). Nessun'altra importazione avviata.

## 2026-12-15 - Contrasto azioni conflitti e foto lotti in dettaglio scheda

- `templates/settings/import_conflicts.html`: colori espliciti ad alto contrasto per testo/istruzioni/selettori e per tutti i pulsanti del pannello azioni, anche con tema chiaro; cache JS conflitti `conflicts5`.
- `static/js/supplier_board.js`: foto lotti rimosse dalla scheda sintetica in bacheca, mantenute nell'elemento `supplierCardLotPhotos` della scheda aperta. Cache dedicata `lot-photos-detail1`.
- Test Node `test_supplier_history_ui.mjs` (copertina senza foto, dettaglio con foto) e `test_import_conflicts.mjs` passati; `git diff --check` pulito.

## 2026-12-15 - Ricettario selettivo, valori base, prodotti e costi cocktail

- Online: Anteprima senza scritture, utilizzabile per calcolo/stampa tramite token server firmato (1 ora); Salva nel ricettario e' una scelta distinta. Omonimi IBA/online conservabili con ID/fonte distinti. Elimina rimuove ricette importate e piani; per le ricette iniziali registra un'esclusione persistente, senza riscrivere il file e senza ricomparsa al reload.
- Ingranaggio Valori base apre modale Bootstrap standard nel body: regole ingredienti/sinonimi con dose/unità, ghiaccio/soda inizialmente vuoti, eventuale aggiunta ghiaccio se manca. Dosaggi personalizzabili per preparazione; submit/handler su shown/hidden, blocco busy ed errori/conflitti. Piani e valori base condivisi in AppPreference con revisione/lock; nessuna nuova tabella o dipendenza.
- Prodotti reali Articoli ricercabili per nome/codice/barcode, con sostituzioni libere e fino a 10 prodotti per ingrediente; quote positive somma 100%. Formato confezione esplicito: niente deduzioni da descrizione/ppc/cpp. Fonte costo ERP/listino secondo resolver ruoli esistente o importo manuale. Dosi/formati/quote salvabili per cocktail, disponibilita momentanee escluse. Costi ERP riletti al calcolo; dati di partenza e giacenze mai modificati.
- Risultato/print con prodotti e quote, costo consumato/per cocktail e spesa confezioni mancanti. Somma per stesso prodotto prima del ceil, conversioni dimensionali, controllo formati/prezzi incoerenti e Decimal. Dati mancanti -> stima incompleta e soli subtotali noti; nessun costo zero implicito. Fonti IVA dichiarate, nessun acquisto/ordine reale. UI helper cocktail_planner.js e cache cocktails4.
- Verifiche: 28 test Python cocktail/catalogo/planning passati (preview senza DB, firma/scadenza, salvataggio/eliminazione/omonimi, seed esclusi, defaults e override, revisioni/rollback, prezzi/accessi, quote/conversioni, aggregazione confezioni e costi incompleti); suite Node client/planner/cache PWA, sintassi/diff check. Fixture reale a due temi/mobile-desktop preparata; Edge headless fuori sandbox non ha restituito risultati DOM. QA visiva/dispositivo e stampa fisica restano da fare.
- Nessun deploy o aggiornamento DB operativo eseguito. Attivazione: aggiornare codice e riavviare web; nessuna migrazione aggiuntiva oltre alla voce menu gia' prevista. Ripartenza: verificare anteprima/salvataggio/eliminazione, impostare ghiaccio/soda, abbinare prodotti e formati su uno Spritz reale, confrontare consumo/spesa confezioni e stampa. Documentazione in docs/cocktails.md.

## 2026-12-15 - Foto cocktail nella scheda e stampa

- Scheda cocktail con foto indicativa TheCocktailDB, alt e attribuzione separata dalla fonte della ricetta. Le nuove importazioni conservano image_url dal campo strDrinkThumb; le ricette gia' importate recuperano la foto per ID, le quattro iniziali tramite nome esatto (Spritz anche Aperol Spritz). Dosi/preparazioni restano quelle archiviate.
- GET /developer/cocktails/photo con guard dev/no-store risolve solo ricette note senza scritture DB, usando l'adapter remoto con timeout/limite risposta gia' esistente. URL immagini limitati a HTTPS e percorso drink del provider; browser senza Referer, nessun download binario server. Metadata memorizzati nella pagina, abort/generazione e fallback per foto assente/errore, senza bloccare calcoli.
- Layout foto/testo responsive, foto anche nella stampa fino a 40 mm; asset cocktails3. Nessuna migrazione o dipendenza. Verifiche: 15 test Python cocktail/catalogo, suite Node estesa a foto/load/error/alt/cache/stale/cleanup; sintassi e diff check. QA visiva/dispositivo e stampa fisica non eseguite.
- Attivazione: aggiornare codice e riavviare web. Nessun deploy o modifica al DB operativo eseguiti. Ripartenza: controllare foto su ricetta iniziale e precedentemente scaricata, cambio cocktail e stampa. Dettagli in docs/cocktails.md.

## 2026-12-14 - Scansione annate in Prezzi rapidi e Stampa etichette

- Causa verificata: Informazioni articoli espande la famiglia dal barcode; ricerca Prezzi rapidi (usata anche dal selettore articoli etichette) confrontava solo associazioni dirette. Nuovo tools/article_barcodes.py riusa la convenzione base/primo trattino + base-* e tutte le associazioni reali, con precedenza id_art sul codice legacy, escape wildcard e deduplica.
- tools/quick_prices.py espone tutte le annate delle famiglie del barcode, con prezzi/listini autorizzati e metadata barcode_search; se barcode riconosciuto non aggiunge articoli estranei che lo contengono nella descrizione. Client prezzi/etichette invita a scegliere annata/prodotto dai risultati; editor/stampa mantengono il codice e prezzo dell'articolo selezionato. Ricerca etichette con navigazione precedenti/successivi oltre 20 righe. Anche archivio etichette risale ai collegamenti delle altre annate della famiglia.
- Nessuna modifica allo scanner condiviso o a Informazioni articoli; camera, lettore e campo testo usano le ricerche corrette. Cache asset prices-vintages1/labels-vintages1. Nessuna migrazione o modifica a barcode, prezzi, articoli o giacenze operativi.
- Verifiche: 39 test Python Prezzi rapidi/etichette, con un caso fixture inizialmente fallito e poi corretto/rieseguito con esito positivo; coperti base/annata, id canonico e legacy discordanti, piu' associazioni, famiglie estranee, codici con wildcard, 25 versioni/paginazione e archivio condiviso. Suite Node prezzi/etichette/modale rapida passate, comprese istruzioni di scelta e paginazione; sintassi Python/JS e diff check. Verifica fisica fotocamera/dispositivo non eseguita.
- Attivazione: aggiornare codice e riavviare web, nessun DB upgrade. Deploy non eseguito. Ripartenza: scansione di un barcode con piu' annate in entrambe le funzioni e scelta della riga corretta prima della stampa. Documentazione in docs/quick_prices.md e docs/product_labels.md.

## 2026-12-12 - Download e archivio ricette cocktail online

- Quando il nome non ha risultati locali, ricerca TheCocktailDB automatica con debounce; Cerca anche online disponibile anche con corrispondenze locali. Selezione esplicita Scarica, recupero server per ID e conservazione condivisa nel DB AppPreference (cocktails.recipe.<id>), riuso alle aperture successive e deduplica per ID/nome. Le ricette IBA iniziali vengono preservate.
- Nuovo tools/cocktail_catalog.py, GET /developer/cocktails/online e POST /download: guard dev non configurabile, no-store, HTTPS host fisso, timeout/limite risposta/no redirect, errori rete/DB leggibili e rollback. Preferenza segreta cocktails.api_key, default sviluppo 1, categoria Cocktail. Nessuna nuova migrazione o dipendenza.
- Misura originale conservata e mostrata; parsing prudente di dosi numeriche/frazioni/unita, convenzioni oz fluide USA/tsp/tbsp dichiarate nelle note. Dosi non riconosciute richiedono input manuale con scelta ml/g/pezzi; disponibilita pulita al cambio unita. Fonte online distinta, italiano se disponibile altrimenti testo originale. Client con abort/generazione/cache ricerche in pagina, download seriale, errori/retry; asset cocktails2.
- Verifiche: 13 test Python di calcolo/accesso/migrazione e catalogo remoto simulato (ricerca senza scritture, download persistente e riuso/calcolo, dosi manuali dimensionali, conservazione ricette locali, errori/rollback, timeout/risposta invalida/limiti); suite Node client estesa a ricerca/cache/selezione/download/stale/errori e cache PWA. Riscontro API reale read-only Mojito: 4 risultati e prima ricetta con 5 ingredienti normalizzata. Nessuna ricetta salvata sul DB operativo o stampa eseguita; QA visiva/dispositivo ancora da fare.
- Attivazione: aggiornare codice e riavviare web; archivio usa tabella gia' esistente, nessun upgrade aggiuntivo. Resta necessaria la migrazione menu della prima bozza se non applicata. Nessun deploy operativo eseguito. Ripartenza: cercare/scaricare un cocktail assente, riaprire la pagina e verificare ricetta, quantita ambigue e stampa. Dettagli aggiornati in docs/cocktails.md.

## 2026-12-12 - Calcolo cocktail, prima bozza

- Nuova /developer/cocktails e voce Developer Calcolo cocktail - bozza, collegamento Dashboard. Accesso dev live non configurabile su pagina/API, destinazione Strumenti/staff al rilascio. Migrazione menu zl0a1b2c3d4e dopo zk9f0a1b2c3d, idempotente; nessuna tabella dati aggiunta.
- Ricettario locale versionato di quattro ricette IBA verificate (Negroni, Margarita, Americano, Spritz), selezione/ricerca, dosi e preparazione/fonte. TheCocktailDB valutato ma non collegato: questa bozza usa il catalogo locale approvato senza dipendenze online runtime.
- Calcolo Decimal per numero richiesto o minimo disponibilita/dose fra ingredienti inseriti; distingue dosi coperte da ingredienti parziali e copertura di tutti i dosati. Vuoto sconosciuto/da acquistare, zero assente; ml/cl/l, g/kg, pezzi. Q.b. espliciti, dose manuale facoltativa prima di usare la disponibilita; nessuna resa peso/volume/frutto dedotta.
- Tabella necessario/ho/mancante/avanzo e stampa browser/PDF con ricetta/fonte; tema/scala condivisi, responsive, errori/retry, invalidazione risultati e risposte obsolete. No-store e service worker v35 senza fallback cache per pagina protetta. Logger cocktails dedicato/aggregato; nessun dato delle disponibilita nei log.
- Verifiche: 7 test Python (calcoli, limiti/input invalidi, unita/decimali, q.b., guard dev/policy/login, migrazione ripetuta/downgrade e template); suite Node client e regressione cache PWA. Sintassi/head Alembic/diff check. QA visiva dispositivo e stampa fisica non eseguite.
- Nessun deploy o aggiornamento DB operativo. Attivazione: codice aggiornato, flask --app app db upgrade, riavvio web. Ripartenza: provare la bozza con account dev, validare flusso/stampa e ampliare il ricettario prima del rilascio in Strumenti. Dettagli in docs/cocktails.md.

## 2026-12-09 - Correzione import articoli e fusione guidata ricodifiche

- MatrixWS aggiorna prezzi 1/3, prezzo legacy, costo e IVA indipendentemente dai conflitti descrittivi. Crea ImportRun e conflitti deduplicati, applica le regole descrittive salvate per campo; risultato con partial e conteggi descrizioni/ricodifiche da verificare.
- Utility senza filtro implicito sul tipo; payload legacy DESCRIZIONE_DIVERGENTE normalizzati. Le decisioni descrittive non ripristinano i prezzi storici presenti nei vecchi payload.
- Possibili ricodifiche proposte solo con corrispondenza univoca descrizione/aggiuntiva e vecchio codice assente dallo snapshot. Nessuna fusione automatica. Pulsante esplicito con conferma vecchio -> nuovo; utilizzabile anche dai conflitti legacy gia presenti per GA26005 -> GA02603.
- tools/article_conflicts.py: fusione transazionale con lock articoli, trasferimento FK reali cod_art/id_art e codici legacy nelle tabelle collegate/inventari, regole descrittive, deduplica del collegamento alla stessa etichetta. Conserva valori ERP del nuovo codice e confezionamento personalizzato del vecchio se il nuovo ha default. Blocca descrizioni, etichette o confezionamenti incompatibili; collisioni vincoli provocano rollback completo. Audit nei conflitti risolti con utente, data, codici e conteggi riferimenti.
- Verifica: 14 test unittest (9 nuovi import/conflitti/fusione, 5 regressione stock/pausa import) su SQLite isolato, chiamate Matrix/Redis simulate; node --check sul client. Nessun import, fusione o modifica al DB operativo eseguito; nessuna nuova migrazione. Dopo deploy, l'import successivo aggiorna i prezzi; le fusioni si confermano nell'utility.

## 2026-12-09 - Diagnosi articoli non aggiornati e GA26005 -> GA02603

- Richiesta di analisi; verifiche DB/log esclusivamente read-only, nessun import, rinnovo secret Matrix, modifica prezzi/articoli o fusione eseguiti.
- Import operativo config/tasks.py:import_articoli_task usa import_articoli_matrixws. Quel flusso salta l'intera riga su discordanza descrizione/aggiuntiva prima di aggiornare prezzi/costo/IVA, contando conflicts senza creare ImportRun/ImportConflict ne' consultare le regole del resolver. Ultimo log letto 09/12 16:46:03: 12.111 righe, 8.046 unchanged, 4.063 conflicts, 2 skipped, zero updated/created, prezzo_3_returned=true, success=true. Il precedente problema di campo prezzo3 assente non descrive piu' lo stato attuale: DB 8.050 prezzo3 presenti su 12.412 articoli.
- Utility: static/js/import_conflicts.js filtra di default solo CODICE_RIASSEGNATO_O_DESC_DISCORDANTE. DB ha invece 4.097 pending DESCRIZIONE_DIVERGENTE, soltanto 38 payload distinti, quindi il filtro nasconde tutti. Inoltre questi payload legacy sono flat (cod_art_csv/match_db) mentre renderer e resolve_conflict pretendono cod_art + csv/db: visualizzazione vuota e risoluzione non supportata anche togliendo il filtro.
- Articolo concreto: GA26005 id_art5080 e GA02603 id_art12211, stessa descrizione ASPARAGI SOTT'OLIO 260gr e aggiuntiva L'ORO DELLA TERRA. Nuovo ha prezzo3 8,90, prezzo1 7,50, costo5,50, IVA10; vecchio solo prezzo legacy8,90 e campi Matrix null. Matching import solo per codice, id_art generato da sequenza locale, nessuna ricodifica/fusione nel flusso; record assenti non eliminati.
- Riferimenti: vecchio ha 2 import_inventario e 2 rettifiche_inventario per id_art, piu' collegamento etichetta; nuovo ha 1 giacenza e collegamento etichetta. Entrambi i collegamenti puntano gia' allo stesso ProductLabel22 (base GA02603). Esistono anche codici articolo legacy non vincolati da FK negli inventari/rettifiche: una fusione deve preservare entrambi i sistemi di riferimento.
- Direzione coerente col sistema esistente: separare prezzi dai conflitti descrittivi; registrare run/conflitti Matrix e applicare le regole; estendere l'utility a tutti i tipi/payload con risoluzione specifica delle ricodifiche; per il caso confermato mantenere GA02603, trasferire i riferimenti e deduplicare il link etichetta prima di rimuovere GA26005. Non dedurre in generale identita' articolo dalla sola descrizione.
- Diagnosi completa in docs/matrixws_price3_diagnostic.md aggiornata al 09/12. Nessuna correzione runtime o fusione ancora implementata in questo intervento; prossimo punto: definire e attuare la correzione controllata dell'import/utility, quindi fusione con audit e test dei riferimenti.

## 2026-12-09 - Nuovi canali Slack e cancellazione giri

- Diagnosi operativa esclusivamente read-only: Tivoli (giro 9, C0CMMNVJ1CP) e pescara-chieti (giro 11, C0CPW0YQJCC) attivi, ID corretti, bot gia' membro di entrambi i canali pubblici. Su Pescara-Chieti messaggi normali acquisiti durante la diagnosi (da 0 a 3 ordini); Tivoli aveva solo eventi di ingresso. Nessuna whitelist aggiuntiva richiesta: il resolver giri e' gia' DB-driven.
- Due eventi Pescara-Chieti gia' ricevuti (17659/17664) hanno text vuoto e contenuto in attachments[].text con is_msg_unfurl/is_share: ignorati dal vecchio estrattore. tools/slack_processor.py ora unisce testo/caption reali e testo degli inoltri Slack, deduplicando parti identiche e ignorando fallback autore e anteprime link generiche. Il giro rimane quello del canale di destinazione.
- Eliminazione: giro TEST-CREAZIONE (10) con 0 SlackOrder ma 3 associazioni clienti e 2 righe Plancia; log NotNullViolation su route_order_board_entries.route_id. La vecchia cancellazione ORM provava a sganciare quei figli impostando NULL. DELETE ora richiede staff, blocca il record giro e preserva disattivandolo se ha storico Slack/Plancia/portale/promemoria; senza storico rimuove configurazione dipendente e giro con SQL esplicito, senza sganci ORM. Rollback ed errori JSON 409/500.
- Verifiche: 16 test Python (7 integrazione nuovi + 9 stati kiosk) e suite Node storico kiosk passati. Coperti inoltri/destinazione/replay, commenti e link, eliminazione configurazioni proprie senza toccare altri giri, Plancia senza ordini Slack, conservazione storico, rollback/JSON e accesso staff. Sintassi/diff check.
- Nessun messaggio/reaction Slack inviato, nessun invito bot, nessun ordine riprocessato o giro modificato in produzione. I messaggi ignorati gia' salvati non sono recuperati automaticamente; presenti anche messaggi precedenti all'ingresso del bot, che non hanno eventi ricevuti.
- Nessuna migrazione o nuova dipendenza. Aggiornare codice e riavviare web/worker per attivare il parser corretto; poi verificare un nuovo inoltro e riprovare Elimina sul giro errato. Deploy non eseguito nella sessione. API Slack usate solo per info/storico e metadati, token mai esposti.

## 2026-12-07 - Cascata aziende e parole chiave

- Su istruzione esplicita utente, disattivare un'azienda imposta is_active=False anche su tutte le parole chiave collegate; eliminare l'azienda elimina prima tutte le keyword collegate, comprese quelle inattive. Sostituito il precedente blocco 409 per associazioni.
- Operazioni atomiche nel commit della route PATCH/DELETE, con conteggio affected_keywords e logging. Lock del record azienda anche in creazione/riassegnazione keyword per coordinare le associazioni. Parole autonome e di altre aziende non coinvolte; snapshot etichette/coda conservati. La riattivazione dell'azienda non riattiva implicitamente keyword precedentemente spente.
- Conferma delete client esplicita su azienda e numero di keyword associate; refresh catalogo/layout e pulizia dell'editor keyword se il record e' stato eliminato insieme all'azienda. Cache labels-catalog4.
- Verifiche: 53 test Python etichette/Prezzi rapidi/IPP/raster e suite Node passati. Coperti cascata attive/inattive, autonomia keyword non collegate, snapshot, rollback completo su commit fallito, conferma con conteggio ed editor resettato. Sintassi/Jinja/diff check.
- Nessuna migrazione o intervento sui dati operativi eseguito. Aggiornare codice e riavviare web; le nuove azioni applicano la cascata senza gestione manuale delle associazioni.

## 2026-12-07 - Azioni catalogo a icone

- Aziende e parole chiave hanno tre azioni a icona: Modifica (matita), Disattiva/Riattiva (toggle), Elimina (cestino), con title e aria-label specifici e glifi decorativi aria-hidden. Riga flex responsive, pulsanti touch da 44px e delete riconoscibile.
- Modifica usa i form esistenti in modalita' editing per ID con Salva modifiche e Annulla modifica: PATCH aggiorna il record, incluso normalized e associazione keyword, senza creare duplicati o riattivare implicitamente record disattivati. Dropdown conserva il riferimento a un'azienda inattiva gia' associata, ma non permette nuove associazioni a inattive.
- Endpoint catalog/<kind>/<id> esteso a PATCH/DELETE con guardia staff e validazione prima di applicare i campi. Eliminazione azienda bloccata 409 se parole chiave la referenziano; keyword eliminabile dopo conferma esplicita, senza modificare snapshot di etichette gia' preparate. Catalogo e layout automatico ricaricati dopo ogni operazione.
- Verifiche: 51 test Python etichette/Prezzi rapidi/IPP/raster e suite Node etichette passati; coperti icone/accessibilita', editing per ID, conferma annullata senza DELETE, stato/riattivazione, cancellazione e riferimenti, duplicati/invalidi, permessi e snapshot conservati. Sintassi/Jinja/diff check. Nessuna stampa fisica o QA visuale dispositivo.
- Cache CSS/JS labels-catalog3. Nessuna migrazione o nuova dipendenza; aggiornare codice e riavviare web. Deploy non eseguito.

## 2026-12-07 - Layout automatico da aziende e parole chiave

- Cause verificate: product_labels.js classificava solo al click Verifica layout, azzerava il layout su qualunque input (anche prezzo/copie), e non classificava automaticamente dopo scelta articolo/archivio. Il classificatore centrale usava le parole chiave e lo stato delle aziende associate, ma non il nome azienda come criterio diretto.
- tools/product_labels.py: aziende attive riconosciute direttamente nelle righe 1-3 insieme alle parole chiave valide; normalizzazione maiuscole/accenti, esclusione vuoti, risultati deduplicati. Disattivare azienda esclude nome e parole collegate; parole autonome attive restano valide. Riga4 non usata.
- Client: classificazione automatica con debounce, abort e generazione per scartare risposte obsolete, dopo selezione, copia archivio, variazione testi, catalogo e rientro pagina. Prezzo/copie non invalidano i testi invariati. Forzature Standard/Catalogo rispettate; Verifica layout resta per retry. Errori espliciti, nessuna richiesta stampante in classificazione.
- Salvataggio coda restituisce anche automatic_layout: anteprima riallineata alla classificazione server, distinta da eventuale forzatura. Snapshot gia' in coda non modificati. Label selettore/istruzioni e cache JS labels-auto1 aggiornati.
- Verifiche: 49 test Python etichette/Prezzi rapidi/IPP/raster e suite Node etichette passati. Coperti azienda senza parole, accenti/disattivazione/deduplicazione, snapshot automatico e forzatura, anteprima automatica, prezzo/copie, rimozione match, stale e scelta esplicita durante richiesta. Sintassi/Jinja/diff check.
- Nessuna migrazione o stampa fisica, nessun deploy operativo eseguito. Aggiornare codice e riavviare web; prossimo riscontro anteprima Automatico con azienda/parola configurata e stampa reale.

## 2026-12-07 - Stampa etichette accessibile allo staff

- Corretto il rilascio incompleto: lo spostamento menu aveva conservato il backend dev e il lookup della vecchia API Developer. Tutte le route product_labels ora usano soglia live staff configurabile; ricerca articoli collegata a search.quick_prices_data gia' operativa per staff/agenti. Messaggio sessione client aggiornato, cache JS labels-staff1. URL storico invariato e coda privata per utente preservata.
- Migrazione zk9f0a1b2c3d dopo zj8e9f0a1b2c allinea sia weight sia minimum_role_id della voce Stampa etichette al ruolo staff del DB; normalizza eventuali FunctionAccessPolicy product_labels a minimo staff senza vecchie allowlist dev. Non altera policy di altre funzioni.
- Diagnosi live read-only: il menu etichette era gia' staff dopo la correzione manuale dell'utente; nessuna policy specifica etichette/Prezzi rapidi trovata. Prezzi rapidi operativo gia' staff/agenti: regressioni di accesso passate, vecchia prova Developer rimane separata.
- Verifiche: 47 test Python etichette/Prezzi rapidi/IPP/raster e suite Node etichette/ricerca prezzi passati. Coperti pagina/API e ciclo stampa per staff/office/dev, peso staff modificato, esclusione sotto soglia, datasource operativo, migrazione menu+policy/idempotenza/downgrade e policy estranee preservate. Sintassi/head/Jinja/diff check.
- Regola concordata aggiunta a new_chat_codex.md: bozza in Developer; al rilascio adeguare insieme menu/FK ruolo, backend, policy e API dipendenti al ruolo operativo corretto. Per Stampa etichette e Prezzi rapidi accesso staff; eventuali ruoli aggiuntivi gia' previsti restano.
- Nessun deploy o aggiornamento DB operativo eseguito. Attivazione: aggiornare codice, flask --app app db upgrade, riavvio web; non occorre correggere manualmente il pannello ruoli. Prossimo riscontro accesso con un account staff reale.

## 2026-12-07 - Menu Bacheche e Stampa etichette in Strumenti

- Verifica DB operativo read-only via SSH: Ordini fornitori (/supplier-orders) e Bacheca fornitori (/supplier-orders/board) sono voci distinte. Chiarimento esplicito utente: spostare Bacheca fornitori, mantenere la gestione Ordini fornitori in Strumenti.
- Migrazione zj8e9f0a1b2c dopo zi7d8e9f0a1b: categoria radice Bacheche, con Bacheca Ordini Fornitori (/supplier-orders/board), Bacheca Pacchi Aziendali (/holiday-orders/board), Bacheca Ordini Clienti (/kiosk/kiosk-ordini). Ordine delle tre voci come richiesto; eventuale categoria gia' presente riutilizzata senza duplicati.
- Stampa etichette (/developer/etichette) spostata da Developer a Strumenti e rinominata senza bozza; rimosso il collegamento nella Dashboard Developer e intestazione della pagina allineata a Strumenti.
- Route e permessi delle singole voci preservati, incluse le autorizzazioni backend dev delle etichette. Soglia Bacheche ricavata dai pesi live dei ruoli dei figli (staff nella configurazione letta), considerando anche eventuali figli preesistenti. Nessuna estensione delle autorizzazioni alle funzioni.
- Verifiche SQLite temporaneo: nomi/posizioni, upgrade ripetuto stabile, downgrade/upgrade, categoria preesistente con figlio agente, route/permessi/visibilita' figli conservati incluso ruolo dev ID 0, gestione fornitori lasciata in Strumenti. Head unica e parsing Jinja dei template/diff check passati.
- Nessun deploy o aggiornamento DB operativo eseguito. Attivazione: aggiornare codice, flask --app app db upgrade, riavvio web. Migrazione necessaria per menu DB-driven; prossimo riscontro voci navbar su account dev/staff/office.

## 2026-12-06 - Archivio con scanner e coda monitorata

- Archivio: ricerca dinamica, Invio/lettore, scanner condiviso e X pulizia/focus; selezione nasconde risultati e invalida richieste tardive. Copiate righe 1-4 mantenendo il prezzo3 suggerito dell'articolo selezionato. API cerca sia archivio storico sia schede native; barcode tramite collegamenti reali ProductLabelArticle/Articoli/Barcode, precedenza id_art sul codice legacy. Nessun abbinamento inventato per le righe storiche senza articolo.
- Submit rinominato Stampa etichetta: salva snapshot e mette in coda, che procede automaticamente mentre la pagina e' aperta/visibile; pausa polling all'uscita e ripresa alla riapertura. Elenco con etichetta, copie e stati In coda/In stampa/Errore, messaggio e recupero esplicito quando ammesso.
- Nuovo tools/product_label_queue.py: claim revisione prima di Print-Job, job ID/host/coda/stato persistiti; POST /api/queue/process interroga Get-Job-Attributes e avvia il prossimo queued. Stati IPP 3/4 in coda, 5/6 in stampa, 7/8 o completamento con errori restano errore. Solo stato 9 senza job-completed-with-errors elimina la voce; ProductLabel e archivio restano. Esiti incerti mai reinviati automaticamente; invii interrotti senza job ID diventano errore dopo 90 secondi.
- Nuova migrazione zi7d8e9f0a1b dopo zh6c7d8e9f0a: status/job_id/printer_host/printer_queue/printer_state/error/submitted_at su LabelPrintItem. Vecchie voci marcate errore da verificare per evitare ristampe involontarie; create_all e upgrade ripetuto compatibili. Cache labels-queue2.
- Verifiche: 33 test Python etichette/IPP/raster, suite Node schermata e modale rapida, sintassi/Jinja/head unica/diff check. Coperti barcode canonical/legacy, copia senza prezzo, risultati/stale/clear/scanner, stati/completamento/errori, privacy/replay, migrazione legacy/idempotente/downgrade e create_all.
- Controllo read-only sul server del vecchio job 21: IPP Job #21 does not exist. Trattato correttamente come esito non verificato, senza rimozione automatica e senza inviare stampe. Nessuna prova fisica nuova o QA visiva dispositivo eseguita.
- Attivazione: aggiornare codice, flask --app app db upgrade, riavvio web. Migrazione operativa e deploy non eseguiti. Prossimo riscontro: scanner archivio e ciclo completo coda su stampa reale; pagina aperta durante gestione coda.

## 2026-12-06 - Stampa Etichette nativa, ricerca e scanner

- Schermata Developer: titolo Stampa Etichette, sottotitolo richiesto Prepara le etichette e le invia alla stampante. Ricerca dinamica con debounce, Invio/lettore, annullamento richieste obsolete; risultati nascosti dopo selezione e risposte tardive invalidate. Barcode tramite scanner condiviso ZXing, X per pulizia/focus; scanner arrestato quando la pagina viene nascosta/chiusa. Editor non perso pulendo la ricerca.
- Rimossi pulsanti/route di export XLS e download LBX, istruzioni NAS/P-touch, funzione export_xls e dipendenza runtime xlwt. Archivio etichette e catalogo gia' nel DB conservati; seed storico e documenti sorgente restano solo provenienza, non servono alla stampa corrente.
- Lista per utente con Stampa per voce: snapshot/layout/copie inviati tramite print_label/IPP esistenti, voce mantenuta per verifica fisica. POST /developer/etichette/api/queue/<id>/print riservato dev, no-store, revisione consumata prima dell'invio per rifiutare replay/doppio invio con stessa revisione; nessun retry automatico. Errori chiari, refresh lista dopo errore e controllo stampante prima di nuovo invio.
- Selezione Developer propone prezzo3 reale corrente (zero distinto da assente), anche con scheda salvata. Copie/layout impostati prima dell'anteprima; prezzi italiani normalizzati al submit. Cache CSS/JS labels-native1.
- Verifiche: 25 test Python etichette/IPP/raster e suite Node Developer/modale rapida passati; coperti coda privata, snapshot, copie, revisioni/replay, errore con coda preservata, permessi, rimozione download, selezione/stale/clear e scanner lifecycle. Sintassi Python/Jinja e diff check. Nessuna prova fisica o QA visuale dispositivo in questa sessione.
- Nessuna nuova migrazione o stampa reale; aggiornare codice e riavviare web. La precedente zh6c7d8e9f0a resta necessaria per l'aggiornamento menu se non ancora applicata. Prossimo riscontro: ricerca/scanner e Stampa dalla lista sul dispositivo.

## 2026-12-06 - Pulizia menu Developer

- Nuova migrazione zh6c7d8e9f0a dopo zg5b6c7d8e9f: disattiva/nasconde la voce /developer/prezzi-rapidi e rinomina /developer/etichette in Stampa etichette - bozza (separatore tipografico nel menu). Operazione per route, compatibile con le diciture storiche prova/bozza.
- Dashboard Developer allineata: rimosso collegamento alla ricerca sperimentale e rinominato collegamento etichette. Route sperimentali conservate; Prezzi rapidi operativo Home invariato.
- Verifiche SQLite temporaneo: upgrade ripetuto, downgrade e nuovo upgrade; menu operativo preservato, singola head Alembic zh6c7d8e9f0a, parsing Jinja e diff check. Nessuna modifica DB operativo o deploy effettuati.
- Attivazione: aggiornare codice, flask --app app db upgrade, riavvio web. Migrazione necessaria per modificare il menu DB-driven sulle installazioni esistenti.

## 2026-12-06 - Accenti etichette: fallback font reale verificato

- Diagnosi read-only dal server: dati corretti (es. Baba con a accentata nel record 47), ma DejaVuSansCondensed-Bold.ttf assente. Famiglia gill ripiegava su Aileron Regular incorporato in Pillow, privo dei glifi accentati italiani; raster server riprodotto con quadratini. Berlin/Rockwell avevano invece DejaVu disponibili.
- tools/product_label_raster.py: aggiunto DejaVuSans-Bold.ttf tra i candidati gill, prima del fallback incorporato. Font gia' presente sul server, nessuna installazione o modifica dati.
- Verifiche: 14 test Python raster/IPP passati, inclusi condensed assente e copertura di 12 accenti per le tre famiglie. Eseguito il renderer corretto in memoria sul server senza deploy: test glifi 12x3 e raster con CAFFE/PERCHE/PIU accentati, minuscole e maiuscole; immagine ispezionata e accenti corretti. Nessun nuovo job fisico inviato.
- Nessuna migrazione o nuova dipendenza. Aggiornare codice e riavviare web; prossima verifica fisica sulla stampa di un articolo con accenti. Deploy non eseguito.

## 2026-12-06 - Prezzo 3 iniziale e Catalogo nero, prova job 21

- tools/quick_price_labels.py: all'apertura la scheda propone sempre il prezzo_3 reale dell'articolo selezionato, anche se la famiglia ha un prezzo salvato diverso. Zero preservato; prezzo3 assente resta vuoto, senza fallback al prezzo legacy. Testi/revisione della scheda conservati; il solo GET non salva modifiche.
- Catalogo in renderer e anteprima: tutte le aree prima bianche diventano nere, righe 1/2/3 bianche senza riquadri rossi, bordi prezzo/formato bianchi; aree prezzo/formato restano rosse. Standard invariato; riga4 mantiene rotazione 180 gradi. Cache CSS labels10.
- Verifiche: 13 test Python trasporto/raster/prezzo3 (scheda nuova/salvata, assenza/zero), suite Node modale e Developer passati; raster locale ispezionato visivamente con colori coerenti. Diff check.
- Su richiesta utente inviata esattamente una prova Catalogo alla Brother dal server tramite sorgenti locali in memoria, senza deploy o modifiche DB/file server: PROVA CATALOGO / LDAPP / TEST STAMPA / 75 cl, prezzo dimostrativo EUR 1.234,56. IPP job 21 accettato; Get-Job-Attributes immediato job-state 5 (elaborazione). Resa fisica ancora da confermare.
- Nessuna migrazione. Aggiornare codice e riavviare web per la funzione applicativa; prova gia' inviata senza attendere deploy. Prossimo riscontro: etichetta fisica e prezzo3 proposto su un articolo reale.

## 2026-12-06 - Correzione risorsa IPP verificata sul server

- Riscontro utente: The printer or class does not exist. Diagnosi read-only via SSH dal server applicativo, con sole richieste Get-Printer-Attributes: /print -> HTTP 200 / IPP 0x0406; /printers/print, /ipp/print e / -> IPP 0. La stampante pubblicizza ipp://192.168.1.125:631/ipp/print. Nessun Print-Job inviato.
- Causa: il trasporto introdotto prima trattava la destinazione CUPS print come percorso assoluto /print. tools/label_ipp.py ora traduce i nomi semplici in /printers/<nome>; i percorsi espliciti /ipp/print o /printers/print sono mantenuti. Host e queue attuali non richiedono modifiche.
- Verifiche: nove test trasporto IPP piu' due raster passati, suite Node modale passata; copertura URL HTTP e attributo printer-uri coerenti, nome coda e percorsi espliciti, escaping. Diff check. Nessuna stampa fisica o deploy eseguiti.
- Attivazione: aggiornare codice e riavviare web, nessuna migrazione o nuova dipendenza. Prossimo riscontro: Ricarica scheda e conferma Stampa dopo aggiornamento.

## 2026-12-06 - Stampa senza lp e recupero errori leggibile

- Errore riportato dall'utente coerente col guard su shutil.which('lp'): flusso applicativo dipendeva dal client locale non disponibile. Sostituito con singolo Print-Job IPP diretto in tools/label_ipp.py, stessi host/coda configurati, PNG 320 dpi e copie. Nessuna installazione sistema o job reale durante l'intervento.
- Client controlla risposta HTTP/IPP, ID richiesta e job annullato/abortito immediato; nessun retry automatico o redirect. Errori di rete/risposta indicano esito non verificato per evitare false certezze e duplicazioni. API preserva saved/revision e messaggio coerente.
- Modale: errore rosso scuro su fondo rosa chiaro con role alert; info su fondo bianco. Ricarica scheda attivo anche dopo errore GET/salvataggio/conflitto/rete, rilegge dati/revisione senza ristampa automatica; conferma Stampa separata. Stato ripristinato anche su shown tardivo. Cache asset aggiornata.
- Verifiche: sette test Python IPP e due raster passati; suite Node modale con errore post-salvataggio, ricarica GET e nuova revisione, e ricerca passate. Diff/sintassi verificati. Prova fisica e visiva dispositivo non eseguite.
- Nessuna migrazione o dipendenza nuova. Aggiornare codice e riavviare web; verificare connessione IPP dal server e stampa reale. Deploy non eseguito.

## 2026-12-06 - Correzione orientamento riga 4

- Correzione esplicita utente: 180 gradi rispetto alla verticale originale, non inclinazione di 10 gradi. CSS rotate(180deg) del solo testo e raster a 270 gradi invece dei 90 originali; pannello invariato. Cache CSS labels9 nei due template.
- Test raster e suite Node modale/etichette passati; nessuna stampa fisica o deploy eseguiti. Nessuna migrazione; aggiornare codice e riavviare web.

## 2026-12-06 - Scorrimento modale e layout etichetta

- Form della modale reso contenitore flex restringibile con overflow nascosto; body scorrevole e footer non comprimibile. Il form intermedio impediva il corretto dimensionamento del corpo nella modal-dialog-scrollable.
- Prezzi anteprima rapida e Developer in formato italiano con raggruppamento sempre attivo e due decimali (esempio EUR 1.234,56). Input italiano con migliaia normalizzato al submit rapido. Il raster stampava gia' in valuta italiana: aggiunti test espliciti.
- Riga 4: solo il testo inclinato di 10 gradi in senso orario rispetto alla verticale, pannello rosso invariato. Renderer ruotato a 80 gradi e testo contenuto/centrato nel pannello; anteprime aggiornate tramite span dedicato. Cache CSS/JS rinnovate.
- Verifiche: suite Node modale (anche valuta e payload), etichette Developer e ricerca passate; due test Python valuta/raster (entrambi i layout, dimensioni PNG e angolo) passati; diff check. Nessuna prova touch/visiva sul dispositivo o stampa fisica eseguita.
- Nessuna migrazione; aggiornare codice e riavviare web. Prossimo riscontro: scorrimento su telefono e inclinazione/prezzo sulla Brother. Deploy non eseguito nella sessione.

## 2026-12-06 - Ripristino apertura modale Stampa etichetta

- Causa verificata in static/js/quick_prices.js: showLabel dichiarata con const nel blocco di inizializzazione della modale, ma richiamata dal click dei risultati fuori dal blocco. Il click generava ReferenceError prima di aprire il riepilogo.
- Handler ora dichiarato nello scope condiviso e assegnato durante l'inizializzazione Bootstrap; mantenuti caricamento campi, anteprima e lifecycle esistenti. Rinnovata la versione dello script nel template per invalidare la cache.
- Verifiche: nuovo test Node del click reale del risultato, apertura, campi/anteprima, stato submit, cleanup, riapertura ed errore API; regressioni ricerca e installazione passate. Nessuna stampa fisica o verifica visiva sul dispositivo eseguita.
- Nessuna migrazione. Attivazione con aggiornamento codice e riavvio web; verificare Stampa etichetta su un risultato in Prezzi rapidi. Deploy non eseguito dalla sessione.

## 2026-12-05 - Prima bozza etichette nel menu Developer
- Quarta fase layout: bordi rossi assottigliati a 0,5 mm e allineati tra fascia prezzo e riga 4; testo rientrato di 1 mm e area grafica rientrata complessivamente di 3 mm dal taglio. Prova `print-5` inviata direttamente alla coda IPP; attendo conferma visiva.
- Terza fase stampa: individuato il job CUPS automatico abortito; invio diretto IPP `print` funziona. Orientamento corretto ruotando il raster portrait; helper a 320 dpi, pagina 70 mm, 3 mm di rientro finale, testo rientrato 1 mm, fascia prezzo e pannello laterale rossi separati da bordi allineati da 0,5 mm. Prova fisica `print-4` inviata, esito grafico in attesa. IPP non espone cutter; automatico disponibile solo app mobile Brother, quindi LDApp dovra' serializzare le copie e attendere conferma taglio manuale.
- Seconda fase: acquisiti i modelli Brother P-touch 25 mm in `config/product_label_templates`, con download protetto dalla schermata etichette; anteprima coerente con riga 4 verticale e colore testo Catalogo/Standard. I due XLS mantengono nome, intestazioni e cartella NAS collegati nei modelli. Nessuna stampa fisica verificata.

- Bozza `/developer/etichette`, voce menu e Dashboard Developer, accesso solo dev. Sei modelli: etichetta di famiglia (riga_1..4/prezzo/revisione), collegamenti espliciti agli articoli, aziende, parole chiave, archivio storico e coda per utente con snapshot/copie/layout. Riutilizzo rimuove solo suffisso finale -NN; prezzo3 assente non trasformato in zero. Nessuna modifica agli articoli ERP.
- Letti XLSM e due export XLS in docs/transport. Seed versionato di 1.710 etichette e 120 parole; nessuna associazione automatica delle vecchie righe senza codice articolo. Aziende inizialmente vuote perché il foglio mescola marchi e nomi di prodotto. Accenti fonte corretti: prima visualizzazione anomala dovuta al terminale. Ricerca e applicazione esplicita dell'archivio, editor aggiornabile, copie 1–999, lista persistente e privata, catalogo con attivazione e associazione parole/aziende.
- Due export nativi BIFF8 Layout_Catalogo.xls/Layout_Normale.xls, stesse 7 intestazioni e valuta dei campioni, righe ripetute per numero copie; non vengono cancellate dopo download. Anteprima solo del contenuto; stampa tramite programma esterno. Snapshot in coda non cambiano con modifiche successive. Logger product_labels/main e no-store; worker v34 esclude pagina/API/export da cache anche offline.
- Migrazione zg5b6c7d8e9f dopo zf4a5b6c7d8e, helper compatibilità create_all, seed idempotente e nuova dipendenza runtime xlwt==1.3.0. Verifiche: 25 test Python (8 nuovi etichette+17 prezzi) e 4 suite Node, export riletti con xlrd, AST/Jinja/head unica/diff check. Nessuna stampa fisica, QA visiva o import nel programma esterno certificati; nessun deploy o upgrade DB operativo eseguito.
- Contrasto Prezzi rapidi già consegnato separatamente nel commit 99cabe4, senza migrazioni. Per provare etichette: aggiornare dipendenze/codice, flask --app app db upgrade, riavvio web; verificare prodotto con annata, associazione storico, copie e i due layout nel programma reale. Dettagli in docs/product_labels.md. Commit/push della bozza distinto dalla correzione già deployabile.

## 2026-12-05 - Contrasto input Prezzi rapidi

- Corretto testo bianco sul campo bianco: i token globali usano superficie bianca e testo bianco per superfici diverse, quindi non erano una coppia adatta all'input. Campo e stato focus ora hanno testo/cursore scuri, sfondo bianco e placeholder leggibile. CSS limitato alla pagina prezzi e cache key prices-contrast2.
- Verifica della cascata CSS e diff check. Modifica isolata per deploy immediato con aggiornamento codice/riavvio web, nessuna migrazione o modifica dati. Commit/push separato prima della bozza etichette richiesta dall'utente.

## 2026-12-05 - Diagnosi operativa listino 3 assente da MatrixWS

- Controlli read-only su produzione e risposta nuova Matrix 500004/1 versione 20260001 ditta1. DB: 12.404 articoli, zero prezzo_3 valorizzati, 12.194 prezzi legacy presenti e 210 privi di entrambi. Codice operativo e064e7b. Il widget legge gli stessi valori del resolver centrale, senza causarne l'assenza.
- Batch diagnostico completato: HTTP200/status ok, 12.103 righe; restituiti M-PREZZO(1), M-COSTOULA, M-ALIVA ma nessun M-PREZZO(3) o altro campo listino equivalente. Ultimo import letto del5/12 ore09:17:44 riporta prezzo_3_returned=false e warning, pur restituendo success=true. Il parser app è già pronto per il campo mancante: interruzione confermata nell'output del servizio Matrix interrogato.
- Seconda criticità: 4.059 conflitti descrizioni nell'ultimo import provocano continue prima dell'aggiornamento prezzi, perciò non basterà aggiungere il campo Matrix per riallineare quei record. Nessun fix automatico o reimport eseguito; nessuna modifica articoli/configurazione/secret. Registrata sola diagnosi in docs/matrixws_price3_diagnostic.md.
- Prossimo punto: esporre/verificare il prezzo3 reale nel tracciato Matrix, separare aggiornamento prezzi e conflitti descrizione con riscontri/test, poi nuova importazione controllata. Non sostituire il prezzo commerciale con un calcolo dal prezzo1. Verifiche di questo intervento: SQL read-only, ultimi log operativi, risposta Matrix completa e lettura dei task/parser/resolver; nessuna modifica runtime o migrazione da collaudare/deployare.

## 2026-12-05 - Prezzi rapidi dalla Home e da desktop/telefono

- Promossa la funzione su `/search/prezzi-rapidi` con API e autorizzazione staff/agenti; pulsante Home dedicato. Clienti esclusi per default, listini/IVA/formattazione/ricerca invariati. Servizio comune tools/quick_prices.py con logger quick_prices/main e template search/quick_prices.html; vista Developer mantenuta sul medesimo servizio con controllo dev.
- Aggiungi a Home o desktop: link Windows .url scaricabile e da spostare sul desktop, copia URL stabile, istruzioni Android/iPhone e prompt installazione quando supportato. Manifest dedicato Prezzi LD con start_url della ricerca; identità, start_url e share_target della PWA LDApp invariati. Aggiunta azione rapida Prezzi nel manifest principale. Dopo richiesta login viene conservato next della ricerca.
- Service worker v33 esclude pagine/API/collegamento prezzi dalle cache anche offline; entrambi i manifest rivalidati e nuovo manifest nel calcolo versione. Nessuna nuova migrazione DB; nessun deploy o installazione sui dispositivi eseguiti. Dettagli e limiti dei prompt con LDApp già installata in docs/quick_prices.md.
- Verifiche: 17 test Python e 3 suite Node passati, AST/Jinja/JSON e diff check. Copertura ruoli Home/API, link Windows, ritorno login, manifest dedicato senza alterare identità principale, prompt/clipboard, ricerca e cache. QA reale Windows/Android/iPhone da completare sui terminali; precedente Edge headless bloccato dall'ambiente. Attivazione: codice aggiornato e riavvio web; aggiunta icona manuale una volta per dispositivo. Commit/push secondo procedura concordata.

## 2026-12-05 - Prova Prezzi rapidi nel menu Developer

- Implementata `/developer/prezzi-rapidi` con ricerca attiva e prezzi reali direttamente nei risultati; descrizione/codice/barcode, input/lettore e scanner condiviso, paginazione, svuotamento, retry e protezione da risposte obsolete. Layout responsive e tema comuni. Accesso pagina/API solo dev non configurabile, nessuna distribuzione definitiva agli operatori o modifica del manifest.
- API catalogo completo anche senza giacenza: 20 risultati/pagina, nessun conteggio globale o query immagini/giacenze; tutte le associazioni dirette barcode con precedenza id_art e fallback legacy cod_art. Listino autorizzato una sola volta/richiesta, nuovo helper centrale product_price_value senza duplicare query ruoli; formato/IVA/fallback/zero/mancante invariati. Nessun dato prodotto modificato.
- Migrazione zf4a5b6c7d8e dopo ze3f4a5b6c7d aggiunge voce DB Developer → Prezzi rapidi — prova, anche accessibile dalla Dashboard Developer. Service worker v32 esclude pagina/API dalle cache anche offline; logger developer/main. Dettagli in docs/quick_prices.md.
- Verifiche: 12 test Python (7 nuovi + 5 listini) e 2 suite Node passati; QA visiva tentata ma Edge headless fallisce all'avvio per GPU inutilizzabile. Restano da verificare resa e fotocamera su Windows/Android/iPhone e prestazioni sul catalogo operativo. Nessun deploy o migrazione DB operativo eseguiti. Per attivare: codice aggiornato, flask --app app db upgrade, riavvio web. Commit/push secondo procedura concordata.

## 2026-12-04 - Cronologia nel footer e nelle tre bacheche

- Spostato Cronologia nel footer della scheda Fornitori, accanto a Elimina/Archivia/Annulla/Salva. Aggiunto nello stesso punto alla scheda Ordini clienti `/kiosk` e a Pacchi aziendali. Viewer condiviso standard, modali seriali nel body, autore/ora Roma/prima-dopo, 50 eventi/pagina, errori/retry e scarto risposte obsolete. I pacchi mantengono lo Storico proposte distinto; Cronologia preserva sezioni non salvate. Gli ordini raggruppati mostrano gli eventi di tutti gli ordini inclusi.
- Nuova BoardCardEvent (customer/holiday), migrazione ze3f4a5b6c7d dopo zd2e3f4a5b6c, compatibilità create_all e nessun backfill di autori ignoti. Clienti: listener ORM transazionali su SlackOrder e materiali SlackOrderEvent, copertura Kiosk/Plancia/Horeca/PWA/Slack, conservazione dopo eliminazione e niente eventi su rollback/no-op. Autori LDApp e Slack distinti, payload materiali filtrati senza URL privati/token/IP.
- Pacchi: registro di modifiche/destinazioni/sezioni/archivio/colonne, versioni/approvazioni/quantità/preparazione/consegne e disponibilità/sostituzioni. Dispatch registra separatamente salvataggio Plancia e pubblicazione Bacheca riuscita, retry idempotenti. Log dedicato board_card_history e aggregato main; API staff per clienti e office per pacchi, no-store. Worker/PWA: v31 esclude le nuove cronologie dalla cache, senza reload forzati.
- Verifiche: 127 test Python e 18 suite Node passati, AST/Jinja, head unica ze3f4a5b6c7d e diff check. Aggiornate fixture pacchi ai tipi destinazione/schema successivo e mock DOM ai metodi già in uso, oltre ai nuovi test cronologia/attori/rollback/gruppi/dispatch/modali/cache. QA visiva browser/dispositivo non eseguita. Dettagli in docs/board_card_history.md.
- Nessun deploy, upgrade DB operativo o invio Slack reale. Per attivare: codice aggiornato, flask --app app db upgrade, riavvio web e worker ordini/Slack. Prossimo riscontro: pulsanti footer e registrazione delle azioni sulle tre bacheche dopo attivazione. Commit/push secondo procedura concordata.

## 2026-12-04 - Ricerca attiva e cronologia schede fornitori

- Campo fornitore della scheda bacheca con risultati immediati sotto l'input, ricerca compatta Rubrica, selezione esplicita, nome/codice/località, rimozione collegamento, debounce e scarto risposte obsolete. Testo modificato annulla l'ID precedente; un testo non selezionato richiede selezione o svuotamento prima del salvataggio.
- Pulsante Cronologia sulle schede esistenti: modale standard nel body, passaggio seriale e ritorno senza resettare campi/sezioni/allegati non salvati; autore, data/ora Roma, azione e differenze prima/dopo, paginazione 50, errori/retry e cleanup delle richieste alla chiusura. Cache history1. Nessuna ricostruzione delle azioni precedenti all'attivazione.
- Nuova tabella SupplierCardEvent e migrazione zd2e3f4a5b6c dopo zc1d2e3f4a5b, compatibile con create_all tramite helper esistente. Registro transazionale per creazione/modifica/eliminazione, fornitore, colonne, archivio, pagamento, allegati/sezioni e modifiche delle definizioni; editor bozze/conferme/PDF, arrivi, eventi attività direttamente collegate e spostamento automatico a lotti completati. Conservazione dopo cancellazione scheda/account; nessun evento persistente su rollback o replay. API history office, no-store; nessuna duplicazione dei binari e nessun backfill inventato.
- Verifiche: 59 test Python fornitori, 83 attività/esiti/albero e quattro suite Node passati. Coperti autore/differenze, eliminazione/conservazione, paginazione/permessi, assenza storico inventato, no-op/invalidi/revisioni/rollback, allegati, ordini/PDF/retry, arrivi/attività e migrazione nuova/ripetuta/incompatibile/offline/downgrade. AST/Jinja, head unico zd2e3f4a5b6c, diff check e log dedicato/aggregato OK. Sistemate le fixture fornitori con ruoli dotati di ID e tabelle attività richieste dalla bacheca attuale. QA visiva browser/dispositivo non eseguita.
- Nessun deploy o upgrade del DB operativo. Attivazione: codice aggiornato, flask --app app db upgrade, riavvio web/worker. Prossimo riscontro: verifica ricerca e Cronologia sulle schede reali dopo attivazione. Dettagli in docs/supplier_external_orders.md; commit/push secondo procedura concordata.

## 2026-12-02 - Pubblicazione ordini pacchi nella Bacheca

- Correzione della diagnosi precedente: `RouteOrderBoardEntry` inserisce la destinazione nella Plancia, ma la Bacheca `/kiosk` legge `SlackOrder`. Il dispatch festività salvava solo la nota della Plancia e lasciava `sent_at` e i riferimenti Slack vuoti: risultava quindi una bozza/non inviata, anche se la riga era visibile in Plancia.
- Il comando Metti in consegna ora pubblica il contenuto nel canale Slack del giro selezionato e crea/aggiorna il record `SlackOrder` consumato dalla Bacheca. Se Slack non è disponibile, conserva la riga in Plancia e mostra un comando Pubblica in Bacheca per riprovare; le destinazioni già pubblicate restano idempotenti. I giri senza canale Slack non sono selezionabili per questa azione.
- Per la destinazione Elthub già collegata ma ancora in bozza, la scheda espone Pubblica in Bacheca: il click riprende la pubblicazione senza duplicare la riga della Plancia. Nessun messaggio inviato durante questa modifica.
- La bacheca festività è stata rinominata Gestione pacchi aziendali; il comando Modifica scheda è arancio. Lo scadenziario ha ora fondo azzurro chiaro e barra del titolo blu. Nessuna migrazione o modifica ai dati. Verifiche automatiche non eseguite; per questo ritocco CSS basta aggiornare il cache-buster a holiday18. Deploy non eseguito.

## 2026-12-01 - Modifica quantità per tipo di pacco

- Ogni riga del riepilogo Pacchi ordinati ha Modifica quantità con modale Aggiungi/Togli, numero intero, nota facoltativa e anteprima del totale del tipo e dell'ordine. Navigazione seriale esistente, feedback/errori in modale e handler mostrati/ripuliti su shown/hidden; cache holiday7.
- L'azione workflow quantity applica direttamente la conferma tramite una nuova versione: variazione approvata per l'ordine approvato, nuova bozza per prototipo/proposta. Non riscrive composizioni/quantità delle versioni precedenti; conserva confezioni già preparate e consegnate. Riduzioni limitate alle non preparate e al totale assegnato alle destinazioni; annullamento integrale via colonna Annullati.
- Identità del tipo derivata da nome, prodotti/quantità e budget: il riepilogo unifica pacchi equivalenti tra versioni, così 20 preparati più 35 residui appaiono come 55 pacchi, 20 preparati. Si possono aggiungere altri pacchi di un tipo storico preservandone contenuto/budget. Eventuali budget specifici sono conservati nel JSON delle composizioni senza nuova migrazione.
- Fabbisogno, disponibilità residue, badge mancanze e quantità da destinare ricalcolati dal workflow esistente. Nuovi pezzi Da verificare; riduzioni rilasciano eccedenze con storico. Concorrenza protetta dalla revisione/lock già presenti; retry obsoleti rifiutati.
- Verifiche: 33 test Python passati (aggiunta/riduzione, tipo selezionato, preparate/destinazioni, storico/budget, bozze, equivalenze e invalidi) e undici suite Node, inclusa la nuova regressione modale quantità/preview/errori/retry/ritorno. Sintassi, head Alembic e diff check OK. QA visiva non eseguita per il limite browser già documentato.
- Nessuna migrazione o modifica ai dati operativi eseguita. Attivare con codice aggiornato e riavvio web; resta necessario lo schema z9e0f1a2b3c4 per le funzionalità precedenti se non applicato. Deploy non eseguito. Documentazione in docs/holiday_orders.md e project_map.md.

## 2026-12-01 - Cliente da Rubrica e scheda festività semplificata

- Campo cliente con ricerca attiva sulla API compatta della Rubrica (nome/codice/P.IVA/codice fiscale), selezione esplicita, debounce e scarto risposte obsolete. Collegamento customer_id validato come cliente attivo, con nome canonico letto dall'anagrafica; titolo ordine indipendente. Nomi legacy conservati senza abbinamenti automatici per omonimia.
- La scheda operativa usa il titolo come intestazione e il cliente come sottotitolo. In testa mostra l'elenco dei pacchi con quantità, budget e preparate, comprese le quantità già confezionate con versioni precedenti. Dati generali e destinazioni modificabili dalla nuova modale Modifica scheda.
- Prototipi e Storico proposte si consultano tramite pulsanti che aprono una modale dedicata e filtrata; creazione/copia versione in un ulteriore editor. Navigazione seriale con una sola modale/backdrop, ritorno alla vista precedente, controlli su busy e conferma scarto modifiche. I pulsanti e gli handler vengono ripristinati all'apertura e ripuliti alla chiusura. Salva sezioni invia soltanto testi/revisione, senza riscrivere dati generali.
- Migrazione z9e0f1a2b3c4 dopo z8d9e0f1a2b3: FK nullable customer_id e nome cliente esteso a 255 caratteri; nessun backfill ambiguo. Downgrade conserva la lunghezza per evitare troncamenti. Nessuna migrazione o deploy sui dati operativi eseguiti.
- Verifiche: 27 test Python passati (inclusi cliente canonico, nome live, fornitori/inattivi/ID invalidi, conservazione legacy, migrazione/downgrade e separazione template con ID univoci). Dieci suite Node su lookup clienti, navigazione modali, riepilogo pacchi, controller scheda, editor/storico proposte e regressioni lavorazione/disponibilità/sezioni/colonne. Sintassi, head Alembic unico e diff check OK. QA visiva su browser/dispositivo resta da eseguire per il limite browser già documentato.
- Attivazione: aggiornare codice, flask db upgrade fino a z9e0f1a2b3c4 e riavviare web. Prossimo riscontro: verifica visiva della nuova scheda e selezione delle anagrafiche sulle schede storiche quando necessario. Documentazione in docs/holiday_orders.md e project_map.md.

## 2026-12-01 - Feedback e click passaggio pezzi

- Verificato un difetto UI: errori di validazione, modifiche non salvate o rifiuti API erano mostrati soltanto dopo tutto lo storico della scheda e potevano restare fuori vista. Il menu proponeva inoltre sempre Da ordinare, anche se coincideva con lo stato sorgente.
- Ora ogni prodotto ha un messaggio accanto a Registra passaggio dei pezzi: validazione immediata (quantità positiva, stato diverso, nome sostitutivo), registrazione in corso, errore con dati conservati e retry, conferma al salvataggio. Il prodotto resta aperto con quantità aggiornate e il messaggio viene portato in vista. Eccezioni di lettura del form vengono intercettate dal controller.
- Destinazioni suggerite coerenti per Da ordinare -> In arrivo, In arrivo -> Arrivati, Da sostituire -> Sostituito con. Cache-buster fulfillment/workflow holiday5. Corrette anche due stringhe con accenti/separatori danneggiati nel riepilogo delle sostituzioni usate.
- Verifiche: nuovo test tests/test_holiday_supply_click.mjs attraverso il listener delegato e i due moduli reali; la versione precedente fallisce il controllo del messaggio inline, quella corretta passa. Testati blocco per dati non salvati, validazione, invio, pending, errore server, conservazione input, retry e conferma con prodotto riaperto. Suite fulfillment/workflow e 24 test Python passati; sintassi e diff check OK. QA visiva non eseguita per il limite browser già documentato.
- Nessuna modifica backend, migrazione o dato operativo. Attivazione con codice aggiornato e riavvio web; deploy non eseguito. Resta necessario raccogliere un eventuale messaggio effettivo del caso live se il salvataggio viene ancora rifiutato dopo l'aggiornamento: questa sessione ha verificato il codice locale, non la scheda di produzione.

## 2026-11-30 - Destinazioni per pacchi e tracciamento mancanze prodotti

- La scheda festività sostituisce il campo data generico con destinazioni multiple: quantità pacchi, data consegna richiesta, luogo, Consegna/Ritiro. Contatori per destinazione e globale; limiti sulle quantità assegnate/consegnate, appartenenza, destinazioni già servite e nuove proposte con totale inferiore alle assegnazioni. Ripartizione parziale consentita con residuo da destinare visibile.
- Disponibilità per prodotto residuo: Da verificare, Disponibili, Da ordinare, In arrivo, Arrivati, Da sostituire e Sostituito con (prodotto/codice/pezzi). Passaggi con conservazione quantità e storico before/after. Pulsante Tutti i prodotti presenti preserva le sostituzioni già registrate. Nessun confronto o mutazione delle giacenze ERP.
- Preparazione bloccata se i prodotti pronti sono insufficienti per il gruppo selezionato; l'impiego consuma le disponibilità dell'ordine e conserva le sostituzioni usate. Le variazioni approvate riallineano solo le quantità residue, con storia delle eccedenze rilasciate e nuova verifica per gli aumenti.
- Badge In attesa di prodotti automatico finché resta almeno un pezzo mancante/non verificato; scompare a copertura completa, senza cancellare note manuali. Codice stabile delle categorie introdotto per separare comportamento e nome visualizzato. Badge sintetici separati dai testi editabili.
- Migrazione z8d9e0f1a2b3 dopo z7c8d9e0f1a2: tre nuove tabelle (holiday_order_deliveries, holiday_order_supplies, holiday_order_supply_events), FK delivery_id sugli avanzamenti e codice sulle sezioni. Contatori/data legacy preservati; consegne pregresse riportate su destinazione da completare. Nessun deploy o modifica al DB operativo eseguiti.
- Verifiche: 24 test Python passati, compreso esempio completo 30 torroni/5 disponibili/20 in arrivo/5 da sostituire e sostituzioni caffè/bianco; conservazione consumi, badge/note, variazioni, quantità frazionarie, ripartizione 60 pacchi in tre destinazioni, storici e migrazione/downgrade. Quattro suite Node passate (workflow, fulfillment, sezioni condivise e colonne); sintassi, head Alembic unico e diff check OK. QA visiva non eseguita per il limite Edge già documentato.
- Documentazione in docs/holiday_orders.md e project_map.md. Attivazione: aggiornamento codice, flask db upgrade fino a z8d9e0f1a2b3, riavvio web; confermare i prodotti residui degli ordini esistenti e completare le nuove destinazioni. Verifica visiva su dispositivo da eseguire dopo attivazione.

## 2026-11-30 - Colonne configurabili e sezioni ordini festività

- Aggiunto «Configura colonne»: CRUD nomi, ordine e flag finale, nuova colonna nel footer sempre accessibile, rimozioni differite fino a Salva. Revisione dell'intera configurazione, lock ordinati e verifica occupazione inclusi ordini archiviati; cancellazione vietata se occupata e almeno una colonna obbligatoria. Salvataggi schede acquisiscono un lock condiviso sulla colonna per evitare corse con le cancellazioni.
- Migrazione z7c8d9e0f1a2 dopo z6b7c8d9e0f1: colonne In definizione (prima) e Annullati (ultima/finale), senza spostare ordini o duplicare nomi già presenti. Modelli HolidayOrderSection/HolidayOrderCardSection con cinque categorie: In attesa di prodotti, Completati, In lavorazione, Fatturazione, Consegna.
- Schede con editor formattato riusato da SupplierBoardSections (mappatura controlli e configuratore facoltativo; default fornitori invariato). Testi salvati con revisione della scheda, sanitizzazione rich_text, badge/anteprima sulle schede con contenuto e ricerca nei testi. Sezioni indipendenti dalle automazioni del workflow; modifiche non salvate bloccano azioni che potrebbero perderle.
- Verifiche: 16 test Python festività passati, inclusi CRUD colonne/conflitti/archiviate, sezioni/sanitizzazione/rollback, rendering template con ID univoci e migrazione/seed/downgrade con ordine esistente. Tre suite Node passate (workflow, colonne, editor sezioni condiviso con default fornitori), sintassi JS/Python, head Alembic unico e diff check OK. QA visiva non eseguita: resta il limite Edge documentato nella voce precedente.
- Aggiornati docs/holiday_orders.md e project_map.md. Nessun deploy o migrazione sui dati operativi eseguiti. Attivare con aggiornamento codice, flask db upgrade fino a z7c8d9e0f1a2 e riavvio web; verificare modali e badge su dispositivo. Il downgrade preserva le colonne aggiunte per non perdere ordini/personalizzazioni.

## 2026-11-30 - Prototipi, proposte e progressivi ordini festività

- Estesa la bacheca esistente: più ordini per cliente, versioni persistenti di prototipo/proposta/variazione con numero confezioni, budget per confezione e composizioni prodotto. Approvazione cliente registrata dall'operatore; lo storico conserva le versioni sostituite.
- La proposta approvata genera la lista prodotti con totale, quantità già nelle confezioni e residuo. Mancanze parziali gestibili con più composizioni sulle confezioni residue; una variazione non altera quelle già preparate. Bozze non cambiano il fabbisogno approvato; approvazione bloccata se la preparazione ha reso obsoleta la base della bozza.
- Preparazione incrementale per composizione e consegna incrementale per ordine. Schede mostrano Preparate X di Y e Consegnate X di Y. Controlli su superamento quantità, consegne rispetto alle preparate, revisione e appartenenza; eventi persistenti degli incrementi.
- Nuova migrazione z6b7c8d9e0f1 dopo z5a6b7c8d9e0: delivered_count e tabelle holiday_order_proposals/holiday_order_progress. Nessuna modifica ai dati operativi eseguita. Attivare con codice aggiornato, flask db upgrade e riavvio web.
- Verifiche: 11 test Python dedicati passati, incluso caso 50/30/10 con sostituzione parziale, budget/quantità, proposta obsoleta, retry e rollback, approvazione e vincoli, migrazione/downgrade con scheda preesistente. Test Node del controller passato per contatori, escaping, residuo, dati non salvati, payload, retry/ripristino disabled e cleanup. Sintassi e diff check OK. QA visiva non conclusa: Edge headless termina senza restituire DOM anche dopo il tentativo fuori sandbox; fixture locale .codex_tmp/test_holiday_workflow_ui.py.
- Confini della prima estensione: cliente e prodotti inseriti manualmente, nessun confronto/prenotazione/scarico giacenze, colonne manuali e incrementi positivi senza UI di rettifica. Dettagli in docs/holiday_orders.md. Prossima ripartenza: revisione del flusso con l'utente e verifica visiva su dispositivo dopo attivazione. Deploy non eseguito.

## 2026-11-28 - Prima bacheca ordini festivit?

- Nuova /holiday-orders/board con shell/tema/modali e layout colonne condivisi con le bacheche esistenti. Creazione/modifica manuale schede, ricerca nei testi, filtro festivit?/edizione, data prevista, cliente/recapito/riferimento, ordine e note; spostamento via selettore o drag desktop, archiviazione/ripristino.
- HolidayOrderColumn e HolidayOrderCard indipendenti dalle bacheche clienti/fornitori. Salvataggi con revisione obbligatoria e lock su scheda; accesso office con policy funzioni esistente. Nessuna automazione, sincronizzazione Slack/Trello o creazione attivit? collegata nella prima bozza.
- Migrazione z5a6b7c8d9e0 dopo z4f5a6b7c8d9: due tabelle, indice, quattro colonne iniziali Da preparare / In preparazione / Pronti / Consegnati e menu Ordini festivit? con riferimento al ruolo office.
- Verifiche: 5 test dedicati passati per CRUD/spostamento/archivio/ripristino, conflitto revisione, validazione senza scritture, permessi, compilazione template e migrazione con seed/menu/downgrade. Sintassi JS/Python, head Alembic unico e diff check OK. QA visiva su browser/dispositivo non eseguita.
- Nessun deploy o migrazione sul database operativo eseguito. Attivazione: aggiornare codice, flask db upgrade, riavvio web. Prossima ripartenza: rivedere la prima bozza con l'utente e definire colonne e funzionamento specifici.

## 2026-11-28 - Foto lotti nella scheda e testo condiviso con le attivit?

- La bacheca e il dettaglio scheda mostrano le foto delle attivit? lotti con anteprima/apertura diretta, data arrivo e indicazione dei cicli precedenti. Include tutti gli arrivi della scheda, anche se un arrivo successivo sostituisce i badge. Comprende ActivityPhoto e gli allegati immagine di esito.
- GET /supplier-orders/api/board/cards/<card_id>/lots/<file_kind>/<file_id>: accesso office tramite il decoratore esistente, verifica appartenenza alla scheda e attivit? lots, private/no-store. Non dipende dalla visibilit? personale dell'attivit?; nessuna copia dei file.
- Il dettaglio delle attivit? di arrivo espone source_context: testo ordine, note scheda/trasmissione, sezioni in testo semplice e righe ordine con quantit?. Lettura corrente dalla scheda, anche per attivit? gi? create; non ? uno snapshot. Gli allegati continuano a essere selezionati alla creazione.
- Verifiche: 25 test attivit? passati, incluso upload/completamento/apertura foto dalla scheda, accesso negato, appartenenza, secondo arrivo e testo nelle tre attivit? preesistenti. Sintassi JS e diff check OK. Suite test_supplier_board.py non eseguibile con la fixture attuale: i ruoli SimpleNamespace non espongono id richiesto dal decoratore; 9 errori in 5 test. QA visiva e deploy non eseguiti.
- Nessuna migrazione. Attivazione: aggiornare codice e riavviare web; verificare su dispositivo le foto gi? salvate e il testo ordine. File foto devono essere presenti nell'instance storage gi? usato dalle attivit?.

## Bacheca fornitori e attività all'arrivo (2026-10-24)

- Alla conferma `Merce arrivata`, la scheda passa a `In Attesa dei lotti` se è selezionato l'invio dei lotti; senza quell'attività passa a `Da Caricare`. Il cambio colonna aggiorna la revisione nello stesso commit dell'arrivo.
- Corretto l'accesso: Staff assegnato vede l'attività aperta e gli allegati, incluso il PDF ordine copiato dalla scheda. Admin scelto come destinatario dell'esito non vede l'attività mentre è aperta e riceve la notifica di completamento. Dev vede tutte le attività per controllo, ma riceve notifiche solo se rientra nei destinatari configurati.
- Il dettaglio si chiude dopo il completamento; le attività specifiche mostrano il pulsante `Attività completata`. Nessuna modifica a dati reali o migrazione.
- Verifiche: `test_activities` 24, `test_activity_events` 8, `test_activity_results` 34 e `test_activity_tree` 13 passati; `node tests/test_activity_create.mjs`, `node --check` sui JS interessati e `git diff --check` passati. Il mock DOM del test attività ora espone `selectedOptions` come nel browser.

## Diagnostica immagini MATRIXWS (2026-10-22)

- Prova servizio documenti vendita richiesta dall'utente: MATRIXWS `147`/schema `1`, versione `20260001`, ditta `1`, in lettura asincrona. Risposta batch HTTP 200/status `ok`, versione applicativa `2026.00.03`, `7928` righe con campi testata (`B-TIPO`, `B-SERIEBOLLA`, `B-NUMBOLLA`, `B-CODCLI`) e corpo (es. `B-DESCRIZ`, `B-QUANTITA`, `B-IMPORTO`). Il filtro `B-CODCLI = <codice>` in `TabellaCampi` ha restituito ancora tutte le `7928` righe (`747` combinazioni tipo/serie/numero, codici tipo `1,2,7,8,9,10`): questo formato non prova il filtro cliente e non va usato come feed cliente. La chiamata sincrona era andata in timeout dopo 60s; quella asincrona ha funzionato. Nessuna fattura salvata o mostrata in app; serve il tracciato Request effettivo di `147/1` per identificare filtro cliente e codici dei tipi fattura.
- Versione corretta indicata dall'utente: ripetuta la chiamata asincrona read-only `101001`/schema `4`, versione `20260003`, ditta `1`, `TabellaCampi` vuota. Batch `5896c008-ce04-11f1-a11f-ab418d41b530` accettato e concluso; HTTP 200/status globale `ok`, ma unico record interno `error`/`000` con descrizione vuota e senza immagini. Il tentativo precedente con `20260000` ha lo stesso esito. La versione non spiega il blocco; nessuna immagine importata o configurazione modificata.
- Su richiesta utente riprovato specificamente101001/schema4 (immagini prodotti), versione20260000 come prova diagnostica derivata dal servizio singolo: la versione della configurazione bulk non e' stata acquisita. Payload read/ditta1/TabellaCampi vuota; batch872f76ea-ce03-11f1-a11f-ab418d41b530 accettatoHTTP200/STARTED, prima lettura BATCH_NOT_FINISHED, poi risposta finaleHTTP200/status globale ok ma unico record dati error/000 senza descrizione, nessun campo immagine o articolo. Anche il nuovo tentativo bulk fallisce a livello applicativo; non e' una prova di assenza immagini. Nessuna importazione o modifica MATRIX; precedenti controlli collegamento riusciti restano validi.
- Controllo collegamento richiesto dall'utente: sullo stesso server/configurazione/secret, 1000/1 e500001/1 restituiscono HTTP200, status applicativo ok e3252 record reali ciascuno (circa14s/19s). Collegamento e autenticazione verificati positivamente: l'errore immagini non dimostra un guasto generale del canale. Nessuna importazione/persistenza dati o rinnovo secret effettuati. Prima dello stop erano stati avviati anche due batch read-only: giacenze1002/1 completato con24673 record/zero record errore; articoli500004/1 ancora BATCH_NOT_FINISHED all'unica lettura eseguita. Su indicazione utente, test e polling aggiuntivi interrotti: il primo esito positivo e' sufficiente. Il batch articoli gia' accettato resta lato MATRIX, non e' un task di importazione dell'app; nessuna revoca tentata.
- Letto Screenshot_22-10-2026_122038_100.73.106.104.jpeg (Gestione campi): Vista8 MAGANA, archivioMAGANA, adattatore vuoto, codice standard vuoto. Nessuna causa certa identificabile dalla schermata; nessuna modifica al servizio proposta/eseguita sulla base di ipotesi. Consultato POST /www/matrixws/batch/status sul batch335c1268-cdfd-11f1-a11f-ab418d41b530: HTTP200, Status=finished, Progress100, nessun dettaglio errore. La conclusione del batch non equivale al successo applicativo: la Response resta error/000. Ripartenza: leggere il log tecnico MATRIXWS relativo al servizio immagini tramite accesso gestionale/amministrativo; l'accesso disponibile via API non espone il dettaglio. Evitare altri tentativi equivalenti o nuovi screenshot dei campi gia' acquisiti. Nessuna immagine importata.
- Letti i due screenshot CONFWS del22/10 in transport: servizio100003/1 attivo, versione configurata20260000 (distinta dal20260003 del template esportato), Output/TS Commerce/JSON. Response: MAGANA.M-CODMAG -> uid, Tipo campo ID Prodotto e condizione Se ID esistente; WSTSCOMM.IMMAGINE -> base64, Tipo campo Valore ID Immagine; WSTSCOMM.RELATED-IMG -> related. Non sono ancora valori effettivamente ricevuti: i tag non provano contenuto Base64 ne' corrispondenza uid/codice articolo. Nuova lettura sincrona read con versione20260000 produce ancora error/000 senza descrizione. La versione non risolve il blocco; prossima verifica e' la scheda Gestione campi per conoscere sorgente/adattatore prima di proporre un servizio personalizzato. Nessuna configurazione MATRIX modificata o immagine importata.
- Acquisito e letto integralmente docs/transport/100003_1.json fornito dall'utente: servizio100003/schema1/versione20260003/operazione vuota/ditta1/TabellaCampi vuota. Prova letterale: HTTP200 senza JSON; seconda prova con la sola Operazione=read: HTTP200, status globale ok, record interno error/000 senza descrizione, nessun dato immagini. La versione corretta non risolve l'errore. Il template non contiene parametri articolo da valorizzare; prossimo dato necessario: schermate CONFWS Parametri e Response del servizio100003/1 per verificarne configurazione e campi in uscita. Nessun import o cambiamento al gestionale.
- Approfondimento autonomo: chiamata sincrona read-only 100003/1 nel formato standard (identificativi numerici, nessuna Versione, TabellaCampi vuota) restituisce anch'essa HTTP200/status globale ok ma record interno error/000 con descrizione vuota. Non dimostra assenza di immagini; contratto, configurazione e causa restano da accertare. Ricerca documentazione nel repository/server applicativo e sui percorsi web verificati senza risultato; nessuna sessione browser collegata disponibile per leggere CONFWS. Minimo dato esterno necessario: export Salva request di 100003/1; poi verificare la Response se non sufficiente. Nessun dato prodotto o configurazione MATRIX modificato.
- Il catalogo repository CONFWS-000.gam elenca 100003/1 (immagini singolo prodotto) e 101001/4 (immagini prodotti); 101001/1 riguarda invece le categorie. Corretto soltanto lo schema del profilo product_images in routes/settings.py da 1 a 4.
- Lettura diagnostica dal server applicativo, senza importazioni o rinnovo/persistenza del secret: EVWSASYNC ha accettato 101001/4 con versione 20260001, operazione read, ditta 1 e TabellaCampi vuota. Batch 335c1268-cdfd-11f1-a11f-ab418d41b530: iniziale BATCH_NOT_FINISHED, poi HTTP 200/status globale ok, ma dati contiene soltanto status=error/statusCode=000 e descrizione errore vuota. Nessun codice articolo o contenuto immagine restituito; la causa non e' determinata.
- Non implementato ne' avviato un import immagini; nessun prodotto/asset modificato e nessun deploy eseguito. Verifica AST e controllo profilo 101001/4 superati. Prossimo punto: acquisire da CONFWS i contratti Request/Response e versione di 101001/4 e 100003/1 prima di ulteriori payload o mapping ProductAsset. La correzione del test web richiede deploy e riavvio web.

## Fix target ruolo minimo per le attività (2026-10-21)

- Le soglie delle attività manuali ora conservano l’ID del ruolo scelto, e lista, dettaglio, azioni e notifiche leggono il suo peso corrente. Gli incaricati dei ruoli espliciti mantengono accesso per ruolo; i destinatari dell’esito possono aprire il dettaglio solo quando l’attività è chiusa.
- Modifica il form attività per inviare il ruolo soglia, non solo il suo peso. Aggiunta migrazione `z4f5a6b7c8d9` per i riferimenti soglia. I record già presenti mantengono il comportamento numerico precedente finché non vengono modificati: il peso storico non identifica con certezza il ruolo selezionato.

## Accesso ai dettagli delle attività completate (2026-10-21)

- L’endpoint di dettaglio ora usa gli stessi criteri di visibilità della lista e delle notifiche, includendo le attività concluse assegnate all’utente o ai suoi ruoli. Gli incaricati non devono più aprire solo le notifiche per consultare l’esito.
- Aggiunto test di regressione: entrambi gli utenti Staff assegnati possono aprire l’attività lotti completata e visualizzarne foto ed esito. Suite attività 20/20; nessuna migrazione richiesta.

## Invio lotti: upload foto e attività assegnate (2026-10-20)

- Una sola sezione per fotografare il lotto: pulsante “Scatta foto”, campo obbligatorio per il prodotto e caricamento nella tabella foto richiesta al completamento. Nell’area allegati dell’attività lotti sono ammessi documenti, così non si confondono foto senza etichetta con le prove lotto. Versione JS aggiornata; gli errori senza JSON ora riportano lo stato HTTP invece del messaggio generico.
- Corretto accesso: chi ha preso in carico un’attività resta autorizzato a vederla e lavorarci anche se nel frattempo scade o viene tolto il ruolo destinatario. I destinatari del solo esito accedono ai dettagli solo dopo la chiusura. Admin/Dev sono riconosciuti per ruolo, e le soglie accettano solo pesi di ruolo operativi configurati. Test coprono Home, elenco, detail e upload dopo scadenza; suite attività 19/19. Nessuna migrazione richiesta.

## Correzioni Rubrica Agente e situazione contabile (2026-10-20)

- Rubrica agente: un solo pulsante “Aggiungi contatto” crea contatto e numero e consente di associarlo a uno o più clienti già assegnati. La finestra nativa ad alto contrasto sostituisce il dialog Bootstrap per evitare problemi di interazione e stacking. Il contatto è condiviso con la rubrica aziendale; l’API verifica l’assegnazione di tutti i clienti selezionati. Nessuna migrazione richiesta.
- Allineate situazione clienti e scheda contabile al CSS/theme engine condiviso; tabelle leggibili su mobile tramite etichette di cella.

## Associazioni Agenti-Clienti (2026-10-20)

- Aggiunta in Impostazioni una schermata per associare agli utenti con ruolo attivo Agente una o più zone gestionali e/o clienti singoli cercati per nome, codice o P.IVA. Le zone includono anche i clienti futuri della zona; i singoli clienti si possono rimuovere senza cambiare le zone.
- Tabelle `agent_customer_zones` e `agent_customers`, migrazione `z3e4f5a6b7c8` dopo `z2d3e4f5a6b7`; le API validano agente, zone e clienti e salvano la sostituzione in transazione.
- Verificati: 3 test API, sintassi AST Python, parsing Jinja e sintassi JavaScript. Produzione non modificata; eseguire `flask db upgrade` dopo il deploy.

## Archivio attività, modifica e sottoattività ad albero (2026-10-15)

- Pulsanti Attività completate/aperte nella testata. Albero ricorsivo con rami conclusi fissati prima degli aperti, paginazione per alberi interi e filtri che mantengono il contesto. Modifica attività nella scheda riusa il form di creazione, precompila titolo/descrizione/incaricati/destinatari, controlla revisioni e registra prima/dopo. Correzioni dopo chiusura generano nuovi avvisi in-app/push a destinatari precedenti del ciclo e aggiornati; non riaprono implicitamente l’attività.
- Crea sottoattività dalla scheda durante la lavorazione, anche per Staff incaricato; stessi criteri di attribuzione/esito. Condivisione selettiva di file/foto della principale come copie private delle istruzioni. Visibilità discendente per incaricati della principale, nessuna visibilità automatica verso l’alto; destinatari di solo esito rimangono in sola lettura. Ufficio operativo sulla principale gestisce i rami collegati. Esiti figlie notificati anche agli incaricati della principale.
- Blocco completamento principale finché le figlie non sono completed/not_required, anche su API; figlie annullate non sbloccano automaticamente. Creazione su principale chiusa e riapertura figlia sotto principale chiusa vietate. Lock sulla radice, revisione principale, chiave retry e massimo8 livelli. Nessun reparent implicito. Migrazione y0b1c2d3e4f5 dopo x9a0b1c2d3e4 aggiunge parent_id indicizzato/FK RESTRICT e preserva le righe esistenti/create_all.
- Test dedicati:12 casi server per workflow Roviano/due riconte, gerarchia/privacy, condivisione/copie, ownership, retry/revisioni, modifica aperta/chiusa e avvisi, riapertura, profondità, paginazione e migrazione/SQL offline/downgrade. Test Node form esteso a edit prefill e contesto figlia; nuovo test renderer albero/pin/escape/genitore nascosto. Superate inoltre28 regressioni attività/esiti,53 fornitori e32 Celery:125 test Python complessivi, più3 test Node e controlli AST/Jinja/head/log. Collaudo visivo e push reali restano da fare dopo deploy; limite Edge della sessione precedente ancora presente.
- Produzione non modificata. Ripartenza: backup, deploy main, venv/bin/flask --app app db upgrade, riavvio web/tutti i worker/Beat; head y0b1c2d3e4f5. Dettagli operativi e permessi in docs/activity_results.md.

## Esiti attività, allegati e codici fornitore facoltativi (2026-10-15)

- Creazione manuale: destinatari esito obbligatori e separati dagli incaricati, con utenti multipli, ruoli esatti e peso minimo; stessi filtri/selezioni indipendenti. Esito persistente per destinatario alla conclusione/Non necessario/annullamento, unico nell’unione dei criteri. Home e Attività mostrano gli esiti non letti; consultazione del dettaglio/allegati in sola lettura per chi riceve soltanto l’esito. Riapertura non espone la nuova lavorazione ai destinatari del ciclo precedente.
- File/foto nelle istruzioni alla creazione e durante la lavorazione/esito, non più soltanto foto lotti. PDF/Word/Excel/JPEG/PNG/WebP, contenuto validato, limiti10 file/10MB ciascuno/50MB per fase, binari differiti nel DB e download protetto/no-store. Retry creazione confronta destinatari e digest file; revisioni/ownership per gli allegati correnti, istruzioni/storico conservati. Foto allegata alla lavorazione valida anche come evidenza lotti.
- ActivityResultRole/User, ActivityAttachment, ActivityResultNotice e campi aggiuntivi OperationalActivity; migrazione x9a0b1c2d3e4 dopo w8f9a0b1c2d3, preservante e compatibile create_all. Push dopo commit tramite task nella coda notifiche, recupero periodico ogni minuto per avvisi non inviati, nuova voce Task Celery. Nessun invio reale durante i test. Attività pregresse/automatiche senza destinatari esito non modificate retroattivamente.
- Ordini da gruppo: codice fornitore facoltativo anche alla conferma/rigenerazione PDF, colonna vuota se assente e nessun fallback al codice interno. In Gestisci prodotti: pulsante Definisci codice fornitore / descrizione, selezione matrice e salvataggio dei campi facoltativi tramite API dedicata ruolo40. Varianti condividono configurazione; PDF precedenti invariati. Configurazione ancora disponibile nell’editor ordine.
- Verifiche superate:113 test Python (28 attività/esiti incluse18 regressioni precedenti,53 fornitori,32 Celery); test Node creazione/selettori/multipart/retry/lifecycle e cache PWA; AST Python, Jinja, singola head Alembic e logging dedicato/main. Migrazione provata su SQLite isolato, schema create_all e SQL PostgreSQL offline, nessun DB operativo toccato. Collaudo visivo non completato: Edge termina senza restituire DOM; verifica dispositivi e push reali restano da eseguire dopo deploy.
- Ripartenza deploy: backup DB e foto lotti, pull, venv/bin/flask --app app db upgrade, riavvio web/tutti i worker/Beat; nuova head x9a0b1c2d3e4, nessuna dipendenza nuova. Verificare modale creazione, download, codice facoltativo e push su dispositivo abilitato. Dettagli in docs/activity_results.md e docs/supplier_external_orders.md. Produzione non modificata.

## Visibilita attivita per utente, ruolo e peso (2026-10-14)

- Corretto il bypass globale degli utenti ufficio (peso >=40): solo Admin/Dev (peso >=900) vedono tutte le attivita. Gli altri vedono l'unione di destinatari personali, ruoli esatti attivi e soglia minima esplicitamente assegnata. Stesso filtro per Home/conteggi/dettaglio/azioni/foto; nessuna visibilita automatica per chi crea.
- Nuova scelta Assegna per peso minimo, indipendente da ruoli/utenti. Assegnazioni etichettate nell'elenco e dettaglio, anche nella Home Admin/Dev. Migrazione w8f9a0b1c2d3 dopo v7e8f9a0b1c2: soglia nullable, preserva le attivita precedenti; compatibile create_all.
- Verifiche: 18 test attivita e 16 casi browser (due temi,320-1440px,ufficio/staff/Home Admin). Produzione da aggiornare tramite pull, db upgrade e riavvio web. Dettagli in docs/activity_visibility.md.

## Bacheca: ordini esterni, pagamento e allegati (2026-10-14)

- Campo Ordine facoltativo e Note da trasmettere separate, contrassegno/termini/data pagamento, allegati multipli con download protetto e sostituzione atomica. PDF generato separato; ordini esterni collegati al gruppo e modificabili dalla scheda, Rubrica facoltativa e colonna obbligatoria.
- Filtro gruppi immediato su nome e note, conteggio e ricerca persistente nella scheda browser. Parametri URL di apertura consumati una volta: salvataggio prodotti e chiusura ricaricano senza riaprire la modale.
- Migrazione v7e8f9a0b1c2 dopo u6d7e8f9a0b1, compatibile create_all. Nuova dipendenza olefile 0.47. API JSON compatibili, multipart transazionale con revisioni, chiave univoca per retry esterni. Area fornitori esclusa dalla cache PWA (v30).
- Verifiche: 52 test fornitori/PDF/migrazioni/nuovi allegati e pagamento + 13 regressioni attivita, test cache PWA online/offline, browser a 320/1440 px con template reali e API simulate (salvataggio/chiusura/ricaricamento, filtro, modali, multipart). Produzione da aggiornare successivamente: pull, installazione requirements, db upgrade e riavvio web; istruzioni in docs/supplier_external_orders.md.

## Attività manuali e destinatari multipli (2026-10-14)

- Pulsante Nuova attività per ufficio/supervisori (peso >=40), titolo e istruzioni, uno o più ruoli e/o utenti. Filtro utenti a partire da un ruolo, ricerca nome/cognome e selezione multipla; selezioni conservate cambiando filtro. Ruoli dinamici secondo appartenenze attive; utenti espliciti restano destinatari anche cambiando ruolo. Una sola attività condivisa, stesso workflow/presa in carico/storico delle attività esistenti.
- OperationalActivity.description/client_key e ActivityTargetUser; migrazione u6d7e8f9a0b1 dopo t5c6d7e8f9a0, preserva le attività precedenti e compatibile con create_all. POST /activities/api idempotente; GET /api/assignees riservato40, solo utenti operativi attivi (ruoli >=30), massimo100 risultati per ricerca. Visibilità unione ruoli/utenti senza duplicati; ricerca elenco estesa a titolo e istruzioni.
- Verifiche:13 test attività e migrazioni +44 regressioni fornitori, PWA,14 casi browser (due temi,320-1440px,ufficio/staff/Home), inclusi filtri utenti, destinatari combinati, retry e dettaglio manuale. Produzione non modificata: pull, venv/bin/flask --app app db upgrade e riavvio web; nuova head u6d7e8f9a0b1.

## Area Attività: prima versione operativa (2026-10-14)

- Nuova pagina /activities e voce menu interna peso30; riepilogo Da fare prima delle azioni rapide della Home, fino a5 attività aperte raggruppate per arrivo e link diretto al dettaglio. Filtri stato/fornitore/riferimento, conteggi, paginazione30 e aggiornamento leggero solo a pagina visibile, senza sovrascrivere le modali aperte.
- models.py: SupplierArrival, OperationalActivity, ActivityTargetRole, ActivityEvent, ActivityPhoto. Migrazione t5c6d7e8f9a0 dopo s4b5c6d7e8f9,5 tabelle/indici/menu, compatibile create_all. Arrivo identificato da event_key univoca e attività univoca per coppia arrivo/tipologia; controlli revisione/lock per presa in carico e azioni. Storico autore/data/nota e ciclo di lavorazione per riaperture.
- routes/activities.py e tools/activities.py: destinatari per ruoli attivi esatti, non soglia staff; ufficio peso40 supervisiona tutte le attività e configura i ruoli delle3 azioni tramite AppPreference activities.supplier_arrival.routing. Default ruolo Staff se presente; se manca occorre configurare destinatari prima dell'arrivo. Regole nuove si applicano ai nuovi arrivi, quelle già assegnate restano sulle attività esistenti.
- Bacheca: Merce arrivata · crea attività su schede esistenti non archiviate/non bozza apre conferma con data, consegna parziale e prodotti/note. Conferma crea controllo merce, invio lotti e sistemazione; retry della stessa event_key non duplica. Arrivi successivi hanno checklist separate, anche parziali (nota prodotti richiesta). Collegamento ritorno apre la scheda corretta incluse archiviate; creazione ordine/data prevista non attivano lavori.
- Azioni condivise: prendi in carico/rilascia/completa; altra persona non modifica l'incarico altrui salvo supervisione40. Lotti: almeno una foto della lavorazione corrente oppure Non necessario con motivo. Riapri/annulla riservati40 e motivati; riapertura mantiene storico/foto precedenti ma richiede nuove evidenze. Copertura dei singoli prodotti resta controllo operativo manuale nella prima versione.
- tools/activity_photos.py: JPEG/PNG/WebP max8MB e20MP, normalizzazione JPEG2048px, fino a20 foto/ciclo con etichetta prodotto. File sotto Flask.instance_path/activity_photos, esclusi dal git e da static, download autenticato e stessi permessi attività, rimozione solo ciclo corrente aperto. Upload multipart richiede header X-Requested-With del client; rollback DB ripulisce il file appena creato. Includere DB e directory foto nei backup.
- PWA service-worker v29: /activities e sotto-route, JSON e foto, sempre rete senza Cache Storage/fallback offline; impedito riuso dati del precedente accesso. Nessuna dipendenza nuova o modifica Celery. In questa fase attività persistenti nell'app: invii push, promemoria/scadenze ed eventi di altri contesti restano da collegare nel passo successivo.
- Verifiche:10 test workflow/autenticazione/ruoli/revisioni/arrivi/routing/foto/migrazione +44 regressioni supplier; tests/test_activity_service_worker.mjs cache online/offline. QA browser .codex_tmp/test_activities_ui.py14 casi (2 temi,320/360/430/768/1440,ufficio/staff/Home), più10 regressioni bacheca; anteprime .codex_tmp/activity_*.png controllate visivamente. Sintassi JS e diff check completati.
- Produzione non modificata. Dopo il pull: venv/bin/flask --app app db upgrade, normale riavvio web e aggiornamento della PWA. Head attesa t5c6d7e8f9a0. Primo uso: Attività > Ruoli destinatari, poi scheda fornitore > Merce arrivata. Prossimo punto: revisione con l'utente e collegamento degli avvisi push alle attività persistenti.

## Bacheca fornitori: colori badge per sezione (2026-10-13)

- SupplierBoardSection: badge_fill/badge_text/badge_border nullable, migrazione s4b5c6d7e8f9 dopo r3a4b5c6d7e8. I valori null mantengono i colori del tema delle sezioni esistenti; modifiche successive immediate sulle schede, nessuna modifica dei testi.
- Configura sezioni: tre selettori colore indipendenti con anteprima dal vivo e Usa colori del tema; badge colorati anche nell'elenco configurazione. API serializzano i colori nelle definizioni e nei contenuti delle schede, validano #RRGGBB, normalizzano minuscolo e preservano valori omessi nei client precedenti. CSS usa variabili per riempimento/testo/cornice, frontend applica soltanto valori esadecimali validi; cache sections2.
- Verifiche:44 test supplier passati (3 nuovi per colori/validazione/migrazione ripetuta e downgrade);10 casi browser su2 temi e320/360/430/768/1440px con anteprima, persistenza sul badge, riapertura e ripristino tema. Sintassi JS e diff check. Produzione non aggiornata: dopo il pull, venv/bin/flask --app app db upgrade e normale riavvio web; nuova head s4b5c6d7e8f9.

## Bacheca fornitori: sezioni configurabili e testo formattato (2026-10-13)

- models.py: nuove SupplierBoardSection e SupplierBoardCardSection, relazione contenuti per scheda con vincolo univoco e cascata su scheda/sezione. Migrazione r3a4b5c6d7e8 dopo q2f3a4b5c6d7: due tabelle, indici e undici sezioni richieste (nuove annate/prodotti, omaggi, anomalie, prezzi, contributi, fine anno, interventi, anomalia sistemata, consegna parziale). Compatibile con tabelle precreate da db.create_all; dati/note/ordini esistenti conservati.
- routes/supplier_orders.py: catalogo e conteggi contenuti nel GET board; GET/POST sections, PUT/DELETE sections/<id>, stessi permessi bacheca peso40. CRUD nome/posizione con validazione, revisioni e controllo utilizzi al delete confermato; eliminazione rimuove anche testi nelle schede archiviate e incrementa la revisione delle schede interessate. Salvataggio scheda accetta sezioni parziali, sanitizza prima di scrivere, preserva testi nei soli spostamenti; revisione esplicita evita sovrascritture obsolete.
- tools/supplier_board_sections.py: formato HTML a soli tag consentiti e senza attributi (elenchi annidati, grassetto/corsivo/sottolineatura, paragrafi), esclusione script/iframe/svg ecc., testo semplice per ricerca e assenza contenuti vuoti. Massimo100 definizioni e20.000 caratteri HTML/sezione; nessuna nuova dipendenza runtime.
- board.html e supplier_board_sections.js/css: Configura sezioni sulla bacheca, editor dedicato dentro la modale, Applica/Annulla/Svuota, toolbar elenchi/rientri e Tab/Maiusc+Tab, sanitizzazione incolla. I testi applicati compaiono nel corpo e si memorizzano con Salva scheda; badge con popover formattato hover/focus/touch, chiusura esterna/Escape, una sola anteprima aperta. Ricerca estesa ai testi. Modali body-mounted, shown/hidden rebind; mobile editor a vista dedicata e footer scheda su due colonne. Cache sections1.
- Verifiche: 41 test supplier (8 specifici sezioni/migration +33 regressioni), migrazione ripetuta e su tabelle create dai modelli, CRUD/revisioni/permessi/cascate, sanitizzazione e liste annidate. Browser .codex_tmp/test_supplier_board_ui.py:10 casi,2 temi,320/360/430/768/1440px, comandi reali dell'editor, roundtrip, hint/configurazione/errori e regressioni scheda. Anteprime mobile/desktop bacheca/editor/config in .codex_tmp/supplier_sections_*.png controllate visivamente; sintassi JS e diff check.
- Produzione non aggiornata da questo intervento. Dopo il pull, dalla directory del progetto eseguire venv/bin/flask --app app db upgrade prima del normale riavvio web; head attesa r3a4b5c6d7e8. Prossimo punto: revisione della struttura con l'utente sulla bacheca aggiornata.

## Agenda: apertura rapida modale versamenti (2026-10-13)

- Individuati due colli di bottiglia: openDepositModal attendeva banche/assegni/versamenti in sequenza prima di show; deposit-available-checks ricostruiva ricorsivamente tutte le giornate precedenti con caricamenti ORM dei movimenti.
- routes/cassa.py riusa _calculate_progressive_saldo_versabile_fast(d), gia' usato dalla preview, con snapshot valido e aggregazione SQL precedente alla data scelta. api_list_deposits esclude caricamenti di vendite/spese/movimenti cassa/POS non usati. Nessuna modifica schema o scrittura dati contabili.
- static/js/agenda.js mostra subito la modale e avvia tre letture in parallelo; selezioni precedenti pulite, salvataggio bloccato finche' banche/assegni non sono disponibili. Generazione/data scartano risposte obsolete dopo chiusura/riapertura; doppio clic non duplica richieste, shown/hidden configurano lo stato del pulsante. Cache agenda deposit-speed1.
- Verifiche: test_deposit_performance.py 13 casi (9 regressioni contabili + 4 specifici), numero query invariato su 1/181 giornate, confine data/centesimi/snapshot validi e stale, nessun caricamento movimenti estranei; test_deposit_modal.mjs apertura immediata, parallelismo, doppio clic, risposte obsolete, errore/ripresa. Browser Agenda esistente 6 casi su 2 temi e 360/430/1920px; sintassi JS e diff check. Tempi effettivi in produzione non misurati; applicare il normale deploy web e verificare il KPI. Produzione non modificata da questo intervento.

## Celery: code per contesto, deduplicazione e contatori skip (2026-10-13)

- Implementati quattro contesti: gestionale (MATRIX/file/diagnostica), notifiche (push, notifiche contabili, link pagamento), spedizioni (Poleepo/tracking), background (mailing/mailbox/social/altre task). tools/celery_contexts.py e task_routes instradano producer automatici/manuali; prefetch1, worker solo e hostname distinti nei template deploy/systemd. CELERY_CONTEXT_QUEUES_ENABLED default false mantiene compatibilita' con l'installazione seriale finche' non sono attivati i nuovi consumer.
- tools/celery_runtime.py e FlaskContextTask.apply_async: prenotazione atomica Redis/Lua prima della pubblicazione per import e periodiche, identita' condivisa per alias giacenze/barcode, skip queued/running conteggiato senza pubblicare un altro messaggio. Notifiche per pratiche e campagne diverse mantengono identita' separate. Ritorno skipped terminale e marker impediscono stati fantasma nel monitor. Pubblicazione fallita libera la prenotazione; retry/trasferimenti mantengono owner e non duplicano i conteggi. Task legacy spostate dalla coda originale al contesto corretto senza risultato prematuro.
- Esecuzione gestionale serializzata anche da lease di contesto; lease task rinnovata ogni15s, timeout180s. Scadenza in coda identica a expires broker (default30min quando assente, dopo ETA quando previsto). Cleanup consumer task_revoked e reaper Beat idempotenti, anche dopo indisponibilita' prolungata; token evita che un vecchio owner cancelli la prenotazione nuova. Crash/perdita rinnovo liberano lease inattive, segnalate separatamente. Un Redis non disponibile blocca ammissione/dispatch; non promette exactly-once degli effetti applicativi. Una task gia' in corso conclude normalmente quando si cambia pausa.
- Pannello Developer esteso con contesto/coda, stato operativo, skip24h/cumulativi e percentuale, queued/running/expired distinti, ultima durata e media24h, errori e lease scadute. Richieste bloccate dalla pausa escluse dagli skip. Percentuale = skip/(avvii+skip valutati24h), avviso da almeno5campioni con skip>=25%, nessuna modifica automatica delle frequenze. Azzera totali con conferma, ruolo999 e revisione corrente conserva storico24h/durate e non altera la configurazione. Poll aggiorna metriche senza sovrascrivere editor aperti. Cache celery2, tema/mobile e lifecycle modale conservati.
- Attivazione preparata: sudo bash deploy/install_celery_contexts.sh dopo deploy codice. Verifica sorgenti/unit prima dello stop, backup, stop controllato senza kill import attivo, installazione3istanze + worker background, flag in .env.local e controllo prontezza PID/code tramite tools/check_celery_workers.py prima di avviare web/Beat. Errori attivazione -> ripiego seriale che consuma anche code nuove. docs/deploy.md aggiorna procedura e servizi da riavviare nei deploy successivi. Nessuna nuova migration o dipendenza runtime; fakeredis[lua] soltanto nei requirements-dev per QA.
- Verifiche:32 test gestione Celery/runtime/API/scheduler e due worker reali su broker memory +3 regressioni pausa import; concorrenza8producer, un solo messaggio broker, contesto seriale con notifica completata mentre l'import e' ancora attivo, scadenze/revoche contate una volta, lease/owner/retry/crash, Redis/pubblicazione/DB offline, marker worker e permessi/reset; salti di singoli elementi non confusi con task interamente skippata e lock legacy non contato due volte nella percentuale. Dieci casi browser reali2temi320/360/430/768/1440px: metriche/durate/avvisi, reset con errore/retry e storico conservato, modali e regressioni comandi. Anteprime desktop/mobile ispezionate. Bash -n e systemd-analyze verify eseguiti su Linux con file temporanei: servizi non modificati. Sintassi JS e diff check passati.
- Stato produzione verificato in sola lettura: checkout239b703, Web/worker/Beat attivi; NAS circa4GB RAM e2GB disponibili al controllo. Questo intervento non ha deployato codice, modificato DB/Redis operativo o attivato worker: prossimo punto e' deploy main + attivazione sudo dello script. La pausa/import settings correnti sono preservati; verificare prontezza quattro worker, indicatore code separate e metriche dopo attivazione. Un riavvio ordinario senza script mantiene il routing seriale, con deduplicazione/metriche gia' disponibili nel codice aggiornato.

## Produzione: rimosso blocco Git al deploy Celery (2026-10-12)

- Il pull 39d7f0f -> a8834e3 era bloccato dai due file config/celery_app.py e config/celeryconfig.py modificati direttamente per la pausa operativa del10/10 e da tools/import_pause.py ancora untracked. Confrontati tutti e tre byte per byte con il commit c4ce0ff: nessuna modifica ulteriore da preservare oltre alla pausa gia' versionata.
- Backup dei tre file in /home/tecno/ld-flask-app-working/.codex_tmp/deploy_unblock_20261012T100110Z; ripristinati soltanto i due file tracciati, spostato soltanto il terzo nel backup, completato git merge --ff-only a8834e3. Verificati HEAD e contenuti dei tre file contro HEAD; git status dei percorsi ora vuoto. Gli altri file locali, allegati e immagini di produzione non sono stati toccati.
- .env.local verificato invariato tramite hash; MATRIX_FILE_IMPORTS_PAUSED=true conservato. Nessuna modifica DB, riavvio o import eseguito. Il checkout server contiene ora il pannello Celery, ma i processi ancora avviati usano il codice precedente.
- Ripartenza: l'utente puo' riprendere il deploy normale e riavviare web/worker/Beat per attivare il pannello; controllare poi l'heartbeat del nuovo scheduler. Il commit di questo aggiornamento stato e' solo documentale; il successivo pull non ha piu' i conflitti dei tre file Celery.

## Impostazioni Developer: gestione task periodiche Celery (2026-10-10)

- Nuovo tile Task Celery nelle Impostazioni, visibile soltanto con peso ruolo999. Pagina /settings/celery-tasks; GET /settings/celery-tasks/data e POST /settings/celery-tasks/<name> con gli stessi controlli login/Developer. Tabella delle13 schedulazioni esistenti: nome, tipologia, frequenza leggibile, stato e Play/Pausa/Elimina; editor inline espandibile per intervalli da1minuto a31giorni o calendario cron con fasce/giorni/mesi, timezone Europe/Rome.
- Persistenza nella tabella esistente AppPreference, chiave celery.periodic_tasks/value_json: stati, frequenze, tombstone eliminate, revision, updated_by/updated_at. Nessuna migration, task/function/args/options non modificabili dall'input. Revisione ottimistica e lock del record impediscono sovrascritture tra sessioni; calendario/intervalli invalidi non salvati. Elimina rimuove la schedulazione con conferma, Mostra eliminate permette Ripristina in pausa senza riattivazioni implicite. Play abilita la frequenza, non forza un'esecuzione immediata.
- tools/celery_scheduler.py/PreferenceScheduler estende il PersistentScheduler installato e legge il DB ogni5s. Configurazione attiva senza riavvio; conserva last_run_at/conteggi delle task presenti e gli argomenti fissi, invalida heap dopo modifiche, persiste lo stato Beat. Nuove attivazioni pianificate dal momento di abilitazione, senza recuperare intervalli persi. In indisponibilita' della configurazione sospende gli invii periodici fino al recupero e segnala lo stato tramite heartbeat Redis30s, visibile nella pagina.
- FlaskContextTask rilegge la configurazione prima delle task gestite e salta quelle in pausa/eliminate, anche manuali o gia' in coda; include alias giacenze/barcode MATRIX. Una task gia' in corso termina. Gli invii manuali di campagne/pagamenti e le altre funzioni non presenti nel catalogo periodico restano indipendenti.
- Pausa MATRIX/file del precedente intervento preservata: MATRIX_FILE_IMPORTS_PAUSED in .env.local resta fallback iniziale; il primo salvataggio memorizza tutti gli stati correnti. Play/Pausa import MATRIX/file agiscono in gruppo anche sulla diagnostica, mantenendo eliminate le schedulazioni cancellate; Play su singola riga abilita solo quella task. Il DB diventa fonte di verita' dopo il salvataggio, senza modificare .env o richiedere riavvii per le azioni della UI.
- Pagina/modale su motore grafico condiviso, tema/scala, tabella desktop e schede mobile; contrasto pannelli corretto dopo controllo visivo. Modale nel body con stacking dedicato, shown/hidden ripristinano pulsanti/handler, chiusura bloccata durante richiesta, errori/retry e cleanup. Poll heartbeat non sovrascrive modifiche in corso.
- Verifiche:9 test API/DB SQLite isolato/scheduler reale (permessi/tile, default/pausa esistente, play/delete/restore, validation/conflitti, args, reload/restart/tick, DB offline e task in coda) +3 regressioni pausa import;10 casi browser Edge su template/base/CSS/JS reali con2temi e320/360/430/768/1440px, errori/retry, frequenze, conflitto, conferma riutilizzabile sopra backdrop, delete/restore e comandi in gruppo. Anteprime mobile/desktop ispezionate; task registrata eredita realmente FlaskContextTask, scheduler configurato correttamente; sintassi JS/diff check passati. Nessun import o invio reale eseguito.
- Attivazione: deploy main e primo riavvio web/worker/Beat per caricare il codice e il nuovo scheduler; nessun DB upgrade. Dopo il deploy le modifiche si gestiscono dal tile senza ulteriori riavvii. Questo intervento non ha deployato il pannello ne' modificato la configurazione di produzione: gli import restano sospesi come nel precedente aggiornamento. Verificare heartbeat applicato e controlli sui dispositivi dopo deploy.

## Pausa temporanea import MATRIX/file per diagnosi rete (2026-10-10)

- Su richiesta utente, pausa attivata in produzione il 10/10/2026 alle 11:51 Europe/Rome: MATRIX_FILE_IMPORTS_PAUSED=true aggiunto a /home/tecno/ld-flask-app-working/.env.local. Restano conservate le frequenze originali: articoli/giacenze ogni5min, anagrafiche ogni30min 6-22, barcode06:20, estratti conto ogni30min anche notturni.
- tools/import_pause.py definisce i dieci task MATRIX/file e diagnostici sospesi. config/celeryconfig.py esclude le cinque schedulazioni relative; FlaskContextTask in config/celery_app.py salta anche le richieste manuali/in coda con success=True, skipped=True, reason=imports_paused, ripulendo il monitor. Poleepo, spedizioni, mailing, promemoria, social e mailbox restano operativi.
- Applicati direttamente sul server soltanto tools/import_pause.py, config/celery_app.py e config/celeryconfig.py dopo confronto con baseline e backup in .codex_tmp/imports_pause_20261010T095129Z. Riavvio controllato tramite SIGTERM dei due processi tecno e Restart=always systemd, senza interrompere forzatamente import attivi. Nessun deploy completo, cambio DB o riavvio web.
- Verifica live: flag true, cinque import assenti dalla configurazione Beat; celery-beat PID11189 e worker PID11190 active/running; inspect active/reserved/scheduled vuoti sul worker celery@nas-galassia. Tre test isolati passati: scope dei task, schedulazioni preservate/ripristinate, task in coda saltato e altre funzioni eseguite. Nessun import di prova lanciato.
- Ripartenza: osservare la rete con gli import sospesi. Solo su richiesta utente, impostare MATRIX_FILE_IMPORTS_PAUSED=false in .env.local e riavviare Beat/worker per ripristinare le frequenze. La pausa non ha scadenza automatica e sopravvive al deploy grazie a .env.local; la causa del rallentamento non e' ancora accertata.

## Comunicazioni contabili: template operativi e PDF allegato (2026-10-09)

- Pulsante Template accanto a Invia estratto conto/Invia sollecito nel dettaglio: modale per creare, modificare ed eliminare con conferma modelli condivisi per tutte le anagrafiche, disponibili agli stessi ruoli della gestione credito (peso40 o office), senza accesso developer alle Impostazioni. Nome, tipo, oggetto, testo e campi cliente/codice_cliente/saldo/partite; dropdown nell'invio separato per tipo, modello standard sempre disponibile.
- Template persistiti in AppPreference.value_json con chiavi customer_credit.template.<uuid>, una riga per modello. Nessuna migration e nessuna interferenza con MailingTemplate/campagne marketing. Testo semplice, placeholder validati; tabella partite obbligatoria una volta, calcolata sul server usando il filtro condiviso dei documenti aperti.
- Comunicazione prodotta in PDF A4 multipagina da ReportLab gia' richiesto dal progetto: tabella con intestazioni ripetute, pagina numerata, anteprima/Apri PDF/Scarica. Mail con breve accompagnamento modificabile e PDF allegato, senza situazione nel corpo HTML. Oggetto modificabile; cambi al documento tramite template e nuova anteprima.
- Invio allega esattamente i byte mostrati nell'anteprima, firmati dal server con scadenza15min e legati a cliente/snapshot/tipo/canale/destinatario/template/test. Token invalido/scaduto o snapshot cambiato bloccano invio; UI consente rigenerazione. Modal handlers su shown, cleanup su hidden, busy e stacking body preservati, blob URL revocati.
- Verifiche:15 test contabili/template/PDF/API isolati, incluse autorizzazioni, CRUD/validazione, closed rows escluse, PDF multipagina, allegato identico e nessun invio su errori/scadenza. Dieci casi browser su template/controller reali, due temi e320/360/430/768/1440px: create/edit/delete, retry, dropdown per tipo, PDF/download, invio simulato, scadenza e riapertura. PDF prova2 pagine renderizzato/ispezionato. pypdf nei soli requirements-dev.txt per i test. Nessuna email reale o modifica produzione; deploy/riavvio necessari, nessun DB upgrade.

## Contabilita' clienti: tecniche e documenti saldati esclusi (2026-10-09)

- Audit produzione read-only BAR KIWI SAS, codice0001066, snapshot213 del08/10/2026 17:32:74 righe,9 tecniche causale096/riferimento00000,9 fatture2016-2019 compensate dai relativi incassi. Fattura890 del14/05/2016:341,38 Dare +341,38 Avere; tecnica gia' esclusa dal saldo. Le comunicazioni escludevano tecniche ma includevano ancora coppie saldate.
- tools/customer_account_rows.py: elenco aperto senza modificare dati; esclude tecniche e interi documenti con somma rilevante esattamente zero, identificati da importazione/cliente/data/numero/suffisso. Causale, riferimento incasso e rata differiscono tra header e incassi e non definiscono l'intero documento. Identita' incomplete/numeri tuttozero, annate/suffissi diversi, crediti non allocati e documenti parzialmente saldati conservati; nessuna imputazione a fatture diverse.
- Criterio comune prima della paginazione nel dettaglio amministrativo e vista cliente, nelle anteprime e generatore comunicazioni. Selezioni obsolete rifiutate da stati amministrativi, QR/bonifici/contestazioni/pagamenti e edit/retry pratiche. Dati, totali contabili e storico originali invariati.
- Verifica snapshot reale:74 ->47 righe visibili,9 tecniche+18 righe di documenti saldati escluse; saldo prima/dopo identico14.110,77EUR. Sette test isolati: equivalenza saldo, parziali/crediti/identita'/annate, paginazione, preview statement/reminder pulita senza invio reale e blocco selezioni obsolete. Nessuna migration o scrittura produzione; attivazione dopo deploy/riavvio.

## Situazioni contabili clienti: motore grafico condiviso (2026-10-09)

- Migrate le tre viste amministrative: Situazione Zone (aree/zone/clienti), Situazione Clienti e dettaglio estratto conto. Shell ld-page/ld-page-standard e pannelli ld-panel, tema/scala comuni, navigazione e pulsanti allineati a sinistra. Un solo customer_credit_engine.css sostituisce i due fogli legacy; eliminati sfondi/font/layout locali estranei al contratto grafico. Cache credit-engine1.
- Tabelle con etichette e schede verticali sul profilo mobile, testi/importi/stati lunghi a capo; grafici con assi leggibili e scorrimento confinato al pannello. Saldi, formule, query, permessi, import e endpoint invariati. Seleziona tutte spostato fuori dall'intestazione nascosta mobile, target selezione partite ampliato, partite associate a pratiche conservano disabilitazione. Link Estratto conto nell'elenco ora cliccabile anche sul pulsante.
- Modali estratto conto/sollecito migrate a ld-modal-standard, tema e dimensioni comuni, body scrollabile e footer accessibile, montate nel body con backdrop esplicito. Handler/testi/pulsanti reimpostati su shown e ripuliti su hidden; blocco chiusura e campi durante anteprima/invio per non cambiare destinatario mentre la richiesta e' in corso. Conservati canali email/PEC, indirizzo manuale, test, oggetto/contenuto modificabili e invio solo dopo anteprima. Nessuna comunicazione reale inviata durante i test.
- Corretto rendering storico mensile quando il grafico corrente non ha esposizioni: lo storico non dipende piu' dalla presenza della torta. Nessuna modifica ai dati contabili.
- Verifiche:46 casi browser su template/CSS/controller reali,2 temi,320/360/430/768/1440px, dati lunghi e stati senza import/senza saldi, grafici/link/filtri, selezione con partita bloccata, hit-test pulsanti, anteprima errore/retry, test invio simulato, PEC/manuale, riapertura e blocco richiesta. Anteprime mobile/desktop, tabelle/partite e modali ispezionate; JS syntax e diff check passati. Nessuna migration; attivazione dopo deploy/riavvio e verifica sui dispositivi fisici.

## Elenco prodotti: filtri prezzo minimo e massimo (2026-10-08)

- Ricerca articoli ad elenco /search/elenco-prodotti: aggiunti Prezzo minimo (€), Prezzo massimo (€) e selettore del listino tra le colonne consentite dal ruolo, con default al listino utente. Campi facoltativi, zero valido, decimali con punto/virgola, limiti inclusivi. Reset ripristina filtri e listino iniziale; cambi filtri ripartono da pagina1.
- API /search/elenco-prodotti/dati applica il range SQL prima della paginazione, insieme a testo/giacenza. Prezzo3 usa lo stesso fallback prezzo_3 -> prezzo mostrato nelle celle; prezzo1/costo rispettano permessi esistenti. Prezzi mancanti esclusi solo quando un limite e' attivo. Validazione client/server per valori invalidi o minimo maggiore del massimo; risposte obsolete non sovrascrivono ricerche successive.
- Verifiche:4 test API/DB SQLite isolato (estremi, zero, fallback/null, listini/permessi, combinazioni e totale paginato, validation);8 casi browser su template reale,2 temi,320/360/430/1440px (range/listino/giacenza/reset/pagina e risposta tardiva), anteprime mobile/desktop ispezionate e diff check passato. Nessuna migration o modifica dati; da attivare col deploy.

## Ordini fornitori: giacenze corrette, bozze, modifica e PDF fornitore (2026-10-08)

- Upgrade q2f3a4b5c6d7 applicato in produzione prima del deploy, da copia temporanea Alembic: 2 schede/6 righe,5 gruppi/5 sottogruppi/39 assegnazioni invariati; configurazioni prodotto39, codici fornitore31. Primo seed non trovava descrizioni perche' separate in due campi: corretto match identico alla label applicativa e ripetuta upgrade idempotente, senza overwrite. Handler bacheca del codice attualmente deployato verificato200. Nessun deploy/riavvio eseguito; necessario deploy main e nuova importazione giacenze.
- Diagnosi live MATRIXWS 1002: righe ripetute per articolo/deposito sommate erroneamente. Tre confronti confermati dall'utente: CF15001 3+1 -> 1, CF10038 8+17 -> 17, CF10006 8+9 -> 9. Nuova lettura CF10038 finale5 confermata sul gestionale; CF15001/CF10006 restano1/9. Non accertata la causa delle duplicazioni nel servizio; ultimo record validato contro gestionale. Parser condiviso tools/matrixws_stock_snapshot.py mantiene ultimo valore per articolo/deposito, distingue0/400, conta duplicati, conserva guardia80% prima dell'import. Usato da import e confronto fonti. Preview live read-only:24658 righe,8408 duplicati,4169 articoli nonzero contro5170 esistenti; guardia passa. I valori DB esistenti richiedono nuova importazione giacenze dopo deploy; nessuna correzione manuale di singoli prodotti.
- Editor ordini aggiornato: giacenze rilette a ogni apertura, autosalvataggio bozza sul DB, Salva bozza e chiudi anche per X/Esc/backdrop; backup locale in caso di rete/validation, avviso prima dell'uscita pagina. Ripresa dell'ultima bozza del gruppo o ordine esplicito dalla bacheca; client_key impedisce duplicazioni dei retry e revision impedisce sovrascritture da sessioni concorrenti. Quantita', titolo e prodotti modificabili, conferma rigenera e sostituisce PDF sulla stessa scheda; errore rollback conserva versione precedente. Bozze nascondono PDF precedente fino alla nuova conferma.
- Scheda: Modifica ordine e PDF apre editor corretto; titolo degli ordini strutturati si cambia solo da editor per mantenere PDF coerente. Elimina scheda con conferma definitiva cancella scheda, righe e blob; archiviazione/ripristino restano disponibili.
- SupplierOrderProductSettings per codice fornitore/descrizione breve per gruppo/matrice, editabili aprendo il prodotto. Conferma bloccata se manca SKU fornitore su prodotti selezionati; PDF non stampa mai codici interni come fallback. Migrazione q2f3a4b5c6d7 dopo p1e2f3a4b5c6: campi bozza/revisione/gruppo/key/data conferma, codici sulle righe e tabella configurazione. Dati iniziali dal PDF riferimento:31 SKU non ambigui/39 descrizioni, solo gruppo e descrizioni esatti, senza sovrascrivere configurazioni esistenti. Otto SKU ambigui/placeholder o sistema/confezione differente lasciati vuoti.
- PDF A4 orizzontale su una pagina per ordini da gruppo, font adattivo minimo7pt; se non entra richiede descrizioni piu' corte. Catalogo reale39 prodotti renderizzato/ispezionato in una pagina, SKU verificati, nessun codice interno. Helper conserva multipagina generica per altri usi.
- Verifiche:33 test fornitori +2 parser giacenze, incluse modifiche/rollback, codice mancante, idempotenza, migrazione ripetuta/schema da modelli/backfill/downgrade/SQL PostgreSQL e seed senza overwrite. Browser:8 casi editor+10 bacheca+20 gruppi,2 temi,320/360/430/768/1440px; bozze/ripresa, retry, modifica, cancellazione, hit-test pulsanti/tema/overflow. Python/JS syntax e diff check passati. Cache draft1. Deploy codice e successiva import giacenze restano necessari; stato upgrade produzione indicato nel successivo aggiornamento.

## Bacheca fornitori: diagnosi HTTP 500 e migrazioni compatibili (2026-10-08)

- Produzione aaf8726: API board fallisce con UndefinedColumn supplier_board_cards.order_pdf_filename, confermato nei log main.log e con handler reale in transazione read-only. Alembic fermo a m8b9c0d1e2f3; tabelle sottogruppi e righe gia' presenti, ma colonne PDF mancanti. Gli import legacy chiamano db.create_all(), creando tabelle nuove senza aggiornare Alembic o aggiungere colonne a tabelle esistenti.
- Migrazioni n9/o0/p1 rese compatibili con schema gia' materializzato: helper tools/supplier_migration_compat.py valida tipi/nullabilita'/PK/chiavi univoche/FK prima di riusare tabelle, assicura indici equivalenti e aggiunge soltanto colonne mancanti. Schema incompatibile -> stop, nessuno stamp forzato. SQL offline conserva creazione completa.
- Passati 4 test migrazioni (tabelle da modelli con dati conservati, schema nuovo/parziale, rifiuto schema incompatibile e SQL offline), 7 regressioni ordini. Simulazione read-only sul DB reale: schema compatibile, sole azioni DDL necessarie order_pdf e order_pdf_filename.
- Riparazione applicata in produzione mediante Alembic con copia temporanea delle migrazioni corrette, senza cambiare checkout o riavviare servizi: revisione m8b9c0d1e2f3 -> p1e2f3a4b5c6. Conteggi prima/dopo invariati: 0 schede/righe, 5 sottogruppi e 39 assegnazioni. Handler reale API board ora restituisce status200/ok=true in verifica read-only. Codice applicativo server resta aaf8726; fix migrazioni pushato su main, da includere al prossimo deploy.

## Bacheca fornitori: modale Nuova scheda cliccabile (2026-10-08)

- Riprodotto il blocco con elementFromPoint: sopra Titolo risultava modal-backdrop su tutti i viewport testati. Il controller ora sposta supplierCardModal direttamente sotto body prima dell'apertura, come gli altri componenti modali; livelli espliciti modale12110/backdrop12100 attivi soltanto durante la sua apertura. Classe body ripulita su hidden, handler e pulsanti continuano a essere reimpostati su shown.
- Cache CSS/JS modal2. Nessuna modifica a dati/API/migration. Verificati 10 casi browser due temi a 320/360/430/768/1440px: campo Titolo e Salva ricevono i click, creazione/modifica, errore e retry, allegato PDF, archiviazione/ripristino e ricerca. Sintassi JS/diff check passati. Dopo deploy verificare Nuova scheda e riapertura sui dispositivi reali.

## Ordini fornitori: PDF generato e allegato alla conferma (2026-10-08)

- Letto e renderizzato `docs/transport/Modello Ordine Caffe' 2026-10-01.pdf`: modello A4 orizzontale, due colonne Descrizione/Codice/Quantita', barre blu per sistema, totale confezioni e data. `tools/supplier_order_pdf.py` riproduce questa struttura con sottogruppi dell'app e codici matrice, includendo i prodotti del gruppo non ordinati con quantita' vuota, come nel modello; righe lunghe a capo e intestazioni ripetute su colonne/pagine successive.
- Conferma ordine e genera PDF produce il documento nella stessa transazione della scheda/righe. PDF conservato come LargeBinary deferred e filename su SupplierBoardCard; non esposto in static/uploads. Il documento confermato resta invariato dopo modifiche a titolo/note/stock/classificazioni. Data ordine Europe/Rome. Errore generazione -> rollback completo, nessuna scheda incompleta.
- Scheda bacheca mostra PDF ordine allegato; nella modale Apri PDF e Scarica PDF, link download anche dopo conferma. GET /supplier-orders/api/board/cards/<id>/order-pdf, inline o download=1, stesso ruolo minimo 40. Schede manuali/pregresse senza PDF restano utilizzabili. Nessun invio al referente eseguito.
- Nuova dipendenza reportlab==4.4.4 in requirements.txt; migration p1e2f3a4b5c6 dopo o0d1e2f3a4b5 aggiunge due colonne nullable. Cache pdf1. Deploy: installare requirements aggiornati, flask db upgrade, riavvio. Nessuna migration o ordine di prova eseguiti in produzione.
- Verifiche: 7 test API/DB/migration (PDF inline/download, permessi, immutabilita', compatibilita' manuali, rollback) e 2 test PDF (A4 orizzontale, testi/accenti/totali, 150 prodotti senza perdita su piu' pagine); 8 casi browser creazione e 10 bacheca con due temi mobile/desktop e link PDF. Renderizzata e ispezionata anteprima simile al modello e tutte le 7 pagine della prova lunga. Sintassi JS, diff check e singolo Alembic head passati. Da verificare dopo deploy con nuovo ordine reale.

## Ordini fornitori: Crea ordine dai gruppi (2026-10-08)

- Consulta rinominato Crea ordine. Modale del gruppo conserva sottogruppi, giacenza totale per matrice e fisarmonica varianti; aggiunto campo Da ordinare sulla riga principale, accanto alla giacenza. Quantita' intere 0/vuoto ignorate, positive incluse; titolo e colonna bacheca selezionabili, prima colonna non finale come default. Footer mobile compatto.
- POST /supplier-orders/groups/<id>/orders valida tutte le righe prima della scrittura (matrice appartenente al gruppo, no duplicati, quantita' 1..1000000, titolo/colonna). Crea scheda e righe in transazione unica. Non invia al fornitore/Slack/Trello e non modifica giacenze. Scheda conserva descrizione, sottogruppo e giacenza al momento della creazione, indipendenti dai successivi aggiornamenti stock/gruppi.
- SupplierBoardOrderLine e migration o0d1e2f3a4b5 (parent n9c0d1e2f3a4), tabella supplier_board_order_lines con FK alla scheda e unicita' matrice/scheda. Le API bacheca espongono order_lines con caricamento aggregato; modale scheda mostra Prodotti ordinati. Modifiche note/titolo/stato non alterano le righe salvate. Cache CSS/JS order1.
- Durante salvataggio chiusura bloccata e campi disabilitati, pulsante riassegnato su shown e ripulito su hidden; errore conserva quantita', chiusura/riapertura mantiene la compilazione non salvata, successo azzera quantita' e offre link bacheca.
- Verifiche: 4 test API/DB/migration isolati e 5 regressioni bacheca; 8 casi browser Crea ordine e 10 bacheca, due temi e smartphone/desktop, validazione, errore/riapertura, righe salvate/escape, modale sopra backdrop. Anteprime ispezionate, sintassi JS/diff check e singolo Alembic head confermati. Deploy richiede flask db upgrade prima del riavvio; nessuna migration o ordine di prova eseguiti in produzione.

## Ordini fornitori: sottogruppi prodotti (2026-10-08)

- Aggiunti sottogruppi definiti dall'utente dentro ciascun gruppo, senza categorie preimpostate. In Gestisci prodotti: creazione, scelta destinazione, Assegna selezionati, rinomina ed eliminazione con conferma. Eliminazione conserva tutti i prodotti, riportandoli a Senza sottogruppo. Nomi e intestazioni renderizzati con escape/textContent.
- Assegnazione a livello di codice matrice: tutte le varianti esplicite o espanse ereditano lo stesso sottogruppo. Esclusivita' per matrice/gruppo, classificazione indipendente fra gruppi. Consultazione giacenze separata per sottogruppo, con totale pezzi della sezione e righe matrice/varianti esistenti; giacenze correnti invariate. Prodotti pregressi inizialmente senza sottogruppo.
- Modelli SupplierOrderSubgroup e SupplierOrderSubgroupMatrix, API CRUD sottogruppi e assegnazione multipla con validazione atomica/ruolo >=40/appartenenza al gruppo. Migration n9c0d1e2f3a4 dopo m8b9c0d1e2f3: due tabelle e indici, nessuna riscrittura prodotti. Richiede flask db upgrade al deploy; non eseguito in produzione.
- Controller modale: reset all'apertura, errori recuperabili, blocco chiusura durante salvataggio, liste aggiornate dopo risposta e refresh pagina alla chiusura se modificata. CSS/JS subgroups1. Pannelli prodotti sul token surface per contrasto e righe grid mobile ad altezza naturale per scorrimento senza sovrapposizioni.
- Verifiche: 6 test API/DB isolato (CRUD, assegnazione multipla/unassign, varianti, sezioni e totali, permessi/validazione, upgrade/downgrade senza perdita prodotti), 2 regressioni giacenze; 20 casi browser pagina/modali e 8 casi sottogruppi con due temi e smartphone/desktop, errori, nomi HTML, classificazione e cancellazione. Anteprime modale ispezionate, sintassi JS/diff check e singolo Alembic head confermati. Dopo deploy+upgrade creare i sistemi del gruppo Caffe' e verificare sui dispositivi reali.

## Ordini fornitori: indicatore fisarmonica (2026-10-08)

- La freccia usava un escape CSS con doppio backslash, mostrando il codice letterale. Sostituita con chevron disegnato con bordi CSS, senza dipendenza dal font icone; ruota da basso ad alto all'apertura e segue il colore accent. Cache CSS engine2. Verifica browser dei gruppi/modali e diff check; nessuna migration.

## Ordini fornitori: fonte giacenze corretta (2026-10-08)

- La consultazione gruppi leggeva InventarioExport (export degli inventari), invece di Giacenza (snapshot corrente importato dal gestionale). Controllo produzione in sola lettura: Cialde/Capsule Caffe', 37 varianti, nessuna riga export inventario, 34 righe Giacenza, 221 pezzi negozio e zero online; la vecchia pagina mostrava zero.
- _stock_map ora usa Giacenza.cod_art e somma giac_neg + giac_www per articolo. Totali matrici continuano ad aggregare le varianti; articoli senza giacenza restano zero. Nessuna modifica ai dati/import o migration.
- Due test DB isolato passati: recupero senza tabella inventario_export, somma depositi/quantita' negative/codici mancanti e totali varianti espanse. Diff check passato. Dopo deploy verificare il gruppo con le giacenze correnti (possono cambiare con gli import).

## Ordini fornitori: migrazione grafica gruppi e giacenze (2026-10-08)

- Bacheca fornitori gia' nel motore condiviso; migrata la pagina gruppi/giacenze `supplier_orders/index.html` da welcome-section/page-shell a ld-page-standard, rimosso container duplicato. Colori, font/spazi e controlli di supplier_orders.css seguono token tema/scala; responsive da data-responsive-mode, senza discriminanti locali dispositivo.
- Modali definizione gruppo, gestione prodotti e giacenze passate a ld-modal-standard con CSS condiviso. Header/body/azioni e selezione prodotti seguono il tema; lista catalogo e assegnati in colonna su smartphone, comandi senza rotazione del contenitore. Submit definizione ripristinato anche su shown.bs.modal. Desktop tabellare; mobile gruppi in schede con etichette e azioni visibili.
- API, gruppi, associazioni, stock e rinomina matrici invariati. Cache CSS/JS engine1. Nessuna migration.
- Verifiche: 20 casi browser con template/base/CSS/JS reali, due temi e 320/360/430/768/1440px, stato vuoto/pieno, testi lunghi, modali stock/creazione/prodotti, ricerca catalogo simulata, riapertura submit e contenimento. Anteprime mobile/desktop ispezionate; sintassi JS e diff check. Da verificare sui dispositivi dopo deploy.

## Versamenti intermedi: cassetto e riepilogo finale (2026-10-08)

- L'utente registra gli intermedi solo in Versamenti. Contanti e assegni intermedi vengono sottratti una sola volta dal cassetto atteso e dalla quadratura, tramite helper comune ai calcoli ORM e SQL. Saldo progressivo e versabile residuo conservano le formule esistenti, gia' comprensive dei depositi.
- Nel riepilogo Totale versabile mostra il residuo finale e il totale della giornata tra parentesi. Totale consegnato mostra il prelievo serale, con il totale completo di prelievi parziali, serali e versamenti intermedi tra parentesi. Versamenti di incassi precedenti distinti.
- Preview/report archiviati adattati su copie in lettura con marcatore idempotente; nessuna riscrittura DB/vault o nuova migration. Cache Agenda aggiornata.
- Verifiche: 9 test su DB SQLite isolato con entrambi i calcoli reali (contanti, assegni depositati, intermedi multipli, fondo finale, centesimi, postdatati e snapshot pregressi); 8 casi del renderer reale del report fiscale/completo e fallback storico. Sintassi JS e diff check passati. Verifica dopo deploy ancora da effettuare; nessun dato di produzione modificato.

## Allegati ordini: apertura in app e pubblicazione Slack sul messaggio principale (2026-10-07)

- Causa attachment_url_missing: kiosk riconosceva come locali soltanto gli allegati source=pwa_share, mentre i file salvati da ordini manuali/Plancia e clienti hanno source=route_board/customer_order e static_path, senza url_private Slack. `tools/order_attachments.py` centralizza il recupero dei file nelle tre cartelle uploads/route_orders, shared_orders e customer_orders, con percorso risolto e contenimento nella cartella upload. Kiosk e Plancia usano lo stesso helper; gli allegati gia' archiviati tornano apribili se il file e' presente, senza riscrivere lo storico.
- Per nuovi ordini manuali/diretti/giro, clienti e PWA, `post_order_message` pubblica testo e file insieme tramite `SlackAPI.post_message_with_files` (files_upload_v2, initial_comment, piu' file, nessun thread_ts). Recupera il timestamp della share nel canale tramite files.info, con quattro tentativi limitati; non usa il timestamp di creazione del file e non crea un secondo messaggio se il riferimento root manca. Senza allegati resta chat_postMessage con client_msg_id dove gia' previsto.
- Conservati ID e percorsi locali, aggiunti slack_file_id/URL privati/anteprime come fallback. Metadata JSON copiati prima dell'aggiornamento per essere persistiti; PWA li trasferisce dagli intent agli eventi. Kiosk riconcilia gli eventi locali/webhook per Slack file ID, senza duplicare allegati e conteggi. Allegati aggiunti successivamente a un ordine esistente restano nel thread corretto.
- Verifiche: 13 test unittest passati, incluse route Flask reale di inserimento manuale multipart -> evento -> apertura file in app (DB e Slack simulati), allegati pregressi di tre origini, Range PDF, contenimento percorsi, download Slack fallback, caricamento multiplo sul root, share pubblica/privata ritardata, riferimento mancante senza seconda pubblicazione, merge/conteggi e metadata PWA. Import route/sintassi e diff check passati. Nessun messaggio di prova inviato in produzione; dopo deploy verificare un nuovo ordine con allegato e il timestamp/share Slack effettivo.

## Storico aggiornamenti e log migrati al motore grafico condiviso (2026-10-07)

- Percorsi reali `/importazioni/storico` e `/logs/view`: template `storico_importazioni.html`/`logs_display.html` usano ld-page-standard + ld-page-viewport. Rimossi welcome-section/page-shell, wrapper/padding duplicati e CSS inline storico. Contratto condiviso `static/css/monitor_pages.css`, fogli specifici `imports_history.css` e `logs_display.css`, cache engine1.
- Tema/scala comune su pagina, filtri, campi, azione Filtra, intestazione tabella, messaggi e metadati log. Conservati colori semantici dei badge successo/errore e DEBUG/INFO/WARNING/ERROR. Storico tabellare desktop, schede con etichette mobile; log su colonne adattabili desktop e dettagli su piu' righe mobile, senza colonne fisse o overflow di messaggi lunghi.
- Desktop a piena area con scorrimento contenuti; mobile pagina ad altezza naturale, filtri scorrevoli con la pagina, storico senza gabbia interna e viewer log alto almeno 240px/scalato o 55dvh. Il contenuto resta raggiungibile anche quando i filtri superano lo spazio visibile. Auto-scroll log all'ultima riga mantenuto; pulizia righe vuote limitata a .log-viewer .log-raw, senza effetti su testo muted di altri componenti.
- Route, query storico, scelta file/livello, parsing log e autorizzazione Developer invariati. Filtri GET e auto-submit del viewer conservati; stati vuoti espliciti. Nessuna modifica a dati, log archiviati o processi.
- Verifiche Edge su template/base/CSS/JS reali: 48 casi, due temi e 320/360/430/768/1440/2560px con altezza 660px; filtri selezionati, 50 aggiornamenti e 80 righe log, messaggi lunghi, traceback, escape HTML, stati vuoti, piena larghezza, ultima riga raggiungibile e auto-scroll passati. Anteprime di entrambe le pagine su smartphone/desktop ispezionate; corretto anche l'override dei colori globali th dopo il controllo visivo. Sintassi JS/diff check passati. Verifica fisica dopo deploy ancora da effettuare.

## Dashboard Developer migrata al motore grafico condiviso (2026-10-07)

- `/developer/dashboard`, `templates/developer/dashboard.html`: ld-page-standard al posto di welcome-section/page-shell, rimossi container/padding duplicati e colori Bootstrap fissi. Foglio dedicato `static/css/developer_dashboard.css` con cache engine1; eliminato il vecchio blocco mobile Developer da style.css.
- Token condivisi per pagina, schede KPI, testo secondario, ruoli, badge numerici e azione Diagnostica responsive; spazi/font derivati dalla scala comune. Tre KPI in riga desktop e colonna mobile via data-responsive-mode. Descrizioni lunghe contenute, utenti senza ruolo attivo distinti e stato vuoto esplicito.
- Query, conteggi, autorizzazione peso 999 e destinazione diagnostica invariati; nessuna modifica a routes/developer.py.
- Verificati template/base/Bootstrap reali in Edge: 24 casi con due temi, sei viewport 320/360/430/768/1440/2560px, valori grandi, descrizioni lunghe e dati vuoti; overflow, colori, valori e link passati. Anteprime smartphone/desktop ispezionate; diff check passato. Verifica fisica dopo deploy ancora da effettuare.

## Elaborazione sconti: migrazione grafica e chiarezza del flusso (2026-10-07)

- Percorso Amministrazione `/sconti/elaborazione-sconti`, template `functions/elaborazione_sconti.html`: eliminata welcome-section e il JavaScript inline. Pagina ld-page-standard, CSS e JS dedicati con cache engine1, colori e misure dal tema/scala comune. Nessuna modale o discriminante per modello/DPR; mobile usa data-responsive-mode.
- Quattro strumenti selezionabili con etichette esplicite: Unisci piu' sconti, Raggiungi uno sconto, Pezzi in omaggio, Omaggi di valore diverso. Sconto equivalente visibile subito; selettore mobile su due colonne e un solo calcolatore visibile. Descrizioni, esempi caricabili, tabella offerte frequenti e risultati con significato economico. Conservate le formule: sconti successivi moltiplicativi, omaggi rapportati al valore totale ricevuto; risultato complementare negativo spiegato come maggiorazione.
- Input sconti su righe separate, merce su righe quantita'/valore unitario con totali aggiornati; supporto virgola/punto decimale. Nessuna conversione automatica di vuoti in zero. Errori visibili, stato busy, risultato invalidato quando si modificano i dati e risposta tardiva ignorata. Tutti gli endpoint e le chiavi JSON di risposta restano quelli esistenti.
- `routes/elaborazioni_sconti.py`: validazione numeri finiti, percentuali 0-100, quantita' intere per offerte pezzi, valore pagato positivo, omaggi non negativi e denominatore complementare valido. JSON malformato/dati non validi -> 400 leggibile. Rimossi log di test e wrapper log_task dai quattro calcoli HTTP, evitando ERROR di task per normali errori di compilazione; restano i log debug dei calcoli. Nessuna modifica a listini, documenti o autorizzazioni.
- Verifiche: sei test Flask API con formule note, maggiorazione, zero/100%, input invalidi/non finiti, JSON malformato; sintassi JS e diff check passati. Template/base/CSS/JS reali in Edge su 320/360/430/1440px con due temi: quattro calcoli usando risposte delle API Flask, righe aggiunte/rimosse, decimale italiano, errori server/rete e risposta obsoleta. Anteprime mobile/desktop ispezionate. Verifica fisica dopo deploy ancora da effettuare.

## Eventi migrati al motore grafico condiviso (2026-10-07)

- Migrati i tre template della sezione: elenco Eventi (anche pubblico), Gestione eventi e Post social. Classe `ld-page-standard`, larghezza dal token page_max_width, font/spazi/controlli dalla scala comune; nessuna discriminante locale per modello o DPR. Non sono presenti modali.
- Estratte 123 regole Eventi da `style.css` in `static/css/events.css`, caricato soltanto dai tre template con cache key engine1. Rimossi colori decorativi fissi, collegati pannelli, campi, pulsanti, badge, date, controlli locandine e anteprime social ai token attivi. Indicatori di eliminazione mantengono il significato danger. Layout smartphone usa data-responsive-mode, editor/anteprime su una colonna e pulsanti allineati a sinistra.
- Route, autorizzazioni, form, upload/conversione PDF, pubblicazione e JS operativo invariati. Le immagini social generate dal backend non vengono modificate da questa migrazione.
- Verificati template/base/Bootstrap reali in Edge: 40 casi con due temi e viewport 320/360/430/1440px, inclusi pagina pubblica, elenco vuoto, editor aperti, carousel locandine e copia bozza. Campi upload collegati al tema dopo riscontro del test. Anteprime Eventi mobile/desktop e Gestione mobile ispezionate. Regressione Home/navbar a otto larghezze passata; confronto CSS conferma che sono state rimosse soltanto regole Eventi. Verifica fisica dopo deploy ancora da effettuare.

## Errori task: esito applicativo e diagnostica MatrixWS (2026-10-07)

- Analisi read-only di Redis e log produzione tramite SSH tecno: 129 stati errore reali (82 giacenze, 46 articoli, 1 anagrafiche), senza residui legacy; 120 HTTP 500, 8 HTTP 502, 1 batch oltre 900 secondi. I 128 segnalati sono saliti a 129 con il fallimento giacenze delle 07:35 del 7 ottobre. Storico DB dal 5 ottobre a mezzanotte piu' ampio del monitor, quindi non equivalente al conteggio dopo reset.
- `tools/log_utils.py`: il decorator comune registra ERROR/Task fallito per risultati con success=False oppure ok=False, INFO/Task non eseguito per skipped=True senza fallimento, successo negli altri casi. Conservati valori di ritorno ed eccezioni: nessuna modifica al contratto dei consumer Celery/API o alla persistenza Redis.
- `MatrixWSError.log_diagnostics` espone kind, status HTTP, batch UUID/elapsed e messaggi d'errore selezionati; titoli HTML dei proxy, rimozione secret configurato/Bearer/URL/credenziali. Non attraversa record dati ne' riversa il corpo completo. `tools/importazioni.py` registra questi dettagli per articoli, giacenze, barcode e anagrafiche; la risposta HTTP anagrafiche e' conservata nei details dell'eccezione.
- Sei test unittest passati: classificazione risultati e skip, propagazione eccezioni, filtro diagnostica, proxy 502, HTTP 500 BATCH_NOT_FINISHED seguito da successo, HTTP 500 definitivo. Nessun errore cancellato, nessun retry o timeout cambiato.
- Ripartenza: dopo deploy manuale e riavvio worker, leggere il prossimo errore MatrixWS con la nuova diagnostica per individuare la causa lato servizio. Gli errori precedenti non acquisiscono retroattivamente dettagli mancanti.

## Bacheca smartphone: testata e comandi compatti (2026-10-06)

- Riscontro utente: la parte fissa sottraeva troppo spazio alle schede. `kiosk_overview.css` dispone ora i quattro comandi su una sola riga (nuovo ordine, Giri, Riprogr., Aggiorna); misura compatta basata su touch_size/scalar comune, superando il min-height dei controlli di pagina soltanto per toolbar e filtri.
- Titolo/data sulla stessa riga; informazioni estese disponibili nel title e visibili su desktop. Ridotti gap, padding pagina/filtri, font della testata e ingombro header colonna; filtri/stati mantengono swipe senza scrollbar visibile. Etichetta Riprogr. su mobile, Riprogramma e nome accessibile completi. Nessuna modifica JS/API; layout desktop preservato. Cache CSS `compact2`.
- Verificato percorso completo /kiosk + iframe con due temi, viewport smartphone alte 660px a 320/360/390/430px: quattro pulsanti con stesso top, testi contenuti, toolbar sotto 70px, almeno 45% della viewport interna riservata alle schede. Passano temi, pagina a piena area e aperture modali; regressione desktop a 1920/2560px passata. Anteprima mobile ispezionata.

## Navbar collegata ai colori del tema (2026-10-06)

- Riscontro utente su Agenda: la navbar conservava il marrone fisso di style.css. Il problema riguardava la shell condivisa, non il caricamento dei token nella pagina Agenda.
- `responsive_profile.css`: contratto cromatico unico per navbar, drawer, dropdown/sottomenu, link abilitati/disabilitati, focus/hover, pulsante Home, badge ruolo e hamburger. Primario per gli sfondi di navigazione, testo del tema per link/icona, accento per Home/stati interattivi/indicatori. Icona hamburger tramite mask e currentColor, bordo collegato al testo; geometria e divisori invariati.
- Cache key `viewport5` in base.html/base_kiosk.html. Nessuna modifica alla logica di navigazione, all'altezza della navbar o agli altri componenti delle pagine.
- Verificato template navbar reale con menu/sottomenu, Bootstrap e CSS applicativi su 360/430/1440px, con tema default e personalizzato: sfondo navbar/drawer/sottomenu, testi, Home, focus desktop e hamburger seguono i token. Test separato geometria Home/navbar su otto larghezze passato.

## Agenda migrata alla gestione grafica condivisa (2026-10-06)

- Percorso effettivo `/cassa/agenda`, template `agenda.html` con base.html: pagina `.ld-page-standard.ld-page-viewport`, 23 modali `.ld-modal.ld-modal-standard`. Cache CSS/JS Agenda `engine1`.
- `agenda.css`/`agenda_mobile.css`: eliminati ingrandimenti touch oltre 820px e override della shell; colori decorativi collegati a superficie/superficie secondaria, primario, accento e testo del tema. Dimensioni derivate da `--ld-ui-scale` e token comuni; layout mobile legge `data-responsive-mode`. Restano struttura dei movimenti, pannelli mobile calendario/KPI/assegni, conteggio fondo e significati degli indicatori operativi.
- Conservati stack modali e adattamento visualViewport alla tastiera: rimosse trasformazioni legacy dei dialog e z-index !important che bloccavano il controller dello stack. Ritaglio assegni con slider/toolbar contenuti anche a 360px. Calendario Flatpickr ora montato esplicitamente dentro agendaCalendar, quindi riceve correttamente layout e tema.
- Confronto JS con HEAD: sole differenze nel criterio pointer coarse e appendTo del calendario. Nessuna modifica a operazioni contabili, API, autorizzazioni, importi, salvataggi o report.
- Verifiche: parsing template completo Agenda/base, Bootstrap e Flatpickr reali, due temi a 360/430/1920 px; ingombro pagina senza limite massimo e overflow orizzontale, temi di pagina/card/calendario e header/body delle 23 modali, aperture/chiusure, stack con z-index reale, visualViewport ridotta per tastiera, portal calendario con ripristino del DOM. Sintassi JS e test Node di focus/ripristino pannelli passati. Anteprime mobile/desktop ispezionate; verifica fisica dopo deploy ancora da effettuare.

## Bacheca: contenitore /kiosk e iframe /kiosk/board/all (2026-10-06)

- Nuovo riscontro utente: viewport ridotta e tema non applicato. Ricostruito il percorso completo: `kiosk_ordini_embed.html` su `/kiosk` estende base.html e contiene un iframe verso `kiosk_overview.html` su `/kiosk/board/all`. Il collaudo precedente riguardava solo il documento interno, non il contenitore effettivamente aperto dal pulsante Home.
- Il contenitore aveva ancora sfondo marrone hardcoded, classi legacy welcome-section/page-shell e padding duplicato. Ora usa classi migrate e `static/css/kiosk_embed.css`, senza colori fissi e con padding zero per lasciare al documento interno tutta l'area disponibile. Rimossa la lazy loading dell'iframe principale.
- Aggiunta variante generale `.ld-page-viewport` al motore condiviso per pagine operative a piena area: larghezza 100%, nessun page_max_width, altezza 100%, min-height zero. Applicata al contenitore e alla pagina interna; le pagine standard normali mantengono il loro limite di larghezza. Cache key motore `viewport4`, contenitore `engine1`.
- Verificato il percorso completo con entrambi i template Jinja reali, navbar/footer/base CSS, iframe e JS bacheca, Bootstrap reale e API simulate. Due temi a 360/430/1920/2560 px: rettangoli contenitore/iframe/pagina interna combaciano con lo spazio di main.app-content (esclusi gli ingombri shell); colori del contenitore e della bacheca seguono il tema; dettaglio ordine e inserimento manuale funzionano. A 1920 il documento interno misura 1854px, a 2560 misura 2494px, senza il precedente tetto 1440px. Verifiche Home/shell separate per assenza regressioni.

## Correzione destinazione: Bacheca ordini reale /kiosk (2026-10-06)

- La richiesta Bacheca ordini indicava il pulsante Home verso `/kiosk`, template `kiosk_overview.html`. L'intervento precedente aveva migrato erroneamente `/route-orders/board` (Plancia ordini): la voce precedente descrive quella pagina e non certifica la Bacheca richiesta. Riscontro utente: il cambio tema non modificava `/kiosk`, ancora con colori fissi.
- `base_kiosk.html` carica ora il profilo responsive comune prima dei CSS e `responsive_profile.css` alla fine; token tema inline sul body. `kiosk_overview.html` usa `.ld-page-standard` e le modali ordine/cliente/consegna/giri `.ld-modal-standard`, incluso l'inserimento manuale condiviso gia' migrato.
- `kiosk_overview.css`: colori decorativi collegati ai token attivi, superficie secondaria per pagina, superficie per schede/modali, testo/primario/accento per titoli e controlli; rimossi due blocchi di ingrandimento touch oltre 820px. Dimensioni derivano dalla stessa scala; struttura mobile legge il profilo comune. Giri conservano i colori DB `--route-bg`, indicatori di ritardo/problemi mantengono i significati operativi. Nessuna modifica alla shell Home/PC.
- JS operativo invariato salvo uniformare i controlli pointer coarse al motore comune, anche con hover presente. Cache key kiosk CSS/JS `engine1`.
- Verifica corretta: template Jinja effettivo `/kiosk`, JS effettivo, Bootstrap reale e API simulate; temi default e personalizzato con tutti i sei colori diversi a 360/430/1440px. Confermati colori computati pagina/scheda/titolo/accento/modali, colore giro distinto, rendering, apertura dettaglio e nuovo ordine, assenza overflow. Il precedente collaudo aveva verificato la pagina sbagliata e non il cambio tema.

## Bacheca ordini migrata al motore grafico condiviso (2026-10-06)

- `templates/route_orders/board.html`: pagina `.ld-page-standard`, pannelli `.ld-panel`, sette modali `.ld-modal-standard`. Rimossi `welcome-section`, `page-shell`, contesto `registry-tools` e import del CSS anagrafica; nuovo asset `static/css/route_order_board.css` con cache key `engine1`.
- Eliminati circa 750 righe di CSS inline e il vecchio ingrandimento touch oltre 820px. Il foglio bacheca conserva struttura tabella desktop/schede mobile e colori semantici degli stati; font, spaziature, controlli e pannelli derivano dai token tema e da `--ld-ui-scale`, senza profili per dispositivo. La struttura mobile legge `data-responsive-mode` del motore comune; JS dettaglio usa viewport <=820 oppure pointer coarse anche con hover disponibile.
- Dettaglio cliente e nuovo ordine usano la modale comune; Home/navbar e criterio di scala invariati. Note e nomi lunghi vanno a capo; status puo' scendere sotto il nome; azioni nel dettaglio si distribuiscono secondo lo spazio, contatti separano etichetta e numero. Scorrimento pagina affidato ad app-content.
- Logica operativa JS verificata identica salvo selettori delle nuove classi e criterio input; nessuna modifica a API, autorizzazioni, ordini o invio Slack.
- Verifiche: parsing Jinja e sintassi JS; Edge headless con Bootstrap reale e risposte API simulate a 320/360/390/412/430/768/980/1440px piu' viewport 980 con puntatore coarse. Passano rendering Giro/Diretti, selezione ordini, dettaglio con sei sezioni, nuovo ordine/caricamento clienti, cleanup modali e assenza overflow con testi lunghi. Anteprime desktop/mobile ispezionate. Verifica fisica dei telefoni dopo deploy ancora da effettuare.

## Navbar mobile: fascia marrone sopra il separatore (2026-10-05)

- Screenshot reale `docs/transport/WhatsApp Image 2026-10-05 at 18.23.33.jpeg`: il separatore brush bianco a dimensione naturale copriva visivamente la meta' inferiore di logo/Home, anche con geometria dentro navbar.
- `responsive_profile.css`: separatore confinato agli ultimi 20px moltiplicati per scala; Home in flusso sotto il logo, header 110px moltiplicati per scala, condiviso con offset contenuto. Cache key `viewport3`. Nessuna modifica al criterio responsive.
- Verificata geometria Edge a otto larghezze: su mobile Home termina prima della fascia separatore; logo contenuto e azioni a sinistra. La precedente verifica del solo rettangolo logo non copriva il difetto dello sfondo.

## Allineamento azioni e contenimento logo (2026-10-05)

- Utente conferma che il motore responsive funziona su tutti e quattro i dispositivi.
- `responsive_profile.css`: azioni condivise allineano icona e testo a sinistra. La navbar mobile deriva l'altezza dal logo piu' spazio verticale; container alto quanto la navbar, senza min-height e padding aggiuntivi, brand centrato e immagine a larghezza automatica. Ingombro header sincronizzato con app-content. Cache key `viewport2`.
- Verifica Edge con logo reale e CSS applicativi a otto larghezze: logo interamente dentro la navbar, azioni flex-start/text-align left, dimensioni responsive e assenza overflow confermate.

## Motore responsive unico per viewport CSS (2026-10-05)

- Le misure reali S25 distinguono sito desktop (viewport 980, scala visuale .367) da mobile (viewport 360, scala visuale 1). Disattivato sito desktop, anche Chrome/PWA mostrano il problema: il vecchio moltiplicatore 2.3 applicato al modello era la causa delle dimensioni gigantesche.
- `static/js/responsive_profile.js`, sincrono prima dei CSS, e' l'unico proprietario della scala: viewport CSS <=360: .92; <=390: 1; <=430: 1.08; <=820: 1.12; oltre: 1. Modalita' mobile per viewport <=820 oppure pointer coarse. Nessuna decisione per user-agent, modello, Client Hints o DPR. Resize aggiorna root/body; zoom visuale e altezza tastiera non aggiungono compensazioni.
- `responsive_profile.css` caricato dopo i CSS pagina definisce il contratto comune di `.ld-page-standard`, `.ld-action-grid`, controlli e modali, oltre alla shell mobile. Rimossi bootstrap duplicato, override alta densita'/bassa risoluzione e dimensioni Home duplicate; Home legacy esclusa dalle classi migrate. Kiosk conserva i propri ingombri shell e il fallback mobile delle modali.
- Diagnostica Developer disponibile e include `mode`; aggiornate cache key degli asset modificati. Le sezioni precedenti sui profili per modello sono storiche e superate da questa policy.
- Verifica: 64 combinazioni viewport/DPR/puntatore con lifecycle e resize; diagnostica copia/refresh/fallback; Edge headless con CSS reali a 320/360/390/412/430/768/980/1440 px, font e dimensioni attese senza overflow orizzontale pagina. A 360 px azione 58.875 px, font 14.72 px, navbar 79.109 px, font modale 16.56 px. Verifica fisica sui quattro telefoni ancora da effettuare dopo deploy manuale.

TEST_SYNC_CODEX_20260507_185518
## 2026-10-05 - Comando Developer Diagnostica responsive

- Riscontro S25: Chrome mostra Home piccola, Samsung Internet gigantesca; diagnostica precedente non individuata dall'utente. Queste osservazioni non sostituiscono le misure; il rapporto precedente era soltanto locale, non presente nei log produzione.
- Nuova route protetta `/developer/responsive`: riusa la funzione Home reale e apre automaticamente il pannello diagnostico. Migration idempotente `l7a8b9c0d1e2` (parent `k6f7a8b9c0d1`) aggiunge `Developer > Diagnostica responsive`; collegamento disponibile anche in Dashboard Developer. Dopo deploy applicare `flask db upgrade` per la voce DB-driven.
- Raccolta Client Hints limitata a 2 secondi per evitare un rapporto bloccato; copia con fallback selezione testo. Nessuna modifica alle regole responsive. Apertura registrata con logger `developer` dedicato e aggregato; misure browser restano copiabili localmente.
- Verificati menu/migration su SQLite temporaneo (ripetizione e downgrade), accesso anonimo/non Developer, riuso Home, logging in `developer.log` e `main.log`, rapporto/copia/fallback/refresh, sintassi Python/JS, parsing Jinja, singola head Alembic e diff.
- Ripartenza: aprire il comando con account Developer sullo stesso S25 prima da Chrome poi da Samsung Internet e incollare entrambi i rapporti; poi confrontare gli altri dispositivi. Deploy e collaudo reale ancora da eseguire.

## 2026-10-05 - Audit responsive e diagnostica dei dispositivi reali

- Riscontro utente dopo `ad98eed`: iPhone corretto, S25 peggiorato, complessivamente 3 dispositivi su 4 corretti. Obiettivo confermato: criterio generale indipendente dal modello e isolamento delle classi nuove dalle dimensioni legacy, con migrazione progressiva delle pagine.
- Audit in `docs/responsive_engine_audit.md`: bootstrap e runtime duplicano la classificazione; componenti nuovi convivono con regole legacy e override Home; `responsive_profile.css` impone il contratto finale soltanto a high-density; modali standard scalano il font ma non tutti gli spazi/controlli.
- Aggiunta diagnostica locale alla Home Developer con `/?responsive_debug=1`: overlay apribile che non altera il layout, misure reali viewport/zoom/DPR/input/Client Hints, profilo, scale, token tema e dimensioni calcolate di shell/Home/azioni. Copia esplicita con fallback selezione testo; nessun invio o salvataggio dei dati diagnostici.
- Verificati sintassi JS, parsing Jinja Home, rapporto/copia/fallback/aggiornamento/API assenti con test simulato, classificazione corrente e `git diff --check`. Nessun collaudo dei telefoni fisici e nessuna nuova modifica alle dimensioni o al criterio.
- Ripartenza: dopo deploy raccogliere i rapporti dai quattro dispositivi nello stesso browser/PWA usato normalmente, poi scegliere il criterio sulla differenza misurata e consolidare il contratto delle classi nuove. La correzione definitiva e il consolidamento restano aperti; non usare altre soglie o whitelist speculative.

## 2026-10-05 - Correzione scala iPhone e Motorola G15

- Individuata nel bootstrap inline e in `base.js` la condizione `DPR >= 2.5 && (Android || touch)`: applicava anche a iPhone e altri Android il profilo S25 a scala `2.3`, ingrandendo shell, controlli e modali.
- Il profilo `high-density` e' ora riservato ai modelli Galaxy S25 riconosciuti da user-agent o Client Hints. iPhone, Motorola G15 e Android non identificati usano le fasce responsive standard; S25 conserva `2.3` e SM-A16 conserva `.92`. Aggiornata la cache key JavaScript a `device-scale8`.
- Verificati con test VM il bootstrap head e il runtime: iPhone/Safari DPR 3, G15 DPR 2.625, Android con UA ridotto, quattro modelli S25, S25/A16 da Client Hints, A16 e desktop; verificata anche la rimozione di una scala inline precedente passando a standard. Sintassi JavaScript, parsing Jinja e `git diff --check` superati.
- Prossimo riscontro: deploy manuale e collaudo reale su iPhone 16 Plus/Motorola G15, con controprova S25 e Android low resolution. Le verifiche della sessione sono simulate e non costituiscono collaudo sui telefoni fisici.

## 2026-10-05 - Finestra notturna import MatrixWS

- L'analisi dei 414 errori conservati nel monitor Celery ha rilevato soprattutto risposte MatrixWS HTTP 500/502 e alcuni rifiuti di connessione in corrispondenza dei riavvii; gli ultimi import risultavano nuovamente completati con successo.
- Celery Beat non avvia piu' gli import MatrixWS di articoli, giacenze e anagrafiche dalle 23:00 alle 05:59. Le esecuzioni periodiche riprendono dalle 06:00; il barcode giornaliero passa dalle 04:20 alle 06:20.
- L'import degli estratti conto clienti resta invariato perche' legge il flusso file e non interroga MatrixWS. Gli errori terminali pregressi possono essere rimossi dal monitor Redis senza cancellare lo storico `Importazione` nel database, che resta disponibile per il confronto del tasso di errore nella settimana successiva.

## 2026-10-05 - Drawer menu S25 a larghezza piena

- Con scala `2.3` il drawer mobile storico restava limitato a `min(76vw, 360px)`, lasciando troppo poco spazio alle etichette ingrandite.
- Nel solo profilo `high-density` il menu aperto usa ora tutta la viewport, include padding e bordi nella larghezza e consente alle etichette lunghe di andare a capo senza troncamento. Gli altri profili conservano la larghezza precedente.
- Aggiornata la cache key di `responsive_profile.css`; test Edge con drawer forzato a 432 px: larghezza client/scroll entrambe 432 px, etichetta lunga client/scroll entrambe 404 px, `white-space: normal` e `overflow-wrap: anywhere`, quindi nessun troncamento orizzontale.

## 2026-10-05 - Scala S25/high-density portata a 2.3

- Su richiesta il fattore del solo profilo `high-density` passa da `1.8` a `2.3`; profilo `standard` e SM-A16 `low-resolution` a `.92` non cambiano.
- Aggiornate le cache key di `style.css`, `responsive_profile.css` e `base.js`; Edge a viewport mobile misura navbar 197.8 px, campo 147.2 px e testo 41.4 px con scala effettiva `2.3`.

## 2026-10-05 - Scala alta densita' aumentata senza alterare gli altri profili

- Il fattore del profilo `high-density` passa da `1.5` a `1.8` per rendere piu' leggibili corpo, controlli e shell sui Galaxy S25 e dispositivi realmente ad alta densita'.
- Rimosso il fail-safe troppo ampio che classificava qualsiasi Android come alta densita': ora servono famiglia S25 esplicita oppure DPR >= 2.5 insieme a piattaforma Android/touch. Desktop e Android ordinari restano `standard`; SM-A16 conserva la precedenza `low-resolution` con scala `.92`.
- Aggiornate le cache key di `style.css`, `responsive_profile.css` e `base.js`. Test Edge superato: S25/DPR 3 usa `1.8` (navbar 154.8 px, campo 115.2 px, testo 32.4 px), Android/DPR 2 resta `standard`, A16/DPR 3 resta `low-resolution` a `.92`.

## 2026-10-05 - Fail-safe profilo grande Android/S25

- Dopo il deploy della correzione precedente, produzione serviva regolarmente la nuova versione ma il dispositivo continuava a non mostrare variazioni: esclusi definitivamente deploy, cache, ordine dei CSS e rimozioni successive della classe dal codice.
- Rimossa la fascia scoperta 601-820 px e la dipendenza dalla segnalazione touch/viewport: ogni client Android riceve il profilo `high-density`; anche un WebView con user-agent nascosto viene riconosciuto tramite touch e DPR >= 2.5. Il riconoscimento esplicito SM-A16 ha precedenza e conserva la scala `.92`.
- La classificazione iniziale avviene inline nel `<head>` e viene applicata a `<html>` prima dei CSS; `responsive_profile.css` non dipende quindi piu' dal caricamento tardivo di `base.js`, che successivamente conferma/raffina il profilo con i Client Hints. Profilo, viewport e DPR letti sono esposti nel DOM per una verifica oggettiva.
- Cache key degli asset aggiornata e cache del service worker portata da `v27` a `v28`, cosi' all'attivazione vengono eliminate anche le vecchie risposte PWA.

## 2026-10-05 - Correzione rilevamento viewport Galaxy S25 in produzione

- Verificato direttamente l'ambiente live dopo il deploy: produzione serve sia `responsive_profile.css` sia la versione aggiornata di `base.js`, e l'HTML renderizzato li include nell'ordine corretto. Il mancato ridimensionamento non era quindi causato da deploy, cache o service worker.
- Individuata la condizione errata: il profilo alta densita' richiedeva contemporaneamente `innerWidth <= 480` e `screen.width <= 480`; alcuni browser/PWA Android espongono `screen.width` in pixel fisici (per esempio 1080 sul Galaxy S25), lasciando il dispositivo sul profilo `standard`.
- `static/js/base.js` usa ora la viewport CSS effettiva (`innerWidth`) fino a 600 px e copre anche le viewport touch Android anomale da 821 px in su; il riconoscimento esplicito S25 e l'override low-resolution per SM-A16 restano attivi. Aggiornate le cache key in `base.html`.
- Test di classificazione superati per S25 con viewport 432/screen 1080, Android touch con viewport ampia, S25 da Client Hints, A16 low-resolution e desktop non touch; verificata anche la sintassi JavaScript.

## 2026-10-04 - Profilo S25 applicato dopo i CSS di pagina

- Individuata la causa residua con misure browser: il fattore globale era definito in `style.css`, ma `home.css` e gli altri CSS caricati in `extra_css` arrivavano dopo e potevano reimpostare dimensioni non scalate. Navbar e footer usavano inoltre valori fissi indipendenti da `--ld-ui-scale`.
- Aggiunto `static/css/responsive_profile.css`, caricato da `base.html` dopo `extra_css`: il profilo `high-density` scala shell, navbar, logo, hamburger, drawer, footer, pagine standard, azioni, campi e modali con lo stesso fattore `1.5`.
- Test Edge headless su viewport 432x900: navbar 86->129 px, logo 46->69, hamburger 44->66, voci menu 18.4/52->27.6/78, input 13.3/15->27/96, pulsanti modali 64->96 e footer 48->72. Screenshot prima/dopo controllati; sintassi e integrita' patch verificate.
- Commit applicativo pushato su `main`; al controllo successivo produzione rispondeva ancora 404 per `static/css/responsive_profile.css`, quindi il deploy manuale non era ancora stato eseguito e il collaudo sul telefono non puo' mostrare questa versione fino al deploy.

## 2026-10-04 - Follow-up scala S25 con user-agent ridotto

- Verificato direttamente che produzione serviva gia' il CSS con fattore `1.5` e il JavaScript del primo fix: l'assenza di variazioni non dipendeva da push, deploy o service worker.
- Il primo rilevamento restava pero' dipendente dal modello nel normale `navigator.userAgent` o da una soglia DPR troppo restrittiva. Con user-agent Chromium ridotto la classe alta densita' poteva quindi non essere assegnata.
- `static/js/base.js` usa ora anche `navigator.userAgentData.getHighEntropyValues(['model', 'platform'])`, considera touch tramite `maxTouchPoints` e assegna il profilo alto agli Android touch entro 480 px salvo modelli low-resolution espliciti. Non dipende piu' da una soglia DPR e applica direttamente sul `body` il valore inline `--ld-ui-scale: 1.5`.
- `data-responsive-profile` espone nel DOM `high-density`, `low-resolution` o `standard`; la classe CSS resta come fallback. Test simulati superati su viewport da 432 px per Android con user-agent ridotto, S25 riconosciuto tramite Client Hints e A16 esplicitamente low-resolution.
- Il follow-up e' stato pushato su `main`, ma al controllo immediatamente successivo produzione serviva ancora il precedente `base.js` (Last-Modified 07:03). `.github/workflows/deploy_production.yml` usa solo `workflow_dispatch`: il push non esegue automaticamente il deploy, che resta da avviare prima del collaudo reale sul telefono.

## 2026-10-04 - Correzione fattore di scala Galaxy S25

- Il Galaxy S25 con viewport CSS stretta e DPR circa 3 veniva classificato come dispositivo low-resolution e riceveva `--ld-ui-scale: .92`, rendendo Home, pagine standard e modali troppo piccole.
- Il rilevamento e' ora globale in `static/js/base.js`: famiglia S25 (`SM-S931/936/937/938`) e Android touch stretti con DPR superiore a 2.75 usano la classe `ld-high-density-mobile`; SM-A16 e dispositivi con DPR fino a 2.75 conservano `ld-low-resolution-mobile`.
- `static/css/style.css` applica al profilo alta densita' il fattore condiviso `1.5`, dopo le fasce viewport: con i default equivale a testo mobile 27 px e target touch 96 px. Home, modali e pagine tematizzate consumano lo stesso fattore senza override specifici.
- Aggiornate le cache key di CSS, `base.js` e `home.js`. Verificati sintassi JavaScript, classificazione simulata S25/A16/Android alta densita', parsing Jinja e `git diff --check`.

## 2026-10-04 - Informazioni articoli: ritorno alla ricerca e tema condiviso

- La ricerca per descrizione conserva nell'URL filtro, opzione `Tutti i prodotti` e pagina corrente; tornando dalla scheda articolo con `Chiudi` o con il comando Indietro, lo script rilegge questi valori e ricarica lo stesso insieme di risultati invece dell'elenco completo.
- `templates/articoli_description.html` e `templates/scheda_articolo.html` adottano `ld-page`, `ld-page-standard`, `ld-panel`, `ld-modal` e `ld-modal-standard` nei rispettivi contenitori, pannelli e modali.
- `static/css/article_information.css` collega ricerca, risultati, scheda e modali ai token `--ld-*`; la scala touch usa i parametri condivisi e non mantiene la precedente variante gigante per viewport touch ampie.
- Verificati sintassi JavaScript, ripristino automatico di filtro/opzione/pagina con test DOM simulato, parsing Jinja dei due template e integrita' della patch con `git diff --check`.

## 2026-10-01 - Pulsanti modali standard a tutta larghezza su smartphone

- Le modali `.ld-modal-standard` su touch usano ora un footer a una colonna; ogni pulsante occupa tutta la larghezza disponibile e mantiene l'altezza `mobile_touch_size` del tema.
- La regola vale anche per `Inserisci ordine` e QR Home, senza cambiare il layout desktop. Nessuna API o logica di salvataggio modificata.
- Verificato il contratto CSS, sintassi JavaScript, parsing Jinja e `git diff --check`. Modifica pronta per il deploy.

## 2026-10-01 - Correzione token della modale Inserisci ordine

- Individuati due override locali: la modale ordine impostava `surface_muted` come sfondo, producendo il marrone, e applicava `mobile_font_size` soltanto a corpo/campi/pulsanti, lasciando titolo e testi Bootstrap fuori dalla scala comune.
- `static/css/ld_modal.css` ora definisce centralmente superficie bianca, testo leggibile derivato dal colore primario, testo secondario, bordi, focus, campi, pulsanti e tipografia dell'intera modale. `manual-order-modal` conserva solo struttura e z-index.
- Su touch la modale usa la stessa scala maggiorata della Home (`mobile_font_size * 2`), con riduzione coerente per dispositivi a bassa densita'; titolo, etichette, aiuti, campi e pulsanti sono tutti espressi rispetto alla scala comune.
- L'anteprima Aspetto grafico rappresenta ora corpo e footer della modale sulla superficie principale e usa gli stessi contrasti. Cache key CSS aggiornata. Nessuna modifica alle API o al flusso ordini.

## 2026-10-01 - Modale standard Inserisci ordine della Home staff

- `partials/manual_order_modal.html`, condiviso da Home staff e Bacheca, adotta `ld-modal ld-modal-standard`: larghezza/raggi/colori dal tema, trascinamento e ridimensionamento desktop, fullscreen touch e corpo scrollabile con footer separato.
- Le regole comuni sono state estratte da `style.css` in `static/css/ld_modal.css`, caricato anche dalla Bacheca con gli stessi token e script. Il form interno usa flex per conservare lo scorrimento durante il ridimensionamento; campi e azioni adottano i token touch.
- Corretto il centramento standard rispetto al selettore Bootstrap `.modal.show .modal-dialog`; il ridimensionamento fissa l'angolo superiore sinistro. Il fullscreen touch prevale sulle dimensioni desktop impostate inline.
- Home e Bacheca inizializzano testo/stato/handler di invio su `shown.bs.modal` e li ripuliscono su `hidden.bs.modal`. Il flusso ordini resta quello esistente; la modale distinta della Plancia non e' stata modificata.
- Verificati sintassi dei tre JavaScript, parsing dei quattro template modificati e `git diff --check`. Collaudo visivo su browser/dispositivo ancora da eseguire, nessun ordine inviato durante le verifiche. Modifica pronta per il deploy.

## 2026-10-01 - Ripristino customer dopo l'ultima associazione

- Rimuovendo l'ultima associazione attiva dal tile Utente-Cliente, la stessa transazione chiude i ruoli `customer_horeca` ancora validi o futuri e assegna `customer` se non gia' attivo. Altri ruoli e storico restano conservati; con altre associazioni attive il ruolo Horeca non cambia.
- Se `customer` non e' configurato, la rimozione viene bloccata prima di modificare associazione o ruoli. Rimozioni ripetute non duplicano il ruolo base; una nuova associazione riattiva normalmente Horeca.
- Test sulla route con SQLite temporaneo superati per rimozione parziale/ultima, ripetizione, ruolo Horeca futuro, conservazione office, ruolo base mancante e nuova associazione. Confermati i test precedenti di attivazione e il logging nei due file; diff verificato. Nessuna migration.
- Prossimo riscontro: dopo deploy rimuovere l'ultima associazione di un utente di prova e verificare il ritorno alla vista customer.

## 2026-10-01 - Ruolo Horeca dal tile Associazioni Utente-Cliente

- La POST `/settings/customer-order-links` ora allinea anche i ruoli durante aggiunta, salvataggio e scelta del cliente predefinito: chiude `customer` e assegna `customer_horeca` se non gia' attivo, seguendo il flusso di attivazione da ticket. Gli altri ruoli vengono conservati.
- Associazione e ruolo vengono salvati nello stesso commit; se il ruolo Horeca non e' configurato, l'operazione viene interrotta prima delle modifiche. La gestione della rimozione e' completata dall'aggiornamento successivo riportato sopra.
- Per correggere utenti gia' associati basta premere `Salva` sulla relativa associazione dopo il deploy. Nessuna modifica retroattiva al database e nessuna migration.
- Test della route con modelli reali e SQLite temporaneo superati: passaggio customer/Horeca, salvataggi ripetuti, associazioni multiple, ruolo scaduto, conservazione office, revoca e ruolo non configurato. Verificato logging sia in `settings.log` sia in `main.log`, sintassi Python e integrita' diff.
- Correzione verificata e pronta per il deploy; prossimo riscontro: verifica dal tile con un utente precedentemente associato dopo l'aggiornamento del server.

## 2026-09-26 - Fondazione aspetto grafico condiviso

- Aggiunto il tile Impostazioni -> Aspetto grafico con preset e token modificabili per colori, tipografia, spaziature, touch target e modali.
- I valori vengono salvati in `AppPreference` nella chiave `ui.theme` e iniettati globalmente come variabili CSS.
- Aggiunte le classi base `.ld-page`, `.ld-panel` e `.ld-modal`; la Home e la modale QR le usano come primo caso pilota.
- Verifica successiva: applicare progressivamente lo standard alle modali e alle pagine responsive senza duplicare parametri locali.
- Il preset `LDApp (attuale)` è stato riallineato ai valori cromatici già presenti nel CSS storico: marrone `#4a2c2a`, accento ciano `#0dcaf0`, testo chiaro e raggi da 10px.
- La pagina Aspetto grafico ora include anteprime live di pagina, pannello, tipografia/comandi touch e finestra modale; i campi aggiornano la sola preview in tempo reale prima del salvataggio.
- Aggiunti i token per i divisori indipendenti navbar/corpo e corpo/footer, con colore e spessore configurabili e anteprima immediata.
- I divisori ora espongono tre modalità reali: `pennellata` con le immagini storiche, `linea` oppure `nessun divisorio`; il preset LDApp mantiene la pennellata attuale.
- Il tile consente anche upload di immagini personalizzate per navbar/footer e salvataggio di combinazioni nominate in `AppPreference` (es. `Pincopal Soft`).
- La Home è il primo collegamento operativo ai token: contenitore pagina, griglia azioni e modale QR reagiscono ai parametri del tema mantenendo i fallback storici.
- La Home rispetta ora la separazione di sezione: `templates/home.html`, `static/css/home.css` e `static/js/home.js`; rimossi gli stili e lo script specifici aggiunti nel file globale/template.
- Ottimizzati i breakpoint Home per desktop e dispositivi touch: la regola tablet globale non può più imporre dimensioni sproporzionate su viewport mobile CSS ampie; su smartphone le azioni passano a due colonne o una colonna sotto 520px.
- I valori responsive della Home sono stati ricondotti a token standard (`page_max_width`, `action_min_height`, `action_gap`, `mobile_action_columns`, `mobile_font_size`, `mobile_touch_size`, `mobile_page_padding`) esposti nel tema e riutilizzabili da componenti analoghi.
- La scala delle classi standard `ld-action-grid`/`quick-action` viene applicata anche ai temi già persistiti, con dimensioni maggiorate per mantenere leggibilità su desktop e smartphone.
- La Home usa il testo neutro “Azioni rapide operative della Web App”; la griglia standard allarga i pulsanti su desktop e aumenta ulteriormente testo e icone sui dispositivi touch mobili.
- Sui dispositivi touch la griglia standard usa una sola colonna a tutta larghezza, indipendentemente dalla viewport CSS riportata dal browser.
- Per smartphone Android stretti a bassa densità è prevista una scala ridotta, così la maggiorazione pensata per S25 non produce testi sproporzionati.
- È stata introdotta la classe modale condivisa `ld-modal-standard`: eredita i token del tema, consente trascinamento tramite intestazione e ridimensionamento dal bordo inferiore destro su desktop; sui touch mantiene il comportamento a schermo pieno.
- L'intestazione della modale standard usa ora il contrasto del tema; su mobile la finestra è ancorata a viewport intera per evitare il centramento parzialmente fuori schermo.
## 2026-09-23 - Confronto effettivo 1011/EC_CLI

- Il confronto diagnostico del test `1011/1` non si limita piu' a conteggi e nomi dei campi: legge tutte le righe valide di `EC_CLI.CSV`, normalizza codici, numeri documento, date, importi e testo, quindi confronta le chiavi record con il batch MATRIXWS completo.
- Il report distingue corrispondenza completa, identita' senza importo, codice/data documento e solo codice; per ogni campo mostra valori distinti, valori comuni e campioni delle righe MATRIXWS senza corrispondenza completa.
- Sono indicati anche candidati di campo alternativi quando MATRIXWS usa un nome diverso da quello atteso. Il confronto resta read-only e non altera importazioni o tabelle operative.
- Verificata la risposta reale: i sette valori arrivano come `CodCli`, `Data Doc.`, `Data Scadenza`, `Importo`, `NrDoc`, `Stato effetto` e `Tipo Effetto`; i candidati univoci vengono ora risolti automaticamente e inclusi nel confronto.

## 2026-09-23 - Timeout MATRIXWS in produzione

- Letti direttamente il database e il `tasks.log` dell'ambiente di produzione: i fallimenti di articoli/giacenze iniziano esattamente 30 secondi dopo l'avvio della chiamata e riportano `Il server MATRIXWS non ha risposto entro il tempo previsto.`; non sono errori di connessione al database applicativo.
- Una verifica read-only diretta ha confermato che `EVWSSYNC` risponde HTTP 200, mentre `EVWSASYNC` puo' impiegare oltre 70 secondi prima di restituire il batch UUID. Il timeout di avvio asincrono di 30 secondi era quindi troppo basso.
- Portato a 300 secondi il timeout di avvio asincrono (test e import) e a 180 secondi il timeout di lettura del batch; non vengono modificati dati operativi da queste diagnostiche.

## 2026-09-22 - Scelta listino scheda articolo e profilo responsive

- La preferenza listino staff e' stata rimossa dalla pagina Modifica Informazioni e viene aggiornata dalla tendina nella scheda articolo. L'impostazione e' salvata su `User.listino_prezzo`; staff seleziona prezzi 1/3, office+ anche costo.
- Client e customer_horeca mantengono la selezione automatica e non ricevono la tendina listino.
- `templates/edit_profile.html` usa `welcome-section page-shell` con campi a griglia e area interna scorrevole, adattata al touch/mobile.

## 2026-09-23 - Correzione 500 scheda articolo

- La scheda articolo chiamava `csrf_token()` nel template, ma l'applicazione non espone quel context processor: il rendering falliva con HTTP 500 per i ruoli che vedevano la tendina listino. Rimosso il campo nascosto non utilizzato; il form segue il modello CSRF già adottato dalle altre route applicative.
- La POST del selettore listino usava `redirect()` senza importarlo in `routes/search.py`: dopo il salvataggio il browser riceveva HTTP 500. Aggiunto l'import esplicito.

## 2026-09-23 - Formato prezzi scheda articolo

- La scheda usa il formato italiano a tre decimali `€. 1.000,000`.
- Quando il listino selezionato e' il Prezzo 1 imponibile, mostra anche tra parentesi il Prezzo 3 IVA compresa; usa il valore MatrixWS se disponibile, altrimenti calcola l'IVA dall'aliquota importata.

## 2026-09-21 - Prezzi MATRIXWS e politica listini

- Preparata la migration `j4d5e6f7a8b9`: `Articoli` conserva prezzo 1 imponibile, prezzo 3 IVA compresa, costo e aliquota IVA; `BusinessRegistry` e `User` hanno il listino selezionato.
- Il parser MATRIXWS 500004 riconosce `M-PREZZO(1)`, `M-PREZZO(3)`, `M-COSTOULA` e `M-ALIVA`; `prezzo` resta un alias compatibile del prezzo 3, con fallback temporaneo al prezzo 1 finché il servizio non espone il prezzo 3.
- Aggiunto il resolver centralizzato della visibilità prezzi: anonimo nessun prezzo, customer prezzo 3, customer_horeca listino dell'anagrafica, staff prezzo 1/3 e office+ prezzo 1/3/costo.
- La visualizzazione è stata collegata alle risposte della ricerca e della scheda articolo; l'importazione MATRIXWS non è ancora stata resa operativa.

## 2026-09-21 - Confronto incrociato file/MATRIXWS

- Aggiunto `compare_file_matrixws_sources()`, che legge i file configurati e i batch `500004/1`, `1006/1`, `1002/1` in memoria e confronta articoli, barcode e giacenze.
- Il confronto restituisce conteggi, record mancanti, record aggiuntivi e campioni delle differenze senza scrivere nelle tabelle operative; la route è `POST /settings/compare_import_sources_matrixws`.
- La modale MATRIXWS espone il comando per avviare il confronto nel worker. La sostituzione dei task schedulati resta sospesa fino alla certificazione dei risultati.

## 2026-09-21 - Adapter import MATRIXWS barcode e giacenze

- Il mapping reale è confermato: `1006/1` usa `AM-CODMAGFOR2` + `WKC-BAR-COD|100237|`; `1002/1` usa `M-CODMAGPR`, `M-DEP` e `M-GIACATT`.
- Aggiunti i task separati `import_barcode_matrixws_task` e `import_giacenze_matrixws_task`, con recupero asincrono completo, validazione, snapshot/deduplicazione e aggiornamento dei riferimenti agli articoli.
- Le route `POST /settings/import_barcode_matrixws` e `POST /settings/import_giacenze_matrixws` avviano i nuovi task; i task schedulati/file-based esistenti non sono ancora sostituiti.

## 2026-09-21 - Contratti MATRIXWS barcode e giacenze

- L'esportazione `docs/transport/CONFWS-000.xlsx` conferma i servizi read-only `1006/1` (Estrazione codici a barre) e `1002/1` (Estrazione giacenze), entrambi attivi e con versione `20260001`.
- Aggiunti i due profili diagnostici al tile MATRIXWS. La prossima verifica deve leggere le risposte reali per fissare i nomi dei campi e il mapping verso `Barcode` e `Giacenza`; nessun import file-based è stato modificato.

## 2026-09-21 - Verifica importazione articoli MATRIXWS

- Il servizio `500004/1` ha restituito il batch completo di 11.928 record; la diagnostica web continua a mostrare soltanto 25 righe come anteprima.
- Aggiunta la funzione worker `preview_matrixws_articoli()` e la route `POST /settings/preview_matrixws_articoli`: recupera l'intero batch asincrono, mappa codice, descrizione, descrizione aggiuntiva e prezzo, confronta i record con `Articoli` e non esegue scritture.
- La verifica conta record validi, nuovi, esistenti, invariati, aggiornabili, scartati, duplicati e decimali non validi; i campi MATRIXWS senza colonne nel modello vengono dichiarati nel riepilogo.
- La modale diagnostica abilita il comando "Verifica importazione articoli" soltanto per `500004/1` e avvia il task senza modificare l'archivio.

## 2026-09-21 - Polling diagnostica MATRIXWS

- Il test asincrono MATRIXWS ora restituisce un endpoint di polling esplicito `/settings/api-keys/matrixws/test-status/<task_id>`, mantenendo compatibile la route precedente `/test/<task_id>`.
- Il frontend ritenta la route legacy se l'alias restituisce 404 e mostra l'URL effettivamente interrogato; questo separa gli errori di routing LDApp dalla risposta del servizio TeamSystem.
- Per evitare il 404 riscontrato sul percorso dinamico, il polling usa ora `GET /settings/api-keys/matrixws/test?task_id=<task_id>`, sulla stessa route di avvio già raggiungibile; i due endpoint dinamici restano compatibili.

## 2026-09-19 - Riferimento stabile carte aziendali

- I pagamenti POS spesa salvano `pos_card_id`; la migration `i3c4d5e6f7a8` collega lo storico esistente tramite il vecchio nome e Agenda mostra la descrizione corrente della carta.

## 2026-09-16 - Ambiente XPay PayByLink

- Il Pay-by-Link amministrativo usa l'API Back Office `POST /ecomm/api/bo/richiestaPayMail`: il payload contiene `apiKey` (Alias), codice transazione, importo in centesimi, timestamp, MAC SHA1, timeout e URL di ritorno. L'endpoint viene scelto in modo coerente con Sandbox/Produzione.

- La normalizzazione dell'ambiente riconosce anche `produzione`, `live` e `pro`; la pagina Chiavi API usa una tendina vincolata a Sandbox/Produzione e il link classico punta all'endpoint coerente con il valore salvato.

## 2026-09-19 - Gestione carte aziendali

- Aggiunta la tabella `company_credit_cards`, il tile Impostazioni e la pagina per aggiungere, modificare, attivare/disattivare ed eliminare le carte.
- La cancellazione viene rifiutata se esistono movimenti in `cash_expense_payments` che conservano quel nome carta; le carte disattivate restano disponibili nello storico ma non vengono proposte in Agenda.
- La lista dei PayByLink si aggiorna automaticamente ogni 15 secondi quando la modale è chiusa; la vista principale mostra i link attivi e il pulsante storico espone quelli conclusi o scaduti. La modale usa colori espliciti coerenti con il tema applicativo.
## 2026-09-16 - PayByLink: lettura affidabile API key XPay

- La pagina e la route di generazione PayByLink recuperano la API key Nexi dalle preferenze cifrate anche se il refresh runtime del worker non è ancora avvenuto; il valore viene allineato solo nella configurazione in memoria e non viene scritto nei log.
- La pagina PayByLink usa ora il contenitore standard `welcome-section page-shell`, così testo e contenuti ereditano colori, spaziatura e scorrimento corretti.
- Aggiunta compatibilità per eventuali preferenze storiche con il valore in `value_text`; il messaggio distingue la API key XPay v2 dalle credenziali Alias/Terminal ID/MAC del flusso classico.
- Allineato il generatore al Pay-by-Link classico documentato da Nexi: quando Alias e chiave MAC sono presenti, crea il link firmato verso `OffLineServlet` e gestisce la notifica form/GET verificando il MAC; l'API REST v2 resta disponibile come fallback.
- La modale Nuovo link non viene più disabilitata lato interfaccia quando la configurazione non è rilevata: resta compilabile e la verifica avviene al submit sul server.
- Corretto lo stacking della modale: viene garantita nel `body` anche all'apertura e usa `z-index: 12050`, sopra il backdrop globale a `12040`.

## 2026-09-15 - Selezione filtri da archivio nel flusso assegni

- I filtri Cliente e Fornitore del flusso di cassa ora usano la ricerca progressiva dell'archivio tramite `/cassa/api/customers/suggest`, con elenco selezionabile e aggiornamento dei dati filtrati.

## 2026-09-15 - Filtri cliente e fornitore nel flusso assegni

- Il prospetto ora accetta filtri testuali separati per cliente (assegni ricevuti) e fornitore (assegni emessi); vengono inviati insieme a date e checkbox.
## 2026-09-15 - Raggruppamento asse X flusso assegni

- Aggiunta tendina Giorno/Mese/Trimestre/Quadrimestre/Semestre; il raggruppamento avviene sul dataset giornaliero senza nuove query e il dettaglio conserva tutte le voci del periodo/categoria selezionati.
## 2026-09-15 - Flusso assegni: stati previsti e chiusi

- Il prospetto distingue quattro categorie: assegni clienti incassati, assegni clienti da incassare, assegni emessi rientrati/pagati e assegni emessi da pagare.
- Le categorie pendenti sono rappresentate con colore chiaro e pattern diagonale; le categorie chiuse restano con colore pieno. Il dettaglio del click è limitato alla categoria della barra.
## 2026-09-15 - Test caricamento assegni emessi

- I log locali non contengono una richiesta recente a `api_list_issued_checks`; l'ultima anomalia di schema registrata riguarda colonne/migration non applicate (`CashCheck.settlement_amount`).
- Aggiunta gestione compatibile con database che non hanno ancora le colonne opzionali delle ricevute assegni: la lista proietta solo le colonne disponibili e continua a restituire i titoli.
- Test isolato della route con schema legacy simulato superato; verificati anche Python, JavaScript e diff.
## 2026-09-15 - Correzione caricamento assegni emessi

- Semplificata la query della lista assegni emessi: evita join obbligatori sulle relazioni opzionali e applica la ricerca tramite relazioni correlate, lasciando al serializer il caricamento dei dati collegati.
- Verificati Python, JavaScript e diff.
## 2026-09-15 - Prima bozza assegni e prospetto flusso di cassa

- Corretto il posizionamento delle voci esistenti: `Gestione Assegni Clienti` e `Gestione Assegni Emessi` vengono ricollocate sotto `Amministrazione > Gestione assegni`, senza lasciarle sotto `Gestione Agenda`.

- Aggiunta la struttura menu Amministrazione > Gestione assegni > Assegni emessi / Assegni clienti; entrambe aprono le schermate assegni gia' esistenti con il relativo filtro.
- Aggiunta Amministrazione > Prospetti > Flusso di cassa, con intervallo date, selezione entrate/uscite, istogramma giornaliero e dettaglio cliccabile delle singole voci.
- Il prospetto è stato ristretto agli assegni clienti (entrate, data ricezione) e agli assegni emessi (uscite, data della giornata contabile); il dettaglio segue la barra e quindi non mescola entrate e uscite.
- Nuova migration `e7f8a9b0c1d2_add_administration_checks_reports_menu.py`.
## 2026-09-14 - Ricevute pagamenti con carta

- I pagamenti POS delle spese aziendali ora mostrano un allegato facoltativo sia nel pagamento singolo sia nelle righe multiple.
- L'immagine/PDF viene preparato con lo stesso flusso di normalizzazione gia' usato per le ricevute assegni; il server valida il contenuto, lo salva in `instance/card_payment_receipts` e offre apertura/eliminazione protetta.
- Le ricevute sono collegate al record `CashExpensePayment` e sopravvivono alle modifiche che ricreano le righe tramite `payment_id`; le righe rimosse e le spese eliminate puliscono i file privati.
- Aggiunta migration `d6e7f8a9b0c1_add_card_payment_receipts.py`. Eseguiti `py_compile`, `node --check` e `git diff --check`; resta da applicare la migration nell'ambiente di deploy.
## 2026-09-12 - Verifica partite dall'area amministrativa al Servizio clienti

- Impostando `under_review` da Situazioni contabili clienti viene creata una pratica `payment_claim`, con documenti/snapshot, nota, operatore ed evento `office_review_submitted`; le partite vengono collegate nella stessa transazione. La pratica alimenta cosi' la coda Contestazioni partite aperte e i badge Servizio clienti gia' esistenti.
- Dopo il commit viene accodato `notify_customer_payment_case_task`: destinatario configurato `DISPUTES_APP_EMAIL`, account SMTP `assistance`, oggetto/testo che distinguono la richiesta dell'ufficio da quella del cliente. Nessun invio SMTP nella richiesta web.
- Le righe selezionate vengono bloccate durante la transazione; un nuovo invio su partite gia' collegate viene respinto dalla protezione esistente. Una verifica richiede partite collegate alla stessa anagrafica; in assenza dell'associazione viene richiesto di completarla prima di salvare.
- Un errore di accodamento conserva la pratica nella coda, registra l'evento e mostra un warning. Gli altri stati manuali conservano il comportamento precedente. Nessun recupero retroattivo o invio di vecchie segnalazioni.
- Test isolati con modelli reali su SQLite temporaneo e SMTP/Celery simulati: pratica, allocazioni, stato partite, audit, riinvio, accodamento fallito, destinatario configurato, origine ufficio, link privato e deduplica email. Verificati logger dedicato/aggregato, sintassi Python e diff. Modifica locale; deploy e riavvio web/worker necessari, nessuna migration.

## 2026-09-12 - Agenda su smartphone e touch ad alta risoluzione

- Aggiunto `static/css/agenda_mobile.css`, caricato dopo gli stili Agenda: calendario a larghezza disponibile, navigazione mese/anno touch, righe movimenti a schede con descrizione intera, badge e importo separati, KPI leggibili e menu azioni scrollabile.
- Le 22 modali Agenda condividono layout fullscreen, campi impilati, controlli da 48 px (92 px sul profilo touch largo), footer separato dal corpo scrollabile e altezza legata alla VisualViewport per la tastiera. Pagamenti multipli, scelta metodo e input allegati rientrano nello stesso profilo.
- Le tabelle operative con intestazioni diventano schede etichettate, aggiornate dopo i caricamenti; fondo cassa conserva la matrice compatta, report conserva la struttura tabellare. I pannelli mobili vivono nel body; le modali e i menu si aprono sopra di essi. Selezionando la data si torna alla giornata.
- Invio dalla tastiera mobile non attiva gli handler di salvataggio rapido; la conferma resta sul pulsante. Il pulsante dell'operazione viene riallineato su apertura/chiusura.
- Verificati sintassi JavaScript, rendering Jinja con 22 modali, apertura/chiusura ripetuta dei pannelli con ripristino posizione DOM e focus tramite test simulato, `git diff --check`. Controllo visivo non eseguibile: questa sessione non espone browser IAB/Edge. Da collaudare dopo deploy su smartphone standard e Galaxy S25, inclusa tastiera aperta. Modifiche locali, nessuna migration o modifica alle formule contabili.

## 2026-09-12 - Preparazione ricevute assegni fornitori

- Il foglio firmato viene preparato prima del salvataggio del pagamento: immagini decodificabili dal browser e PDF vengono convertiti in JPEG, ridimensionati mantenendo il foglio intero e compressi. Nessun ritaglio automatico dell'assegno sulla ricevuta.
- La preparazione riusa poi `crop-preview` con `source_only=1` come verifica server preventiva. Un errore impedisce di salvare il pagamento; se fallisce il successivo upload, il modulo conserva il file e passa in modifica del pagamento salvato per consentire il tentativo successivo senza duplicarlo.
- Gli errori HTTP non JSON riportano anche lo stato HTTP; normalizzazione e salvataggio scrivono nel logger `cassa` e in `main.log`. Asset Agenda versionati `receipt-prepare1`.
- Verificati normalizzatore reale con A4 4960x7016 in PNG/PDF e immagine TIFF, proporzioni e segno nella zona firma preservati; test JavaScript con decoder/canvas simulati su input 30 MB, sintassi JS/Python e log duplicati. Il TIFF da 104 MB e' stato testato direttamente nel normalizzatore, non attraverso il trasporto: i formati non decodificabili dal browser conservano il limite server di 25 MB.
- Lo screenshot riporta un errore generico, senza codice HTTP; manca il file originale per confermare la causa esatta e ripetere il caso reale. Modifica locale, non distribuita; prossimo riscontro: collaudo del foglio originale sul dispositivo dopo deploy.

# STATUS.md — aggiornamento Agenda / Cassa
Data aggiornamento: 2026-09-05

## 2026-09-05 - Richiesta e attivazione collaboratori Horeca

- Aggiunta l'area `Collaboratori attività`, accessibile soltanto ai clienti Horeca che amministrano l'anagrafica associata; il titolare può invitare per email un utente LDApp già registrato e scegliere permessi amministrativi, gestione ordini o entrambi.
- La richiesta resta senza effetti operativi fino all'approvazione dello staff e viene gestita nella stessa coda `Attivazioni clienti Horeca`, con evidenza di richiedente, cliente e permessi richiesti.
- L'approvazione crea una membership secondaria senza sovrascrivere il cliente principale o altri collegamenti; sono quindi supportati più utenti per cliente e più clienti per utente.
- Richieste pendenti annullabili dal richiedente; storico e collaboratori attivi visibili nell'area dedicata. UI ottimizzata per desktop, smartphone standard e touch ad alta risoluzione.
- Nuova migration head `f2a3b4c5d6e7`; dopo il deploy eseguire `python -m flask --app app.py db upgrade` prima del riavvio.

## 2026-08-29 - PayByLink autonomi da Amministrazione

- Predisposta la voce `Manda un link di pagamento` per `office`: importo e descrizione, generazione Nexi, copia negli appunti, invio a email libera, utente LDApp o cliente e storico dei link/invii.
- Il workflow usa tabelle proprie e non interferisce con pratiche contabili, fatture selezionate o checkout XPay HPP dei clienti Horeca.
- Invii SMTP eseguiti esclusivamente in background e registrati come `queued/sent/failed`; ricerca utenti/clienti limitata e caricata su richiesta.
- Payload e webhook seguono le specifiche ufficiali `POST /v2/orders/paybylink`: ordine univoco massimo 18 caratteri, scadenza a data, URL pubblici senza slash finale, token e validazione completa della notifica `PAY_BY_LINK`.
- Interfaccia mobile responsive con modale spostata nel `body` per evitare il noto problema di stacking/focus. API key assente: pagina consultabile e generazione disabilitata fino alla configurazione Nexi.
- Nuova migration head `b9c0d1e2f4a6`; dopo il deploy eseguire `python -m flask --app app.py db upgrade` prima del riavvio di web app e worker Celery.

## 2026-08-26 - Comunicazione bonifici dall'area contabile Horeca

- Coordinate bancarie rifinite: IBAN italiano mostrato nel formato `XX X XX XXXXX XXXXX XXXXXXXXXXXX` senza modificare il valore canonico copiato; la modalita' di impostazione `dev` e' piu' larga e usa testi, campi, switch e pulsanti maggiorati anche su smartphone. Cache key `payments3`.
- Correzione compensazione: oltre alle fatture `001` sono selezionabili le note di credito `002`; il totale e le allocazioni conservano il segno contabile. Sul caso reale cliente `01978`, 5.051,91 euro di fatture meno 923,67 euro di NC produce correttamente un bonifico netto di 4.128,24 euro; resta possibile scegliere una fattura e una NC soltanto. Il netto comunicato deve comunque essere maggiore di zero.
- Attivata la selezione delle fatture pagabili nell'ultimo snapshot, con conteggio e totale in tempo reale e barra azione compatibile con quella dei processi in background.
- Il cliente puo' allegare una contabile PDF o immagine (massimo 12 MB), indicare data, CRO/riferimento e nota. La richiesta crea una pratica `awaiting_accounting`, blocca le partite da nuove comunicazioni e conserva allegato e audit in area privata.
- La pagina mostra le pratiche ancora aperte e permette di riscaricare la contabile soltanto agli utenti autorizzati per la stessa anagrafica o al ruolo esatto `dev`.
- Aggiunte coordinate bancarie centralizzate con pulsante di consultazione e copia IBAN. Il ruolo `dev` modifica intestatario, IBAN, banca, BIC/SWIFT, indirizzo, causale, note e visibilita'; l'IBAN e' validato anche con checksum MOD-97.
- Selezione, upload e coordinate sono ottimizzati sia per smartphone standard sia per touch ad alta risoluzione, con modali fullscreen scrollabili e senza sovrapposizioni.
- Nuova migration head `c4d5e6f7a0b1`; dopo il deploy eseguire `python -m flask --app app.py db upgrade` prima del riavvio.

## 2026-08-25 - Prime basi area contabile clienti Horeca

- L'intera area contabile e' touch-first: intestazione, filtro/selettore Developer, riepiloghi, avvisi, paginazione e movimenti sono ottimizzati per smartphone. Le righe contabili diventano schede verticali e non richiedono zoom o scorrimento orizzontale.
- Come nelle altre aree LDApp sono previste due scale: smartphone standard fino a 820 px (o qualunque dispositivo touch) e touch ad alta risoluzione da 821 px, con controlli da 92 px, tipografia e spazi maggiorati per Galaxy S25. Inclusi safe-area e cache key `payments2`.
- Accesso reso esplicito per ruolo, senza soglie di peso: `customer_horeca` vede soltanto i clienti assegnati; `dev` (nome verificato nella tabella `roles`) apre la medesima vista in modalita' anteprima e dispone del selettore filtrabile di tutte le anagrafiche cliente attive.
- Aggiunta l'associazione molti-a-molti `CustomerRegistryMembership`: un utente puo' operare per piu' clienti e piu' utenti possono essere autorizzati sullo stesso cliente, mantenendo `User.customer_registry_id` come cliente principale compatibile con i flussi esistenti.
- La migration `b3c4d5e6f9a0` crea le associazioni e importa automaticamente tutti i collegamenti Horeca gia' presenti, senza rimuovere o riscrivere l'associazione storica.
- L'attivazione Horeca e la configurazione dei collegamenti ordine registrano ora anche la nuova membership; l'inserimento ordini continua a usare il cliente principale.
- Nuova area protetta `/customer-account/`, disponibile ai clienti Horeca, con scelta dell'anagrafica autorizzata, ultimo aggiornamento, totali Dare/Avere/saldo e movimenti contabili paginati. La pagina e' responsive e mostra soltanto dati dell'anagrafica effettivamente assegnata all'utente.
- Predisposto il dominio delle pratiche di pagamento: checkout online tramite provider esterni, comunicazione bonifico e contestazione di una partita, con allocazioni, allegati privati, audit degli eventi e stato operativo LDApp separato dallo stato contabile TeamSystem.
- Le azioni usano una chiave deterministica composta dai campi stabili MATRIXWS e mai l'ID volatile della riga importata. Una futura chiave nativa della scadenza esposta dal servizio potra' sostituire questa composizione senza legare le pratiche agli snapshot.

## 2026-08-16 - Cambio stato ordine da notifica su smartphone

- Il click sulla push ordine continua ad aprire `/kiosk/order/<id>`, ma il dettaglio ha ora una UI mobile dedicata: stato corrente leggibile, select a piena larghezza, pulsante esplicito `Aggiorna stato` e feedback accessibile senza alert.
- Su smartphone il pannello stato resta sticky durante lo scorrimento, usa target touch da almeno 50 px e safe-area; intestazione, metadati, testo e pannelli sono stati compattati per viewport stretti.
- Da 680 px in su rimane la griglia rapida desktop di tutti gli stati. Dopo un aggiornamento, select, badge, griglia e stato interno vengono sincronizzati senza reload.
- Aggiornate le cache key di CSS e JavaScript del dettaglio ordine.
- Correzione Galaxy S25 e dispositivi touch ad alta risoluzione: la variante desktop richiede ora anche mouse e supporto hover, non soltanto una viewport larga. Il dettaglio usa cache key `mobile-status3` e risposta HTTP `no-store`.
- Aggiunta la seconda scala mobile gia' adottata nel resto dell'app: sui dispositivi touch con viewport dichiarata da almeno 821 px (come S25) contenitore, testi, metadati, selettore, pulsante, pannelli e allegati hanno dimensioni maggiorate. Cache key aggiornata a `mobile-status4`.

## 2026-08-16 - Inserisci ordine ottimizzato per smartphone

- La modale `Inserisci ordine` della Plancia ordini e' ora fullscreen sui dispositivi touch, con corpo scrollabile, header/footer fissi, campi e lista clienti dimensionati per il tocco.
- Sono previste due scale: smartphone standard fino a 820 px e touch ad alta risoluzione da 821 px, con controlli da 92-94 px e tipografia maggiorata per Galaxy S25.
- La modale si apre subito mostrando il caricamento clienti; la ricerca e' temporizzata, scarta risposte superate e l'invio espone validazione, avanzamento ed errori inline. Cache key `direct-order-mobile1`.

## 2026-08-16 - Rubrica clienti e contatti su smartphone

- La fisarmonica anagrafica mostra i contatti con nome, ruolo, telefono/email e note su righe separate; numeri ed email sono direttamente azionabili con `tel:` e `mailto:`.
- Sezioni, testi e pulsanti Modifica/Dissocia sono dimensionati per il tocco nelle due scale mobile standard e ad alta risoluzione S25.
- Il form Nuovo/Modifica contatto e' fullscreen, scrollabile e a campi impilati su tutti i touch; tastiera telefono/email coerente col tipo selezionato, validazione e stato salvataggio inline. Cache key aggiornata a `book2`.
- Integrato il Contact Picker nativo: su browser Android compatibili e contesto HTTPS il pulsante `Importa dalla rubrica del telefono` acquisisce, previa scelta esplicita dell'utente, nome e primo telefono condiviso oppure email. Browser non compatibili mantengono l'inserimento manuale; cache key `book3`.
- Aggiunto il fallback vCard alla rubrica clienti: Safari/iOS e gli altri browser privi di Contact Picker possono selezionare un file `.vcf`; nome e recapiti vengono mostrati nell'anteprima prima del salvataggio. Limite file 2 MB; cache key `book4`.
- Esteso il Web Share Target PWA alle vCard: su Android/Chrome con LDApp installata, la condivisione di un contatto apre l'anteprima con scelta del cliente; lo stesso flusso viene usato dal selettore `.vcf` della rubrica.
- Il parser vCard importa tutti i telefoni/email e, quando incorporata, la foto `PHOTO`; l'immagine viene validata, ridimensionata a 512x512, convertita in JPEG e conservata nell'area privata `instance/registry_contact_photos`, mentre il file `.vcf` originale non viene salvato.
- Aggiunti avatar nella rubrica, riuso del contatto quando un recapito identico esiste gia' e migration `ce5f60718293`; manifest versionato `20260816-vcard1`. Su iOS resta necessario il selettore file per assenza di Web Share Target in Safari.

## 2026-08-13 - QR home e totale consegnato nel report Agenda

- Identificata la causa residua della modale QR: il backdrop globale e' a `z-index: 12040`, mentre la modale QR conservava lo z-index Bootstrap `2100`; pur essendo nel `body`, risultava quindi visivamente presente ma non interattiva. `appQrModal` e' ora esplicitamente a `12050` e la cache CSS e' stata aggiornata.
- Nel riepilogo di chiusura del report Agenda, `Totale consegnato` mostra come importo la somma dei soli prelievi titolare `take_type=serale`. La somma di tutti i prelievi, serali e parziali, viene riportata tra parentesi nell'etichetta come `totale prelevato`; i calcoli contabili e le API restano invariati.
- Aggiornata la cache key di `agenda.js` per rendere immediata la nuova stampa dopo il deploy.

## 2026-08-13 - Home e monitor processi in background

- La modale QR della home viene trasferita direttamente nel `body` e aperta con un'istanza Bootstrap esplicita; rimosso il trigger dichiarativo duplicato che poteva lasciare backdrop/focus sopra la modale.
- Il monitor dei task e' sempre visibile nelle pagine degli utenti autenticati, anche quando non esistono attivita', e mostra separatamente conteggio attivi, errori e avanzamento medio dei soli processi attivi.
- L'elenco dettagli ha altezza massima e scroll verticale su desktop, tablet e mobile; messaggi e nomi provenienti da Redis vengono sottoposti a escaping prima del rendering.
- Causa degli circa 80 errori: le chiavi `task_status:*` di errore venivano salvate senza TTL e l'endpoint escludeva soltanto lo stato `completato`, presentando per sempre ogni errore storico come processo attivo. I nuovi stati hanno timestamp e TTL (24 ore per attivi, 7 giorni per errori).
- Gli errori terminali mostrano `Rimuovi` invece di `Stop`; il comando cumulativo `Rimuovi errori archiviati` elimina soltanto errori/revoche dal monitor Redis senza inviare revoke ai task attivi. Lo stop di un processo vero resta disponibile e non forza piu' il segnale Unix `SIGKILL`.
- Endpoint di stato, dettaglio, stop e pulizia sono ora autenticati. Verificati sintassi Python/Jinja/JavaScript, lifecycle Redis simulato e `git diff --check`.

## 2026-08-11 - Verifica situazioni contabili via MATRIXWS

- Il catalogo CONFWS identifica `1011/1 - Estrazione scadenze` come servizio standard read-only piu' vicino all'attuale `EC_CLI.CSV`.
- Le schermate CONFWS confermano che `1011/1` usa la Vista `251 - Scadenze per WS`, archivio tecnico `WKSCADWS`, senza Adattatore e con versione configurata `20260100`.
- La scheda Request e' vuota: il servizio standard non accetta filtri configurati, quindi la lettura restituisce l'intera vista. La Response contiene esattamente sette campi tecnici: `WKSCADWS-DTDOC`, `WKSCADWS-DTSCAD`, `WKSCADWS-NRDOC`, `WKSCADWS-TEFF`, `WKSCADWS-STATO-EFF`, `WKSCADWS-IMPEFF`, `WKSCADWS-CODCF`.
- La chiamata sincrona senza filtri viene accettata ma termina con HTTP 408 interno TeamSystem. Lo stesso payload tramite `EVWSASYNC` parte correttamente e il polling `/www/matrixws/batch/response` completa il batch in circa due minuti; durante l'elaborazione il server usa HTTP 500 + `BATCH_NOT_FINISHED` come stato transitorio.
- Il batch reale contiene 98.291 scadenze: 96.098 chiuse e 2.193 aperte. La Response standard espone soltanto `CodCli`, `Data Doc.`, `Data Scadenza`, `NrDoc`, `Tipo Effetto`, `Stato effetto` e `Importo`.
- Il servizio standard non e' equivalente allo snapshot contabile dell'app: l'ultimo `EC_CLI.CSV` contiene 1.814 movimenti di 186 clienti e richiede Dare/Avere, data registrazione, descrizioni, causale e riferimento. Sulle scadenze aperte del `1011`, 956 righe hanno un codice presente sia tra clienti sia tra fornitori e manca il discriminante del tipo; il confronto esatto su codice/date/documento/importo non trova sovrapposizioni con lo snapshot corrente.
- L'importazione produttiva resta quindi file-based. Per la sostituzione REST occorre una personalizzazione che replichi `MOESEQ-LD` oppure arricchisca una copia del `1011` almeno con tipo cliente/fornitore, segno Dare/Avere, data registrazione, ragione sociale, descrizioni, causale, riferimento e numero rata; il trasporto dovra' usare il batch asincrono.
- Il servizio e' stato duplicato come `500003/1` e nella Request e' stato aggiunto `WKSCADWS-STATO-EFF`. Il diagnostico usa ora versione `20260100` e filtro esatto `Stato effetto = Aperto`; questa prova non modifica ancora l'importazione produttiva.
- La prima prova di `500003/1` restituisce HTTP di trasporto 200 ma errore applicativo `ERR_PARAM_REQUEST - Non sono presenti tutti i parametri della request`: il filtro non e' stato ancora eseguito. Prima di correggere il payload occorre acquisire il JSON prodotto dal comando CONFWS `Salva request`, che rappresenta il contratto effettivo della copia personalizzata.
- L'export reale `docs/transport/500003_1.json` spiega l'errore: nella Request e' presente soltanto `WKSCADWS-TIPODIST`, non `WKSCADWS-STATO-EFF`; riporta inoltre `Versione=20260001`. Prima di ripetere il test bisogna sostituire il campo Request con `WKSCADWS-STATO-EFF` e riesportare il contratto.
- CONFWS sostituisce sistematicamente `WKSCADWS-STATO-EFF` con `WKSCADWS-TIPODIST` anche dopo rimozione e nuovo inserimento. Non e' un errore dell'utente: nella vista `WKSCADWS` lo stato e' disponibile in output ma non come parametro di selezione; il solo input esposto dalla vista e' il tipo distinta. Il `500003/1` non puo' quindi filtrare lato server le sole righe `Aperto` con la configurazione standard della vista.

## 2026-08-10 - Import anagrafiche ogni 30 minuti in background

- Celery Beat accoda `config.tasks.import_anagrafiche_task` ai minuti `.00` e `.30` di ogni ora.
- Il messaggio scade dopo 25 minuti se non e' ancora stato preso in carico, evitando il recupero tardivo di esecuzioni ormai obsolete.
- L'intero flusso resta nel worker Celery e anche l'avvio manuale usa `.delay()`, senza eseguire l'importazione nel processo web.

## 2026-08-10 - Clienti e fornitori dalla stessa chiamata MATRIXWS

- Ogni ciclo esegue una sola lettura del servizio `500001/1` e partiziona la risposta CLIFOR esclusivamente tramite `CF-TIPO`: `1` nei registry `customer`, `2` nei registry `supplier`, `0` scartato come record tecnico.
- `CFCOD` viene normalizzato a cinque cifre per entrambi i tipi. Lo stesso codice puo' esistere una volta per tipo grazie alla chiave distinta `(kind, source, source_code)`; solo il ramo cliente sincronizza `CashCustomer` e relativi alias.
- Deduplicazione, controllo delle identita' discordanti e guardia sui precedenti record contaminati vengono applicati separatamente a clienti e fornitori prima dell'upsert transazionale.
- Il file `exp_for.csv` non viene piu' letto. Clienti e fornitori sono stati rimossi dalla configurazione dei trasferimenti file-based; restano file-based articoli, giacenze, barcode e situazioni contabili.

## 2026-08-09 - Import anagrafiche clienti tramite MATRIXWS

- Il task anagrafiche non legge piu' il file export clienti: usa `POST EVWSSYNC`, servizio personalizzato `500001/1`, versione `20260001`, operazione `read`, ditta `1`.
- Dal 2026-08-10 anche i fornitori provengono dalla stessa risposta MATRIXWS; entrambi i rami condividono lo stesso upsert idempotente di `BusinessRegistry` e contatti, mentre `CashCustomer` riguarda soltanto i clienti.
- Il mapping salva area, zona e codici statistici 1-5; `CF-STAT2` e' la chiave cluster Action. Le descrizioni non esposte non vengono azzerate su record gia' presenti.
- Il rinnovo del secret scaduto e il salvataggio cifrato vengono eseguiti automaticamente anche dal task di importazione.
- Il riepilogo del task segnala chiavi tecniche mancanti e annota i campi da aggiungere alla Response: descrizioni area/zona/categoria/sottocategoria/statistici, cellulare, fax e PEC/email alternativa.
- `BusinessRegistry` e' stato esteso con colonne dedicate e indice `(kind, statistical_code_2)`; migration `cd4e5f607182_add_business_registry_matrixws_fields.py`.
- Verificati mapping campione, sintassi Python, head Alembic `cd4e5f607182` e `git diff --check`. La chiamata reale e l'upsert DB richiedono deploy, migration e test dal server con accesso Tailscale.

## 2026-08-09 - Isolamento modale test MATRIXWS

- Il pulsante `Verifica connessione` e' annidato nella riga che apre la configurazione API; il suo handler ora blocca esplicitamente default e propagazione del click prima di mostrare `matrixwsTestModal`.
- Rimosso il trigger Bootstrap dall'intera riga API: l'apertura della configurazione e' ora gestita esplicitamente solo per click su zone non interattive, eliminando alla radice la doppia apertura e i conflitti di focus/backdrop.
- Tutte le modali della pagina Chiavi API sono trascinabili dall'intestazione su viewport desktop; posizione e stili vengono ripristinati alla chiusura, mentre su mobile rimane il comportamento responsive standard.

## 2026-08-09 - Contratto codici cliente MATRIXWS

- Il servizio personalizzato `500001/1` e' stato alleggerito in TeamSystem e restituisce ora chiavi JSON univoche per area, zona, categoria, sottocategoria e `CF-STAT1`...`CF-STAT5`, senza espansioni descrittive.
- Il cliente `CFCOD=11` conferma un caso Action valorizzato: `CF-STAT2=1`.
- Il diagnostico passa temporaneamente al servizio dizionario `3/1` e cerca la chiave esatta `TIPOREC=02`, `CODICEX=000001`, `TIPO=0` per verificare la descrizione dell'Action 1.
- La prima chiave esatta `02/000001/0` ha restituito `ERR_REC_NOT_FOUND`. Il test prova ora in una sola esecuzione 11 combinazioni controllate di padding `CODICEX` e `GT05-TIPO` (`1`, `0`, spazio), interrompendosi al primo record valido e mostrando tutti gli esiti senza segreti.
- Tutte le 11 combinazioni hanno restituito `ERR_REC_NOT_FOUND`: il problema non e' il padding di `CODICEX` ne' `GT05-TIPO`; non e' verificato che il gruppo Action corrisponda tecnicamente a `GT05-TIPOREC=02`.
- Prossimo punto: duplicare `3/1` nelle personalizzazioni (proposto `500002/1`), lasciare vuota la Request ed esporre in Response `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`, `GT05-DESC`; una lettura senza filtri fornira' il dizionario reale.
- Il servizio personalizzato `500002/1` e' stato creato. Il diagnostico interroga ora il dizionario completo con `Operazione=read` e `TabellaCampi=[]`, mostrando al massimo 25 righe e il totale ricevuto.
- La lettura senza filtri di `500002/1` restituisce ancora `ERR_REC_NOT_FOUND`: la personalizzazione ha conservato una semantica di lettura puntuale per chiave e non sta enumerando GTAB0500. Prima di altri payload occorre verificare in CONFWS Parametri, Gestione campi, Request e Response del nuovo servizio.
- Screenshot CONFWS verificati: `500002/1` e' attivo, Output JSON, Request realmente vuota e Response corretta sui quattro campi; la sorgente e' pero' `Gestione campi = Tabellare`, tabella `GTAB0500-X` (Raggruppamenti statistici alfanumerici), archivio `GTABE`. Il comportamento conferma che questa modalita' esegue una lettura per chiave, non una scansione completa come la Vista CLIFOR.
- Poiche' la sorgente Tabellare e' bloccata e `Adattatore` richiede codice TeamSystem specifico, nella Request di `500002/1` e' stato aggiunto soltanto `GT05-TIPOREC`. Il primo tentativo ha usato la chiave minima a lunghezza fissa (due spazi) con operatore `>=`.
- Anche la chiave minima a spazi con `>=` ha restituito `ERR_REC_NOT_FOUND`; il test ha quindi provato quattro forme esatte del solo gruppo Action (`02`, spazio+`2`, `2`+spazio, `2`).
- Il test delle varianti ha stabilito che `GT05-TIPOREC` e' numerico: `02` e' valido ma inesistente, mentre spazio+`2` produce `ERR_NUMERIC_FIELD`. Il diagnostico usa ora il minimo numerico `0` con `>=`, mantenendo come unico campo Request `GT05-TIPOREC`.
- Anche `GT05-TIPOREC=0` con `>=` restituisce `ERR_REC_NOT_FOUND`: `500002/1` Tabellare non enumera GTAB0500 tramite Request parziale. I tentativi sul dizionario diretto vengono sospesi.
- Strategia corretta: importare direttamente da `500001/1` tutti i codici anagrafici e statistici; `CF-STAT2` e' gia' sufficiente come chiave di cluster Action. Le descrizioni, attualmente vuote, sono un arricchimento successivo e non bloccano importazione o clusterizzazione.

## 2026-08-08 - Accesso persistente dal menu profilo

- Il checkbox `Ricordami` gia' presente nel login e' nuovamente collegato a `login_user(..., remember=True)` quando selezionato.
- Il menu profilo espone `Rimani connesso` / `Non restare connesso`; il comando agisce sul solo dispositivo corrente e la disattivazione non chiude la sessione in corso.
- Il remember cookie e' HttpOnly, SameSite Lax, dura 365 giorni e rinnova la scadenza durante l'uso dell'app.
- Nuova route autenticata `POST /profile/remember-login`; gli eventi sono registrati dal logger `auth` senza salvare token.
- Verificati sintassi Python, parsing Jinja e `git diff --check`.

## 2026-08-08 - Estrazione clienti personalizzata MATRIXWS

- Connessione, autenticazione, rinnovo secret e lettura sincrona verificati sul servizio standard `1000/1`: risposta applicativa `200` con 3.234 anagrafiche.
- Il servizio standard e' stato duplicato dall'utente nelle personalizzazioni come `500001/1`, aggiungendo area, zona e i codici statistici 1-5 sia come codice sia come descrizione.
- Il diagnostico `POST /settings/api-keys/matrixws/test` interroga ora `500001/1` con versione `20260001`, operazione `read`, ditta `1` e nessun filtro; la risposta resta limitata a 25 record in UI con conteggio totale.
- La lettura reale di `500001/1` risponde correttamente con stato applicativo `200` e restituisce anagrafiche, area, categoria/sottocategoria e campi statistici personalizzati.
- Il contratto non e' ancora importabile in sicurezza: la chiave JSON `CF-ZONA` compare ripetutamente nello stesso record e un parser JSON conserva soltanto l'ultima occorrenza. Anche le uscite statistiche `GT05-*|9000xx|` devono essere associate con certezza ai campi 1-5.
- Dopo l'aggiunta delle descrizioni il servizio puo' superare i 25 secondi del client sincrono; il solo diagnostico `500001/1` usa ora un timeout di lettura di 120 secondi. L'import periodico definitivo dovra' usare il dispatcher asincrono MATRIXWS, senza tenere aperta una richiesta browser.
- Il tentativo di filtro `CFCOD = 11` non e' stato applicato dal servizio perche' il campo non e' configurato nella Request; l'anteprima applicativa ha comunque limitato a 25 i 3.234 record ricevuti.
- Nota storica superata il 2026-08-09: la Response e' stata semplificata con alias univoci e l'estrazione e' ora collegata all'upsert di `BusinessRegistry`; le descrizioni restano l'arricchimento successivo.

## 2026-08-04 - Configurazione TeamSystem MATRIXWS

- Aggiunta al tile `Chiavi API` la sezione `TeamSystem MATRIXWS`.
- Campi disponibili: indirizzo server, ambiente, start, applicativo (default `MULTI`) e secret Bearer.
- Il secret segue il sistema esistente `AppPreference`: storage cifrato, campo vuoto dopo il salvataggio e mantenimento del valore se non viene reinserito.
- I valori sono caricati nella configurazione runtime tramite le chiavi `MATRIXWS_*`; non sono ancora eseguite chiamate verso TeamSystem.
- Corretto il focus delle modali del tile Chiavi API: sono portate nel `body`, hanno lifecycle esplicito dei pulsanti e `z-index` superiore al backdrop globale.
- Verificati compilazione Python, parsing Jinja e `git diff --check`.
- Prossimo punto: inserire i dati noti e reperire sull'installazione lo Swagger statico, la start e il servizio di lettura anagrafiche/clienti.

## 2026-08-05 - Test read-only TeamSystem MATRIXWS

- Aggiunto nella riga MATRIXWS del tile `Chiavi API` il pulsante `Verifica connessione`.
- Il backend usa server, ambiente, start, applicativo e secret cifrato gia' presenti nella configurazione runtime.
- Il test replica la richiesta GET con body della collection Postman verso `EVWSSYNC`, usando `CodiceWS 500008` e `Operazione: read`.
- Il secret e' utilizzato solo nell'header Authorization e non viene restituito alla UI o incluso nei messaggi diagnostici.
- La verifica TLS resta abilitata; un certificato non valido o non corrispondente all'IP produce un'indicazione esplicita verso l'uso del DNS Tailscale.
- Verificati compilazione Python, costruzione endpoint, parsing Jinja e `git diff --check`. Nessuna chiamata reale e' stata eseguita dall'ambiente locale.
- Prossimo punto: deploy, compilazione di `start=gamma` e `applicativo=GAMMA`, quindi esecuzione del test dalla UI e analisi della risposta.
- Dopo un `401`, il test richiama una sola volta `pgsecrenew` con il Bearer scaduto, valida il nuovo valore, lo salva cifrato in `AppPreference` e ritenta la richiesta originale.
- Se rinnovo o persistenza falliscono, il vecchio secret non viene sovrascritto; nessun valore vecchio o nuovo viene inviato al browser o scritto nei log diagnostici.
- Il parser del rinnovo riconosce anche i nomi campo TeamSystem prefissati/suffissati (es. `JSsecret`); in caso di formato ancora ignoto espone solo nomi, tipi e lunghezze della risposta, mai i valori.
- Verificato dal manuale TeamSystem e dalla risposta reale che `pgsecrenew` restituisce `auth.headers.Authorization: Bearer PGAUTH-...`; il parser rimuove il solo prefisso `Bearer ` e salva cifrato il token `PGAUTH-...`.
- Letta l'esportazione reale `docs/transport/CONFWS-000.xlsx`: `CodiceWS 500008` non e' configurato in `GALASSIA`; il test usa ora `CodiceWS 3`, schema 1, `Estrazione informazioni statistiche (GTAB0500)`, attivo e read-only.
- Servizi reali rilevanti per i prossimi passi: `25/1 CFEST08 - READ` e `1000/1 Estrazione clienti/fornitori`; non vengono ancora richiamati per evitare estrazioni anagrafiche non filtrate.
- Il successivo export testuale `CONFWS-000.gam` conserva esplicitamente `Codice 3`: l'ipotesi degli zeri iniziali e' stata rimossa e il diagnostico usa nuovamente il codice esatto esportato. Il file e' solo un catalogo e non include versione, Request o Response.
- Quattro screenshot CONFWS del servizio `3/1` mostrano la versione reale `20260001` (la collection esterna usava erroneamente `20250005`), azienda/ditta 1, Request `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO` e Response `GT05-CODICEX`, `GT05-DESC`, `GT05-TIPOREC`.
- Il test statistico usa ora `Versione 20260001` e filtra `GT05-TIPOREC = 02`, corrispondente al secondo raggruppamento statistico `Action` indicato dall'utente.
- Metodo HTTP allineato al manuale TeamSystem/Postman: `EVWSSYNC` viene chiamato con `POST` e body JSON; la collection esterna usava invece un GET con body non standard.
- Letto `docs/transport/3_1.json`, generato dal pulsante CONFWS `Salva request`: per questo servizio `Operazione` deve essere vuota e `TabellaCampi` deve contenere nello stesso oggetto tutti i campi `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`, inizialmente vuoti e senza `operatore`.
- Il diagnostico replica ora esattamente il template TeamSystem; eventuali filtri Action verranno aggiunti solo dopo una prima risposta valida.
- Dopo che `POST + request CONFWS` ha restituito lo stesso `500 UnhandledException`, il diagnostico usa esplicitamente `GET + body`, come la collection Postman (`disableBodyPruning`). E' la prima prova che combina metodo della collection e payload reale dell'ambiente.
- La pagina ufficiale `MANUALE_WEBSERVICE.1.25.htm` chiarisce il formato dei servizi standard in lettura: `CodiceWS`, `Schema` e `Ditta` numerici, nessun campo `Versione`, `Operazione: read`, `TabellaCampi: []` per lettura senza filtri. Il test `3/1` replica ora questo formato con metodo POST.
- `3_1.json` viene trattato come template dei campi configurati (utile per nomi Request), non come prova che valori vuoti e `Operazione` vuota costituiscano una chiamata eseguibile.
- Il test temporaneo sul servizio standard `1/1` ha isolato con successo infrastruttura e autenticazione. Il diagnostico e' tornato al servizio obiettivo `3/1`, usando la struttura esportata da CONFWS in `3_1.json` e valorizzando `Operazione: read`.
- 2026-08-06: individuata la chiave risorsa case-sensitive dell'ambiente: la sigla amministrativa `GALASSIA` e' registrata in `mwsresources.json` come `env:galassia`; con `MATRIXWS_ENVIRONMENT=galassia` EVWSSYNC risponde HTTP 200 e autentica correttamente.
- La risposta applicativa `ERR_PARAM_REQUEST` ha confermato il trasporto funzionante. Il confronto con l'esempio ufficiale TeamSystem conferma il payload `1/1` senza `Versione`; occorre confrontarlo con la scheda Request della configurazione locale CONFWS, che puo' richiedere campi diversi.
- Il servizio `3/1` risponde HTTP 200 e, con i tre campi esportati valorizzati a stringa vuota, restituisce `ERR_REC_NOT_FOUND`: MATRIXWS interpreta quindi quel record come chiave esatta vuota. Il diagnostico usa ora la lettura senza limiti documentata (`TabellaCampi: []`, identificativi numerici e nessuna `Versione`).
- La lettura `3/1` con `TabellaCampi: []` restituisce `ERR_PARAM_REQUEST`, confermando che la configurazione locale rende obbligatori tutti i campi Request. Il test usa ora la chiave composta minima del gruppo Action (`GT05-TIPOREC: 02`, altri segmenti vuoti) con operatore `>` per estrarre i record successivi senza cercare una chiave vuota esatta.
- CONFWS indica lunghezze fisse Request `GT05-TIPOREC=2`, `GT05-CODICEX=6`, `GT05-TIPO=1`. Le stringhe di lunghezza zero spiegano il precedente errore COBOL `Reference modifier range error ... length = 0`; il test riempie ora i segmenti vuoti con rispettivamente 6 e 1 spazi.
- Il manuale MATRIXWS definisce l'operatore `A partire` come `>=`. Poiche' la chiave `02` con segmenti a spazi non trova record, il diagnostico parte dalla chiave minima completa a lunghezza fissa (`00`, `000000`, `0`) con `>=`, rimandando il filtro Action alla risposta.
- Il test usa il secret rinnovato gia' cifrato nell'app, evitando di esporlo o copiarlo in Postman.

## Regola prioritaria modali

Quando si implementa o si modifica una modale, il bottone di conferma va inizializzato su `shown.bs.modal` e ripulito su `hidden.bs.modal`.
Non va mai lasciato affidato al solo stato iniziale del DOM perché nel progetto tende a restare disabilitato o con handler residui al primo utilizzo.

## Regola universale logging

Ogni modulo nuovo o modificato deve usare il sistema centralizzato `tools.log_utils.get_logger("<nome_modulo>")`.
Gli eventi operativi e gli errori devono essere scritti contemporaneamente:

- nel file dedicato `logs/<nome_modulo>.log`;
- nel log aggregato `logs/main.log`.

Il logger di modulo deve coprire almeno avvio, conclusione, identificativi tecnici utili, conteggi, cambi di stato, errori gestiti e traceback degli errori imprevisti.
I task asincroni devono usare nel decorator `log_task` il logger del modulo funzionale, non soltanto il logger generico `tasks`.
Gli errori gestiti e assorbiti dal flusso devono comunque essere registrati nel logger di modulo.
Nei log non devono mai comparire password, token, cookie, chiavi API o altri segreti; dati identificativi come email o ID vanno registrati soltanto quando sono necessari alla diagnosi amministrativa.
Ogni implementazione deve verificare che almeno un evento significativo compaia sia nel file dedicato sia in `main.log`.

---

## 🔄 Stato generale modulo Agenda / Cassa

La base del modulo è attiva e utilizzabile.
Le principali CRUD della giornata risultano operative.
La preview dei KPI e il report diagnostico giornata sono attivi.

Dopo le ultime correzioni, la parte **spese** non fa più esplodere l’applicazione e sono state allineate diverse logiche della modale pagamenti rispetto agli incassi.

---

## Task corrente (metodologia Codex)

- Aggiornamento 2026-07-21 - menu Eventi:
  - `Eventi > Calendario Eventi` ora punta a `/events/`, la stessa pagina aperta dal pulsante Eventi della home;
  - modifica distribuita tramite migrazione dati `a4b5c6d7e8f9_update_events_calendar_menu_route.py`.

- Aggiornamento 2026-07-21 - ritaglio intelligente scansione assegni:
  - dopo foto/selezione viene aperto il confronto tra originale e assegno estratto;
  - OpenCV rileva il quadrilatero, elimina sfondo/contorno e corregge la prospettiva;
  - l'utente conferma il ritaglio oppure mantiene l'originale;
  - se i bordi non sono affidabili il ritaglio viene disabilitato con indicazione di usare uno sfondo contrastato;
  - endpoint protetto `/cassa/api/checks/scan/crop-preview`, testato con immagine prospettica sintetica.

- Aggiornamento 2026-07-21 - scansione assegni:
  - acquisizione da fotocamera posteriore o file nella Gestione assegni e nell'inserimento Agenda, anche per pagamenti multipli;
  - upload protetto JPG/PNG/WebP, massimo 8 MB, con verifica reale dell'immagine tramite Pillow;
  - file conservati in `instance/check_scans`, non esposti nella cartella pubblica `static`;
  - anteprima, sostituzione e rimozione nella modale assegno;
  - stampa costo collegata automaticamente alla scansione;
  - migrazione `93a4b5c6d7e8_add_cash_check_scan.py` applicata e test upload/lettura/rimozione superato.

- Aggiornamento 2026-07-21 - stampa professionale calcolo assegno:
  - titolo centrato e intestazione cliente/numero assegno bianca su fascia scura;
  - storia organizzata in tabella senza bordi con colonne data, voce, note, addebiti e pagamenti;
  - riepilogo contabile allineato con dovuto, pagamenti, residuo ed eventuale saldo e stralcio;
  - sezione finale predisposta per l'immagine dell'assegno, con segnaposto finché la scansione non sarà disponibile.

- Aggiornamento 2026-07-21 - separazione storia assegni / Agenda:
  - spese, penali e pagamenti registrati nello storico assegno non generano movimenti Agenda;
  - modifica o cancellazione di un evento storico non aggiorna e non elimina eventuali vecchie spese Agenda collegate;
  - rimossa dalla modale evento la selezione della banca contabile;
  - gli eventuali movimenti Agenda preesistenti restano invariati e sono gestibili manualmente.

- Aggiornamento 2026-07-21 - seconda revisione UI assegni e pagamenti:
  - Gestione assegni ridotta a filtri persistenti, tabella, totali e pulsanti finali;
  - form assegno reso parte reale della modale nuovo/modifica, eliminando il trasferimento della card errata;
  - sottotitolo storico reso bianco e leggibile;
  - cambio stato spostato in una modale dedicata;
  - aggiunta modale pagamenti con inserimento, modifica e cancellazione in cronologia;
  - calcolo costo spostato in modale dedicata e stampabile, con pagamenti sottratti dal dovuto;
  - migrazione `8293a4b5c6d7_add_cash_check_payments.py` applicata e CRUD pagamenti testata end-to-end.

- Aggiornamento 2026-07-21 - leggibilità e correzione storico assegni clienti:
  - filtri persistenti con pulsanti `Applica` e `Ripristina`;
  - form nuovo/modifica assegno spostato in una modale dedicata;
  - apertura dello storico anche cliccando la riga dell'assegno;
  - modifica e cancellazione di ogni evento, compresi gli step iniziali importati, con riallineamento dello stato corrente;
  - sincronizzazione delle spese Agenda collegate durante modifica/cancellazione evento;
  - prospetto costo (importo, spese, penali e totale dovuto) e saldo e stralcio persistente;
  - migrazione `718293a4b5c6_add_check_settlement_amount.py` applicata e verificata;
  - test end-to-end superato per correzione insoluto→versato, nuova spesa, saldo e stralcio e cancellazione evento.

- Aggiornamento 2026-06-02:
  - creato modulo `Spedizioni` raggiungibile da `/shipping`;
  - aggiunta voce menu `Spedizioni` con peso `30`;
  - aggiunta migrazione `c4d5e6f7a8b9_add_shipping_tracking.py`, gia' applicata localmente:
    - `courier_integrations`;
    - `shipments`;
    - `shipment_tracking_events`;
    - `external_orders`;
  - aggiunti modelli:
    - `CourierIntegration`;
    - `Shipment`;
    - `ShipmentTrackingEvent`;
    - `ExternalOrder`;
  - aggiunti file:
    - `routes/shipping.py`;
    - `tools/shipping_connectors.py`;
    - `templates/shipping/index.html`;
    - `static/js/shipping.js`;
    - `static/css/shipping.css`;
  - UI spedizioni:
    - elenco tracking;
    - ricerca per tracking/cliente/riferimento;
    - filtro corriere;
    - creazione manuale spedizione;
    - dettaglio spedizione con eventi tracking;
    - sezione ordini Poleepo importati;
  - seed integrazioni:
    - `brt`;
    - `gls`;
    - `dhl`;
    - `poleepo`;
  - connettori BRT/GLS/DHL:
    - predisposti ma non ancora collegati alle API reali;
    - servono credenziali, endpoint e formato risposta;
  - Poleepo:
    - lette da app config le variabili `POLEEPO_URL`, `POLEEPO_PKEY`, `POLEEPO_PPKEY`;
    - implementato `PoleepoConnector` secondo documentazione ufficiale API `2022-03`;
    - flusso implementato:
      - `POST /oauth/access_token`;
      - `GET /orders`;
      - normalizzazione verso `ExternalOrder`;
    - endpoint import:
      - `POST /shipping/api/poleepo/import`;
    - test reale API:
      - chiamata raggiunge Poleepo;
      - OAuth riuscito con `POLEEPO_PKEY` come `client_id` e `POLEEPO_PPKEY` come `client_secret`;
      - `GET /orders` restituisce ordini reali;
      - import iniziale completato con 100 ordini;
      - import incrementale corretto: `updated_after` ora viene inviato in UTC/RFC3339 senza microsecondi;
      - test rotta import: `200`, importati 2 nuovi ordini;
      - corretto `ExternalOrder.to_dict`: un metodo duplicato degli alert sovrascriveva la serializzazione degli ordini e causava `HTTP 500` nel box ordini Poleepo;
      - test rotta elenco ordini Poleepo: `200`;
      - aggiunto dettaglio spedizioni Poleepo via `GET /shippings/{id}`;
      - aggiunto endpoint `POST /shipping/api/poleepo/sync-shipments`;
      - sincronizzazione reale su 20 ordini: create 15 spedizioni BRT da payload Poleepo;
      - le spedizioni importate usano `parcel_id` come `tracking_number` e `source='poleepo'`;
    - stato operativo:
      - codice pronto;
      - credenziali validate;
      - endpoint `POST /shipping/api/poleepo/import` operativo.
    - Account corrieri:
      - aggiunto modello `CourierAccount`;
      - aggiunta migrazione `d5e6f7a8b9c0_add_courier_accounts.py`, applicata localmente;
      - aggiunta migrazione `e6f7a8b9c0d1_add_courier_account_validity.py`, applicata localmente;
      - creata tabella `courier_accounts`;
      - aggiunto `shipments.courier_account_id`;
      - aggiunti `valid_from` e `valid_to` agli account corriere;
      - password account cifrata con `EncryptedString`/`FERNET_KEY`;
      - aggiunta UI nella pagina `/shipping` per creare/modificare account corriere;
      - le spedizioni possono selezionare un account specifico oppure usare selezione automatica;
      - il refresh tracking prova account compatibili con la data spedizione/ordine, usando account senza date come fallback;
    - BRT tracking-only:
      - implementato connettore su `GET https://api.brt.it/rest/v1/tracking/parcelID/{tracking_number}`;
      - risolto `MISSING PARAM`: il WADL esposto da `OPTIONS` indica header obbligatori `userID` e `password`;
      - il tracking BRT usa header `userID`/`password`, non Basic Auth;
      - test reale su spedizione recente: tracking BRT `200`, eventi salvati e `last_error` pulito;
      - lista spedizioni ordinata per data spedizione dalla piu' recente alla piu' vecchia;
      - aggiunti filtri UI/API per corriere, stato e ciclo `attive/chiuse`;
      - aggiunta visualizzazione data ordine su ordini Poleepo e data spedizione su spedizioni;
      - corretta sync spedizioni Poleepo: ora usa `ordered_at` e non `updated_at`, evitando di importare vecchi ordini 2023 toccati dall'import 2026;
      - spedizioni storiche oltre 180 giorni marcate `expired`/`Storica` e rimosse dalle attive;
      - dettaglio tracking arricchito con riepilogo reale BRT ed eventi con data/ora;
      - inserimento eventi tracking reso idempotente per evitare duplicati sui refresh successivi;
      - endpoint `POST /shipping/api/shipments/refresh-open` operativo;
      - notifiche PWA predisposte su cambi stato `out_for_delivery`, `delivered`, `exception`;
    - GLS/DHL ancora da collegare agli endpoint reali.
  - notifiche/PWA ultimi interventi:
    - introdotto controllo versione app tramite `/app-version.json`;
    - aggiunto `static/js/app_update.js` per polling versione e reload controllato;
    - notifiche ordine arricchite con categoria/tag/azioni testuali;
    - creato dettaglio ordine standalone `/kiosk/order/<id>`;
    - le notifiche ordine ora puntano al dettaglio ordine invece della bacheca generale;
    - per compatibilita' mobile sono stati rimossi SVG e action icon dal payload notifiche, mantenendo PNG sicuro `icon-192.png`;
    - service worker portato fino a `ldapp-cache-v12`;
    - nota: su PC le azioni notifica risultavano visibili; su dispositivi mobili il comportamento dipende da browser/PWA e `Notification.maxActions`.
  - verifiche eseguite:
    - `python -m py_compile` su moduli shipping/Poleepo/app factory;
    - `node --check static/js/shipping.js`;
    - `flask db upgrade` ok fino a `e6f7a8b9c0d1`;
    - route `/shipping/*` registrate.
  - Aggiornamento 2026-06-03:
    - separata la pagina monolitica `/shipping` in tre viste operative:
      - `/shipping/shipments` per consultazione tracking spedizioni;
      - `/shipping/orders` per ordini Poleepo e sync spedizioni collegate;
      - `/shipping/accounts` per gestione account corrieri;
    - `/shipping` resta route padre e reindirizza a `/shipping/shipments`;
    - aggiunta sottNavigazione interna tra le tre sezioni;
    - aggiunti template dedicati:
      - `templates/shipping/shipments.html`;
      - `templates/shipping/orders.html`;
      - `templates/shipping/accounts.html`;
      - `templates/shipping/_nav.html`;
    - aggiunti script dedicati:
      - `static/js/shipping_common.js`;
      - `static/js/shipping_shipments.js`;
      - `static/js/shipping_orders.js`;
      - `static/js/shipping_accounts.js`;
    - aggiunta migrazione `f7a8b9c0d1e2_split_shipping_menu.py` per creare le tre voci figlie del menu `Spedizioni`;
    - dashboard riepilogativa rimandata a quando account, ordini e tracking saranno stabilizzati.
  - Correzione ordini Poleepo 2026-06-03:
    - sistemato layout pagina ordini con scroll interno lista e wrapping testi lunghi;
    - individuata causa ordini mancanti: il connettore leggeva solo `offset=0&max=100`;
    - `PoleepoConnector.import_orders` ora pagina con `offset`/`max` fino a esaurimento pagine;
    - aggiunto pulsante `Importa storico` che invia `force_full=true`;
    - l'import incrementale resta disponibile come `Importa ordini`;
    - `GET /shipping/api/external-orders` restituisce conteggio totale locale e limite visualizzato;
    - verifica lettura remota non distruttiva: Poleepo restituisce 383 ordini nelle prime pagine, contro 102 presenti localmente prima dell'import storico.
  - Correzione spedizioni Poleepo 2026-06-03:
    - lo sync spedizioni non e' piu' limitato a massimo 300 ordini quando viene richiesta la modalita' storica;
    - `POST /shipping/api/poleepo/sync-shipments` accetta `sync_all=true` e `include_old=true` per processare tutti gli ordini Poleepo locali;
    - la risposta espone `processed_orders` e `total_orders`;
    - aggiunto pulsante `Importa storico spedizioni` nella pagina `/shipping/orders`;
    - il pulsante standard `Importa spedizioni` resta limitato agli ultimi ordini/recenti per uso ordinario.
  - Correzioni UI/processo spedizioni 2026-06-03:
    - nella lista spedizioni viene mostrato esplicitamente il nome account corriere associato;
    - aggiunto filtro `Account corriere` nella pagina `/shipping/shipments`, oltre al filtro macro `Corriere`;
    - lista spedizioni e dettaglio hanno scroll indipendenti;
    - i pulsanti `Importa spedizioni` e `Importa storico spedizioni` sono stati spostati nella pagina `/shipping/shipments`;
    - import storico ordini e import storico spedizioni vengono avviati come task Celery in background;
    - il monitor task globale mostra avanzamento tramite Redis;
    - corretto monitor task globale:
      - non va piu' in HTTP 500 se Redis non e' raggiungibile;
      - usa `CELERY_BROKER_URL` come fallback per host/porta/db Redis se `REDIS_HOST` non e' impostato;
      - la barra task viene posizionata sopra il footer fisso;
    - aggiunti task Celery:
      - `config.tasks.import_poleepo_orders_task`;
      - `config.tasks.sync_poleepo_shipments_task`;
      - `config.tasks.refresh_open_shipments_task`;
    - Celery Beat pianifica import ordini Poleepo, sync spedizioni Poleepo e refresh tracking aperte;
    - arricchimento dati BRT da payload tracking salvato: data spedizione, riferimento e destinatario/indirizzo quando BRT li restituisce;
    - verifica non distruttiva su payload BRT: recuperati `shipped_at`, riferimento e localita/provincia destinatario da record esistente.

- Stato aggiornato al ciclo corrente di sviluppo Agenda / Cassa / Ordini:
  - report giornata completo/fiscale rifinito e collegato a menù
  - modalità fiscale allineata su KPI e report
  - gestione assegni avviata con endpoint, CRUD, stati e status bar riepilogativa
  - gestione menu riparata e resa applicabile senza cambio pagina
  - parser Slack ordini esteso per allegati e indicazioni consegna
  - notebook tab deduplicato per pagina: riapertura modulo esistente porta il tab in primo piano senza crearne uno nuovo
  - tab log viewer etichettato come `log viewer`
  - layout di gestione menù e visualizzazione log riportati a shell piena con scroll interno
  - gestione menù e log viewer riallineati alla stessa logica di overflow della agenda
  - separata la visuale kiosk: `/kiosk` per la versione dentro la webapp, `/kiosk/board/all` per i display fullscreen esterni
  - rimossi i tab laterali dalla base fullscreen kiosk: la vista pura non monta più il notebook della webapp
  - rubriche clienti/fornitori convertite in pagine dirette con ricerca e indice alfabetico laterale
  - fixato il restack dell'agenda per non spegnere le modali non-agenda (rubriche, gestione menu, ecc.)
  - modale di modifica menu spostata nel body per evitare il piano disabilitato
  - ricerca prodotto per descrizione uniformata alla shell agenda e arricchita con scansione barcode diretta
- Rimossa dal manifesto Codex la procedura RAW/incolla-file e allineato il workflow a lettura diretta repository locale
- Prospettiva AI futura annotata:
  - introdurre un modulo astratto `AIProvider` configurabile, inizialmente su OpenAI API e in futuro sostituibile/affiancabile da provider locale tipo Ollama
  - funzioni previste: trascrizione audio Slack, OCR/riconoscimento testo immagini Slack, assistente vini su catalogo prodotti
  - per l'assistente vini usare approccio RAG: schede tecniche/documentazione indicizzate, risposte basate solo sui dati di catalogo disponibili
  - prevedere cache dei risultati AI su DB, limiti di costo/configurazione, log dei consumi e flag di abilitazione tipo `AI_PROVIDER` / `SLACK_AI_EXTRACTION_ENABLED`
  - evitare di legare il codice applicativo a un singolo vendor: il resto dell'app deve chiamare interfacce interne, non direttamente le API del provider

---

## ✅ Completato / stabile

### Report giornata
- Creato report giornata con vista completa/fiscale:
  - titolo “Report completo giornata dd.mm.yyyy” se vault sbloccato
  - titolo “Report fiscale giornata dd.mm.yyyy” se vault bloccato
- Collegamenti menu previsti:
  - `/cassa/agenda/report` per visualizzare report
  - `/cassa/agenda/report/print` per stampa diretta
- Nel report fiscale:
  - `Totale consegnato` visualizzato uguale a `Totale atteso nel cassetto`
  - dati PRI esclusi
- Nel report completo:
  - intestazione Chiusura senza header colonne
  - aggiunti `Totale x` e `Totale +` sotto `Totale Versabile`
  - `Totale consegnato` resta il valore reale
- Sezione incassi corretta:
  - flag `+` dettagliati
  - `Totale Privati` somma solo flag `x` del cliente `Privato` / `Privati`

### Gestione assegni
- Aggiunta route menu:
  - `/cassa/agenda/checks`
- Aggiunte API:
  - `GET /cassa/api/checks`
  - `POST /cassa/api/checks`
  - `GET /cassa/api/checks/<id>`
  - `PUT /cassa/api/checks/<id>`
  - `DELETE /cassa/api/checks/<id>`
- Aggiunta modale `Gestione assegni`:
  - lista filtrabile per testo, stato, data ricezione da/a
  - creazione assegno
  - modifica dati assegno
  - aggiornamento stato
  - eliminazione solo se non collegato a movimenti/versamenti/prelievi
- Stati gestiti:
  - in pancia / ricevuto
  - spostato
  - anticipato
  - versato
  - incassato
  - insoluto
  - protestato
  - ritirato
- Ogni cambio stato passa da `CashCheckEvent`.
- Aggiunta status bar in fondo alla modale con:
  - totale assegni in pancia
  - totale assegni versati
  - totale assegni insoluti/protestati
- Nota: la gestione assegni è un buon punto di partenza, da rifinire con l’uso reale.

### Modalità fiscale / full
- KPI `Cassetto` in modalità fiscale visualizzato uguale al `Totale di Giornata`.
- In modalità fiscale il click su `Cassetto` non apre la modale.
- In modalità fiscale il pulsante `+` dei movimenti di cassa mostra:
  - “Attenzione! Funzione ancora non implementata”
- Corretto caricamento iniziale vault:
  - UI e movimenti privati ora vengono riallineati allo stato reale all’avvio.

### Filtri quadranti
- Aggiunti filtri contestuali POS:
  - per device
  - per circuito
  - reset filtri
  - totale POS filtrato racchiuso tra parentesi quando un filtro è attivo
- I filtri POS sono sottomenù con valori presenti nel quadrante e voci `tutti` / `nessuno`.
- Aggiunti filtri per:
  - incassi: tipo incasso, flag, cassa/fuori cassa
  - spese: tipo incasso/pagamento, flag, cassa/fuori cassa
  - movimenti di cassa: tipo movimento, direzione
- Corretto comportamento livelli menù contestuali:
  - click su pulsante riga: solo menù riga
  - click destro quadrante: menù riga + quadrante + generale

### Gestione Menu
- Riparata app `Gestione Menu`:
  - drag & drop funzionante anche per sottomenù
  - azioni menù riga ripristinate
  - `Nuovo Menù (root)` ripristinato
  - aggiunto pulsante `Applica`
  - modifiche operative senza cambiare pagina
- Aggiunta gestione separatori.
- Aggiunto flag `visibile/non visibile`.
- Semantica attuale:
  - attivo: voce visibile e funzionante
  - non attivo ma visibile: voce visibile in grigio, funzione non ancora attiva

### Ordini Slack / consegne
- Parser Slack esteso per messaggi con allegati:
  - didascalia usata come testo ordine
  - foto/audio allegati alla card ordine
- Annotata prospettiva AI:
  - trascrizione audio
  - OCR immagini
  - valutazione costi OpenAI API vs locale
- Migliorato parsing consegna:
  - `domani mattina`, `domattina`, `dopo le 17`, fasce orarie e indicazioni simili
  - badge consegna accanto alle azioni card
  - route/pulsante `Riprogramma` per ricalcolare consegne attive
- Aggiunte evidenze card:
  - prossime alla consegna
  - lampeggio se in orario consegna e non in stato `in Consegna`
  - rosso/lampeggio se consegna oltrepassata
  - esclusi gli ordini `annullato` dal lampeggio
- Aggiunta gestione giri:
  - modale gestione giri
  - variazioni una tantum / periodo / definitive
  - giorno, orario e frequenza
  - CRUD giri
  - possibilità di spostare consegna card cliccando sul badge

### Giornata / preview / KPI
- Creazione o recupero giornata tramite `/cassa/api/day`
- Preview giornata tramite `/cassa/api/day/<day_date>/preview`
- KPI collegati alla preview
- Gestione fondo cassa tramite `CashDrawerCount`
- Gestione corrispettivi
- Gestione prelievi titolare / cassetto
- Gestione movimenti spicci
- Gestione versamenti bancari
- Report diagnostico giornata apribile dal menù contestuale

### Incassi
- Inserimento incassi singoli funzionante:
  - cash
  - pos
  - bank
  - check
- Inserimento incassi multipli funzionante
- Correzione bug grave su `api_create_sale`:
  - i pagamenti multipli non vanno più in errore con `sale_id = NULL`
- Divergenza logica assegni incasso vs assegni spesa correttamente ripristinata
- Modifica ed eliminazione incassi operative

### Spese
- Inserimento spese singole cash funzionante
- Inserimento spese singole POS funzionante con nuova logica descrittiva:
  - niente dispositivo POS
  - niente circuito POS
  - uso di `pos_card_label`
  - uso di `pos_is_personal`
- Inserimento spese singole bank funzionante
- Inserimento spese singole check funzionante
- Inserimento spese multiple funzionante
- Correzione dei pannelli dinamici della modale spese:
  - i pannelli assegno spesa ora divergono da quelli assegno incasso
- Correzione validazione importi e campi obbligatori nella modale spese
- Modifica ed eliminazione spese operative

### POS
- CRUD movimenti POS operative
- Lista POS operativa
- Modifica / eliminazione movimenti POS operative

### Movimenti di cassa
- CRUD movimenti cassa operative
- Separazione `kind="altro"` e `kind="spicci"`
- Lista movimenti cassa operativa
- Modifica / eliminazione movimenti cassa operative

### Spunte di controllo righe
- Toggle spunte su:
  - incassi
  - spese
  - POS
  - movimenti cassa

---

## ✅ Modifiche strutturali recenti

### `CashExpensePayment`
La logica POS sulle spese è stata cambiata.

Rimossi:
- `pos_device_id`
- `pos_circuit_id`

Aggiunti:
- `pos_card_label`
- `pos_is_personal`

Questa modifica è già migrata.

### Nuovo archivio assegni emessi
È stata introdotta e migrata la tabella dedicata agli assegni emessi per le spese.

Scopo:
- separare completamente gli assegni emessi dagli assegni clienti
- tracciare assegni di pagamento con:
  - banca emittente
  - numero assegno
  - data scadenza
  - importo

Gli assegni emessi:
- non stanno nella tabella assegni clienti
- non concorrono al versabile
- serviranno per scadenze e gestione futura

---

## ⚠️ Nota importante sulle formule
Le formule di `cash_math.py` sono state corrette manualmente localmente dall’utente dopo diversi aggiustamenti.
Quindi:

- il contenuto attuale di `cash_math.py` **non va dedotto dalla memoria storica**
- prima di qualunque modifica futura bisogna rileggere il file reale aggiornato
- evitare interventi speculativi sulle formule

---

## 📌 Stato attuale della modale operazioni
La modale unica `opModal` è ancora condivisa tra incassi e spese, ma ora contiene logiche differenziate lato JS.

### Incassi
- POS con device/circuit
- assegni cliente con dati banca cliente

### Spese
- POS descrittivo con carta aziendale / carta personale
- assegni emessi con:
  - banca nostra
  - numero assegno
  - scadenza

La divergenza funzionale è stata già avviata e funziona sui casi testati.

---

## 🧪 Ultimo esito test
Ultimi test riferiti a:
- spese singole
- spese multiple
- incassi multipli
- assegni incasso / assegni spesa
- POS spesa descrittivo

Esito:
- nessun errore bloccante riscontrato nei casi testati
- i flussi principali coinvolti risultano funzionanti

---

## 🔜 Prossimo task
Il prossimo step previsto è:

### Consolidamento Agenda / Cassa
- Testare in uso reale la nuova gestione assegni:
  - CRUD
  - cambio stato
  - status bar riepilogativa
  - interazione con versamenti, cassetto e versabile
- Rifinire la modale gestione assegni in base ai casi reali emersi.
- Proseguire rifinitura report giornata:
  - impaginazione finale
  - verifica stampa su una/due pagine
  - eventuali totali aggiuntivi richiesti dall’uso.
- Continuare test regressione modalità fiscale/full:
  - KPI
  - report
  - lock/unlock vault
  - visibilità movimenti PRI.
- Proseguire test ordini Slack:
  - parsing consegna
  - allegati
  - giri e riprogrammazione.

---

## Nota operativa per la prossima chat
Prima di intervenire:
- rileggere i file reali aggiornati
- non assumere il contenuto di `cash_math.py`
- non riusare versioni vecchie della modale pagamenti
- partire dallo stato attuale effettivo del codice

## Aggiornamento situazione — Agenda / Cassa

### Completato

- Implementata sincronizzazione multi-client tramite Redis:
  - `_bump_agenda_day_version(day_date)`
  - endpoint `/cassa/api/day/<day_date>/version`
  - polling frontend con `pollAgendaVersion()`
- Agganciate alla sincronizzazione le principali CRUD:
  - incassi
  - spese
  - movimenti di cassa
  - POS
  - row-check
  - fondo cassa / drawer-count
  - corrispettivi
  - prelievi titolare / cassetto
  - versamenti
  - eCommerce
- Aggiunta route `PUT /api/ecommerce/<id>` e gestione frontend modifica eCommerce.
- Sistemata sincronizzazione stato vault:
  - `private_vault:unlocked`
  - `private_vault:state_version`
  - polling frontend dedicato.
- Sistemato caricamento iniziale agenda:
  - stato grafico vault e dati caricati risultano coerenti.
- Sistemati KPI fiscal/full:
  - preview ora usa `view=fiscal|complete`
  - modalità fiscale esclude PRI
  - modalità full include PRI.
- Corretta quadratura:
  - incassi banca non devono entrare nel cassetto atteso.
- Corretta UI “Fuori cassa”:
  - disponibile solo per pagamenti cash.
  - disabilitata per banca/POS/assegno/multipli.
- Corretto parser importi JS:
  - `12,50` e `12.50` vengono interpretati entrambi come `12.50`.
- Disabilitato watchdog `vault-healthcheck`, risultato non adatto con automount/autofs.

### In sospeso / prossima chat

- Proseguire test regressione generale Agenda:
  - insert/update/delete su tutte le sezioni
  - sync tra più client
  - KPI fiscal/full
  - lock/unlock vault
  - mount/unmount chiavetta.
- Verificare in produzione la gestione assegni appena avviata:
  - totali status bar
  - duplicati banca/numero
  - cancellazione assegni collegati
  - stati `versato`, `incassato`, `insoluto`, `protestato`, `ritirato`.
- Verificare report fiscale/completo dopo le ultime correzioni:
  - `Totale consegnato` in fiscale uguale ad atteso cassetto
  - `Totale x` / `Totale +` solo in completo
  - `Totale Privati` solo per cliente Privato con flag `x`.
- Valutare sostituzione futura del bump manuale con hook centralizzato SQLAlchemy.
- Sistemare definitivamente gestione robusta chiavetta USB:
  - rimozione improvvisa
  - reinserimento
  - automount
  - recovery da stato autofs/mount incoerente.

---

## Aggiornamento situazione - 2026-05-19

### Task Agenda / Cassa

- La fase Agenda / Cassa descritta sopra e' da considerare chiusa per il lavoro immediato.
- Le formule e la chiusura cassa sono state trattate nel ciclo precedente; se si dovra' riaprire il tema, rileggere sempre i file reali prima di intervenire.
- Punto da ricordare: `cash_math.py` non va ricostruito da memoria, perche' era gia' stato corretto manualmente e va preso come fonte effettiva.

### Task corrente: import anagrafiche da gestionale

Il lavoro da riprendere dopo aggiornamento Codex e' l'importazione delle anagrafiche esportate dal gestionale.

Stato noto:
- prima di riprendere l'import, e' stata corretta la cancellazione dei task nel monitor basso:
  - `static/js/task_status.js` ora usa `task.task_id` invece di `task.id`;
  - `tools/task_monitor.py` revoca il task e rimuove lo stato Redis dal monitor;
  - `tools/redis_utils.py` scrive le nuove chiavi come `task_status:<id>` e cancella anche le vecchie `task_status: <id>`;
- import anagrafiche corretto e verificato manualmente il 2026-05-19:
  - causa 1: `serve_risorsa()` cercava solo file locali in `EXPORT_FOLDER`; ora usa fallback remoto su `EXPORT_FOLDER_URL/get/<file>`;
  - causa 2: `BusinessRegistry` veniva flushato prima di valorizzare `display_name`, violando il NOT NULL;
  - causa 3: lo storico errori poteva fallire se `Importazione.messaggio` superava 255 caratteri;
  - causa 4: il monitor task nascondeva gli errori, facendo sparire il task anche in caso di fallimento;
  - import manuale verificato: `business_registries=2935`, `business_registry_contacts=2485`, `cash_customers=1970`;
  - riesecuzione idempotente verificata: clienti `unchanged=2002`, fornitori `unchanged=933`, fornitori saltati `3`;
- Prima separazione clienti/fornitori in Agenda/Cassa:
  - `/cassa/api/customers/suggest` ora accetta `kind=customer|supplier|all`;
  - modale incasso cerca solo clienti;
  - modale spesa cerca solo fornitori e non valorizza `customer_id`;
  - dedup risultati per tipo+codice, cosi' CashCustomer e BusinessRegistry con stesso codice non appaiono come doppioni;
  - verificato DB: nessun duplicato per `CashCustomer.codice_cliente`, nessun duplicato per `CashCustomer.partita_iva`, nessun duplicato per `BusinessRegistry(kind, source_code)`.
- Bozza 2026-05-20 per funzioni anagrafiche successive:
  - migration applicata `d4e5f6a7b8c9`;
  - nuove tabelle:
    - `delivery_route_customers`: associa clienti (`BusinessRegistry.kind=customer`) ai giri (`DeliveryRoute`);
    - `registry_contacts`: contatti autonomi riusabili su piu' anagrafiche;
    - `registry_contact_points`: telefoni/email/PEC del contatto;
    - `business_registry_contact_links`: ponte contatto-anagrafica, dissociabile senza cancellare il contatto;
  - nuovo blueprint `/registry`;
  - endpoint pagina da mettere a menu:
    - `/registry/customer-routes` = modale associazione clienti-giri;
    - `/registry/customers` = rubrica clienti;
    - `/registry/suppliers` = rubrica fornitori;
  - API bozza:
    - `GET /registry/api/routes/customers`;
    - `POST /registry/api/routes/<route_id>/customers`;
    - `GET /registry/api/registries?kind=customer|supplier&q=...`;
    - `POST /registry/api/registries/<registry_id>/contacts`;
    - `DELETE /registry/api/registries/<registry_id>/contacts/<contact_id>`;
  - verifiche dopo migration: `DeliveryRoute=8`, `BusinessRegistry customer=2002`, `BusinessRegistry supplier=933`;
  - test API lettura: clienti `A.B.S.` = 3 risultati, fornitori `BAKER` = 1 risultato, clienti-giri `A.B.S.` = 3 clienti + 8 giri.
  - fix permessi 2026-05-20: `routes/registry.py` deve usare `tools.role_required.role_required`, non `routes.decorators.role_required`, per rispettare `active_roles`, `max_role_weight` e wildcard ruoli;
  - verificato con utente `dev` peso `999`: `/registry/customer-routes`, `/registry/customers`, `/registry/suppliers` rispondono `200`.
  - revisione UX associazione clienti-giri:
    - pagine registry dentro `section.welcome-section`;
    - `/registry/customer-routes` mostra in pagina tendina giri e box anagrafiche associate;
    - ogni riga associata ha pulsante `Elimina` che disattiva l'associazione;
    - aggiunti endpoint puntuali:
      - `POST /registry/api/routes`;
      - `POST /registry/api/routes/<route_id>/customers/<registry_id>`;
      - `DELETE /registry/api/routes/<route_id>/customers/<registry_id>`;
    - anagrafiche gia' associate a un giro sono esposte con `assigned_route_id/assigned_route_name` e visualizzate in corsivo/sbiadite;
    - se si seleziona un'anagrafica gia' associata a un altro giro, API risponde `409 needs_confirm` e UI chiede conferma per sostituire;
    - test scrivi/rimuovi eseguito su giro `marsica` e cliente `A.B.S. SPA`: associazione persistita e poi rimossa correttamente.
    - fix visualizzazione multi-associazione: `GET /registry/api/routes/customers` restituisce anche `assigned_customers` separato dai risultati di ricerca, cosi' il box del giro mostra tutte le anagrafiche associate anche dopo una ricerca filtrata;
  - test controllato: due clienti associati allo stesso giro restano entrambi visibili in `assigned_customers` anche con ricerca senza risultati, poi rimossi.
- Bozza 2026-05-20 per plancia ordini giri:
  - migration applicata `e5f6a7b8c9d0`;
  - nuove tabelle:
    - `route_order_board_entries`: stato operativo per cliente/giro/data plancia, nota ordine, consegna pianificata, flag lista fatta e riferimenti Slack;
    - `business_registry_alerts`: avvisi attivi sul cliente con periodo opzionale;
  - nuovo blueprint `/route-orders`, registrato in app factory;
  - endpoint pagina da mettere a menu:
    - `/route-orders/board` = plancia ordini giri, peso funzione staff `30`;
  - API bozza:
    - `GET /route-orders/api/board`;
    - `POST /route-orders/api/entries`;
    - `POST /route-orders/api/routes/<route_id>/delivery-date`;
    - `POST /route-orders/api/entries/<entry_id>/send-slack`;
    - `GET /route-orders/api/registries/<registry_id>/alerts`;
    - `POST /route-orders/api/registries/<registry_id>/alerts`;
    - `DELETE /route-orders/api/alerts/<alert_id>`;
  - UI dentro `section.welcome-section`:
    - tendina giri;
    - data prossima consegna del giro calcolata da `DeliveryRoute` + `DeliveryScheduleRule`;
    - box clienti del giro con telefoni, stato, nota ordine, lista fatta, invio Slack e gestione avvisi;
    - click sulla data in alto crea/aggiorna una variazione una tantum del giro;
    - click sulla data nella riga posticipa la consegna del singolo cliente;
  - reset plancia:
    - la board usa la prossima consegna corrente come `board_date`;
    - quando la consegna avanza, le righe della vecchia plancia non sono piu' caricate, salvo quelle con `planned_delivery_at` posticipata oltre la nuova board date;
  - Slack:
    - invio messaggio su canale del giro con nome cliente e nota ordine;
    - se `lista fatta` e' attiva viene aggiunta reaction `white_check_mark`;
    - se il giro non ha canale Slack reale o manca `SLACK_BOT_TOKEN`, l'API restituisce errore esplicito;
  - verifiche:
    - `py_compile` ok su modelli, blueprint e app factory;
    - `flask db upgrade` ok;
    - test lettura `/route-orders/api/board` con utente `office` peso 40: 200 OK;
    - test scrittura controllato su `route_order_board_entries`: creazione riga, risposta JSON e cancellazione riga test ok.
  - fix 2026-05-21 dopo test utente:
    - recupero telefoni plancia reso esplicito da `business_registry_contacts` e dai contatti riusabili collegati, senza dipendere dalle relationship gia' caricate;
    - gli alert futuri non scaduti sono ora mostrati in plancia come hint/indicatore, non solo quelli gia' attivi alla data odierna;
    - l'errore Slack sull'aggiunta reaction `white_check_mark` non blocca piu' l'invio/salvataggio dell'ordine: viene restituito come warning;
    - verificato API: giro `aquila` mostra i telefoni importati; giro `lago` mostra l'alert futuro di `AMELIE SRL`.
  - revisione 2026-05-21:
    - i telefoni in plancia sono ora visualizzati uno per riga con etichetta e numero cliccabile;
    - aggiunta gestione contatti direttamente dalla riga cliente:
      - pulsante `Contatto` per aggiungere un numero;
      - pulsanti modifica/cancellazione su ogni numero;
      - endpoint dedicati `phone-contacts` per contatti importati e contatti riusabili;
    - l'invio Slack dalla plancia crea/aggancia anche uno `SlackOrder`, cosi' la bacheca ordini puo' gestire gli stati;
    - la reaction `listato` usa la configurazione `OrderStatus.slack_reaction` (`:white_check_mark:`) ed e' obbligatoria: se fallisce, la chiamata torna errore invece che warning;
    - aggiunto pulsante `Annulla ordine`, che applica la reaction dello stato `annullato` (`:x:`), resetta nota/lista fatta nella plancia e aggiorna lo `SlackOrder` ad annullato se presente;
    - verifiche: `py_compile` ok, template Jinja caricato, endpoint route-orders registrati, test controllato creazione/rimozione contatto ok.
  - fix reaction 2026-05-21:
    - `SlackAPI.post_message()` ora restituisce `resp.data` come gia' faceva `send_message`, cosi' la plancia recupera correttamente il `ts` del messaggio Slack;
    - se Slack non restituisce `ts`, `/route-orders/api/entries/<id>/send-slack` torna errore esplicito invece di saltare silenziosamente la reaction;
    - le reaction `lista fatta` e `annulla ordine` vengono aggiunte usando lo stesso percorso delle automazioni: `SlackProcessor.execute_actions()` con action `addReaction`;
    - verificato che gli stati leggono le reaction configurate: `listato -> white_check_mark`, `annullato -> x`.
  - revisione grafica 2026-05-21:
    - aggiunto stylesheet condiviso `static/css/registry_tools.css` per plancia ordini giri, associazione clienti-giri e rubriche;
    - corretto il problema testo bianco su fondo bianco forzando contrasto scuro su pannelli, tabelle, modali, input e liste delle pagine create;
    - la `welcome-section` della plancia/anagrafiche usa larghezza `80vw` con `max-width: 1600px`, cosi' la plancia ordini giri ha piu' spazio utile;
    - verificato caricamento template Jinja: `route_orders/board.html`, `registry/customer_routes.html`, `registry/registry_book.html`.
  - micro-fix 2026-05-21:
    - centrata la `welcome-section` della plancia ordini giri anche quando supera la larghezza del container Bootstrap;
    - rimossa l'evidenza lampeggiante delle card in stato `inconsegna` nella visualizzazione ordini.
- PWA 2026-05-21:
  - implementato primo strato `share_target` nel manifest:
    - action `/pwa/share`;
    - supporto a `title`, `text`, `url` e file `image/*`, `audio/*`, `text/plain`, `application/pdf`;
  - nuovo blueprint `/pwa` registrato in app factory;
  - nuova pagina review condivisione:
    - `/pwa/share/<intent_id>`;
  - nuove API push:
    - `GET /pwa/api/push/config`;
    - `POST /pwa/api/push/subscribe`;
    - `POST /pwa/api/push/unsubscribe`;
    - `POST /pwa/api/push/test`;
  - nuove tabelle migrate con revision `f6a7b8c9d0e1`:
    - `shared_order_intents`;
    - `push_subscriptions`;
  - service worker aggiornato a cache `ldapp-cache-v4` con gestione `push` e `notificationclick`;
  - aggiunto JS globale `static/js/pwa_push.js`;
  - aggiunta voce profilo `Abilita notifiche`;
  - installata dipendenza `pywebpush==2.0.3` e aggiornata `requirements.txt`;
  - generate chiavi VAPID locali:
    - `private_key.pem` / `public_key.pem` ignorate da git;
    - `.env.local` aggiornato con `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY_FILE`, `VAPID_SUBJECT`;
    - corretto encoding `.env.local` rimuovendo BOM iniziale che impediva a `python-dotenv` di leggere `DATABASE_URL`;
  - verifiche:
    - `flask db upgrade` ok;
    - `py_compile` ok;
    - endpoint `/pwa/*` registrati;
    - `GET /pwa/api/push/config` torna `enabled=True`;
    - test controllato share target: creazione redirect `/pwa/share/<id>` e cancellazione bozza ok.
    - test reale notifiche push da browser completato: subscription salvata e notifica ricevuta correttamente;
    - endpoint test push arricchito con dettagli `errors` per diagnosi futura di invii falliti.
  - micro-fix share target 2026-05-21:
    - dopo reinstallazione PWA il target di condivisione compare correttamente tra le destinazioni del telefono;
    - rimossa dalla pagina `/pwa/share/<id>` la nota provvisoria "Bozza ricevuta..." mostrata all'utente;
    - aggiunti pulsanti rapidi `Copia` e `Plancia giri` nella pagina di ricezione ordine condiviso;
    - verificato caricamento template Jinja della pagina share review.
  - evoluzione share target 2026-05-21:
    - la pagina `/pwa/share/<id>` ora permette di selezionare il giro, cercare un cliente appartenente al giro e modificare la nota ordine precompilata;
    - aggiunto invio diretto su Slack dalla pagina share, con creazione/aggiornamento della riga in `route_order_board_entries`;
    - se `Lista fatta` e' spuntato, l'invio applica la stessa reaction usata dalla plancia ordini giri;
    - nuovi endpoint staff:
      - `GET /pwa/api/share/<intent_id>/options`;
      - `GET /pwa/api/share/<intent_id>/customers`;
      - `POST /pwa/api/share/<intent_id>/send`;
    - test controllato endpoint options/clienti ok: 8 giri attivi e clienti restituiti per il primo giro.
  - integrazione ordini condivisi 2026-05-22:
    - aggiunta scelta `Ordine di giro` / `Ordine diretto - Carsoli` nella pagina share;
    - in modalita' diretta la ricerca cliente non e' vincolata al giro e l'ordine viene inviato sul canale del giro `carsoli` (`CAX2A3C9F` nel DB locale);
    - gli allegati condivisi da telefono vengono salvati con metadata persistenti (`id`, `static_path`, `content_type`, `size`) e caricati nel thread Slack dell'ordine;
    - la visualizzazione ordini ora sa servire anche allegati locali `pwa_share`, non solo file privati Slack;
    - gli ordini creati dalla webapp scrivono eventi `SlackOrderEvent` con allegati, cosi' la card in visualizzazione ordini mostra foto/file condivisi;
    - primo allineamento Slack -> app:
      - `message_deleted` marca l'ordine come `cancellato`, lo chiude e resetta l'eventuale riga plancia;
      - `message_changed` aggiorna `raw_text` dell'ordine e la nota plancia collegata;
      - reaction di stato annullato/cancellato da Slack resetta anche la riga della plancia;
    - verifiche: `py_compile` ok su PWA, kiosk, Slack API e Slack processor; endpoint share testati in modalita' giro e diretta; rendering template ok.
  - fix integrazione ordini 2026-05-22:
    - la share page non espone piu' l'azione come invio Slack: pulsante e messaggi parlano di invio a LDApp, con Slack trattato come display collegato;
    - manifest PWA allargato per share file:
      - accetta sia parametro `files` sia parametro `file`;
      - aggiunti `video/*` e fallback `*/*`;
      - i file condivisi senza filename vengono salvati con nome generato da mimetype;
    - aggiunta API Slack `chat_delete` per cancellare messaggi pubblicati dal bot;
    - plancia ordini giri:
      - aggiunto pulsante `Elimina ordine`;
      - nuovo endpoint `DELETE /route-orders/api/entries/<entry_id>` che cancella messaggio Slack, card `SlackOrder` e riga plancia;
      - `Annulla ordine` resta separato e applica la reaction di annullamento;
    - corretto doppio processamento:
      - lo Slack processor ignora i messaggi bot/app non gia' agganciati;
      - se arriva un evento Slack con timestamp gia' presente in `SlackOrder`, non crea una seconda card e al massimo aggancia allegati;
    - notifiche push:
      - aggiunto `send_push_to_staff`;
      - invio push su nuovo ordine da share PWA, da plancia giri e da Slack processor;
    - verifiche: `py_compile` ok su PWA, route-orders, kiosk, Slack API, Slack processor e push notifications; rendering pagina share ok; canale diretto locale risolto su `carsoli` / `CAX2A3C9F`.
  - fix follow-up 2026-05-22:
    - PWA share allegati:
      - `/pwa/share` ora acquisisce tutti i file presenti in `request.files`, indipendentemente dal nome campo usato dal browser (`files`, `file`, chiavi custom, ecc.);
      - se non arrivano file, viene loggata diagnostica con `form_keys`, `file_keys` e `content_type`;
      - test controllato ok: file inviato sotto chiave arbitraria `weirdkey` salvato in `SharedOrderIntent.files` con metadata e path statico;
    - aggiornamento PWA:
      - cache service worker portata a `ldapp-cache-v6`;
      - aggiunto listener `SKIP_WAITING`;
      - manifest link versionato `v=20260522-2`;
      - registrazione service worker forza `registration.update()` e reload su `controllerchange`;
      - manifest e `/pwa/*` esclusi dal cache-first, sempre network-first/no-store;
    - eliminazione ordini:
      - plancia ordini: `DELETE /route-orders/api/entries/<entry_id>` non fallisce piu' tutta l'operazione se Slack non cancella il messaggio; cancella comunque DB/plancia/bacheca e torna eventuale `warning`;
      - bacheca ordini: aggiunto endpoint `DELETE /kiosk/api/order/<order_id>` e voce `Elimina ordine` nel menu della card;
      - eliminazione da bacheca rimuove anche eventuali righe plancia collegate e prova a cancellare il messaggio Slack scritto dal bot;
    - verifiche:
      - `py_compile` ok;
      - rendering PWA ok;
      - test controlled share file con chiave arbitraria ok.
  - diagnostica share allegati 2026-05-22:
    - dal DB locale le ultime condivisioni reali PWA risultavano con `SharedOrderIntent.files=[]`, quindi il file non arrivava al backend dal browser/PWA;
    - aggiunta diagnostica persistente nella bozza quando `/pwa/share` non riceve file:
      - `form_keys`;
      - `file_keys`;
      - `content_type`;
      - `content_length`;
    - la pagina share mostra il box diagnostico "Nessun allegato ricevuto dal dispositivo" invece di fallire silenziosamente;
    - `_upload_shared_files_to_slack` ignora le righe diagnostiche;
    - test controllato ok: share multipart senza file crea diagnostica in `SharedOrderIntent.files`.
  - fix manifest share allegati 2026-05-22:
    - test reale utente: share foto produce POST multipart ma senza campi form e senza campi file (`form_keys=[]`, `file_keys=[]`);
    - manifest PWA reso piu' conservativo:
      - un solo parametro file `name=file`;
      - aggiunti MIME espliciti `image/jpeg`, `image/png`, `image/webp`, `image/heic`, `image/heif`;
      - aggiunte estensioni `.jpg`, `.jpeg`, `.png`, `.webp`, `.heic`, `.heif`, `.pdf`;
      - rimosso doppio descrittore `files/file` e fallback generico `*/*`, che su alcuni Web Share Target puo' dare comportamento ambiguo;
    - manifest versionato a `v=20260522-3` e service worker portato a `ldapp-cache-v7`.
  - fallback Samsung Internet 2026-05-22:
    - test reale utente da Samsung Galaxy S25 / Samsung Internet: share foto continua a produrre multipart vuoto (`form_keys=[]`, `file_keys=[]`), quindi il browser apre la PWA ma non passa il file al Web Share Target;
    - aggiunto fallback operativo nella pagina `/pwa/share/<id>`:
      - input `Aggiungi allegato`;
      - endpoint `POST /pwa/api/share/<intent_id>/files`;
      - upload manuale sostituisce la diagnostica e aggiorna `SharedOrderIntent.files`;
    - test controllato ok: intent con diagnostica + upload manuale `foto.jpg` salva correttamente metadata e path statico.
  - fix cancellazione Slack 2026-05-22:
    - test reale: cancellando da bacheca/Slack, Slack emette talvolta `message_changed` con testo `This message was deleted.` invece di `message_deleted`;
    - lo Slack processor ora tratta quel testo come cancellazione:
      - marca `SlackOrder.status = cancellato`;
      - chiude l'ordine;
      - elimina le righe `RouteOrderBoardEntry` collegate, invece di copiare il testo nella nota plancia;
    - bonifica DB locale eseguita sugli ordini `1059` e `1060`, che erano rimasti con raw text `This message was deleted.`; eliminata la riga plancia collegata `22`;
    - test controllato endpoint `DELETE /kiosk/api/order/<id>` ok: anche se Slack risponde `channel_not_found`, l'ordine locale viene eliminato e la risposta e' `ok=True` con `warning`, non 500.
  - micro-fix share UX 2026-05-22:
    - dopo invio riuscito dell'ordine a LDApp, la pagina `/pwa/share/<id>` tenta `window.close()`;
    - se il browser non consente la chiusura automatica, dopo breve fallback reindirizza a `/kiosk` invece di lasciare la pagina di condivisione aperta.
- Nota upgrade futura menu/permessi:
  - oggi il menu confronta `Menu.weight` con `current_user.max_role_weight`;
  - da valutare una plancia developer per attribuire il peso alle funzioni/route e derivare da li' anche la visibilita' menu, evitando di dichiarare il peso direttamente sulla voce menu.
- Plancia ordini giri / layout operativo 2026-05-23:
  - aggiunta migrazione `a2b3c4d5e6f7_add_document_flag_to_slack_orders.py`;
  - `SlackOrder` ora ha `document_issued` e `document_issued_at` per distinguere ordini con documento emesso / da emettere;
  - `RouteOrderBoardEntry` ora conserva `order_attachments` temporanei, usati per allegare file dalla plancia prima dell'invio Slack;
  - backend plancia:
    - `/route-orders/api/board` restituisce gli ordini reali collegati a ogni cliente, permettendo ordini multipli per lo stesso cliente;
    - filtro `only_with_orders=1` per mostrare solo clienti con ordini;
    - `POST /route-orders/api/direct-orders` crea ordini diretti con allegati e li invia a LDApp/Slack;
    - `GET /route-orders/api/direct-orders` mostra gli ordini diretti attuali;
    - `POST /route-orders/api/orders/<id>/document` aggiorna il flag documento;
    - `POST /route-orders/api/orders/bulk-status` consente evasione massiva/parziale degli ordini selezionati;
    - `POST /route-orders/api/entries/<id>/attachments` salva allegati della plancia prima del post;
    - `POST /route-orders/api/orders/<id>/attachments` aggiunge allegati a ordini gia' postati;
  - UI plancia:
    - due modalita': `Giro` e `Diretti`;
    - righe clienti con ordini multipli visualizzati in schede interne;
    - checkbox documento per ogni ordine;
    - selezione ordini e pulsante `Segna evasi`;
    - inserimento ordine diretto con ricerca cliente, testo, data personalizzata e allegati;
    - il post da plancia porta lo stato chiamata a `Ordine fatto`; l'annullamento porta a `Ordine annullato`;
  - layout applicazione:
    - aggiunti fold laterali rapidi per Agenda, Plancia ordini e Bacheca ordini;
    - visibilita' fold con logica peso: staff vede plancia/bacheca, agenda da peso 40 in su, cliente/visitatore non vede i fold;
    - home trasformata in pulsantiera rapida con inserisci ordine, rubrica clienti, bacheca, informazioni articoli, LD Selection e agenda dove consentita;
    - link LD Selection predisposto su `/static/documents/LD_Selection.pdf` (file PDF da posizionare nel deploy se non presente);
  - verifiche:
    - `flask db upgrade` locale eseguito fino a `a2b3c4d5e6f7`;
    - `py_compile` ok su `routes/route_orders.py`, `routes/kiosk.py`, `models.py`;
    - rendering template plancia ok;
    - endpoint `/route-orders/api/board` testato con utente staff/dev: risposta `ok=True`, 8 giri, 10 clienti nel primo giro locale.
  - follow-up documento 2026-05-23:
    - se un ordine gia' marcato con documento emesso riceve una nuova aggiunta, il flag viene tolto automaticamente;
    - casi coperti:
      - risposta/nota nel thread Slack;
      - nuovo messaggio Slack accodato allo stesso cliente/giorno;
      - modifica del testo root su Slack;
      - allegati aggiunti dalla plancia a ordine gia' esistente;
    - viene registrato un evento `SlackOrderEvent` con motivo del reset;
    - verifica: `py_compile` ok su `routes/route_orders.py` e `tools/slack_processor.py`.
  - correzioni UI plancia 2026-05-23:
    - fold laterali trasformati in tab verticali stile notebook;
    - link Agenda corretto da `/agenda` a `/cassa/agenda`;
    - larghezza plancia portata a `90vw` per migliorare leggibilita';
    - switch `Giro | Diretti` reso esclusivo: la sezione giri viene nascosta quando si passa a Diretti;
    - badge documento spostato sotto il nome cliente:
      - `documenti emessi` se tutti gli ordini del cliente sono flaggati;
      - `doc da emettere` se almeno un ordine non e' flaggato;
    - verifica route Flask: Agenda risulta esposta su `/cassa/agenda`;
    - verifica: `py_compile` ok su `routes/route_orders.py` e `tools/slack_processor.py`.
  - rifinitura notebook/plancia 2026-05-23:
    - linguette rese piu' piccole e aderenti al bordo del foglio, stile rubrica telefonica;
    - linguetta attiva in negativo: sfondo bianco e testo marrone;
    - partial unico `templates/partials/context_tabs.html`;
    - CSS dedicato `static/css/context_tabs.css`;
    - linguette incluse anche in `base_kiosk.html`, quindi visibili anche sulla bacheca ordini;
    - box Diretti uniformato al box clienti del giro con tabella `Cliente / Ordini / Azioni`;
    - colori del pannello plancia rinforzati per evitare note/testi bianco su bianco;
    - render test autenticato ok:
      - plancia contiene tabs, Agenda e sezione `Clienti fuori giro`;
      - bacheca contiene tabs e linguetta Bacheca attiva;
    - verifica: `py_compile` ok su route ordini, Slack processor e kiosk.
  - allineamento funzionale Diretti 2026-05-23:
    - endpoint `/route-orders/api/direct-orders` ora restituisce anche righe cliente con `phones`, `alerts` e `orders`, non solo la lista piatta degli ordini;
    - aggiunti endpoint:
      - `POST /route-orders/api/orders/<id>/status`;
      - `POST /route-orders/api/orders/<id>/delivery`;
    - box Diretti allineato alla struttura del box Giro:
      - colonna cliente;
      - colonna contatti;
      - colonna stato con `Ordine annullato`;
      - colonna lista;
      - colonna ordini;
      - azioni ordine, consegna, avvisi, invia su Slack, annulla;
    - lo stato dei singoli ordini ora e' modificabile anche dalla scheda ordine interna;
    - `Ordine` e `Invia su Slack` nei Diretti aprono la modale di inserimento ordine diretto;
    - `Consegna` nei Diretti aggiorna la data dell'ultimo ordine diretto del cliente;
    - `Avvisi` e contatti nei Diretti usano gli stessi endpoint della vista Giro;
    - verifica endpoint Diretti ok: risposta con `customers`, `phones`, `alerts`, `orders`;
    - render test plancia ok: presenti contatti, stato ordine, annulla e invia Slack per Diretti;
    - verifica: `py_compile` ok su `routes/route_orders.py`.
  - fix Diretti bulk/stati/documenti 2026-05-23:
    - aggiunti nel box Fuori giro i pulsanti `Seleziona ordini` e `Segna evasi`;
    - distinta la differenza tra stato tecnico bacheca e stato operativo plancia:
      - `acquisito`, `listato`, `controllato`, `evaso` vengono mostrati in plancia come `Ordine fatto`;
      - `annullato` viene mostrato come `Ordine annullato`;
      - l'endpoint ora ritorna anche `board_status`;
    - la select degli ordini diretti usa stati operativi `Ordine fatto` / `Ordine annullato`, evitando il fallback errato su `Da chiamare`;
    - `POST /route-orders/api/orders/<id>/status` traduce `ordine_fatto` nello stato tecnico corretto (`acquisito`, oppure mantiene `listato` se gia' listato);
    - reset automatico `documento emesso` esteso:
      - nuovo ordine diretto dello stesso cliente;
      - nuovo ordine da PWA/share dello stesso cliente;
      - oltre ai casi gia' coperti di note/allegati/modifiche sullo stesso ordine;
    - bonifica DB produzione:
      - normalizzato ordine diretto `1074` da `da_chiamare` ad `acquisito`;
      - aggiunto evento `status_change` con `via=normalize_direct_order_status`;
    - verifiche:
      - `py_compile` ok su `routes/route_orders.py` e `routes/pwa.py`;
      - endpoint Diretti ok: primo ordine tecnico `acquisito`, `board_status=ordine_fatto`.
  - fix integrazione plancia/bacheca 2026-05-23:
    - corretto errore 500 dopo invio Slack da plancia Giro:
      - `_ensure_slack_order` usava una variabile `channel_id` non definita dopo il post Slack;
      - ora usa `entry.slack_channel_id`, quindi la card bacheca viene creata nello stesso flusso;
    - invio Slack da Giro e Diretti ora intercetta eccezioni Slack e ritorna errore JSON esplicito `502`, evitando HTTP 500 generici;
    - nuovo ordine diretto resetta eventuali flag `documento emesso` sugli altri ordini aperti dello stesso cliente/canale;
    - aggiunto timbro stato bacheca su ogni ordine in plancia:
      - `Acquisito`, `Listato`, `Preparato`, `Controllato`, `In consegna`, `Evaso`, `Annullato`;
    - gli ordini `Evaso` risultano sbiaditi e non selezionabili per il bulk `Segna evasi`;
    - selezione massiva Giro e Diretti ignora le checkbox disabilitate;
    - bulk status lato backend ignora ordini gia' nello stato target;
    - verifica:
      - `py_compile` ok su `routes/route_orders.py` e `routes/pwa.py`;
      - test `_ensure_slack_order` su DB produzione con rollback ok su entry `26`, senza creazione persistente di nuovi ordini.
  - layout notebook 2026-05-24:
    - `base.html` e `base_kiosk.html` portati a layout a viewport fisso:
      - navbar ancorata in alto;
      - footer ancorato in basso;
      - linguette notebook in colonna fissa a sinistra tra navbar e footer;
      - contenuto della webapp in area centrale scrollabile senza sovrapposizioni;
    - le linguette usano variabili CSS per allinearsi al layout sia in base standard sia in kiosk;
    - il messaggio flash e' stato spostato in overlay fisso sotto la navbar per restare visibile nel nuovo frame;
    - verifica: `py_compile` ok su `routes/route_orders.py` e `routes/pwa.py`.
  - tab pagina dinamico 2026-05-24:
    - aggiunto nel notebook un secondo livello di linguette per le pagine aperte fuori dai tre contesti fissi:
      - le pagine dinamiche si registrano in `sessionStorage`;
      - ogni linguetta ha il titolo pagina e un pulsante `x` di chiusura;
      - la chiusura di un tab dinamico riporta al tab precedente se presente, altrimenti all'ultima linguetta fissa visitata;
    - linguette fisse mantenute immutate:
      - `Agenda`;
      - `Plancia ordini`;
      - `Bacheca ordini`;
    - le route fisse sono state rese precise sulle sole pagine richieste, senza inglobare prefissi più ampi;
    - il layout centrale si allarga solo quando esistono pagine dinamiche aperte;
    - la barra dinamica e' disabilitata sui layout kiosk;
    - verifica: modifiche in `templates/base.html`, `templates/partials/context_tabs.html`, `static/css/context_tabs.css`, `static/css/style.css`, `static/js/base.js`.
  - etichette esplicite tab dinamici 2026-05-24:
    - aggiunta in `static/js/base.js` una mappa label per le pagine aperte piu' comuni, cosi' le linguette non usano piu' nomi grezzi o tecnici;
    - esempi coperti:
      - `Gestione menù`;
      - `Associazione clienti-giri`;
      - `Rubrica clienti`;
      - `Rubrica fornitori`;
      - `Conflitti import`;
      - `Gestione azioni Trello`;
      - `Connessioni Trello`;
      - `Condivisione ordine`;
      - `Installazione app`;
      - `Gestione foto profilo`;
      - `Modifica profilo`;
    - fallback finale ancora basato su titolo pagina e poi sul path leggibile;
    - verifica: route reali allineate con i path usati nella mappa.
  - shell pagina uniforme 2026-05-24:
    - `Agenda`, `Plancia ordini` e `Status ordini` sono state portate tutte a una `welcome-section` piena altezza:
      - la sezione riempie l'area di lavoro;
      - il contenuto interno scorre solo quando supera lo spazio disponibile;
      - sono stati evitati sbordi fuori dal frame della `welcome-section`;
    - `Plancia ordini` non usa piu' il centraggio/traslazione a `90vw`, ma occupa tutta la shell con flex layout;
    - `Status ordini` e' stata racchiusa in una `welcome-section` dedicata, cosi' non resta piu' allo stato brado;
    - le linguette dinamiche restano aggiunte a quelle statiche e la barra notebook continua a vivere nel layout fisso;
    - verifiche:
      - `node --check static/js/base.js` ok;
      - `git diff --check` senza errori di patch.
  - tab dinamici verticali 2026-05-24:
    - le linguette dinamiche sono state riallineate allo stesso orientamento verticale delle fisse;
    - la colonna dinamica resta sotto le fisse e non apre piu' una fascia orizzontale separata;
    - la larghezza laterale occupata dal notebook resta quella delle tab verticali, senza allargare ulteriormente la shell;
    - verifica: `node --check static/js/base.js` ok.
  - bordo pagina notebook 2026-05-24:
    - aggiunta una linea verticale separatrice sul lato destro del notebook per simulare il bordo della pagina;
    - aumentata la spaziatura tra le tab fisse e quelle dinamiche per dare piu' respiro visivo;
    - il bordo viene nascosto sui layout mobili;
    - verifica: `git diff --check` e `node --check static/js/base.js` ok.
  - rifinitura bordo notebook 2026-05-24:
    - il bordo pagina ha ora una linea piu' sottile con lieve ombra e un alone laterale per effetto carta/rubrica;
    - le tab mantengono la stessa geometria verticale, ma il margine visivo lato contenuto e' piu' morbido;
    - verifica: `git diff --check` su `static/css/context_tabs.css` e `node --check static/js/base.js` ok.
  - allineamento linguette notebook 2026-05-24:
    - le linguette ora risultano agganciate alla linea verticale con margine negativo sul lato destro;
    - la linguetta attiva nasconde il tratto di bordo lato contenuto, cosi' non mostra la linea di selezione;
    - le label delle linguette dinamiche sono ruotate di 180 gradi per uniformarle al verso richiesto;
    - verifica: `git diff --check` su `static/css/context_tabs.css` e `node --check static/js/base.js` ok.
  - stack modali notebook 2026-05-24:
    - abbassato il `z-index` del notebook sotto il piano delle modali Bootstrap/Agena per evitare ombre e blocchi di interazione;
    - la linea pagina e le linguette restano visibili sulle viste normali ma non interferiscono con i dialoghi;
    - la linea separatrice e' stata avvicinata al bordo delle linguette per migliorare l'aggancio visivo;
    - verifica: `git diff --check` su `static/css/context_tabs.css` e `static/css/style.css` ok, `node --check static/js/base.js` ok.
  - fix modale agenda 2026-05-24:
    - rimosso il blocco `pointer-events: none` dalla modal underlay dell'agenda, cosi' una modale eventualmente classificata come underlay resta interagibile;
    - il notebook resta piu' basso nel piano degli z-index per non coprire i dialoghi;
    - verifica: `git diff --check` su `static/css/context_tabs.css` e `static/css/agenda.css` ok.
  - modal stack agenda 2026-05-24:
    - la pila delle modali dell'agenda ora segue l'ordine di apertura effettivo invece dell'ordine DOM;
    - l'ultima modale aperta viene forzata in cima con `modal-top`;
    - il blocco agenda risulta verificato con `node --check static/js/agenda.js`;
    - il notebook resta sotto il piano modali anche dopo il restack.
  - z-index modali agenda 2026-05-24:
    - alzati i livelli delle modali/backdrop agenda sopra navbar e footer fissi (`2055/2050`);
    - aggiunta una regola CSS esplicita per `modal.show` e `modal-backdrop.show` dell'agenda;
    - la modale top torna completamente opaca e interagibile;
    - verifica: `git diff --check` e `node --check` ok su agenda/base scripts.
  - modali sopra navbar/footer 2026-05-24:
    - portate le variabili Bootstrap `--bs-modal-zindex` e `--bs-backdrop-zindex` a `2100/2090` sia in `style.css` sia via JS su `body`, per tenere modale sopra navbar/footer senza spegnere tutta la UI;
    - abbassata l'opacita' della backdrop agenda a `0.22` e rimosso il blur, per evitare l'effetto "schermo spento";
    - la backdrop della modale agenda e' stata confinata all'area di lavoro tra navbar, footer e colonne laterali, cosi' header e footer restano liberi;
    - i backdrop multipli non vengono piu' impilati sopra la modale: tutti restano al medesimo livello inferiore al dialogo attivo;
    - le modali agenda vengono spostate nel `body` al bootstrap del JS, per evitare che restino intrappolate nello stacking del contenitore pagina e risultino visibili ma non interagibili;
    - rimossa l'opacita' residua dalla modal underlay dell'agenda, lasciando solo lo spostamento e la saturazione ridotta;
    - la modale attiva deve ora restare pienamente leggibile e cliccabile sopra al notebook e sopra ai fixed header/footer;
    - verifica: `node --check static/js/agenda.js` ok.
  - ld selection notebook tab 2026-05-26:
    - il pulsante home LD Selection punta ora a una route interna `/ld-selection` invece che al PDF statico diretto;
    - aggiunta la pagina contenitore `templates/documents/ld_selection.html` con iframe del PDF;
    - registrata la nuova label in `static/js/base.js` cosi' la pagina apre una linguetta del notebook;
    - verifica: `python -m py_compile routes/documents.py` ok.
  - ld selection per ruolo 2026-05-26:
    - la route `/ld-selection` sceglie ora il PDF in base al ruolo attivo: `LD_Selection_top.pdf` per staff e superiori, `LD_Selection.pdf` per customer, `LD_Selection_pro.pdf` per horeca;
    - per staff e superiori e' rimasto un solo flusso di condivisione con modale intermedia di scelta versione, share nativo e copia link;
    - il PDF viene passato come URL assoluto alla pagina per rendere la condivisione immediata;
    - verifica: `python -m py_compile routes/documents.py tools/app_factory.py` ok.
  - modale share ld selection 2026-05-26:
    - la modale intermedia di condivisione non usa piu' la classe agenda-modal e ha un proprio z-index dedicato (`5000+`) per non ereditare le regole dell'agenda;
    - il backdrop della share modal resta sotto il dialogo e sopra l'iframe del PDF, cosi' la finestra torna cliccabile;
    - il nodo della modale viene spostato nel `body` all'avvio dello script, cosi' non resta intrappolato nella section che contiene l'iframe;
    - prima del `navigator.share` la modale viene chiusa, cosi' lo share sheet non resta sovrapposto al dialogo aperto;
    - la modale apre il focus sulla tendina versione per migliorare l'usabilita';
  - audit log progetto 2026-05-26:
    - il viewer dei log mostra solo i file `.log` base, esclude backup rotati e lock file, e ordina la lista mettendo `main.log` in testa;
    - il viewer valida la selezione e ripiega su `main.log` se arriva un file non ammesso;
    - i log dispersi in `current_app.logger` nei moduli principali (`route_orders`, `pwa`, `trello`, `trello_client`) sono stati riportati ai logger di modulo, cosi' finiscono anche nei file dedicati oltre che in `main.log`;
    - verifica: `python -m py_compile routes/logs_display.py routes/route_orders.py routes/pwa.py routes/trello.py tools/trello_client.py tools/log_utils.py` ok.
  - layout log e plancia 2026-05-26:
    - la pagina log ora usa una `welcome-section page-shell` piena altezza, con il viewer interno che scrolla senza sbordare dal contenitore;
    - la plancia ordini torna a usare un layout flex reale su `routeBoard` e `directBoard`, cosi' la tabella clienti del giro ha overflow verticale raggiungibile oltre le righe iniziali;
    - la modalita' attiva della plancia non viene piu' forzata a `display:block`, evitando il blocco del chain di altezza;
    - il viewer log ha ora un wrapper intermedio `d-flex flex-column` con `min-height: 0`, necessario per attivare lo scroll interno reale;
  - notebook riapertura tab 2026-05-26:
    - il notebook ora identifica i tab dinamici per chiave di pagina (path) e non li duplica quando la stessa vista viene riaperta;
    - il tab della visualizzazione log e' etichettato `Log Viewer`;
    - la pagina `Gestione menù` e' stata portata a layout `page-shell` pieno, con card e tree scrollabili senza sbordo;
- il gestionale espone/esportava file collegati a clienti e fornitori;
- erano stati considerati nomi come `EXP_CLIENTI`, `EXP_FORNITORI`, `ECCLI.CSV`, `ECFOR.CSV` e endpoint sotto `https://ldapp.ldenoteca.it/exported/`;
- nella cartella locale `esportazioni/` risultano presenti al momento `ARTICOLI.CSV`, `GIAC_LD.CSV` e `STAECCLI.pdf`, ma non i CSV anagrafiche clienti/fornitori;
- il task Celery collegato e' `config.tasks.import_anagrafiche_task`, che chiama `tools.importazioni.import_anagrafiche`.

Punto di ripartenza consigliato:
- rileggere `tools/importazioni.py`;
- verificare come vengono risolti percorso/nome file per clienti e fornitori;
- controllare se l'import si aspetta CSV locali, file remoti da `/exported`, oppure entrambi;
- verificare struttura dei modelli anagrafica/business registry in `models.py`;
- riprodurre l'errore con un comando mirato prima di modificare codice.

### Nota operativa per nuova chat / post aggiornamento

Se la chat viene riaperta dopo aggiornamento, ripartire da:

`Schede prodotto: completare la gestione immagini per piattaforma partendo da ProductAsset, routes/search.py, templates/scheda_articolo.html e static/js/scheda_articolo.js.`

---

## Aggiornamento 2026-06-11 - Schede prodotto / immagini piattaforme

Contesto ripreso:
- ristrutturato import articoli da Prestashop;
- dati prodotto targetizzati per fonte/piattaforma;
- campi piattaforma gia' visualizzati nella scheda prodotto;
- immagini prodotto con badge di provenienza;
- badge presenza piattaforme per Prestashop, Poleepo, Ebay, Amazon;
- import prodotti Poleepo gia' presente.

Intervento eseguito localmente:
- esteso `routes/search.py` con metadati immagine piu' completi e slot piattaforme;
- aggiunto endpoint `POST /search/scheda_articolo/<cod_art>/images`;
- upload immagini da PC tramite LDApp salvato in `static/images/products/ldapp/`;
- nuovo asset registrato come `ProductAsset(source_platform='ldapp')`;
- deduplica tramite `content_hash` per articolo;
- immagini legacy e vecchi asset `manual` mappati nello slot `LDApp`;
- aggiornata `templates/scheda_articolo.html` con barra thumbnail piattaforme sopra il carousel;
- aggiunto pulsante upload manuale e pulsante creazione immagine disabilitato;
- aggiunto menu contestuale su immagine con azioni verso Prestashop/Poleepo/Ebay/Amazon disabilitate;
- predisposto drag/drop su slot piattaforma, con azione esterna ancora non implementata;
- aggiornato `static/js/scheda_articolo.js` per upload async, context menu, drag/drop e selezione immagine da slot.

Verifiche eseguite:
- `python -m py_compile routes/search.py` ok;
- `node --check static/js/scheda_articolo.js` ok;
- render template scheda prodotto su articolo reale `BB01502` ok;
- serializzazione `BB01502`: 1 immagine, slot `prestashop` popolato.

Stato operativo:
- upload immagini LDApp implementato;
- pubblicazione immagine verso piattaforme esterne non implementata;
- Ebay/Amazon restano disabilitati;
- creazione nuova immagine resta disabilitata, da discutere in seguito.

Follow-up 2026-06-11:
- aggiunto pulsante `Chiudi` nella testata della scheda prodotto;
- il pulsante torna alla pagina precedente tramite `history.back()`;
- se non esiste cronologia utile, ripiega su `/search/ricerca_x_descrizione`;
- verifica `node --check static/js/scheda_articolo.js` ok;
- render template scheda prodotto `BB01502` ok con pulsante presente.

Fix plancia ordini 2026-06-11:
- individuato errore di associazione ordini tra `PIZZERIA CORRADO SAS di MOSCA S.` e `BALLISTIC SRLS`;
- causa: `_orders_for_customers()` interpretava una `SlackOrder.customer_key` numerica prima come `BusinessRegistry.id` e solo dopo come `BusinessRegistry.source_code`;
- caso reale:
  - Pizzeria Corrado: `BusinessRegistry.id=1178`, `source_code=01232`;
  - Ballistic SRLS: `BusinessRegistry.id=1232`, `source_code=01286`;
  - la chiave ordine `01232` veniva convertita in intero `1232`, finendo sulla riga Ballistic;
- correzione in `routes/route_orders.py`: match esatto su `source_code` prima del fallback su ID numerico;
- verifica mapping giro `marsica`:
  - Ballistic -> ordine `1172`;
  - Pizzeria Corrado -> ordini `1174`, `1241`.

Follow-up scheda prodotto permessi 2026-06-11:
- verificati ruoli reali DB:
  - `staff=30`;
  - `office=40`;
  - `admin=100`;
- aggiunta soglia `OFFICE_ROLE_WEIGHT = 40` in `routes/search.py`;
- `get_product_by_code()` espone `can_manage_images` e `can_publish_products`;
- utenti sotto office non vedono:
  - badge provenienza immagini;
  - badge piattaforme;
  - barra thumbnail piattaforme;
  - upload immagini;
  - menu contestuale invio piattaforme;
- endpoint `POST /search/scheda_articolo/<cod_art>/images` rifiuta utenti sotto office;
- verifiche:
  - `python -m py_compile routes/search.py` ok;
  - `node --check static/js/scheda_articolo.js` ok;
  - render simulato ruoli `20/30/40/100`: strumenti visibili solo da `40` in su;
  - helper ruolo: `30=False`, `40=True`.

Follow-up plancia ordini / associazione Slack 2026-06-11:
- problema affrontato: ordini arrivati da Slack con nome cliente diverso dall'anagrafica non comparivano sulla riga cliente del giro;
- causa tecnica: `tools/slack_processor.py` salva `SlackOrder.customer_key` come chiave normalizzata dal testo Slack, mentre la plancia agganciava gli ordini a `BusinessRegistry` tramite `source_code`/ID;
- aggiunta funzione `_route_orders_for_board()` in `routes/route_orders.py` per avere una base unica degli ordini del giro/data;
- aggiornata `_orders_for_customers()` per risolvere gli ordini tramite `_registry_for_order()`, includendo anche match esatti su `display_name`/`legal_name`;
- aggiunta `_unmatched_orders_for_customers()` e campo API `unmatched_orders` in `GET /route-orders/api/board`;
- aggiunto endpoint `POST /route-orders/api/orders/<order_id>/customer`:
  - valida `BusinessRegistry(kind='customer', is_active=True)`;
  - aggiorna `SlackOrder.customer_display` e `SlackOrder.customer_key`;
  - registra `SlackOrderEvent(type='customer_link')` con valori precedenti e nuovi;
- aggiornata UI `templates/route_orders/board.html`:
  - box `Ordini da associare` sopra la tabella clienti;
  - modale di ricerca cliente e conferma associazione;
  - pulsante link sulle card ordine gia' visibili per correggere manualmente associazioni;
- verifica DB reale:
  - giro `aquila`, data consegna `2026-06-12`;
  - `matched_orders 1`;
  - `unmatched [1281]`;
- verifiche tecniche:
  - `python -m py_compile routes/route_orders.py` ok;
  - `node --check` sullo script estratto da `templates/route_orders/board.html` ok;
  - render template `route_orders/board.html` ok con `associateOrderModal` e `unmatchedOrdersPanel` presenti.

Fix layout plancia ordini 2026-06-11:
- corretto box `Ordini da associare` in `templates/route_orders/board.html`;
- aggiunti `min-width: 0`, contenitore body interno e wrapping forzato su testo/metadati degli ordini;
- su viewport stretti il pulsante `Associa` passa sotto il testo per evitare overflow orizzontale;
- verifica `node --check` sullo script estratto dal template ok.

Secondo fix layout box ordini da associare 2026-06-11:
- rimossa la griglia a due colonne dalle card degli ordini non associati;
- ogni card ora e' verticale, con azione `Associa` sotto il testo;
- aggiunti limiti espliciti `width/max-width/min-width/overflow` su panel, lista, card e body;
- applicato `word-break: break-all` sui testi ordine/metadati per impedire overflow anche con token lunghi;
- verifica `node --check` sullo script estratto dal template ok.

Fix associazione clienti-giri 2026-06-11:
- corretto overflow dati in `templates/registry/customer_routes.html`;
- aggiunti vincoli locali su pagina, panel, `table-responsive`, tabella e risultati rapidi;
- tabella associazioni impostata a `table-layout: fixed` con scroll orizzontale interno al box;
- risultati di `Aggiungi anagrafica` resi verticali e wrappabili;
- le modali `.registry-tools-modal` della pagina vengono spostate in `document.body` prima dell'istanza Bootstrap;
- gestita classe `registry-tools-modal-open` per mantenere z-index/backdrop coerenti;
- verifiche:
  - `node --check` sullo script estratto da `templates/registry/customer_routes.html` ok;
  - render template `/registry/customer-routes` ok con `routeCustomerAddModal` presente.

Follow-up scroll associazione clienti-giri 2026-06-11:
- la sezione `customer-routes-page` ora usa layout flex verticale;
- il panel `Anagrafiche associate` occupa lo spazio disponibile con `min-height: 0`;
- la `.table-responsive` interna ha `overflow: auto`, quindi la lista clienti del giro scorre dentro il box;
- verifica `node --check` sullo script estratto da `templates/registry/customer_routes.html` ok.

Diagnosi versabile 2026-06-12:
- ricostruita sequenza saldo versabile giorno per giorno dal DB;
- sul 2026-06-12 il calcolo restituisce:
  - saldo precedente `29794.22`;
  - versabile giornata `-218.81`;
  - assegni postdatati `678.85`;
  - totale versato oggi `2080.00`;
  - debito contanti incasso `0.00`;
  - saldo versabile risultante `28174.26`;
- non risulta un versamento contanti oltre il massimo consentito: il debito incasso resta zero;
- dati reali del 2026-06-12:
  - `CashDeposit id=35`, tipo `versamento_incasso`, contanti `2080.00`, banca `MPS`;
  - `total_corrispettivi=0`;
  - incassi cash `625.90`;
  - incassi POS da pagamenti `405.92`;
  - POS da `PosMove` `1250.63`;
- causa probabile del disallineamento visibile: giornata 2026-06-12 con corrispettivi non ancora registrati, mentre i POS sono gia' sottratti dal versabile fisico;
- simulazione 2026-06-12:
  - con corrispettivi `0`: versabile giornata `-218.81`, saldo `28174.26`;
  - con corrispettivi `1250.63`: versabile giornata `1031.82`, saldo `29424.89`;
  - con corrispettivi `1710.73`: versabile giornata `1491.92`, saldo `29884.99`;
- da verificare funzionalmente: se il deposito MPS `2080.00` del 2026-06-12 e' corretto come versamento incasso di saldo pregresso oppure se appartiene a un'altra giornata/tipologia.

UX modale POS Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#posModal`;
- all'apertura, focus automatico su `#posMoveAmount` con valore selezionato;
- premendo `Tab` dall'importo il focus passa direttamente alla tendina `#posMoveCircuit`;
- premendo `Enter` nella modale viene eseguito `savePosMove()`;
- premendo `Esc` la modale viene chiusa senza salvare;
- verifica `node --check static/js/agenda.js` ok.

UX modale movimenti di cassa Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#cashMoveModal`;
- all'apertura, focus automatico su `#cashMoveAmount` con valore selezionato;
- premendo `Tab` dall'importo il focus passa direttamente al campo `#cashMovePerformedBy` (`Chi`);
- premendo `Enter` nella modale viene eseguito `saveCashMove()`;
- premendo `Esc` la modale viene chiusa senza salvare;
- verifica `node --check static/js/agenda.js` ok.

UX modale Incasso/Spesa Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale unica `#opModal`;
- premendo `Enter` nella modale viene eseguito `saveOperation()` sia per incassi sia per spese;
- premendo `Esc` la modale viene chiusa senza salvare;
- alla chiusura viene riabilitato `#opSaveBtn` in caso di stato residuo;
- verifica `node --check static/js/agenda.js` ok.

UX modale conteggio fondocassa Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#drawerCountModal`;
- all'apertura, focus automatico sulla quantita' della moneta `0.10` / `0,10`, con valore selezionato;
- in assenza del taglio `0.10`, fallback sul primo campo quantita' disponibile;
- la navigazione successiva resta affidata al `Tab` naturale sui tagli successivi;
- premendo `Enter` nella modale viene eseguito `saveDrawerCount()`;
- premendo `Esc` la modale viene chiusa senza salvare;
- `#drawerSaveBtn` viene disabilitato durante il salvataggio e riabilitato in uscita;
- verifica `node --check static/js/agenda.js` ok.

Fix selezione iniziale conteggio fondocassa 2026-06-13:
- reso robusto il lookup del taglio `0.10` usando confronto numerico su `data-denom`;
- i campi quantita' `.drawer-qty` passano da `type="number"` a `type="text"` con `inputmode="numeric"` e `pattern="[0-9]*"`, per permettere selezione completa del valore;
- il focus/selezione viene applicato sia con `requestAnimationFrame` sia con fallback `setTimeout(120)`, evitando race con il focus trap della modale Bootstrap;
- verifica `node --check static/js/agenda.js` ok.

UX modale e-commerce Agenda 2026-06-13:
- aggiornati `templates/agenda.html` e `static/js/agenda.js` per la modale `#ecommerceModal`;
- campo `#ecoAmount` convertito a `type="text"` con `inputmode="decimal"` per selezione affidabile del valore;
- all'apertura, focus automatico su `#ecoAmount` con valore selezionato;
- premendo `Tab` dall'importo il focus passa direttamente a `#ecoDescription`;
- premendo `Enter` nella modale viene eseguito `saveEcommerce()` come click su `Aggiungi` / `Salva modifica`;
- `#ecoAddBtn` viene disabilitato durante il salvataggio e riabilitato in uscita;
- verifica `node --check static/js/agenda.js` ok.

UX modale versamenti Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#depositModal`;
- all'apertura, focus automatico su `#depositCashAmount` con valore selezionato;
- ordine Tab esplicito:
  - importo contanti;
  - checkbox assegni disponibili, nell'ordine della tabella;
  - banca `#depositBank`;
  - data `#depositDate`;
- `Tipo versamento`, `Totale versamento` e `Nota` vengono esclusi dalla tabulazione standard ma restano selezionabili col mouse;
- l'ordine Tab viene ricalcolato dopo ogni reload degli assegni disponibili;
- premendo `Enter` nella modale viene eseguito `saveDeposit()` come click su `Salva versamento`;
- verifica `node --check static/js/agenda.js` ok.

UX modale corrispettivi Agenda 2026-06-13:
- aggiornati `templates/agenda.html` e `static/js/agenda.js` per la modale `#receiptModal`;
- all'apertura, focus automatico su `#rc_amount` con valore selezionato;
- premendo `Tab` dall'importo il focus passa direttamente alla tendina `#rc_type`;
- premendo `Enter` nella modale viene eseguito `saveReceiptClosure()` come click su `Aggiungi` / `Salva`;
- rimosso dal footer della modale il pulsante `Stampa report completo`;
- verifica `node --check static/js/agenda.js` ok.

UX modale Cassetto / Prelievi titolare Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#ownerTakeModal`;
- all'apertura, focus automatico su `#ownerTakeCashAmount` con valore selezionato;
- ordine Tab esplicito:
  - contanti;
  - tipo prelievo `#ownerTakeType`;
  - checkbox assegni disponibili, nell'ordine della tabella;
- `Nota` e pulsante `Salva prelievo` vengono esclusi dalla tabulazione standard ma restano selezionabili col mouse;
- l'ordine Tab viene ricalcolato dopo ogni reload degli assegni disponibili;
- premendo `Enter` nella modale viene eseguito `saveOwnerTake()` come click su `Salva prelievo`;
- verifica `node --check static/js/agenda.js` ok.

UX modale Spicci Agenda 2026-06-13:
- aggiornata `static/js/agenda.js` per la modale `#spicciModal`;
- all'apertura, focus automatico su `#spicciMoveAmount` con valore selezionato;
- ordine Tab esplicito:
  - importo;
  - chi `#spicciMovePerformedBy`;
  - tipo `#spicciMoveType`;
- `Note` e pulsante `Salva` vengono esclusi dalla tabulazione standard ma restano selezionabili col mouse;
- premendo `Enter` nella modale viene eseguito `saveSpicciMove()` come click su `Salva`;
- premendo `Esc` la modale viene chiusa senza salvare;
- verifica `node --check static/js/agenda.js` ok.

Barra giornata Agenda 2026-06-13:
- aggiunti in alto a destra nella card `#agendaDayHeader` due pulsanti icon-only:
  - `#btnDayReportView` con icona report e tooltip `Visualizza report`;
  - `#btnDayReportPrint` con icona stampa e tooltip `Stampa report`;
- i pulsanti richiamano rispettivamente `openDayReport()` e `printCompleteDayReport()`;
- il click sui pulsanti non propaga alla card giornata, evitando il toggle del vault;
- aggiunto CSS dedicato in `static/css/agenda.css`;
- verifica `node --check static/js/agenda.js` ok.

Misura tempi apertura giornata Agenda 2026-06-13:
- richiesta diagnostica su `2026-06-13` vuoto e `2026-06-12` pieno;
- misura fatta sugli endpoint Flask reali con accesso DB remoto, bypassando solo i decorator di autenticazione nel test locale per evitare redirect del test client;
- `loadDay()` chiama `/api/day`, poi `preview`, poi in parallelo incassi/spese/POS/movimenti/saldo spicci/assegni rientranti; assegni in scadenza parte fuori dal blocco atteso;
- endpoint `preview` (`api_cash_day_preview`) non termina entro 90s su entrambi i giorni;
- il collo di bottiglia e' `_calculate_progressive_saldo_versabile()`, che ricostruisce ricorsivamente il saldo su tutte le giornate precedenti;
- misura senza `preview`, processo caldo:
  - `2026-06-12` pieno: stima UI `3.545s` (`/api/day` `0.629s`, massimo parallelo `2.917s`);
  - `2026-06-13` vuoto: stima UI `3.242s` (`/api/day` `0.673s`, massimo parallelo `2.569s`);
- rispetto ai target indicati: pieno nel range 3/4s solo escludendo preview; vuoto sopra il target 1/2s anche escludendo preview; con preview il caricamento reale e' nettamente fuori target.

Decisione architetturale snapshot chiusura Agenda 2026-06-13:
- obiettivo: raggiungere apertura giornata entro 3/4s evitando il ricalcolo ricorsivo del saldo versabile progressivo;
- vincolo funzionale confermato: dati aziendali/fiscali restano nel DB, dati privati restano nel vault PRI;
- lo snapshot non deve essere un totale unico indistinto:
  - snapshot fiscale/AZ persistito nel DB, leggibile anche a vault bloccato;
  - snapshot PRI persistito nel vault cifrato annuale, leggibile solo a vault sbloccato;
  - snapshot completo = composizione runtime di AZ + PRI solo in modalita' report completa;
- in modalita' report fiscale devono essere mostrati solo dati AZ/DB;
- in modalita' report completa devono essere mostrati AZ + PRI, mantenendo evidenza del perimetro dati;
- modifiche su giornate gia' chiuse non devono essere distruttive:
  - registrare audit con utente, data/ora, entita', before/after, motivo e impatto sui progressivi;
  - permettere visualizzazione degli effetti prima/dopo;
  - permettere rimozione/reversione tramite evento compensativo, non cancellazione silenziosa;
  - ricalcolare snapshot dal giorno modificato in avanti solo quando serve.

Performance apertura giornata Agenda 2026-06-13:
- aggiunta migrazione `1a2b3c4d5e6f_add_cash_closure_fiscal_snapshot.py`;
- aggiunti su `CashClosure` campi snapshot fiscale/AZ:
  - `fiscal_snapshot_version`;
  - `fiscal_snapshot`;
  - `fiscal_snapshot_created_at`;
  - `fiscal_snapshot_stale`;
  - `saldo_versabile_precedente`;
  - `versabile_giornata`;
  - `saldo_versabile_finale`;
- migrazione applicata al DB remoto (`flask db upgrade`: `c0d1e2f3a4b5 -> 1a2b3c4d5e6f`);
- `api_cash_day_preview()` non usa piu' `_calculate_progressive_saldo_versabile()` ricorsiva;
- aggiunto calcolo progressivo veloce:
  - usa l'ultimo snapshot fiscale chiuso valido, se presente;
  - in assenza di snapshot ricostruisce il saldo precedente con una singola query aggregata SQL;
- aggiunto calcolo giornaliero fast per la preview con una query aggregata invece di molte query separate;
- rimosso eager loading non necessario di incassi/spese nella preview;
- ridotte da due a una le letture dello stato vault dentro la preview;
- `refreshAgendaData()` ora carica preview e liste in parallelo, non piu' preview prima e liste dopo;
- stima apertura warm con DB remoto:
  - `2026-06-12` pieno: `3.607s`;
  - `2026-06-13` vuoto: `3.627s`;
- primo giro freddo del processo ancora piu' lento (`2026-06-12` pieno `5.356s`) per costo iniziale DB/cache;
- verifiche ok: `python -m py_compile routes/cassa.py models.py`, `node --check static/js/agenda.js`.
- chiusura giornata in corso di implementazione:
  - aggiunto endpoint `POST /cassa/api/day/<day_date>/close` per salvare snapshot di chiusura;
  - il snapshot fiscale viene salvato nel DB su `CashClosure`;
  - il snapshot PRI/complete viene salvato nel vault annuale sotto la giornata;
  - `GET /cassa/api/day/<day_date>/closure-snapshot` riusa lo snapshot quando il report viene riaperto;
  - la preview delle giornate chiuse riusa lo snapshot DB quando disponibile e non stantio;
  - `printCompleteDayReport()` ora chiama la chiusura prima della stampa.
- audit non distruttivo in corso:
  - aggiunta tabella `cash_day_audit_events`;
  - listener SQLAlchemy per tracciare create/update/delete sulle entita' cassa quando la giornata e' chiusa;
  - le chiusure successive alla modifica marcano `fiscal_snapshot_stale` sulle giornate chiuse dalla data toccata in avanti.
- stato giornata operabile dalla badge in alto a destra:
  - toggle `open/closed` sulla giornata corrente;
  - se si prova a inserire o modificare un movimento su giornata chiusa, la UI chiede se riaprire la giornata oppure passare a oggi;
  - backend bloccato su create/update/delete per le principali entita' cassa anche nei rami PRI e AZ.
- bootstrap home reso tollerante se il DB non e' raggiungibile: `inject_menus` ora degrada a menu vuoto invece di mandare in 500 la pagina iniziale.
- crash agenda risolto: `templates/agenda.html` era stato salvato con encoding non UTF-8 e Jinja falliva con `UnicodeDecodeError`; il file e' stato riscritto in UTF-8.
- pulizia encoding Agenda completata: simboli `€`, trattini e accenti italiani nel template sono stati normalizzati.
- ancora da fare: eventuale UI per mostrare/revertire gli eventi di audit.

- scheda prodotto articoli:
  - attivata la pubblicazione immagini dalla scheda verso le piattaforme presenti sull'articolo;
  - la pubblicazione e' effettiva su Prestashop tramite upload webservice;
  - il menu contestuale mostra solo i target attivi e supportati, con disabilitazione esplicita per quelli non ancora implementati;
  - le immagini caricate dall'app possono ora essere inviate anche alla piattaforma scelta o trascinate sul relativo slot;
  - introdotto raggruppamento immagini per famiglia con badge `prestashop | poleepo | ldapp` quando la stessa immagine e' presente su piu' target;
  - introdotto default immagine per famiglia con azione esplicita `Imposta come default` e badge visivo `Default` sulla primaria;
  - introdotta rimozione immagini con perimetro esplicito: da piattaforma o da LDApp si selezionano le copie da eliminare, mantenendo la distinzione tra archivio locale e copie pubblicate; su Prestashop la rimozione esegue anche la cancellazione remota della copia fisica.
  - attivata anche la pubblicazione immagini verso Poleepo con `PoleepoConnector.upload_image()`, usando un path upload configurabile e gli stessi asset LDApp come sorgente;
  - l'upload Poleepo prova piu' candidati di path e di nome campo file (`image/file/media/upload`), poi una variante JSON con URL pubblica e infine un PUT binario grezzo prima di fallire; il fallback finale prova anche `PUT /products/{id}` con il campo `images` del prodotto;
  - resta da verificare sul server Poleepo quale combinazione di endpoint/payload immagini sia effettivamente accettata: finora i candidati upload dedicati rispondono `502 Bad Gateway`;
  - aggiunta cancellazione remota anche per Poleepo tramite `PoleepoConnector.delete_image()`, con fallback configurabile sul path di delete e uso dei dati gia' persistiti sull'asset (`source_external_id`, `remote_url`);
  - migliorato il feedback frontend della pubblicazione immagini: ora il popup mostra l'errore per piattaforma quando Poleepo non risponde con il path giusto o con un payload valido;
  - le immagini provenienti da Prestashop/non-LDApp ora passano da un proxy server-side di LDApp, cosi' il browser non chiede piu' credenziali HTTP basic per `www.ldenoteca.it`.
  - corretto il delete frontend della scheda prodotto: gli endpoint usano il prefisso corrente del blueprint, quindi non tornano piu' HTML 404 quando si prova a eliminare una copia remota;
  - il parsing delle risposte delete/default e' stato reso robusto per non esplodere su pagine HTML di errore;
  - la modale di rimozione immagini e' stata resa piu' uniforme con il resto dell'app usando un dialog Bootstrap standard centrato e scrollabile.

- regola trasversale modali:
  - quando si implementa una nuova modale, il pulsante di conferma non va lasciato nel solo stato iniziale del DOM;
  - l'abilitazione/disabilitazione, il testo e l'azione del bottone di conferma vanno impostati all'apertura `shown.bs.modal` e ripristinati su `hidden.bs.modal`;
  - se la modale contiene una conferma critica, il default deve essere esplicito e non ereditato da uno stato precedente di riuso del nodo;
  - questa regola serve a evitare il problema ricorrente del bottone conferma disabilitato al primo utilizzo o dopo aperture successive.
- chiusura report giornaliero:
  - resa idempotente la route di chiusura; se la giornata ha gia' una `CashClosure` esistente, ora la aggiorna invece di provare a ricrearla;
  - rimosso il `noload` sulla relazione `CashDay.closure` nella chiusura e nel recupero snapshot, che impediva di vedere la chiusura gia' salvata.
  - snapshot e report payload vengono normalizzati con `_json_safe` prima del commit e del salvataggio nel vault, per evitare 500 causati da oggetti non serializzabili.
  - stampa report su giornata gia' chiusa: il bottone usa lo snapshot salvato e non richiama piu' la chiusura.

- pannello impostazioni/preferenze:
  - aggiunta pagina `/settings` come hub di configurazione;
  - dashboard trasformata in tile di categoria, con voce `Utenti` in apertura;
  - aggiunti i tile `Banche`, `Circuiti Carte` e `Dispositivi POS`, collegati a pagine read-only di riepilogo;
  - rese modificabili le aree `Banche`, `Circuiti Carte` e `Dispositivi POS` con salvataggio inline e associazione circuiti per il POS;
  - i circuiti carte mostrano ora icona e logo in forma grafica, con picker icone tramite modale e upload logo da file;
  - il picker icone dei circuiti usa Font Awesome gia' caricato nel layout e la modale viene portata nel `body` per evitare problemi di stacking;
  - il logo del circuito resta invariato finché non viene caricato un nuovo file;
  - i dispositivi POS usano checkbox leggibili per i circuiti associati invece del multiselect;
  - la validazione dei record nuovi avviene prima della creazione per evitare inserimenti vuoti lasciati in sessione;
  - aggiunte azioni esplicite di disattivazione e cancellazione, con blocco quando esistono riferimenti storici o associazioni;
  - aggiunta pagina `/settings/preferences` con configurazioni divise per categoria;
  - aggiunta pagina `/settings/users` read-only per vedere utenti, ruoli attivi e dati anagrafici principali;
  - introdotta tabella `app_preferences` per le preferenze runtime persistenti;
  - il runtime ricarica le preferenze dal DB mantenendo fallback sui valori base di avvio;
  - aggiunta modifica ruoli nella stessa area impostazioni;
  - aggiunto link "Impostazioni" nel menu profilo per gli utenti con peso >= 900;
  - i principali parametri di integrazione (`PS_*`, `POLEEPO_*`, `TRELLO_*`, `SLACK_*`, `VAPID_*`) e la soglia `OFFICE_ROLE_WEIGHT` possono essere governati dal pannello senza intervenire sui file `.env` per i valori salvati.
  - la migration `2b3c4d5e6f70_add_cash_day_audit_events.py` e' stata resa tollerante ai DB che hanno gia' la tabella `cash_day_audit_events`, cosi' `flask db upgrade` non si ferma piu' su `DuplicateTable`.
  - la pagina preferenze e i loader runtime ora degradano con warning invece di andare in 500 se la tabella `app_preferences` non e' ancora disponibile o il DB non e' allineato.
  - fix pagina preferenze: nel template `section["items"]` sostituisce `section.items`, evitando il crash Jinja `builtin_function_or_method object is not iterable`.
- 2026-06-18: aggiunti `valid_from`/`valid_to` a `PosCircuit` e `PosDevice`; la dashboard POS ora filtra i lookup per data e la lista movimenti POS non blocca piu' la lettura sulle giornate chiuse.
- 2026-06-18: la modale icone dei circuiti e' stata portata direttamente nel `body` e aperta via JS per evitare lo stacking issue ricorrente.
- 2026-06-18 fix emergenza: le pagine POS e l'agenda non vanno piu' in errore se `valid_from`/`valid_to` non sono ancora presenti nel DB; le query ora leggono solo le colonne realmente disponibili e degradano in modo compatibile.
- 2026-06-18 fix emergenza 2: il runtime prova a creare automaticamente `valid_from`/`valid_to` su `pos_circuits` e `pos_devices` se il DB non e' ancora migrato, per evitare blocchi sulla pagina dispositivi/circuiti e sull'agenda.
- 2026-06-18 fix emergenza 3: la select dei circuiti associati ai dispositivi POS ora viene eager-loaded, evitando query lazy che potevano rompere la pagina su DB non allineato.
- 2026-06-18 fix emergenza 4: la modale icon picker dei circuiti usa un layer Bootstrap piu' robusto con `modal-content` attivo e z-index molto alto.
- 2026-06-18 fix POS: rimossa l'eager loading sulla relazione dinamica `PosDevice.circuits`, che generava `object population` e rompeva la pagina dispositivi.
- 2026-06-18 fix POS: i logo dei circuiti ora vengono salvati in `static/images/pos` e serviti da `images/pos/...`, in modo coerente con gli altri asset dell'app.
- 2026-06-18 fix POS: la modale icon picker dei circuiti e' stata resa custom e auto-gestita, senza dipendere dal layering Bootstrap che la teneva invisibile.
- 2026-06-18 fix POS: i simboli valuta corrotti nella UI Agenda sono stati ripuliti nel file `static/js/agenda.js`.
- 2026-06-18 fix finale POS: la modale icone dei circuiti torna ad essere una vera Bootstrap modal con backdrop e dialog attivo; il picker ora si apre correttamente in primo piano.
- 2026-06-18 fix finale POS: i logo dei circuiti vengono salvati in `static/images/pos` e serviti da `images/pos/...`, cosi' il browser li carica davvero.
- 2026-06-18 fix finale POS: la ricerca dei circuiti del device usa una query esplicita sulla tabella di associazione, evitando dipendenze da `dynamic` relationship.
- 2026-06-18 fix finale Agenda: ripulite le sequenze valuta corrotte residue in `static/js/agenda.js`.
- 2026-06-18 fix UI POS: il picker icone dei circuiti gira ora in `{% block extra_js %}` dopo Bootstrap, e il logo del circuito viene servito dalla route `settings.pos_circuit_logo` per evitare cache/percorso static errati.
- 2026-06-19 fix POS loghi circuiti: `_save_uploaded_logo()` e `settings.pos_circuit_logo` usano ora `current_app.static_folder`; i nuovi upload vanno realmente in `static/images/pos` invece che nel percorso errato derivato da `current_app.root_path`.
- 2026-06-19 loghi banche:
  - aggiunto `CashBank.logo_path`;
  - aggiunta migration `5e6f708192a3_add_cash_bank_logo_path.py`, applicata localmente fino a head `5e6f708192a3`;
  - la pagina `/settings/banks` consente upload e preview del logo banca;
  - i loghi banca vengono salvati in `static/images/banks`;
  - aggiunta route `settings.bank_logo` per servire i loghi con cache disabilitata;
  - `/cassa/api/banks` espone anche `logo_path`.
- 2026-06-19 fix ristampa report giornata riaperta:
  - corretto `api_close_cash_day()` in `routes/cassa.py`;
  - la route ora carica `CashDay.closure` con `selectinload` e ha fallback esplicito su `CashClosure.query.filter_by(cash_day_id=...)`;
  - risolto il caso giornata gia' chiusa, poi riaperta e modificata: alla ristampa aggiorna la `CashClosure` esistente invece di tentare un secondo insert bloccato da `uq_cash_closure_day`;
  - verifica read-only su DB: `2026-06-19 open` vede correttamente `closure.id=7`.
- 2026-06-19 fix snapshot report giornata:
  - la chiusura ora salva nel DB anche `fiscal_snapshot["report_payload"]`, cioe' il payload fiscale completo del report con liste movimenti, POS, versamenti, ecommerce, corrispettivi e banche;
  - la chiusura manuale e la stampa report usano lo stesso snapshot backend, quindi una giornata chiusa puo' ristampare valori e movimenti dallo snapshot salvato;
  - se la giornata e' aperta, `Stampa report` chiude la giornata, riceve lo snapshot appena salvato e stampa quello;
  - il badge stato agenda viene aggiornato subito a `CLOSED` dopo chiusura da stampa;
  - gli snapshot fiscali delle giornate chiuse successive vengono marcati stale e rigenerati in cascata dopo la chiusura di una giornata modificata;
  - se una giornata chiusa ha snapshot stale, `/cassa/api/day/<day_date>/closure-snapshot` lo rigenera prima di restituirlo;
  - in modalita' fiscale la costruzione dello snapshot forza il vault PRI come non sbloccato, evitando righe private nel DB fiscale;
  - in modalita' completa il vault continua a salvare il payload completo ricevuto dal client quando disponibile;
  - verifiche: `python -m py_compile routes/cassa.py` ok, `node --check static/js/agenda.js` ok.
- 2026-06-20 nota operativa report/quadratura:
  - validazione utente completata su due giornate reali: report/quadratura risultano coerenti;
  - la sospensione operativa viene rimossa e la correzione snapshot/report viene considerata chiusa, salvo nuovi casi reali da analizzare.
- 2026-06-21 fix prima stampa report completa:
  - caso reale validato: con vault PRI/completo la prima `Stampa report` dopo chiusura usava lo snapshot fiscale restituito da `/cassa/api/day/<day_date>/close`, mentre la seconda stampa poteva usare il payload completo client/vault;
  - sintomo: nella prima stampa mancavano movimenti nei box incassi e la quadratura era fiscale/sballata; alla seconda stampa comparivano i movimenti e la quadratura completa corretta;
  - `api_close_cash_day()` ora restituisce in `snapshot` il payload completo ricevuto dal client quando `view=complete` e il vault e' sbloccato, invece di sovrascriverlo con il report fiscale backend;
  - `/cassa/api/day/<day_date>/preview?view=complete` su giornata chiusa prova prima a leggere la preview del report completo dal vault; se non la trova non rientra nello snapshot fiscale e prosegue col ricalcolo live completo;
  - verifica diagnostica DB: snapshot fiscali 2026-06-19/20 contenevano delta fiscali `39.30` e `652.93`, coerenti col bug;
  - verifica controllata: giornata temporanea `2099-01-01` chiusa con payload completo sentinella restituisce subito `delta_quadratura=-123.45` e riga incasso sentinella; cleanup eseguito;
  - verifiche: `python -m py_compile routes/cassa.py`, `git diff --check`.
- 2026-06-21 UI Chiavi API tabellare:
  - `templates/settings/api_keys.html` trasformato da form lungo a widget tabellare coerente con gli altri widget impostazioni;
  - righe integrazione per Prestashop, Poleepo, Trello, Slack e VAPID, con azioni modifica, disattiva ed elimina override;
  - modifica apre modale con i campi dell'integrazione; i segreti restano vuoti con placeholder "Lascia vuoto per mantenere";
  - disattiva crea override DB vuoti per svuotare la config runtime senza cancellare `.env.local`;
  - elimina rimuove gli override DB e ripristina eventuali valori `.env.local`/default;
  - aggiunta creazione/modifica/eliminazione di chiavi ambiente custom in `.env.local` con marker descrittivo `# LDAPP_DESC KEY: ...`;
  - le chiavi custom mostrate sono solo quelle create/marcate dal widget, evitando di esporre tutte le variabili ambiente esistenti;
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `git diff --check`, GET reale `/settings/api-keys` 200, ciclo controllato crea/elimina `CODEX_TEMP_API_KEY` con ripristino di `.env.local`.
- 2026-06-20 widget utenti impostazioni:
  - aggiunti modelli `SpecialPermission` e `UserSpecialPermission`;
  - aggiunta migration `6f708192a3b4_add_user_special_permissions.py`, applicata localmente fino a head `6f708192a3b4`;
  - corretta la validita' dei ruoli attivi: `User.active_roles` considera anche `valid_from`;
  - `/settings/users` ora mostra azioni rapide per cambio ruolo, autorizzazioni speciali, reset password ed eliminazione;
  - click sulla riga utente apre una modale dettaglio con modifica dati, eliminazione o chiusura;
  - cambio ruolo sostituisce i ruoli attivi correnti con un nuovo ruolo lifetime;
  - autorizzazioni speciali consente aggiunta di ruolo temporaneo o autorizzazione speciale con `valid_from`/`valid_to`;
  - il pulsante creazione autorizzazione speciale e' presente ma disabilitato, da definire in seguito;
  - reset password admin genera token valido 24 ore, invalida reset precedenti aperti e invia il link via email all'utente;
  - le modali utenti ripristinano il pulsante conferma su `shown.bs.modal` e `hidden.bs.modal`;
  - verifiche: `python -m py_compile models.py routes/settings.py`, `flask db current`, render template `settings/users.html` con dati reali.
- 2026-06-20 regola modali stacking/focus:
  - le modali create dentro template complessi, card, shell, pagine impostazioni, agenda o contenitori con overflow/transform/z-index devono essere spostate in `document.body` prima dell'apertura;
  - se restano dentro il contenitore originale, in questo progetto tendono ad aprirsi con backdrop attivo ma dialog non in focus/non cliccabile;
  - pattern richiesto: su `DOMContentLoaded`, per ogni modale della pagina, eseguire `document.body.appendChild(modal)` se il parent non e' gia' `document.body`;
  - dopo lo spostamento, inizializzare/ripristinare pulsanti e handler su `shown.bs.modal` e `hidden.bs.modal`;
  - questa regola va applicata preventivamente a ogni nuova modale, non come fix successivo.
  - applicato subito a `templates/settings/users.html`.
- 2026-06-20 UI widget utenti:
  - i flash nella pagina `/settings/users` sono stati riposizionati fixed sotto la navbar, con z-index alto e larghezza controllata;
  - le modali utenti usano classe `settings-user-modal` con header marrone coerente con le modali Agenda, bordo, shadow, footer separato e body scrollabile;
  - evitato l'effetto "total white" e il taglio della barra titolo nelle modali utenti;
  - verifica render template `settings/users.html` ok.
- 2026-06-20 UI impostazioni banche/circuiti/POS:
  - `templates/settings/banks.html`, `templates/settings/pos_circuits.html` e `templates/settings/pos_devices.html` sono stati uniformati allo stile del widget utenti;
  - le liste ora usano tabella compatta con click riga per aprire la modale dettaglio/modifica;
  - le azioni rapide di riga espongono modifica, toggle attivo/disattivo ed eliminazione;
  - i form di creazione sono stati spostati in modale dedicata;
  - flash e modali usano lo stesso styling corretto: header marrone, body scrollabile, footer separato e flash fixed sotto navbar;
  - tutte le modali vengono spostate in `document.body` su `DOMContentLoaded` e i pulsanti submit vengono ripristinati su `shown.bs.modal`/`hidden.bs.modal`;
  - per i circuiti carte e' stato mantenuto il picker icone in modale con layer dedicato;
  - verifica render template con dati reali ok per `settings/banks.html`, `settings/pos_circuits.html`, `settings/pos_devices.html`.
- 2026-06-20 fix creazione dispositivo POS:
  - corretto `routes/settings.py` in `/settings/pos-devices`: sui nuovi `PosDevice` viene eseguito `db.session.flush()` prima di associare i circuiti many-to-many;
  - la relazione dinamica `device.circuits` viene svuotata solo sui dispositivi esistenti, evitando errori su oggetti non ancora persistiti;
  - aggiunto `db.session.rollback()` nel blocco `except` della route per non lasciare la sessione SQLAlchemy in stato fallito;
  - verifiche: `python -m py_compile routes/settings.py` ok; POST reale di test crea un POS temporaneo con circuito associato, ritorna 302 e cleanup ok.
- 2026-06-20 UI gestione menu:
  - restyling di `templates/settings/menus.html` e `static/css/menus.css`;
  - aggiunta testata pagina con titolo, descrizione e rientro alla dashboard impostazioni;
  - card struttura menu resa coerente con il resto delle impostazioni: bordo leggero, shadow, toolbar ordinata e pulsanti con icone;
  - albero menu reso piu' leggibile con righe arrotondate, indentazione gerarchica, connettori verticali, stati inattivo/nascosto/separatore differenziati e menu azioni piu' pulito;
  - modale menu uniformata al tema impostazioni con header marrone, body scrollabile e controlli coerenti;
  - mantenuto invariato il funzionamento JS/endpoint esistente;
  - verifiche: render template `settings/menus.html` ok, `node --check static/js/menu_management.js` ok, `git diff --check` ok.
- 2026-06-20 fix menu azioni Gestione menu:
  - il dropdown di riga ora usa `dropdown-menu-end`, quindi apre verso l'interno invece di uscire dal bordo destro;
  - rimossi gli overflow clipping da `.menus-page`, `.container-fluid`, `.menu-card` e `.menu-card-body`;
  - il nodo con dropdown aperto riceve classe `menu-node-actions-open` e z-index elevato per non finire sotto gli item successivi;
  - rimossa la traslazione hover sulle righe, che creava stacking context sfavorevoli;
  - verifiche: `node --check static/js/menu_management.js` ok, `git diff --check` ok.
- 2026-06-20 semplificazione azioni Gestione menu:
  - rimosso il dropdown di riga dal widget `/settings/menus`;
  - `static/js/menu_management.js` ora genera pulsanti rapidi inline per sotto-menu, separatore, modifica, attiva/disattiva, mostra/nascondi ed elimina;
  - `static/css/menus.css` definisce dimensioni stabili per i pulsanti rapidi e layout responsive;
  - eliminata alla radice la criticita' hover/orientamento/z-index del menu "...";
  - verifiche: `node --check static/js/menu_management.js` ok, render template `settings/menus.html` ok, `git diff --check` ok.
- 2026-06-20 fix contenimento Gestione menu:
  - ripristinato clipping/scroll interno del box menu dopo la rimozione del dropdown;
  - ridotta l'indentazione delle gerarchie per evitare overflow laterale;
  - le righe menu ora possono andare a capo e i pulsanti rapidi si dispongono su piu' righe dentro il box quando lo spazio non basta;
  - verifiche: `node --check static/js/menu_management.js` ok, `git diff --check` ok.
- 2026-06-20 UI conflitti import:
  - restyling di `templates/settings/import_conflicts.html` come pagina operativa coerente con le altre impostazioni;
  - aggiunta toolbar con titolo, descrizione e ritorno alla dashboard;
  - aggiunta card stato/coda, card dato certo e confronto CSV/DB in due pannelli scrollabili;
  - barra azioni sticky con pulsanti Usa CSV, Usa DB e Salta;
  - `static/js/import_conflicts.js` ora renderizza righe campo con classi dedicate e mantiene la pill del tipo conflitto;
  - verifiche: `node --check static/js/import_conflicts.js` ok, render template `settings/import_conflicts.html` ok, `git diff --check` ok.
- 2026-06-21 logica conflitti import:
  - `/settings/next_conflict` restituisce `pending_count`, `current_position` e `duplicate_count` per mostrare avanzamento e duplicati identici;
  - `/settings/resolve_conflict` risolve automaticamente tutti i conflitti pending identici allo stesso payload del conflitto corrente;
  - `SKIP` non lascia piu' il conflitto in coda pending: lo marca `skipped` con `resolved_at`/`resolved_by`;
  - aggiunti in UI i pulsanti `Sempre CSV` e `Sempre DB`, che salvano regole di risoluzione `ALWAYS`;
  - l'import articoli consulta `ImportConflictResolution` prima di creare un nuovo conflitto `CODICE_RIASSEGNATO_O_DESC_DISCORDANTE`;
  - l'import articoli non reinserisce duplicati pending identici: se il payload e' gia' in coda, salta la creazione;
  - verifica su DB reale: primo conflitto reale espone `pending_count=2487`, `current_position=1`, `duplicate_count=156`;
  - verifica controllata: due conflitti temporanei identici risolti insieme con `duplicates_resolved=2`, regole temporanee ripulite;
  - verifiche: `python -m py_compile routes/settings.py tools/importazioni.py`, `node --check static/js/import_conflicts.js`, `git diff --check`.
- 2026-06-21 separazione widget Configurazione:
  - aggiunto widget `/settings/api-keys` per chiavi e parametri integrazioni esterne: Prestashop, Poleepo, Trello, Slack e notifiche push;
  - aggiunto widget `/settings/roles-permissions` per ruoli applicativi e soglie autorizzative;
  - dashboard impostazioni aggiornata con tile `Chiavi API` e `Ruoli e Autorizzazioni`;
  - `/settings/preferences` resta come configurazione residuale e rimanda ai widget estratti;
  - `tools/preferences.save_preferences_from_form()` ora salva solo le chiavi presenti nel form, evitando cancellazioni quando una sezione viene spostata fuori dal vecchio widget;
  - aggiunti breadcrumb client-side in `static/js/base.js`;
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `node --check static/js/base.js`, render template nuovi con DB reale, POST innocue su `/settings/api-keys` e `/settings/roles-permissions` con redirect 302.
- 2026-06-21 ruoli/autorizzazioni impostazioni:
  - `/settings/roles-permissions` ora gestisce creazione, modifica ed eliminazione dei ruoli;
  - l'eliminazione di un ruolo controlla gli utenti collegati e richiede un ruolo di destinazione quando esistono assegnazioni da ricanalizzare;
  - le autorizzazioni speciali sono gestite come record `SpecialPermission` con identificatore `code`, non come soglie/pesi ruolo;
  - aggiunte creazione, modifica, attivazione/disattivazione ed eliminazione delle autorizzazioni speciali;
  - l'eliminazione di un'autorizzazione controlla `UserSpecialPermission` e richiede una destinazione quando esistono assegnazioni utente;
  - la pagina mostra conteggi utenti e conteggi funzione: i menu/funzioni attuali usano ancora soglie numeriche di peso, non FK a ruolo o permesso speciale;
  - prima delle create viene riallineata la sequence PostgreSQL del PK se risulta arretrata rispetto ai record presenti;
  - tutte le modali seguono il pattern preventivo `document.body.appendChild(modal)` e reset submit su `shown.bs.modal`/`hidden.bs.modal`;
  - verifiche: `python -m py_compile routes/settings.py`; GET reale `/settings/roles-permissions` 200; ciclo reale crea/elimina ruolo e crea/elimina autorizzazione con record temporanei e cleanup ok.
- 2026-06-21 scroll widget impostazioni:
  - aggiunto scroll interno ai box Ruoli e Autorizzazioni in `/settings/roles-permissions`, con intestazioni tabella sticky;
  - aggiunto scroll interno al corpo del form `/settings/api-keys`, lasciando visibile la barra di salvataggio;
  - verifiche: `git diff --check`; GET reali `/settings/roles-permissions` e `/settings/api-keys` entrambi 200.
- 2026-06-21 fix ruolo dev id 0:
  - il ruolo `dev` esiste nel DB con `id=0` e peso `999`;
  - corretti i controlli su `role_id`, `replacement_role_id` e `permission_id` in `routes/settings.py` usando `is not None` invece di truthy check;
  - ora il ruolo `dev` puo' essere selezionato in cambio ruolo, autorizzazioni temporanee e ricanalizzazione cancellazione ruolo;
  - verifiche: `python -m py_compile routes/settings.py`; lettura DB `Role.query.get(0)` restituisce `dev 999`.
- 2026-06-21 visibilita' ruolo dev:
  - in `/settings/roles-permissions` la tabella ruoli e' ordinata per peso decrescente, cosi' `dev` e `admin` restano in alto;
  - aumentata l'altezza utile del box scrollabile ruoli/autorizzazioni con `clamp(...)`;
  - verifica render reale: prima riga tabella ruoli `dev ID 0` peso `999`.
- 2026-06-21 fix scrollbar widget impostazioni:
  - `/settings/roles-permissions` usa classe pagina dedicata `roles-permissions-page`;
  - la `welcome-section` resta contenitiva (`height:100%`, `overflow:hidden`) per non far uscire i box dal pannello;
  - lo scroll verticale e' sul `.container-fluid` interno (`overflow-y:auto`, `padding-bottom`), cosi' le tabelle non vengono tagliate e restano dentro la welcome-section;
  - rimosso lo scroll interno dalle tabelle ruoli/autorizzazioni: resta solo `.table-responsive` per eventuale overflow orizzontale;
  - il corpo di `/settings/api-keys` mantiene invece `height: clamp(...)` e `overflow-y: scroll`, con barra salvataggio esterna;
  - verifiche: `git diff --check`; GET reale `/settings/roles-permissions` 200.
- 2026-06-21 rimozione widget Configurazione:
  - rimosso il tile `Configurazione` dalla dashboard impostazioni perche' le funzioni sono state estratte nei widget dedicati;
  - `/settings/preferences` resta come redirect informativo verso `/settings/`, senza piu' renderizzare il vecchio widget vuoto;
  - rimossa la label breadcrumb client-side `Preferenze`;
  - in `/settings/api-keys` aggiunto scroll verticale interno alle tabelle integrazioni e chiavi custom (`settings-table-scroll`);
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `node --check static/js/base.js`, `git diff --check`, GET reale `/settings/` 200 senza `Configurazione`, GET reale `/settings/preferences` 302 verso `/settings/`, GET reale `/settings/api-keys` 200.
- 2026-06-21 widget Database:
  - aggiunto tile `Database` nella dashboard impostazioni e nuova route `/settings/database`;
  - il widget legge `DATABASE_URL` da `.env.local` con fallback alla config runtime, mostra tipo/host/porta/nome DB/utente/password mascherata e stringa di collegamento mascherata;
  - la modale di modifica permette di salvare tipo DB, indirizzo, porta, nome DB, nome utente e password; la stringa viene calcolata lato client per anteprima e lato server per il salvataggio;
  - il salvataggio e l'eliminazione aggiornano `.env.local`; l'app segnala che serve riavvio per applicare la connessione al motore SQLAlchemy gia' avviato;
  - le modali seguono il pattern `document.body.appendChild(modal)` e reset submit su apertura/chiusura;
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `node --check static/js/base.js`, `git diff --check`, GET reale `/settings/` 200 con tile Database, GET reale `/settings/database` 200, test builder URI con password contenente `@`.
- 2026-06-21 widget Email:
  - aggiunto tile `Email` nella dashboard impostazioni e nuova route `/settings/email`;
  - il widget legge e modifica da `.env.local` le chiavi `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER`;
  - UI tabellare coerente con gli altri widget: valori, origine `.env.local`/runtime, azioni modifica/elimina;
  - `MAIL_PASSWORD` viene mostrata solo mascherata e non viene precompilata nel DOM della modale; se il campo resta vuoto durante il salvataggio, viene mantenuto il valore esistente;
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `node --check static/js/base.js`, `git diff --check`, GET reale `/settings/email` 200 con password reale assente dal markup e password mascherata presente.
- 2026-06-21 fix scroll widget Email:
  - aggiunto wrapper `settings-table-scroll` alla tabella `/settings/email`, con altezza massima e scrollbar verticale interna;
  - verifiche: `python -m py_compile routes/settings.py tools/preferences.py`, `git diff --check`, GET reale `/settings/email` 200 con wrapper scroll presente e password reale assente dal markup.
- 2026-06-21 fix encoding tile impostazioni:
  - corretti i caratteri accentati mojibake nei tile impostazioni (`Gestione menù`, `visibilità`) e in alcune flash/error message di `routes/settings.py`;
  - verifiche: `python -m py_compile routes/settings.py`, `git diff --check`, GET reale `/settings/` 200 con `Gestione menù`/`visibilità` corretti e nessun carattere `Ã` nel markup dashboard.
- 2026-06-22 scheda prodotto - bozza pubblicazione piattaforme:
  - aggiunti schema iniziale campi e mapping LDApp per pubblicazione prodotto su Prestashop e Poleepo in `routes/search.py`;
  - aggiunti endpoint `GET/POST /search/scheda_articolo/<cod_art>/publish/<platform>/draft` per generare e salvare la bozza campi piattaforma;
  - la bozza usa `ProductPlatformField` per conservare i valori articolo/piattaforma prima dell'invio remoto;
  - la scheda prodotto mostra pulsanti `Pubblica su Prestashop/Poleepo` solo se l'articolo risulta assente dalla piattaforma;
  - aggiunta modale di revisione campi con evidenza dei campi obbligatori mancanti; l'invio remoto resta volutamente non attivo finche' non validiamo mapping e payload;
  - verifiche: `python -m py_compile routes/search.py`, `node --check static/js/scheda_articolo.js`, `git diff --check`, GET reale bozza `PD02217/prestashop` 200 con 10 campi e `id_category_default` mancante, POST bozza controllato 200 con ripristino dati, render reale scheda `PD02217` 200 con pulsanti publish.
- 2026-06-22 scheda prodotto - publish Prestashop:
  - aggiunto `tools.ps_util.create_product()` per creare prodotti Prestashop via webservice XML;
  - aggiunto endpoint `POST /search/scheda_articolo/<cod_art>/publish/prestashop`;
  - il publish salva i campi correnti in bozza, valida obbligatori, invia a Prestashop e crea/aggiorna `ProductPlatformLink` con `external_id`, `external_url`, stato `present` e payload remoto;
  - la modale scheda prodotto ora include il pulsante `Pubblica su Prestashop`; Poleepo resta disabilitato per publish reale finche' non validiamo payload/API prodotto;
  - verifica non distruttiva: POST publish su `PD02217/prestashop` senza `id_category_default` torna 400 `Campi obbligatori mancanti` prima di chiamare Prestashop; render scheda 200 con bottone publish.
- 2026-06-22 scheda prodotto - select Prestashop:
  - aggiunti helper `get_category_options()` e `get_tax_rule_group_options()` in `tools/ps_util.py`;
  - nella bozza Prestashop `id_category_default` e `id_tax_rules_group` sono `select` con opzioni lette dal webservice;
  - la modale pubblicazione mostra un filtro testuale sulle select lunghe;
  - verifica reale: bozza `BB03308/prestashop` restituisce 588 categorie e 6 tax rule group; `python -m py_compile routes/search.py tools/ps_util.py`, `node --check static/js/scheda_articolo.js`, `git diff --check`.
- 2026-06-22 scheda prodotto - performance/UX bozza Prestashop:
  - aggiunta cache in memoria 30 minuti per liste Prestashop categorie/tax rule group;
  - il salvataggio bozza non ricarica piu' le opzioni remote, quindi resta locale/DB;
  - la modale chiarisce la differenza tra `Salva bozza` locale e `Pubblica` reale, e i campi lista hanno help specifico;
  - verifica reale `BB03308/prestashop`: primo GET con fetch remoto 21.82s, secondo GET da cache 0.37s, POST bozza 1.46s senza opzioni remote.
- 2026-06-22 primo publish prodotto Prestashop:
  - pubblicato articolo `BB03308` su Prestashop con bozza campi: categoria `195`, tax rule group `1`, `active=0`;
  - Prestashop ha restituito prodotto `32361`, salvato in `ProductPlatformLink(platform='prestashop', external_id='32361', status='present')`;
  - verifica render scheda `BB03308` 200: il pulsante `Pubblica su Prestashop` non viene piu' mostrato e il badge piattaforma risulta attivo.
- 2026-06-22 punto deploy / ripartenza:
  - stato pronto per deploy della prima versione di pubblicazione prodotto Prestashop da scheda articolo;
  - limiti consapevoli: lo schema campi Prestashop e' ancora minimale, le liste remote usano cache in memoria e il primo caricamento dopo restart puo' essere lento, Poleepo resta in sola bozza;
  - domani ripartire dalla documentazione Prestashop/Poleepo per completare mapping campi, creazione di categorie/caratteristiche mancanti, gestione attiva/disattiva/elimina prodotto remoto e payload prodotto Poleepo.
- 2026-06-23 scheda prodotto - primo backend publish Poleepo:
  - verificato payload reale `GET /products` Poleepo: campi presenti `id`, `active`, `type`, `sku`, `title`, `price`, `vat_rate`, `price_with_tax`, `quantity`, `main_category_id`, `images`, `provisions`, `tags`;
  - verificato `OPTIONS /products`: metodi disponibili `GET,HEAD,POST,OPTIONS`;
  - aggiunto `PoleepoConnector.create_product()` con `POST /products` e payload minimo verificato: `sku`, `title`, `price`, `vat_rate`, `quantity`, `active`, `main_category_id`;
  - la bozza Poleepo in scheda articolo usa ora `title`, `vat_rate` e `main_category_id`; il default categoria e' `8360` (`NON CATEGORIZZATO`) o `POLEEPO_DEFAULT_CATEGORY_ID` se configurato;
  - la modale pubblicazione abilita il bottone anche per Poleepo, non solo Prestashop;
  - verifiche: `python -m py_compile routes/search.py tools/shipping_connectors.py`, `node --check static/js/scheda_articolo.js`, validazione locale campi mancanti senza chiamata remota, bozza reale `PD02217/poleepo` generata senza obbligatori mancanti;
  - non e' ancora stato creato un prodotto remoto Poleepo di test: prossimo step operativo e' pubblicare un articolo controllato, verificare risposta/propagazione store e poi aggiungere attiva/disattiva/elimina.
- 2026-06-24 scheda prodotto - modifica prodotto Poleepo:
  - dopo test utente il publish Poleepo ha creato correttamente un prodotto remoto, ma la scheda non esponeva piu' azioni per modificarlo dall'app;
  - aggiunta azione `Modifica su Poleepo` per piattaforme gia' presenti e aggiornabili (`ProductPlatformLink.status != absent/error` con `external_id`);
  - aggiunto endpoint `POST /search/scheda_articolo/<cod_art>/publish/<platform>/update`, separato dal publish per evitare ricreazioni accidentali;
  - l'update remoto e' abilitato solo per Poleepo; Prestashop resta escluso finche' non viene implementato update XML completo;
  - `PoleepoConnector.update_product()` ora restituisce un formato normalizzato e gestisce anche risposte `204`;
  - create/update Poleepo filtrano entrambi il payload ai soli campi verificati: `sku`, `title`, `price`, `vat_rate`, `quantity`, `active`, `main_category_id`, piu' dimensioni/peso se presenti;
  - verifiche: `python -m py_compile routes/search.py tools/shipping_connectors.py`, `node --check static/js/scheda_articolo.js`, payload filtrato senza `description`/`barcode`, articolo reale `VB075515-23` riconosciuto come modificabile e bozza Poleepo senza obbligatori mancanti;
  - non e' ancora stato premuto `Modifica su Poleepo`: il prossimo test reale deve cambiare un dato innocuo e verificare aggiornamento remoto/propagazione.
- 2026-06-24 correzione bozza modifica Poleepo:
  - la modale `Modifica su Poleepo` ora parte dai valori realmente presenti sul prodotto remoto, letti con `GET /products/<id>`, non dai valori proposti da LDApp;
  - i valori LDApp restano visibili come suggerimento quando divergono dal remoto, ad esempio `title` mostra il valore remoto e indica il titolo LDApp completo con `descrizione_aggiuntiva`;
  - per le nuove pubblicazioni Poleepo il titolo proposto usa `descrizione + descrizione_aggiuntiva`, cosi' non si perde l'identita' del vino/prodotto;
  - la bozza mostra anche campi Poleepo in sola lettura non modificati dall'update: `id`, `type`, `price_with_tax`, `sales`, `main_category_path`, `creation_date`, `update_date`, `images`, `provisions`, `tags`;
  - il POST update usa i valori salvati dalla modale, non una rilettura remota successiva, per evitare di sovrascrivere le modifiche appena inserite;
  - verifiche su `VB075515-23`: `title` remoto letto come `VINO TREBBIANO 2023 75cl`, suggerimento LDApp `VINO TREBBIANO 2023 75cl - LE MASSERIE - TENUTA MAGNA`, priorita' dei valori salvati confermata senza chiamare il PUT remoto.
- 2026-06-24 scheda prodotto - copia immagine da altro prodotto:
  - aggiunta azione nella toolbar immagini della scheda articolo per copiare un'immagine da un altro prodotto;
  - nuova modale `Copia immagine da prodotto` con ricerca per codice, descrizione e descrizione aggiuntiva;
  - nuovo endpoint `GET /search/scheda_articolo/<cod_art>/images/copy-candidates` per cercare articoli sorgente con asset immagine moderni;
  - nuovo endpoint `POST /search/scheda_articolo/<cod_art>/images/copy` per copiare l'asset selezionato sull'articolo corrente come asset `ldapp`;
  - la copia conserva `local_path`, `remote_url`, hash, filename, mime type e metadata di provenienza (`copied_from_asset_id`, `copied_from_cod_art`, `copied_at`);
  - prima versione limitata agli asset moderni `ProductAsset`, non alle immagini legacy pure;
  - verifiche: `python -m py_compile routes/search.py tools/shipping_connectors.py`, `node --check static/js/scheda_articolo.js`, presenza DB di asset moderni copiabili con `local_path`;
  - prossimo step separato: definire `Crea prodotto da altro prodotto` per nuova annata, copiando dati/bozze/immagini in modo controllato senza creare subito remoto.
- 2026-06-24 fix copia immagine remota:
  - caso reale: immagine Poleepo copiata dal Trebbiano 2024 al 2023 ha creato asset `ldapp` con `remote_url` ma senza `local_path`, quindi la pubblicazione su Poleepo falliva con `L'immagine selezionata non ha un file locale pubblicabile`;
  - `_copy_product_asset_to_article()` ora, se la sorgente ha solo `remote_url`, scarica l'immagine in `static/images/products/ldapp` e salva `local_path`, hash, filename e mime type;
  - `_publish_product_image_to_platform()` ora ripara anche asset gia' copiati solo-remoti: prima di fallire tenta il download remoto e materializza il file locale;
  - verificato asset reale `4039` su `VB075515-23`: prima era `local_path=False`, `remote_url=https://app.poleepo.cloud/image/show/24374099.jpeg`; URL remoto scaricabile con `HTTP 200 image/jpeg`.
- 2026-06-24 fix fallback upload immagini Poleepo:
  - errore reale: dopo i tentativi multipart/json/raw, il fallback `PUT /products/<id>` con `images` passava da `update_product()`, che ora valida i campi prodotto obbligatori e bloccava con `Campi Poleepo obbligatori mancanti`;
  - separato il PUT prodotto validato dal PUT grezzo interno: `update_product()` resta vincolato ai campi prodotto, mentre il fallback immagini usa `_put_product_payload()` senza richiedere `sku/title/price/vat_rate/main_category_id`;
  - verifica: `python -m py_compile tools/shipping_connectors.py`; `update_product()` continua a bloccare payload incompleti.
- 2026-06-24 modifica Poleepo - copia valori da altro prodotto:
  - aggiunto pannello `Copia valori da altro prodotto` dentro la modale `Modifica su Poleepo`;
  - nuova API `GET /search/scheda_articolo/<cod_art>/publish/poleepo/copy-candidates` per cercare prodotti origine gia' collegati a Poleepo;
  - nuova API `GET /search/scheda_articolo/<cod_art>/publish/poleepo/copy-values` per leggere i valori remoti Poleepo dell'articolo origine;
  - i candidati origine sono ammessi solo se hanno codice articolo diverso dal target e identita' descrittiva diversa (`descrizione + descrizione_aggiuntiva`);
  - quando si copiano i valori, ogni campo editabile parte dal valore origine e mostra vicino al campo il valore letto dall'origine;
  - i valori possono essere variati prima di salvare/aggiornare;
  - corretto bug bozza su valori falsy: `quantity=0` e `active=false` non vengono piu' trasformati in stringa vuota;
  - corretto errore frontend `insertBefore`: il box del valore origine ora viene inserito solo rispetto a nodi figli diretti del wrapper campo, evitando crash su layout input/select annidati;
  - verifica reale non distruttiva tra `VB075515-24` e `VB075515-23`: origine valida, link Poleepo `11926582`, valori remoti letti e quantità/attivo preservati.
- 2026-06-25 requisito registrato - copia/clone articolo:
  - la copia immagini da altro articolo oggi permette una sola immagine; va estesa a selezione multipla con checkbox su ogni immagine sorgente e comandi `Seleziona tutte` / `Deseleziona tutte`;
  - il caso d'uso principale e' la nuova annata di un vino gia' presente: copiare tutte le immagini della vecchia annata oppure solo quelle non obsolete;
  - il clone/copia dati da altro articolo deve trasferire anche i campi interni non modificati esplicitamente, incluse immagini secondo la selezione multipla e contenuti come la scheda tecnica (`SchedeProdotti`);
  - caso reale da cui nasce il requisito: copiando dati dal Trebbiano 2024 Le Masserie al Trebbiano 2023 Le Masserie, la scheda tecnica non viene trasferita.
- 2026-06-25 implementazione locale - copia immagini/dati articolo:
  - `POST /search/scheda_articolo/<cod_art>/images/copy` ora accetta `asset_ids` multipli mantenendo compatibilita' con `asset_id` singolo;
  - la modale `Copia immagine da prodotto` mostra checkbox su ogni immagine sorgente, comandi `Seleziona tutte` / `Deseleziona tutte` per prodotto e pulsante finale `Copia selezionate`;
  - aggiunto endpoint locale `POST /search/scheda_articolo/<cod_art>/copy-local-data`;
  - nel flusso `Modifica su Poleepo` / `Copia valori da altro prodotto`, oltre a precompilare i campi remoti, LDApp copia la scheda tecnica locale (`SchedeProdotti.descrizione` e `short`) dall'articolo origine se il target non ne ha gia' una;
  - la copia scheda tecnica e' conservativa: non sovrascrive una scheda target gia' compilata senza override esplicito backend;
  - verifiche: `python -m py_compile routes/search.py`, `node --check static/js/scheda_articolo.js`, route Flask registrate per copy immagini/copy valori/copy-local-data.
- 2026-06-25 implementazione locale - label campi Poleepo:
  - `main_category_id` Poleepo non viene piu' esposto solo come input numerico quando sono disponibili descrizioni;
  - la bozza prodotto prova a costruire opzioni `ID - descrizione` dai prodotti Poleepo gia' presenti, usando `main_category_path`;
  - se la descrizione non e' disponibile, il valore resta visibile ma viene marcato come `descrizione non disponibile`, cosi' l'utente sa che non puo' validarlo con certezza;
  - aggiunto supporto a `POLEEPO_DEFAULT_CATEGORY_LABEL` per dare un nome leggibile a default numerici configurati come `59271`;
  - verifiche: `python -m py_compile routes/search.py`, `git diff --check`.
- 2026-06-25 implementazione locale - copia valori con immagini/barcode:
  - nel pannello `Copia valori da altro prodotto` i risultati origine mostrano ora anche barcode e immagini locali copiabili;
  - le immagini sono mostrate con checkbox e comandi `Seleziona tutte` / `Deseleziona tutte`, poi vengono passate a `copy-local-data` come `asset_ids`;
  - `copy-local-data` copia anche i barcode dell'origine solo se il target non ha gia' barcode, senza sovrascrivere identificativi esistenti;
  - prima iterazione: il bottone frontend era stato rinominato in `Copia valori e dati`; subito dopo e' stato separato in `Confronta valori` e `Copia dati locali` per evitare copie alla cieca;
  - verifiche: `python -m py_compile routes/search.py`, `node --check static/js/scheda_articolo.js`, `git diff --check`.
- 2026-06-25 correzione UX - confronto valori padre/figlio:
  - il flusso non copia piu' i valori piattaforma alla cieca;
  - il bottone e' diventato `Confronta valori` e mostra, accanto a ogni campo editabile del target, il valore origine e il valore corrente;
  - per ogni campo sono disponibili le azioni `Usa origine` e `Mantieni corrente`;
  - `Copia dati locali` resta un comando separato per scheda tecnica, immagini selezionate e barcode, evitando che il confronto campi faccia anche trasferimenti locali impliciti;
  - verifiche: `node --check static/js/scheda_articolo.js`, `python -m py_compile routes/search.py`, `git diff --check`.
- 2026-06-25 fix visibilita' confronto valori:
  - la modale pubblicazione ora forza sfondo bianco e testo scuro su contenuto, label e testi informativi, evitando titoli bianchi su bianco ereditati dalla pagina;
  - i box confronto padre/figlio hanno colori espliciti: arancio per valori diversi, verde per valori uguali;
  - `Confronta valori` ora conta davvero i campi confrontati: se non inserisce nessun box mostra warning invece di dire che i valori sono stati scritti;
  - dopo il confronto la UI scrolla al primo box inserito;
  - verifiche: `node --check static/js/scheda_articolo.js`, `python -m py_compile routes/search.py`, `git diff --check`.
- 2026-06-25 fix confronto non visibile:
  - oltre ai box accanto ai campi, `Confronta valori` renderizza ora anche un riepilogo confronto direttamente sotto il prodotto sorgente cliccato;
  - il riepilogo mostra per ogni campo il valore origine, il valore corrente e i pulsanti `Usa origine` / `Mantieni corrente`;
  - l'inserimento del box campo avviene subito sotto la label del campo, non piu' in posizione dipendente da input/help;
  - lo scroll viene applicato al contenitore interno `productPublicationFields`, cosi' il primo campo confrontato entra davvero nella vista;
  - verifiche: `node --check static/js/scheda_articolo.js`, `python -m py_compile routes/search.py`, `git diff --check`.
- 2026-06-26 refactor modale Poleepo comparativa:
  - `Modifica su Poleepo` ora usa una matrice dedicata: immagini in alto, ricerca prodotto padre subito sotto, tabella campi con colonne `Poleepo`, `LDApp` e `Prodotto padre`;
  - per ogni campo editabile la scelta del valore da usare passa da radio button; il valore scelto alimenta gli input hidden raccolti dal submit esistente;
  - il draft Poleepo include anche immagini remote Poleepo e immagini LDApp del prodotto corrente;
  - quando si carica un prodotto padre, la terza colonna della tabella viene popolata con i valori origine e la colonna immagini padre mostra le immagini selezionabili per la copia locale;
  - i valori vengono formattati in UI come valuta per prezzi/costi, percentuali per IVA/rate e interi per campi numerici interi;
  - verifiche: `python -m py_compile routes/search.py`, `node --check static/js/scheda_articolo.js`, `git diff --check`.
- 2026-06-26 fix modale Poleepo comparativa:
  - corretto errore su `Confronta valori` dopo ricerca prodotto padre: la riga di confronto e la riga editor sono ora gestite separatamente;
  - sotto ogni riga campo e' presente `Valore scelto e modificabile`, input/textarea editabile alimentato dal radio selezionato;
  - la modale pubblicazione e' larga `80vw`, alta `86vh`, con contenuto ridimensionabile e area principale scrollabile;
  - verifiche: `python -m py_compile routes/search.py`, `node --check static/js/scheda_articolo.js`, `git diff --check`.
- 2026-06-28 UI mobile home:
  - avviato filone smartphone friendly partendo dalla home;
  - `templates/home.html` usa classe dedicata `home-page` senza cambiare la resa desktop;
  - aggiunti override mobile `max-width: 768px` in `static/css/style.css`: navbar piu' bassa, contenuto senza tabs laterali, footer compatto, home full-width e quick action in lista touch-friendly;
  - desktop lasciato invariato salvo la classe aggiunta alla section;
  - verifiche: render GET `/` 200, presenza `home-page` nel markup, `git diff --check`.
- 2026-06-28 fix navbar mobile home:
  - da screenshot in `docs/transport` il pattern bianco della navbar mobile tagliava visivamente logo e hamburger;
  - su mobile la navbar ora usa fondo pieno senza pattern, logo ridotto/centrato e toggler 44x44 centrato;
  - i tab laterali `context-tabs` vengono nascosti su mobile per non sovrapporsi alla home;
  - verifiche: render GET `/` 200, `git diff --check`.
- 2026-06-28 fix cache mobile/PWA:
  - se un telefono vede ancora la home desktop dopo deploy, la causa piu' probabile e' cache/service worker: `style.css` era linkato senza query versionata e precacheato in `ldapp-cache-v12`;
  - `templates/base.html` ora versiona `style.css`, `context_tabs.css`, `task_status.css` e la registrazione `service-worker.js` con `app_version`;
  - service worker portato a `ldapp-cache-v13` e precache CSS aggiornato;
  - breakpoint mobile home allargato da `768px` a `820px` per coprire viewport CSS mobili piu' larghe;
  - verifiche: render GET `/` 200 con `style.css?v=...` e `service-worker.js?v=...`, `git diff --check`.
- 2026-06-28 fix mobile trigger Samsung:
  - se Galaxy/PWA continua a vedere desktop, il solo `max-width` puo' non bastare o il browser puo' servire asset con URL invariato;
  - media query home mobile estesa a `(hover: none) and (pointer: coarse)`, oltre a `max-width: 820px`;
  - asset CSS e service worker versionati con suffisso esplicito `mobile2`;
  - service worker portato a `ldapp-cache-v14`;
  - verifiche: render GET `/` 200 con `style.css?v=...-mobile2` e `service-worker.js?v=...-mobile2`, `git diff --check`.
- 2026-06-28 fix screenshot S25 home:
  - dagli screenshot in `docs/transport` il layout mobile era attivo, ma le tab contestuali laterali restavano visibili perche' `context_tabs.css` veniva caricato dopo `style.css`;
  - `context_tabs.css` ora nasconde le tab su mobile/touch con override dedicato e `style.css` usa `!important` sullo stesso fallback;
  - la barra task attivi e' stata compattata su mobile/touch per non schiacciare home e footer quando sono presenti processi in corso;
  - asset CSS e service worker versionati con suffisso `mobile3`, service worker portato a `ldapp-cache-v15`.
- 2026-06-28 fix scala visuale S25:
  - lo screenshot S25 mostra layout mobile attivo ma dimensioni visive troppo piccole, compatibili con viewport touch larga;
  - aggiunto profilo CSS dedicato `(hover: none) and (pointer: coarse) and (min-width: 821px)` che aumenta header, logo, hamburger, titoli, quick action, footer e barra task senza alterare il desktop;
  - asset CSS e service worker versionati con suffisso `mobile4`, service worker portato a `ldapp-cache-v16`.
- 2026-06-28 ritocco scala visuale S25:
  - aumentata ulteriormente la scala del profilo touch largo: header 168px, logo 88px, hamburger 76px, titoli/testi e quick action piu' grandi;
  - asset CSS e service worker versionati con suffisso `mobile5`, service worker portato a `ldapp-cache-v17`.
- 2026-06-28 ritocco mobile menu S25:
  - aumentata di circa 40% la scala del profilo touch largo rispetto al ritocco precedente: header 235px, logo 123px, hamburger 106px e quick action 157px;
  - su mobile/touch l'hamburger viene ordinato prima del logo;
  - il menu mobile non appare piu' come overlay centrale: diventa un drawer laterale sinistro e, quando aperto, sposta a destra contenuto, footer e barra task tramite classe `mobile-menu-open`;
  - `menu.js` e' versionato come gli asset CSS; suffisso asset `mobile6`, service worker `ldapp-cache-v18`.
- 2026-06-28 ritocco font menu S25:
  - il drawer mobile ora sovrascrive font e padding ereditati dalla vecchia navbar mobile: voci menu con target touch piu' alto e font piu' leggibile;
  - nel profilo touch largo S25 le voci menu usano font 2.25rem, altezza minima 96px e padding 24x28px;
  - suffisso asset `mobile7`, service worker `ldapp-cache-v19`.
- 2026-06-28 ritocco profilo drawer mobile:
  - nel drawer mobile il blocco utente/profilo viene trattato come footer: spinto in fondo, separato da bordo superiore e centrato;
  - nel profilo touch largo S25 `Ciao ...` usa font 2.25rem e foto 96x96px, proporzionati alle voci menu;
  - suffisso asset `mobile8`, service worker `ldapp-cache-v20`.
- 2026-06-28 fix interazioni drawer mobile:
  - corretto allineamento voci drawer: il primo menu sovrascrive `mx-auto`/`justify-content-center` e torna in alto a sinistra;
  - la riga profilo nel footer drawer e' cliccabile e apre il menu utente come l'icona profilo;
  - aggiunte gesture touch: swipe da bordo sinistro verso destra apre il drawer, swipe verso sinistra lo chiude quando e' aperto;
  - suffisso asset `mobile9`, service worker `ldapp-cache-v21`.
- 2026-06-28 fix menu utente e gesture drawer:
  - su mobile il menu utente nel footer drawer viene gestito manualmente per evitare doppio toggle con la delega dropdown;
  - il dropdown utente si apre verso l'alto dentro il drawer, con posizione assoluta sopra la riga profilo;
  - gesture drawer rese piu' permissive: zona di apertura fino a 120px/12% viewport e supporto sia touch events sia pointer events;
  - suffisso asset `mobile10`, service worker `ldapp-cache-v22`.
- 2026-06-28 bozza mobile informazioni prodotti:
  - ricerca prodotto per descrizione trasformata su mobile/touch in lista card touch-friendly con input, scanner, risultati e paginazione scalati anche per viewport S25 larga;
  - `search_by_description.js` aggiunge classi semantiche ai risultati senza cambiare il comportamento di selezione/apertura scheda;
  - scheda articolo ottimizzata su mobile/touch: titolo, chiudi, slot immagini, upload, carousel, metadati, piattaforme, barcode, scheda tecnica e modali principali scalati;
  - verifica: `node --check static/js/search_by_description.js`, `git diff --check`; render `/search/ricerca_x_descrizione` restituisce 302 per sessione richiesta.
- 2026-06-28 UX ricerca prodotto:
  - rimosso il pulsante `Scheda` dai risultati della ricerca per descrizione;
  - click/tap sull'intera riga/card prodotto apre direttamente la scheda quando la pagina passa `onRowClick`, mantenendo il fallback `onSelect` per altri usi del componente.
- 2026-06-28 fix paginazione/scanner ricerca prodotti:
  - `GET /search/lista_articoli` accetta `stock_only` e filtra gli articoli con giacenza prima della paginazione SQL, evitando pagine vuote o irregolari;
  - con ricerca vuota vengono mostrati gli articoli con giacenza, mentre il checkbox `Tutti i prodotti` passa `stock_only=0` e mostra tutto l'archivio;
  - la ricerca include anche `cod_art` e ordina in modo stabile per descrizione/codice;
  - `scanner.js` conserva il callback `onScan` anche dopo cambio camera, cosi' la scansione barcode continua ad aprire la scheda/ricerca prevista.
- 2026-06-28 fix barcode informazioni prodotti:
  - nella pagina informazioni articoli la scansione barcode apre direttamente la scheda se l'articolo e' univoco;
  - se il barcode corrisponde a piu' varianti/annate, viene mostrata una modale di scelta prima di aprire la scheda;
  - `scanner.js` ora emette anche eventi `input`/`change` dopo la lettura e usa il callback attivo come fallback, evitando che il valore venga solo scritto nel campo senza attivare la ricerca.
- 2026-06-28 sostituzione colore primary/info:
  - sostituite le classi Bootstrap visuali `primary` con `info` in template e JS/CSS generato dinamicamente: bottoni, outline, badge, card border/header e testi;
  - sostituiti i blu hardcoded `#0d6efd` con `#0dcaf0` dove usati come accento grafico;
  - lasciati invariati i riferimenti logici `primary` legati a dati/funzioni (`is_primary`, immagine default, variabili interne);
  - verifiche: `node --check` su tutti i JS modificati, `python -m py_compile routes/settings.py`, `git diff --check`.
- 2026-06-28 restyling login:
  - `templates/login.html` usa una card dedicata con sfondo chiaro, labels scure, input leggibili, bottone `btn-info` e link ordinati;
  - aggiunti breakpoint mobile/touch e profilo touch largo S25 per scalare titolo, campi, checkbox, bottone e link;
  - verifica render `/auth/login` 200 con `login-card` e `btn-info`, `git diff --check`.
- 2026-06-28 ritocco login/drawer anonimo:
  - la riga `Accedi` nel drawer mobile anonimo ora e' centrata e scalata come il footer profilo autenticato;
  - login card riportata sul look LDApp marrone/bianco con link chiari e hover `info`, mantenendo input leggibili e bottone `btn-info`.
- 2026-06-28 restyling registrazione:
  - `templates/register.html` usa una card coerente con login: marrone semitrasparente, testo bianco, input chiari, bottone `btn-info`;
  - layout a griglia due colonne su desktop e singola colonna su mobile/touch, con profilo S25 scalato per campi, select, bottone e link;
  - aggiunti autocomplete semanticamente corretti e link di ritorno al login;
  - verifica render `/auth/register` 200 con `register-card` e `btn-info`, `git diff --check`.
- 2026-06-28 restyling password dimenticata:
  - `templates/forgot_password.html` usa card coerente con login/registrazione: marrone semitrasparente, testo bianco, input chiaro, bottone `btn-info`;
  - aggiunti breakpoint mobile/touch e profilo touch largo S25 per titolo, testo, input, bottone e link;
  - verifica render `/auth/forgot-password` 200 con `forgot-card` e `btn-info`, `git diff --check`.
- 2026-06-29 restyling scheda articolo:
  - `templates/scheda_articolo.html` allinea la scheda articolo al look LDApp: contenitore marrone semitrasparente, card interne scure, testi bianchi e accenti `info`;
  - metadati, barcode, badge piattaforme, slot immagini, upload e scheda tecnica hanno ora superfici coerenti e leggibili;
  - rimossa una doppia graffa CSS residua a fine blocco responsive;
  - verifica render `/search/scheda_articolo/<codice>` 200 e `git diff --check`.
- 2026-06-29 fix scelta varianti da scanner:
  - nella pagina informazioni articolo la modale `barcode-choices-modal` viene forzata sopra scanner/backdrop con z-index dedicato;
  - `scanner.js` spegne e nasconde l'overlay camera prima di eseguire la callback di scansione, evitando che la scelta varianti resti in secondo piano;
  - `scanner.js` e' versionato nella pagina con suffisso `barcode-choice1`;
  - verifiche: `node --check static/js/scanner.js`, render `/search/ricerca_x_descrizione` 200 e `git diff --check`.
- 2026-06-29 fix definitivo scelta varianti scanner:
  - applicato il pattern ricorrente documentato per le modali: `barcode-choices-modal` viene spostata in `document.body` su `DOMContentLoaded`;
  - suffisso cache scanner aggiornato a `barcode-choice2`;
  - verifica render `/search/ricerca_x_descrizione` 200 con `barcode-choice2` e `appendChild(barcodeChoicesModalEl)`.
- 2026-06-29 modale scelta varianti full screen:
  - `barcode-choices-modal` usa `modal-fullscreen` invece di dialog centrato, evitando decentramenti laterali su smartphone;
  - body scrollabile, contenuto centrato con `barcode-choices-inner` e look marrone/bianco coerente con LDApp;
  - verifica render `/search/ricerca_x_descrizione` 200 con `modal-fullscreen` e `barcode-choices-inner`.
- 2026-06-29 bozza UI mobile bacheca ordini:
  - `kiosk_overview.css` aggiunge una prima bozza coerente con LDApp: shell marrone, colonne traslucide, card ordine piu' leggibili, filtri giro orizzontali e scaling mobile/touch largo;
  - `templates/kiosk_overview.html` versiona CSS/JS con suffisso `mobile-board1`, rinomina il titolo in `Bacheca ordini` e corregge il blocco script duplicato;
  - `templates/kiosk_ordini_embed.html` rende il wrapper iframe coerente con la shell mobile;
  - verifiche: render `/kiosk` e `/kiosk/board/all` 200, `kiosk_overview.js` emesso una sola volta, graffe CSS bilanciate e `git diff --check`.
- 2026-06-29 seconda bozza mobile bacheca ordini:
  - su mobile/touch la board passa da colonne orizzontali a tab per stato (`Tutti`, stati dinamici) con liste verticali; desktop resta Kanban;
  - `kiosk_overview.js` aggiunge `currentMobileStatusFilter`, generazione tab stato, contatori e filtro mobile-only tramite classe `is-mobile-status-hidden`;
  - `kiosk_overview.css` aggiunge stile tab stato e override mobile per mostrare le colonne come sezioni verticali;
  - asset board versionati a `mobile-board2`; verifiche statiche: `node --check static/js/kiosk_overview.js`, graffe CSS bilanciate, `git diff --check`. Render `/kiosk` in test client andato in timeout durante questa verifica.
- 2026-06-30 trigger contestuale menu card bacheca:
  - rimosso l'ingombro visibile del toggle menu card, che si sovrapponeva al badge consegna;
  - il menu azioni della card si apre con click destro su desktop e long press su touch/pen, riusando il dropdown Bootstrap esistente;
  - asset board versionati a `mobile-board3`; verifiche: `node --check static/js/kiosk_overview.js`, graffe CSS bilanciate e `git diff --check`.
- 2026-06-30 scala dettaglio ordine/menu bacheca:
  - aumentati font e target touch del dettaglio ordine aperto dalla card su mobile/touch;
  - corretto stile del testo ordine applicando le regole anche a `.kiosk-pre`, usata dal markup JS;
  - aumentati font, padding e larghezza del menu contestuale aperto con long press/click destro;
  - asset board versionati a `mobile-board4`; verifiche: `node --check static/js/kiosk_overview.js`, graffe CSS bilanciate e `git diff --check`.
- 2026-07-01 bozza mobile plancia ordini:
  - `templates/route_orders/board.html` aggiunge una prima ottimizzazione mobile/touch coerente con LDApp: shell marrone, controlli piu' grandi, segmenti `info` e pannelli leggibili;
  - su smartphone le tabelle della plancia diventano righe-card verticali con etichette campo, azioni touch-friendly e sezioni cliente/lista/ordini piu' scandibili;
  - modali registro/clienti rese full-screen e scalate su mobile, con profilo touch largo per viewport tipo S25;
  - verifiche: graffe CSS bilanciate, `git diff --check`; render diretto `/route-orders/board` non confermato per redirect 302 dovuto a sessione/ruolo richiesti.
- 2026-07-01 fix overflow/scroll plancia mobile:
  - le card cliente della plancia mobile sono vincolate al 100% della larghezza del pannello, con `box-sizing` coerente e wrapping dei testi lunghi;
  - lo scroll viene ripristinato sull'area card/table responsive con overflow verticale touch e overflow orizzontale nascosto.
- 2026-07-01 plancia ordini mobile compatta:
  - su mobile le righe della plancia mostrano solo cliente e stato, con colore pieno per stato operativo e apertura dettaglio full-screen al tap;
  - il dettaglio full-screen clona le sezioni complete della riga e inoltra cambi/click ai controlli originali, mantenendo le API e i gestori esistenti;
  - su desktop resta la tabella completa, ma con bordo sinistro colorato per stato in modo piu' leggero rispetto al riempimento pieno;
  - verifiche: graffe CSS bilanciate, `node --check` dello script estratto, render template Flask con `routeBoardDetailModal`, `git diff --check`.
- 2026-07-01 ritocco plancia/bacheca ordini:
  - la card mobile della plancia usa una sola barra per cliente, con fascia laterale intensa per stato e badge stato interno;
  - il riepilogo mobile e' stato spostato dentro la prima cella della tabella per evitare markup tabellare fragile e doppie righe;
  - il menu contestuale della bacheca ordini viene spostato temporaneamente nel `body` come floating menu a posizione fissa, cosi' non viene tagliato dai box stato;
  - asset bacheca versionati a `mobile-board5`; verifiche: graffe CSS bilanciate, `node --check` su plancia estratta e `kiosk_overview.js`, `git diff --check`.
- 2026-07-01 fix scroll/menu plancia-bacheca:
  - la plancia ordini ora mantiene scroll verticale sull'area attiva e sul pannello ordini da associare, evitando che testi lunghi blocchino accesso ad associazione/clienti giro;
  - il menu contestuale della bacheca chiude il dropdown gia' aperto prima di mostrare quello nuovo;
  - su mobile/touch il menu contestuale della bacheca diventa un pannello fixed in basso, con font e righe piu' grandi;
  - asset bacheca versionati a `mobile-board6`; verifiche: graffe CSS bilanciate, `node --check` su plancia estratta e `kiosk_overview.js`, `git diff --check`.
- 2026-07-01 fix iterazione scroll/menu:
  - associazione ordini da plancia: se viene scelto un cliente fuori dal giro, il cliente viene agganciato al giro e l'ordine prende sempre la route selezionata, cosi' esce dai non associati;
  - layout plancia: rimossa la compressione flex che riduceva i clienti del giro a una riga quando il pannello non associati era lungo;
  - bacheca: apertura di un nuovo menu contestuale chiude il precedente e apre subito il nuovo; CSS floating applicato anche dopo lo spostamento nel `body`;
  - drawer mobile: i submenu principali tornano nel flusso del menu con `position: static`, evitando sovrapposizioni con le voci sotto; asset globali `mobile11`, bacheca `mobile-board7`.
- 2026-07-02 ritocco menu contestuale bacheca mobile:
  - rimosso il comportamento bottom-sheet del menu contestuale su touch: il menu resta in overlay vicino alla card madre;
  - aggiunti stile LDApp, bordo `info`, freccia di aggancio alla card, ombra piu' marcata e dimensioni touch piu' grandi per S25;
  - asset bacheca versionati a `mobile-board8`; verifiche: `node --check static/js/kiosk_overview.js`, render template bacheca, `git diff --check`.
- 2026-07-02 fix comportamento menu contestuale bacheca:
  - rimosso il ritardo apertura dopo chiusura del menu precedente: un nuovo long press/click destro apre subito il menu della nuova card;
  - aggiunta chiusura esplicita con click/tap fuori dal menu e con tasto Esc;
  - forzato reset di `transform/inset` Popper quando il menu viene spostato nel `body`, e aumentata ulteriormente la scala touch S25; asset `mobile-board9`.
- 2026-07-03 prima bozza restyling rubrica:
  - `registry_book.html` mostra le anagrafiche come righe compatte: nome/metadati visibili, dettaglio espandibile al click con dati anagrafici e contatti;
  - indice alfabetico trasformato in pulsanti che scrollano il contenitore interno della rubrica, non la pagina;
  - `registry_tools.css` allinea la rubrica al look LDApp, rende l'indice a tutta altezza visibile e scala font/target touch per mobile e S25;
  - API rubrica: senza ricerca il limite sale a 2000 record, con ricerca a 120; verifica JS inline, `py_compile routes/registry.py`, render template.
- 2026-07-03 fix rubrica modale/indice:
  - la modale associa contatti viene spostata in `document.body` prima di creare l'istanza Bootstrap, evitando problemi di focus/backdrop;
  - l'indice alfabetico usa `scrollIntoView` sulla sezione lettera, rendendo lo scroll piu' affidabile nel contenitore interno; verifiche: JS inline, render template, `git diff --check`.
- 2026-07-03 fix query rubrica:
  - l'endpoint `/registry/api/registries` non forza piu' `limit=120` quando la ricerca e' vuota: usa il limite esteso della query iniziale, cosi' l'indice alfabetico puo' coprire tutte le lettere;
  - la risposta include `count` e `limited` per distinguere lista completa e risultati filtrati; verifica: `py_compile routes/registry.py`, `git diff --check`.
- 2026-07-06 policy LD Selection:
  - home: pulsante LD Selection disabilitato per utenti non autenticati/guest, abilitato da `customer` in su;
  - `/ld-selection`: customer vede Standard senza share/copia, customer_horeca e staff+ vedono Horeca, staff+ puo' condividere/copiare Standard e Horeca, admin+ anche Top;
  - versione aperta scelta automaticamente senza conferme; asset globali versionati a `mobile12`; verifiche con utenti locali customer/staff/admin e home anonima, `py_compile routes/documents.py`, `git diff --check`.
- 2026-07-06 viewer LD Selection:
  - sostituito iframe PDF con viewer interno PDF.js: canvas a pagina intera, navigazione pagina precedente/successiva, input pagina e zoom +/-;
  - il pulsante `Apri PDF` resta visibile solo da staff in su per apertura esterna nell'app associata;
  - corretti i nomi file PDF secondo case reale (`LD_Selection_Pro.pdf`, `LD_Selection_Top.pdf`); verifiche customer/staff/admin con test client.
- 2026-07-06 bozza modulo eventi:
  - aggiunto modello `Event`, migrazione `7a8b9c0d1e2f_add_events.py`, blueprint `/events` e pulsante `Eventi` in homepage visibile a tutti;
  - `/events/` mostra i prossimi eventi pubblicati; da `office` in su compare gestione con inserimento, modifica, pubblicazione/nascondimento ed eliminazione;
  - UI coerente con LDApp e scalata per mobile/S25 tramite `static/css/style.css`;
  - migrazione applicata in locale; verifiche: `py_compile`, render home, render eventi anonimo senza form, render eventi office+ con form, `git diff --check`.
- 2026-07-06 bozza ordini clienti Horeca:
  - aggiunto modulo `/customer-orders`: i clienti `customer_horeca` e staff+ vedono `Fai un ordine` in home; staff+ vede anche `Ordini Horeca`;
  - ordine cliente supporta testo, foto da camera, allegati, registrazione vocale browser e scelta consegna da opzioni configurabili;
  - aggiunti `CustomerOrderDeliveryOption`, `CustomerOrder`, `CustomerOrderRevision` e collegamento `User.customer_registry_id` verso anagrafica cliente;
  - aggiunta pagina impostazioni `/settings/customer-order-options` per opzioni consegna e associazione account-anagrafica;
  - le modifiche ordine vengono registrate come `addition` o `replacement`; lo staff vede gli ordini ricevuti in `/customer-orders/manage`;
  - migrazione `8b9c0d1e2f3a_add_customer_orders.py` applicata in locale con opzioni iniziali (`prossimo giro`, `prima possibile`, `urgente`, `data consegna`, `entro giorno`);
  - limite consapevole della bozza: gli ordini sono salvati e consultabili, ma non vengono ancora pubblicati automaticamente su Slack/plancia;
  - verifiche: `py_compile`, `flask db upgrade`, render staff di `/customer-orders/manage` e `/settings/customer-order-options`, render home staff, `git diff --check`.
- 2026-07-06 fix upload ordini Horeca:
  - aggiunto limite upload applicativo configurabile con `MAX_UPLOAD_MB` (default 64 MB) e pagina 413 dedicata per `/customer-orders`;
  - la form ordine ora mostra riepilogo allegati prima dell'invio: tipo, nome file e dimensione totale, includendo il vocale registrato;
  - i metadati allegati salvati distinguono `image`, `file` e `audio`, con `size_label` visibile nello storico cliente e nella vista staff;
  - verifica salvataggio in request context: foto, PDF e audio vengono riconosciuti e salvati come tre allegati distinti; `py_compile`, `git diff --check`.
- 2026-07-06 compressione allegati ordini Horeca:
  - le foto scattate/caricate nella pagina ordine vengono compresse lato browser: ridimensionamento max 1600px e conversione JPEG qualita' 0.72 se il risultato e' piu' leggero dell'originale;
  - i vocali usano `MediaRecorder` con codec Opus/WebM o OGG quando disponibile e bitrate audio 24 kbps;
  - il riepilogo allegati viene aggiornato dopo la compressione, cosi' il cliente vede il peso effettivamente inviato; verifica `git diff --check`.
- 2026-07-06 fix ordine Horeca solo testo:
  - corretto 500 quando `Data consegna` resta su `Nessuna preferenza`: `delivery_option_id=""` viene normalizzato a `None` prima della query su colonna integer;
  - applicata la stessa normalizzazione alle revisioni ordine;
  - verifica reale con POST solo testo: risposta 302, ordine creato e poi rimosso dal DB test; `py_compile`, `git diff --check`.
- 2026-07-06 fix 413 foto ordine Horeca:
  - la compressione foto lato browser viene ora attesa al submit: il form mostra `Preparo allegati` e invia solo dopo il ridimensionamento;
  - abbassato il profilo foto a max 1200px e JPEG qualita' 0.55 per ridurre il rischio di blocco proxy/app;
  - gli ordini ricevuti sono consultabili dallo staff in home con `Ordini Horeca` o direttamente da `/customer-orders/manage`; verifica `git diff --check`.
- 2026-07-06 allegati su modifica ordine Horeca:
  - anche le revisioni di un ordine gia' inviato ora hanno foto, file e vocale, con lo stesso riepilogo allegati del primo invio;
  - la compressione foto viene applicata a tutti gli input `photos`, incluse le modifiche ordine, e il submit attende la compressione della form corrente;
  - verifica script inline con `node --check`, `git diff --check`.
- 2026-07-06 fix submit vocale ordini Horeca:
  - corretto blocco su `Preparo allegati`: il submit non usa piu' `requestSubmit()` ricorsivo, ma attende preparazione allegati e poi invia direttamente la form;
  - se il vocale e' ancora in registrazione al submit, viene fermato e finalizzato prima dell'invio;
  - verifica script inline con `node --check`, `git diff --check`.
- 2026-07-07 home ordini Horeca:
  - il pulsante `Fai un ordine` in home e' ora visibile solo agli utenti con ruolo `customer_horeca`;
  - gli utenti aziendali mantengono `Inserisci ordine` e `Ordini Horeca`;
  - verifica render home staff: `Fai un ordine` assente, `Ordini Horeca` e `Inserisci ordine` presenti.
- 2026-07-07 utenti mobile azioni:
  - nella modale dettaglio utente sono stati aggiunti i pulsanti azione: ruolo, autorizzazioni, reset password, elimina;
  - sulla riga utente la pressione lunga touch e il click destro aprono una action sheet con le stesse azioni;
  - il tap normale continua ad aprire il dettaglio utente;
  - verifiche: script inline `node --check`, render `/settings/users` con admin/dev 200 e markup azioni presente, `git diff --check`.
- 2026-07-07 impostazioni office e split Horeca:
  - dashboard `/settings/` accessibile da `office` in su e filtra i tile per soglia: office vede Utenti, Banche, Circuiti Carte, Dispositivi POS, Email, Conflitti import, Opzioni consegna Horeca, Associazione Utente-Cliente;
  - i tile sensibili Database, Chiavi API, Ruoli e Autorizzazioni, Gestione menu restano dev/admin tecnico secondo soglie esistenti;
  - abbassate a `office+` le route operative richieste: utenti, banche, circuiti carte, dispositivi POS, email, conflitti import e ordini clienti Horeca;
  - separata `/settings/customer-order-options` dalle associazioni: ora gestisce solo le opzioni consegna;
  - aggiunta `/settings/customer-order-links` per collegare account utente ad anagrafica cliente, con layout a card responsive per smartphone;
  - verifiche: `py_compile routes/settings.py`, render office+ di `/settings/`, `/settings/customer-order-options`, `/settings/customer-order-links`, `/settings/users`, `/settings/email`, `/settings/import_conflicts`; `git diff --check`.
- 2026-07-07 locandina eventi:
  - aggiunto `Event.poster_path` e migrazione `9c0d1e2f3a4b_add_event_poster.py`;
  - i form evento supportano upload locandina JPG/PNG/WebP con salvataggio in `static/uploads/events`;
  - la locandina viene mostrata nelle card pubbliche evento e nella gestione office, dove puo' essere sostituita o rimossa;
  - migrazione applicata in locale; verifica upload test con evento creato e rimosso subito, `py_compile`, `git diff --check`.
- 2026-07-07 locandina eventi PDF:
  - le locandine evento accettano ora anche PDF (`accept="image/*,.pdf"` e validazione backend `.pdf`/`application/pdf`);
  - i PDF vengono mostrati come riquadro/link `Apri locandina PDF`, mentre le immagini restano in anteprima;
  - i PDF selezionati nei form evento vengono convertiti lato browser nella prima pagina JPEG leggera prima dell'invio, con lato massimo 1600px e qualita' 0.72;
  - portato il controllo client-side a 30 MB sul file finale per gestire locandine PDF intorno ai 20/25 MB senza 413 quando la conversione riesce;
  - la pagina 413 dedicata viene usata anche per `/events`;
  - verifica upload PDF test con evento creato e rimosso subito, `py_compile`, script inline `node --check`, `git diff --check`.
- 2026-07-07 agenda mobile prima bozza:
  - aggiunta barra mobile sticky in `templates/agenda.html` per saltare a Giorno, Totali, Movimenti e Assegni;
  - `static/css/agenda.css` ora contiene breakpoint smartphone dedicato: pagina scrollabile, colonne riordinate in flusso, KPI piu' leggibili, righe movimento con target touch piu' grandi, calendario adattato, modali agenda full-screen e menu contestuale ingrandito;
  - aggiunto cache-buster `agenda.css?...-mobile1`;
  - verifiche: render diretto `agenda.html` in Flask context, `git diff --check`.
- 2026-07-07 agenda mobile dashboard:
  - sostituita la bozza mobile a pagina lunga con dashboard compatta: barra azioni KPI/Calendario/Assegni/Fiscale-Full, testata giornata e 4 tile quadrante con soli totali;
  - i tile Incassi, Spese, Movimenti di cassa e POS aprono il rispettivo quadrante in pannello full-screen scrollabile, riusando le liste e le azioni esistenti;
  - KPI, calendario e assegni vengono spostati temporaneamente nello stesso pannello mobile e poi ripristinati alla chiusura;
  - il pulsante Fiscale/Full in barra usa il toggle vault esistente e aggiorna la label in base a `priVaultUnlocked`;
  - cache-buster agenda aggiornato a `mobile2`; verifiche: `node --check static/js/agenda.js`, render diretto `agenda.html`, `git diff --check`.
- 2026-07-07 fix switch fiscale/full agenda:
  - rimosso il pulsante Fiscale/Full dalla barra mobile: lo switch resta sul click della barra giornata `#agendaDayHeader`;
  - confermato che lo sblocco deve usare la password hardcoded `TEST123`, senza prompt, per coerenza con il meccanismo operativo esistente;
  - cache-buster agenda aggiornato a `mobile3`.
- 2026-07-08 fix agenda mobile e drawer:
  - corretto `bindAgendaMobileShell()`: i tasti KPI, Calendario e Assegni aprono ora pannelli distinti invece di ricadere sempre su calendario/assegni;
  - allineato il breakpoint agenda mobile a `(max-width: 820px), (hover: none) and (pointer: coarse)` per Samsung/PWA con viewport ampia;
  - i tile dei quattro quadranti in mobile sono ora in colonna singola;
  - ripristinato `unlockPrivateVault()` senza prompt e con password hardcoded `TEST123`;
  - migliorato il drawer mobile: scroll sul menu principale e sottomenu annidati forzati nel flusso verticale;
  - cache-buster agenda aggiornato a `mobile4`.
- 2026-07-08 affinamento agenda/drawer S25:
  - il drawer mobile non applica piu' stili inline ai dropdown: i sottomenu annidati restano nel flusso verticale sotto il padre, leggermente indentati;
  - aggiunte regole specifiche per `li.dropdown-item.dropdown` e dropdown annidati nel drawer;
  - i tile agenda mobile hanno ora larghezza contenuta nel viewport, padding coerente e colonna singola senza tagli laterali;
  - aggiunto layer touch/coarse per S25 con font e target piu' grandi;
  - cache-buster agenda aggiornato a `mobile5`.
- 2026-07-08 home/agenda S25 tuning:
  - reso esplicito lo scroll verticale di `main.app-content` su mobile/touch e rimossa l'altezza piena forzata dalla home;
  - aumentati font, pulsanti e spaziature home nel layer S25;
  - aumentato padding laterale agenda S25 a 42px per lasciare sfondo visibile e ingranditi ulteriormente tile, font e target touch;
  - cache-buster agenda aggiornato a `mobile6`.
- 2026-07-09 agenda S25 refine:
  - ingranditi titolo agenda, stato `OPEN/CLOSED`, pulsante spicci e relative icone;
  - ingrandite le icone della barra KPI/Calendario/Assegni rispetto ai pulsanti;
  - rimossa la banda bianca dei tile quadrante usando card trasparenti e header colorati pieni;
  - padding laterale S25 agenda aumentato a 54px;
  - cache-buster agenda aggiornato a `mobile7`.
- 2026-07-09 fix agenda mobile actions:
  - corretto definitivamente `bindAgendaMobileShell()`: rimossa chiamata assegni fuori ramo, ora i tre pulsanti usano una mappa esplicita azione -> pannello;
  - reso piu' robusto il click su `#agendaDayHeader` per toggle fiscale/full, ignorando solo i bottoni report interni;
  - confermato sblocco full senza prompt con password hardcoded `TEST123`.
- 2026-07-09 fix cache/sblocco agenda:
  - aggiunto cache-buster a `static/js/agenda.js` (`mobile-actions2`) per evitare codice JS stale in PWA;
  - `unlockPrivateVault()` ora segnala errore se `/api/private/unlock` risponde senza `vault.unlocked === true` o se dopo il refresh lo stato full non risulta attivo.
- 2026-07-09 fix vault locale:
  - reso il controllo vault compatibile con ambiente locale/Windows o path configurati via `PRIVATE_VAULT_MOUNT_ROOT` / `PRIVATE_VAULT_DIR`: in questi casi non dipende piu' solo da `/dev/disk/by-uuid` e `os.path.ismount`;
  - rimosso dal frontend il messaggio tecnico sul mancato mount: `unlockPrivateVault()` torna al comportamento silenzioso precedente, ma usa il backend corretto;
  - cache-buster `agenda.js` aggiornato a `mobile-actions3`.
- 2026-07-09 fix default vault Windows:
  - su Windows senza env vault esplicite, `_vault_config()` usa ora `instance/private_vault` invece del default Linux `/mnt/archive/runtime`;
  - in locale Windows `_vault_device_present()` e `_vault_mount_ready()` non bloccano piu' lo sblocco prima della creazione della directory vault;
  - verifica locale helper: `device_present=True`, `mount_ready=True`, path `instance/private_vault`.
- 2026-07-09 bozza Ordini fornitori:
  - aggiunto modulo `/supplier-orders/` accessibile da office in su (`weight >= 40`) e registrato nel menu come `Ordini fornitori`;
  - modelli `SupplierOrderGroup` e `SupplierOrderGroupItem` per creare gruppi fornitore e associare articoli, con relazione molti-a-molti tramite tabella item;
  - UI iniziale per creare/modificare gruppi, cercare articoli, aggiungerli/rimuoverli e vedere la vista acquisto con giacenze;
  - la vista acquisto espande le varianti per codice base solo su suffisso annata a 4 cifre (`19xx`/`20xx`) o codice base esplicito, evitando falsi positivi su codici tecnici con trattini;
  - migrazione `a0b1c2d3e4f5_add_supplier_orders.py` applicata in locale; verifiche: `py_compile`, `node --check`, render `/supplier-orders/` 200, API ricerca articoli 200.
- 2026-07-09 Ordini fornitori refine ricerca/groupage:
  - ricerca articoli ora usa descrizione composta `descrizione - descrizione_aggiuntiva` e cerca anche in `descrizione_aggiuntiva`;
  - vista acquisto aggregata per groupage/codice base: mostra descrizione senza annata e giacenza totale sommata sulle varianti;
  - clic sul groupage apre il dettaglio varianti con codice, descrizione completa e giacenza singola;
  - verifiche: `py_compile routes/supplier_orders.py`, `node --check static/js/supplier_orders.js`, render `/supplier-orders/` 200, API ricerca 200.
- 2026-07-10 Ordini fornitori UI semplificata:
  - pagina principale ridotta a pulsante `Definisci Gruppo` ed elenco gruppi esistenti;
  - definizione/modifica gruppo e associazione articoli spostate in modale dedicata;
  - click su un gruppo apre la modale giacenze aggregate, con dettaglio varianti espandibile;
  - aggiunta ricerca silent sull'elenco gruppi: con il riquadro gruppi selezionato, digitando lettere viene evidenziato il primo match e Invio apre il gruppo;
  - verifiche: `py_compile routes/supplier_orders.py`, `node --check static/js/supplier_orders.js`, render `/supplier-orders/` 200.
- 2026-07-10 fix modali Ordini fornitori:
  - applicato pattern ricorrente documentato: tutte le `.supplier-orders-modal` vengono spostate in `document.body` all'inizializzazione JS;
  - aggiunta classe body `supplier-orders-modal-open` e z-index dedicato per dialog/backdrop, evitando modale visibile ma non interattiva in secondo piano;
  - reset ricerca articoli e pulsanti submit su chiusura modale;
  - cache-buster asset fornitori aggiornato a `draft4`; verifiche: `node --check static/js/supplier_orders.js`, render `/supplier-orders/` 200.
- 2026-07-10 eventi multi-giorno/locandine/link pubblico:
  - gli eventi pubblicati vengono ora renderizzati come occorrenze giornaliere: un evento dal 11 al 12 luglio appare sia nell'11 sia nel 12;
  - aggiunto modello `EventPoster` e migration `b1c2d3e4f5a6_add_event_posters.py` con backfill da `events.poster_path`;
  - i form evento accettano piu' locandine, immagini o PDF convertiti lato browser, e la pagina pubblica le mostra in carosello;
  - aggiunto link pubblico `/events/public`, senza strumenti di gestione, per condivisione esterna/social;
  - corretto filtro prossimi eventi: gli eventi senza data fine restano visibili nel giorno dell'evento ma non per sempre;
  - verifiche: `py_compile`, `flask db upgrade`, render `/events/` 200, render `/events/public` 200, helper multi-giorno con 2 occorrenze.
- 2026-07-10 eventi split consultazione/gestione:
  - `/events/` mostra solo la pagina eventi pubblica; se l'utente ha ruolo office+ compare il pulsante `Gestisci eventi`;
  - aggiunta pagina `/events/manage` per inserimento/modifica eventi e consultazione del link pubblico;
  - aggiunto endpoint dedicato `POST /events/<id>/posters` e form `Scegli file` + `Carica` per aggiungere una o piu' locandine a un evento gia' salvato senza ripubblicare o risalvare i dati evento;
  - lo script locandine/carousel e conversione PDF e' condiviso in `templates/events/poster_script.html`;
  - verifiche: `py_compile`, render `/events/` 200, `/events/public` 200, `/events/manage` 200 con sessione test.
- 2026-07-10 QR app in homepage:
  - aggiunto tile `QR App` visibile a tutti in homepage;
  - il tile apre una modale con QR code per `https://ldapp.ldenoteca.it`, link cliccabile e pulsante `Copia link`;
  - la modale viene spostata in `document.body` all'avvio per evitare problemi di focus/z-index ricorrenti;
  - verifica: render home 200 e presenza markup QR anche per utente anonimo.
- 2026-07-10 fix QR app homepage:
  - sostituito QR remoto `api.qrserver.com` con asset locale `static/img/ldapp_qr.png`, evitando blocchi rete/PWA o mancato caricamento esterno;
  - aggiunto reset CSS su `.quick-action` per rendere coerente il tile `button` con i tile `a`;
  - verifiche: home punta al QR locale, nessun riferimento remoto residuo, asset `/static/img/ldapp_qr.png` servito 200 come `image/png`.
- 2026-07-10 QR app homepage dimensioni:
  - aumentata dimensione dichiarata del QR a 520px e larghezza CSS fino a 520px/92vw;
  - aggiunte regole touch/S25 per modale piu' ampia e QR fino a 760px compatibile con viewport;
  - verifica: render home con asset QR locale e nuova dimensione.
- 2026-07-10 QR app modale tema/touch:
  - modale QR uniformata al tema app con sfondo marrone scuro, testo chiaro e link azzurro info;
  - aggiunta microcopy `Inquadra il codice per aprire LDApp`;
  - ingranditi `btn-close`, pulsanti footer e font; nel layer touch/S25 i pulsanti diventano target da 96px con layout a due colonne;
  - verifica render home con contenuto modale aggiornato.
- 2026-07-10 bozza social eventi:
  - aggiunte categorie `Facebook` e `Instagram` nel tile `Chiavi API/Accounts`, con placeholder Meta App, Page ID, token, Instagram Business Account ID e flag auto-pubblicazione eventi;
  - aggiunto modello `SocialEventPost` e migration `c2d3e4f5a6b7_add_social_event_posts.py` per salvare bozze/stati dei post social eventi;
  - aggiunto servizio `tools/social_events.py` per generare periodi `Eventi della settimana` e `Questo weekend`, selezionare eventi pubblicati nel periodo e creare caption con link pubblico;
  - in `/events/manage` aggiunta sezione `Post social eventi` con generazione bozza e copia testo;
  - aggiunti task Celery `create_weekly_events_social_post_task` e `create_weekend_events_social_post_task`, schedulati lunedi' e venerdi' alle 09:00; per ora creano bozze/stato `config_missing/ready`, senza chiamate API Meta;
  - verifiche: migration applicata, `py_compile`, render `/events/manage` 200, render `/settings/api-keys` con Facebook/Instagram, POST bozza social 302 con caption contenente `/events/public` e rimozione bozza test.
- 2026-07-10 social eventi brand/media:
  - caption social aggiornata con header `LD Enoteca` e footer `LDApp: http://ldapp.ldenoteca.it`;
  - payload media aggiornato con logo aziendale `images/loghi_azienda/logo-ldenoteca-bianco.png` in posizione header;
  - `Eventi della settimana` resta formato `text_list`, mentre `Questo weekend` prepara formato `carousel` con locandine immagine degli eventi del periodo, escludendo PDF;
  - la gestione eventi mostra preview del logo, formato previsto e miniature delle locandine carousel quando la bozza contiene payload media;
  - verifiche: `py_compile tools/social_events.py`, generazione payload weekend con header/footer, formato carousel e locandine candidate; render con bozza temporanea non ripetuto per timeout DB remoto.
- 2026-07-11 anteprima social eventi:
  - in `/events/manage` ogni bozza social mostra anteprima in due colonne: card stile Facebook e card stile Instagram;
  - Facebook mostra avatar/logo LD Enoteca, caption completa e box link pubblico eventi;
  - Instagram mostra carousel quadrato se il payload e' `carousel`, altrimenti card grafica testuale con logo e periodo;
  - aggiunti stili responsive/touch per anteprime grandi e leggibili su smartphone;
  - verifiche: render `/events/manage` 200 e presenza classi anteprima Facebook/Instagram.
- 2026-07-11 anteprima social eventi refine:
  - anteprime Facebook/Instagram aggiornate con barra header nera e logo LD Enoteca grande;
  - sfondo preview portato al marrone app;
  - link app `http://ldapp.ldenoteca.it` reso elemento cliccabile nell'anteprima;
  - payload carousel weekend ora usa una sola locandina per evento anche se l'evento ne ha piu' di una;
  - slide carousel arricchite con badge data in stile calendario (mese/giorno);
  - verifiche: `py_compile tools/social_events.py`, payload weekend con una slide per evento e date calendario valorizzate.
- 2026-07-11 correzione formato post weekend:
  - caption `weekend` cambiata in `In programma questo weekend`, senza riga date e senza header testuale `LD Enoteca`;
  - rimosse dalla caption le righe `Tutti gli eventi:` e `LDApp:`;
  - footer anteprima/post impostato a `Tutti gli eventi e le info sulla nostra app nella sezione eventi` con CTA cliccabile `LDApp` verso `https://ldapp.ldenoteca.it`;
  - anche l'anteprima Facebook usa il carousel locandine per il post weekend, con fallback testuale per eventi senza locandina;
  - preview locandine ora preferisce `poster_path` locale rispetto a URL assoluti salvati nel payload, evitando immagini non caricate dopo deploy;
  - verifiche: `py_compile`, caption weekend senza righe ridondanti, payload con una slide per evento, render `/events/manage` 200.
- 2026-07-11 eliminazione bozze social:
  - aggiunta route `POST /events/social-posts/<id>/delete` protetta office+;
  - in `/events/manage` ogni bozza social ha pulsante `Elimina bozza` con conferma browser;
  - verifiche: `py_compile routes/events.py`, render `/events/manage` 200 con form delete presente.
- 2026-07-11 grafica post eventi settimana:
  - payload `Eventi della settimana` cambiato da `text_list` a `week_card`, mantenendo stessa anteprima per Facebook e Instagram;
  - card settimana con header nero/logo, sfondo marrone app, titolo `Eventi della settimana`, sottotitolo date periodo e corpo con righe evento;
  - ogni riga mostra data in stile calendario, titolo, data/luogo e miniatura locandina se presente;
  - non viene ripetuto il logo dentro la grafica, resta solo nella testata;
  - footer/CTA LDApp condiviso con le altre anteprime;
  - verifiche: `py_compile`, payload settimana `week_card` con 4 eventi/4 miniature, render anteprima con bozza temporanea e rimozione immediata.
- 2026-07-11 allineamento anteprime settimana:
  - anteprima Facebook allineata a quella Instagram: entrambe usano la stessa `events-week-card-preview`;
  - rimosso testo/caption ridondante sotto la grafica nelle anteprime;
  - rimossa sfumatura dalle aree grafiche social, sostituita da marrone pieno app;
  - date multi-giorno nei badge calendario mostrate come intervallo, es. `JUL` e `11 - 12`;
  - verifiche: `py_compile`, test calendario multi-giorno, bozza settimana temporanea con due card preview e nessuna caption visibile, poi rimossa.
- 2026-07-11 eventi/admin split e registrazione esercente:
  - gli eventi ora distinguono data obbligatoria e orario opzionale: aggiunti flag `starts_time_known` e `ends_time_known`, migration `d3e4f5a6b7c8_event_time_flags_and_role_requests.py`;
  - nei form gestione eventi l'inizio/fine sono separati in data e ora opzionale; la pagina pubblica mostra l'orario solo se indicato;
  - separata la sezione social in `/events/social-posts`, raggiungibile dal tasto `Post social` accanto a `Gestisci eventi`; `/events/manage` resta dedicata alla gestione eventi;
  - aggiunto modello `RoleActivationRequest` e checkbox `Esercente` in registrazione, che crea una richiesta pendente per ruolo `customer_horeca`;
  - verifiche: migration applicata fino a `d3e4f5a6b7c8`, `py_compile`, render `/events/`, `/auth/login`, `/auth/register`, `events/manage.html` e `events/social_posts.html`.
- 2026-07-12 contattaci:
  - aggiunto pulsante `Contattaci` nel gruppo utente della navbar/drawer, posizionato prima del menu profilo/accesso;
  - aggiunta modale globale con oggetto predefinito, email risposta modificabile/precompilata per utenti autenticati, campo `Altro` condizionale e messaggio obbligatorio;
  - aggiunta route `POST /auth/contact` che invia email a `assistenza.ldapp@ldenoteca.it`, usando `reply_to` con l'email indicata dall'utente;
  - verifiche: `py_compile routes/auth.py`, render navbar con modale, POST test con `mail.send` simulato e oggetto `altro - ...`.
- 2026-07-12 fix contattaci drawer:
  - il click su `Contattaci` chiude preventivamente il drawer mobile e rimuove `mobile-menu-open`;
  - alzato lo z-index della modale `ld-contact-modal` e del backdrop sopra i vecchi layer del drawer;
  - verifica: render navbar con trigger `#ldContactModal`.
- 2026-07-12 registrazione esercente mail:
  - quando in registrazione viene spuntato `Esercente`, oltre alla richiesta `RoleActivationRequest` viene inviata una mail a `assistenza.ldapp@ldenoteca.it`;
  - oggetto email `attivazione cliente horeca`, `reply_to` impostato sull'email dell'utente e corpo con dati anagrafici/contatto utili per rispondere ad attivazione completata;
  - label e placeholder del campo città cambiati in `Citta di residenza`;
  - verifiche: `py_compile`, render `/auth/register`, POST registrazione test con `mail.send` simulato, richiesta creata e record test ripuliti.
- 2026-07-12 ticket assistenza/admin:
  - aggiunti modelli `SupportTicket`, `SupportTicketMessage`, `SupportTicketAttachment` e migration `e4f5a6b7c8d9_add_support_tickets.py`;
  - `Contattaci` ora crea un ticket `support`, salva primo messaggio e allegati, poi invia notifica da `assistenza.ldapp@ldenoteca.it`;
  - la registrazione con `Esercente` crea anche ticket `horeca_activation` collegato a `RoleActivationRequest`;
  - aggiunte pagine impostazioni `Assistenza LDApp` (developer, peso 900) e `Attivazioni Horeca` (office+, peso 40), con dettaglio ticket, risposta email, allegati e cambio stato;
  - l'attivazione Horeca associa utente a `BusinessRegistry`, chiude ruolo `customer`, aggiunge `customer_horeca`, marca ticket/richiesta approvati e invia email al cliente;
  - aggiunto badge ruolo sotto il profilo: `visitatore` per anonimi, ruolo attivo massimo per utenti autenticati;
  - verifiche: `py_compile`, `flask db upgrade` a `e4f5a6b7c8d9`, render liste admin, POST `Contattaci` e registrazione esercente con `mail.send` simulato e cleanup dati test.
- 2026-07-12 rifiniture notifiche/menu/assistenza:
  - task-status in-app centrato nella pagina e non piu' ancorato a tutta la larghezza fuori schermo; durante drawer aperto segue lo shift senza uscire dal viewport;
  - invii email assistenza/reset uniformati tramite connessione esplicita `mail.connect()`, evitando l'errore `please run connect() first`;
  - nuova migration dati `f5a6b7c8d9e0_reorganize_customer_service_menus.py`: nasconde root `Impostazioni`, sposta i figli sotto `Strumenti`, crea root `Servizio clienti` con `Attivazioni Horeca` e `Assistenza LDApp`;
  - rimossi i tile Assistenza/Attivazioni dalla dashboard Impostazioni: ora si raggiungono dal menu;
  - logo navbar arricchito con hint visivo `Home` e title/aria-label `Torna alla home`;
  - gestione menu: modale spostata/focalizzata correttamente in apertura e drag/drop limitato al primo livello root per ridurre l'ingombro visivo dello spostamento;
  - verifiche: `py_compile`, `flask db upgrade` a `f5a6b7c8d9e0`, lettura menu DB, render navbar/menus/settings, POST Contattaci con `_send_mail` simulato e cleanup.
- 2026-07-12 fix flash e invio assistenza:
  - i flash globali `#flash-message` vengono centrati nella pagina con override `!important`, cosi' vincono anche sugli stili locali delle pagine impostazioni e non restano tagliati a sinistra;
  - `_send_mail()` reinizializza Flask-Mail con `current_app.config` prima di inviare, necessario per rispettare i parametri email aggiornati runtime da preferenze/impostazioni;
  - verifiche: `_send_mail()` con `MAIL_SUPPRESS_SEND=True` non apre connessioni SMTP; POST `/auth/contact` crea il ticket e mostra `Richiesta inviata correttamente`, poi cleanup ticket test; `py_compile routes/auth.py routes/settings.py`.
- 2026-07-12 fix mittente mail assistenza:
  - reset password usa il mittente SMTP predefinito, mentre contattaci/assistenza forzavano `assistenza.ldapp@ldenoteca.it` come `sender`;
  - aggiunto `_mail_sender()` per spedire le mail assistenza con `MAIL_DEFAULT_SENDER`/`MAIL_USERNAME`, mantenendo `assistenza.ldapp@ldenoteca.it` come destinatario o `reply_to` dove necessario;
  - verifiche: nessun `sender=ASSISTANCE_EMAIL` residuo, `py_compile`, POST `/auth/contact` con invio soppresso crea ticket e flash success.
- 2026-07-12 account mail assistenza separato:
  - introdotta configurazione SMTP dedicata `ASSISTANCE_MAIL_*` per usare `assistenza.ldapp@ldenoteca.it` come vero account mittente delle comunicazioni assistenza;
  - `MAIL_*` resta riservato alle email applicative come reset password, mentre contattaci, risposte ticket e attivazioni Horeca usano `send_assistance_mail()`;
  - pagina Email estesa con campi `ASSISTANCE_MAIL_SERVER/PORT/USE_TLS/USE_SSL/USERNAME/PASSWORD/DEFAULT_SENDER`;
  - verifiche: `py_compile`, POST `/auth/contact` con invio soppresso e account assistenza configurato crea ticket e flash success.
- 2026-07-13 account email DB-driven:
  - aggiunto modello `EmailAccount` e migration `0a1b2c3d4e5f_add_email_accounts.py`, applicata al DB;
  - password SMTP salvate cifrate con `EncryptedString`;
  - `/settings/email` mostra account codificati invece dei singoli parametri sparsi;
  - codici di sistema: `general` per reset password/notifiche applicative e `assistance` per ticket/attivazioni Horeca;
  - mantenuto fallback su `MAIL_*` e `ASSISTANCE_MAIL_*` finche' i due account non vengono salvati dal pannello;
  - aggiunta modale unica per creazione/modifica con nome, codice, server, porta, TLS/SSL, username, password, mittente e stato attivo;
  - account personalizzati eliminabili; account di sistema disattivabili ma non eliminabili;
  - servizio `send_account_mail(code, message)` disponibile per collegare nuovi account a future funzioni applicative;
  - fix modale in secondo piano: append al `body` prima dell'istanza Bootstrap, z-index dedicato per dialog/backdrop e reset submit su apertura/chiusura;
  - verifiche: `py_compile`, `git diff --check`, migrazione DB fino a `0a1b2c3d4e5f`, GET `/settings/email` 200, creazione/cifratura/rimozione account temporaneo, render account legacy e `node --check` dello script renderizzato.
- 2026-07-13 predisposizione risposte email ticket - step 1:
  - esteso `EmailAccount` con configurazione IMAP completa: server, porta, TLS/SSL, username, password cifrata, cartella e abilitazione;
  - aggiornata la modale `/settings/email` per creare/modificare nello stesso account sia SMTP sia posta in entrata;
  - aggiunto `SupportTicket.public_token` non prevedibile per il futuro accesso sicuro ai ticket anonimi; i ticket esistenti sono stati backfillati;
  - aggiunti a `SupportTicketMessage` i campi `source`, `external_message_id` univoco e `in_reply_to` per correlazione RFC e deduplica delle risposte ricevute;
  - migration `1b2c3d4e5f60_add_inbound_mail_ticket_fields.py` applicata al DB;
  - il numero ticket restera' una chiave di correlazione ma non sara' sufficiente come autorizzazione web: per le email verra' verificato anche il mittente, per il browser verra' usato il token pubblico;
  - verifiche: `py_compile`, `git diff --check`, migrazione DB fino a `1b2c3d4e5f60`, account IMAP temporaneo creato con password cifrata e rimosso, token ticket esistenti completi/univoci, `node --check` dello script Email renderizzato;
  - prossimo step: servizio IMAP periodico con parsing messaggi/allegati, correlazione ticket e deduplica.
- 2026-07-13 Help Desk e risposte email ticket - implementazione completata:
  - scelta naming: `Help Desk` e' il punto di accesso utente in navbar/drawer; `Servizio clienti` resta il menu interno dello staff per Attivazioni Horeca e Assistenza LDApp;
  - la modale Help Desk espone `Nuova richiesta` e, per autenticati, `I miei ticket` con elenco, stato e ultimo aggiornamento;
  - aggiunte route cliente `GET /auth/help-desk/tickets` e `GET/POST /auth/help-desk/ticket/<token>`;
  - il dettaglio mostra l'intera corrispondenza e consente risposte/allegati; gli allegati cliente passano da route protetta dal token invece che da URL statico diretto;
  - ticket anonimi accessibili con token sicuro ricevuto via email; se l'utente accede dal link dopo login con la stessa email, il ticket viene associato al suo account;
  - alla creazione viene inviata conferma al cliente con numero ticket e link sicuro, salvata anche nella conversazione come messaggio di sistema;
  - le risposte staff includono `Message-ID`, `[Ticket #ID]` e link alla conversazione;
  - aggiunto `tools/support_mailbox.py`: polling IMAP, parsing testo/HTML, allegati, correlazione tramite `In-Reply-To`/`References` e fallback numero ticket, controllo mittente e deduplica `Message-ID`/hash;
  - aggiunto task `config.tasks.sync_support_mailbox_task` ogni 2 minuti e pulsante `Sincronizza assistenza` in `/settings/email`;
  - una risposta cliente ricevuta riapre il ticket e viene salvata con `source='email'`;
  - verifiche: `py_compile`, `node --check static/js/menu.js`, `git diff --check`, render Help Desk anonimo, elenco autenticato 200, dettaglio token 200, risposta web 302, conferma con due messaggi e `Message-ID`, import IMAP simulato `imported=1` e seconda lettura `duplicates=1`, cleanup dati test;
  - test reale residuo: configurare e abilitare IMAP sull'account `assistance`, poi usare `Sincronizza assistenza` o attendere Celery Beat.
- 2026-07-13 fix encoding email UTF-8:
  - `send_account_mail()` passa ora a `smtplib.sendmail()` il MIME serializzato con `Message.as_bytes()` invece di `as_string()`;
  - risolto l'errore `ascii codec can't encode character` con accenti nei messaggi Help Desk/assistenza e negli altri invii centralizzati;
  - verifica con SMTP simulato: oggetto e corpo contenenti `è`, `à` e `ò` serializzati/inviati come bytes MIME UTF-8.
- 2026-07-13 bollini nuovi messaggi Help Desk:
  - aggiunti `SupportTicketMessage.read_by_user_at` e `read_by_support_at` con migration `2c3d4e5f6071_add_ticket_message_read_state.py`, applicata al DB;
  - i messaggi preesistenti sono stati marcati letti durante la migrazione per evitare notifiche storiche spurie;
  - messaggi `support` non letti alimentano il bollino utente sulla navbar Help Desk e il conteggio per singolo ticket in `I miei ticket`;
  - messaggi `user` non letti alimentano il bollino staff sulla voce DB `Assistenza LDApp` e sulle righe della lista assistenza;
  - endpoint conteggio: `/auth/help-desk/unread-count` per l'utente e `/settings/support-tickets/unread-count` per l'assistenza;
  - polling frontend ogni 60 secondi su entrambi i lati; apertura dettaglio marca letti soltanto i messaggi destinati al lato che sta visualizzando;
  - messaggi creati via web/IMAP vengono marcati letti dal mittente e lasciati non letti per il destinatario;
  - verifiche DB end-to-end: conteggi iniziali utente/assistenza `1/1`, apertura utente `0/1`, apertura staff `0`, badge presenti nel menu/lista, `node --check`, `py_compile`, `git diff --check`.
- 2026-07-13 fix modali tile utenti:
  - le modali di `/settings/users` hanno ora stacking dedicato sopra il backdrop globale dell'app;
  - i passaggi dalla scheda utente alle modali Ruolo, Autorizzazioni, Reset password ed Elimina attendono la chiusura completa della modale corrente prima di aprire la successiva;
  - append al `body`, gestione backdrop e lifecycle sono limitati alle sole modali utenti.
- 2026-07-13 pubblicazione ordini clienti Horeca:
  - `POST /customer-orders/` pubblica ora l'ordine sul canale Slack del giro associato e crea contestualmente `SlackOrder` e `RouteOrderBoardEntry`;
  - `CustomerOrder.route_board_entry_id` e `CustomerOrder.slack_order_id` vengono valorizzati e usati come guardia idempotente contro doppie pubblicazioni;
  - Slack riceve un `client_msg_id` stabile per ordine e gli allegati caricati dal cliente sono ammessi nel flusso di upload Slack;
  - i messaggi generati da bot/app vengono esclusi dal dispatcher delle automazioni Slack dopo il side-effect ordini, evitando catene ricorsive;
  - se Slack o la pubblicazione in bacheca falliscono, la transazione ordine viene annullata e il cliente riceve un errore esplicito;
  - verifica con Slack simulato e DB in rollback: un post, collegamenti bacheca/Slack presenti, seconda pubblicazione idempotente, automazioni bot non eseguite.
- 2026-07-14 badge gerarchici e gestione menu:
  - il badge di `Servizio clienti` somma ora gli elementi da gestire presenti nei figli visibili `Assistenza LDApp` e `Attivazioni Horeca`;
  - il polling staff aggiorna separatamente i conteggi assistenza/attivazioni e tutti i relativi antenati; endpoint disponibile da peso ruolo 40;
  - l'albero `/settings/menus` e' collassabile e SortableJS e' attivo su ogni livello, incluse le liste figlie vuote, consentendo di trasformare una voce principale in sotto-menu;
  - durante il drag viene mostrato un placeholder azzurro nel punto di inserimento e le liste vuote espongono una zona di rilascio esplicita;
  - la modale menu viene spostata nel `body`, usa z-index dedicato sopra il backdrop globale e ripristina pulsante/stato su `shown.bs.modal` e `hidden.bs.modal`;
  - verifiche: `py_compile`, `node --check` sui due script, `git diff --check`, GET home/menu/endpoint 200 e rendering reale del badge aggregato `activation,support`.
- 2026-07-14 stabilizzazione inserimenti Agenda incassi/assegni/clienti:
  - corretto lo stato persistente dei carrier: all'apertura di un nuovo incasso e nel caricamento in modifica `applyPriCarrierRules()` riallinea sempre i controlli al flag corrente;
  - aggiunto lock frontend `operationSaving` prima delle risoluzioni asincrone, impedendo submit concorrenti prima che il pulsante Salva venga disabilitato;
  - la scelta da suggeritore/modale conserva `registry_id` e demanda la risoluzione a un unico punto durante il salvataggio, eliminando richieste concorrenti e selezioni transitorie;
  - aggiunto modello/tabella `CashCustomerRegistryLink` e migration `3d4e5f607182_add_cash_customer_registry_links.py`, applicata al DB;
  - il resolver usa prima l'associazione persistente, crea collegamenti solo per match univoci codice/P.IVA e rifiuta esplicitamente eventuali ambiguita';
  - backfill completato: 2.002/2.002 anagrafiche clienti attive collegate, zero codici ambigui; doppia risoluzione verificata idempotente senza nuove righe;
  - `static/js/agenda.js` normalizzato in UTF-8 sostituendo i byte CP1252 invalidi preesistenti (`€`, `•`, accenti);
  - verifiche: `py_compile`, `node --check`, `git diff --check`, endpoint suggerimenti/resolve 200 e Alembic current/head `3d4e5f607182`.
- 2026-07-14 cancellazione ordini Slack non proprietari:
  - confermato il limite Slack: il bot puo' cancellare con `chat.delete` soltanto messaggi pubblicati dallo stesso bot;
  - `SlackAPI.delete_or_mark_message()` tenta prima la cancellazione reale e, se rifiutata, inserisce nel thread `Ordine eliminato dalla bacheca da <operatore>` e applica `:wastebasket:` al messaggio radice;
  - fallback condiviso dai percorsi di cancellazione Kiosk e bacheca ordini; la cancellazione locale continua e la UI informa l'operatore quando Slack e' stato soltanto contrassegnato;
  - test simulati: messaggio del bot cancellato senza marker; messaggio non eliminabile marcato con commento nel thread e reaction corretti.
  - corretto il successivo HTTP 500 nella cancellazione locale: gli eventi `SlackOrderEvent` vengono ora eliminati in cascata dall'ORM, senza tentare di impostare a `NULL` la loro chiave obbligatoria; entrambi gli endpoint eseguono rollback e restituiscono un errore esplicito se il commit locale fallisce.
  - la cancellazione Slack legge ora l'intero thread e rimuove prima le risposte/allegati pubblicati dall'app, quindi il messaggio radice; in presenza di risposte di altri autori non elimina la radice e applica invece commento e reaction, evitando allegati orfani.
- 2026-07-14 associazione attivazioni Horeca:
  - rimosso il limite statico delle prime 500 anagrafiche nelle pagine elenco e dettaglio ticket;
  - aggiunto lookup server-side sull'intero archivio clienti attivi per denominazione, ragione sociale, codice cliente e partita IVA, con selezione obbligatoria di un risultato valido;
  - verifica DB su 2.002 clienti attivi: trovato correttamente tramite codice un cliente in posizione 701, oltre il vecchio limite; verificati template, JavaScript, Python e `git diff --check`.
- 2026-07-15 revisione gestione gruppi ordini fornitori:
  - risolto il fuori fuoco delle modali: il backdrop globale e' a quota `12040`, quindi le modali fornitori vengono ora portate nel `body`, aperte tramite istanza Bootstrap esplicita e posizionate a `12110` con backdrop dedicato a `12100`;
  - resa evidente l'azione `Gestisci prodotti` e rinominata la sezione di ricerca in `Aggiungi prodotti al gruppo`, con istruzioni e validazione che obbliga a scegliere un risultato valido;
  - il `group_id` gia' presente nei redirect viene ora letto: dopo creazione/modifica/aggiunta la modale si riapre, il gruppo interessato resta espanso e il focus torna alla ricerca prodotti;
  - aggiunta gestione leggibile degli errori del lookup articoli e reset coerente dei pulsanti/risultati nei lifecycle `show/shown/hidden`;
  - verifiche: pagina autorizzata 200 con gruppo richiesto aperto, lookup reale 200/20 risultati, template compilato, `node --check`, `py_compile`, `git diff --check`.
- 2026-07-16 nuova UI gruppi ordini fornitori:
  - `Definisci Gruppo` apre una modale dedicata esclusivamente a nome/note; in creazione il comando `Crea e gestisci prodotti` salva e apre automaticamente il gestore del nuovo gruppo, mentre la stessa modale viene riusata da `Modifica` con i dati esistenti;
  - i gruppi sono esposti a righe con azioni `Consulta`, `Prodotti`, `Modifica`, `Elimina`; click/Invio/spazio sulla riga apre la consultazione per codice matrice e giacenze;
  - aggiunta cancellazione gruppo con conferma e nuova route `POST /supplier-orders/groups/<id>/delete`;
  - il gestore prodotti usa due pannelli alfabetici: catalogo filtrato a sinistra e prodotti associati a destra, selezionabili con click o spazio; disponibili aggiunta/rimozione dei selezionati e operazioni massive sui risultati visibili/intero gruppo;
  - aggiunte API `GET /supplier-orders/groups/<id>/items` e `POST /supplier-orders/groups/<id>/items/batch`; descrizioni sempre composte da `descrizione` e `descrizione_aggiuntiva`;
  - test end-to-end con gruppi temporanei: creazione 302 verso gestore, pagina 200, aggiunta batch 1, lettura 1, rimozione batch 1, lettura 0, eliminazione 302 e zero residui; verificati template, JS, Python e diff.
- 2026-07-16 fix refresh, matrici e titoli ordini fornitori:
  - alla chiusura del gestore prodotti la pagina viene ricaricata soltanto se una modifica e' stata salvata, aggiornando conteggi e modali di consultazione;
  - `_variant_root()` riconosce ora annate sia a due cifre (`-20`) sia a quattro (`-2020`); la variante piu' recente viene scelta con ordinamento cronologico del suffisso;
  - introdotto `SupplierOrderMatrixName` e migration `4e5f60718293`, applicata al DB, per salvare un titolo personalizzato per coppia gruppo/codice matrice senza modificare articoli o matrice;
  - la consultazione mostra codice matrice, numero varianti e comando di rinomina; nome vuoto rimuove l'override e ripristina la descrizione completa dell'ultima variante;
  - test reale `VR075156`: una sola matrice con 8 varianti (`-14` ... `-23`), default `VINO MONTEPULCIANO 2023 75cl - CHRONICON - ZACCAGNINI`, rinomina persistita e reset con zero override residui;
  - verificati migration, modello, route, template, JavaScript, Python e `git diff --check`.
- 2026-07-18 menu contestuale card bacheca ordini:
  - la pressione lunga touch/pen usa una soglia di movimento di 20 px invece di annullarsi a ogni minimo `pointermove`; durata 420 ms;
  - la scelta di un nuovo stato o dell'eliminazione chiude sincronicamente il dropdown prima della richiesta e del rerender;
  - il menu viene chiuso su tap/click fuori da menu e toggle, cambio focus, `Escape`, blur finestra, resize, scroll e pagina nascosta;
  - ogni rerender/refresh automatico chiude e ripristina prima il menu flottante, impedendo nodi orfani nel `body`;
  - cache asset portata a `mobile-board10`; verificati `node --check`, compilazione template e `git diff --check`.
- 2026-07-18 refresh trasparenti bacheca/Agenda e cornice card:
  - la bacheca calcola una firma dei dati renderizzati e non ricostruisce il DOM durante il polling se nulla e' cambiato;
  - se arrivano modifiche mentre un menu card e' aperto, conserva DOM/menu e differisce il rendering fino alla chiusura; le azioni sulla card chiudono il menu e applicano subito il refresh pertinente;
  - un errore temporaneo del polling non svuota piu' una bacheca gia' popolata;
  - le card hanno sfondo bianco e cornice da 3 px ottenuta dal colore precedente, resa piu' decisa tramite `color-mix`; mantenuti gli indicatori speciali di consegna;
  - `_bump_agenda_day_version()` restituisce la versione Redis incrementata e il toggle check la invia al frontend come `agenda_version`; la modifica locale viene registrata subito e non innesca il successivo refresh del polling;
  - i refresh Agenda realmente esterni preservano scroll della pagina e dei pannelli Incassi, Spese, POS e Movimenti di cassa;
  - asset aggiornati a `mobile-board11` e `mobile-actions4`; verificati JS, Python, template, bump versione simulato `42` e `git diff --check`.
- 2026-07-18 fix pressione lunga su mobile reale:
  - le hot-zone laterali della card non escludono piu' il long press; il click di cambio stato viene soppresso quando il gesto ha aperto il menu;
  - il drag HTML5 delle card resta disponibile con mouse ma viene disabilitato sui dispositivi `hover:none/pointer:coarse`, evitando il `pointercancel` del browser mobile;
  - su mobile le card usano `touch-action: pan-y`, callout e selezione testo disabilitati, mantenendo lo scroll verticale senza cedere la pressione lunga al drag nativo;
  - cache aggiornata a `mobile-board12`.
- 2026-07-18 diagnosi strumentata e fix rilascio long press mobile:
  - riprodotto in Edge mobile 390x844 tramite eventi touch CDP: il menu si apriva correttamente dopo 420 ms a `x=25, y=310`, ma il click sintetico al rilascio colpiva il menu appena sovrapposto e Bootstrap lo chiudeva subito;
  - il primo click sintetico touch/pen successivo al long press viene ora intercettato in capture, senza selezionare voci e senza raggiungere l'auto-close Bootstrap;
  - controprova automatizzata: dopo `touchEnd` il menu resta presente, visibile e aperto (`320x520`); cache aggiornata a `mobile-board13`.
- 2026-07-18 posizionamento e scroll menu card mobile:
  - il dropdown flottante viene vincolato con coordinate `fixed` alla `visualViewport`, neutralizzando gli aggiornamenti tardivi di Popper; il centro verticale del menu segue quello della card e viene limitato entro 14 px dai bordi visibili;
  - altezza massima calcolata dalla viewport dinamica, overflow verticale touch, overscroll contenuto e scorrimento inerziale rendono raggiungibili tutte le azioni;
  - il listener globale non chiude piu' il dropdown quando a scorrere e' il menu stesso, ma continua a chiuderlo per scroll esterni;
  - test reali Edge/CDP con 17 card: menu interamente nella viewport a inizio/centro/fondo pagina su 390x844 e 360x640; su 360x520 pannello `492 px`, contenuto `572 px`, overflow `auto` e `scrollTop` modificabile senza chiusura; cache `mobile-board14`.
- 2026-07-18 ruolo registrazione e logo navbar assistenza:
  - `POST /auth/register` assegna contestualmente il ruolo lifetime `customer`; se il ruolo base non e' configurato la registrazione viene fermata con errore esplicito invece di creare un utente senza autorizzazioni;
  - il brand navbar non puo' piu' restringersi nel layout flex, il logo dichiara dimensioni e priorita' di caricamento ed e' precaricato dal service worker `ldapp-cache-v23` per il fallback di rete;
  - test end-to-end con utente temporaneo: redirect login e unico ruolo `customer`, poi cleanup verificato; pagina assistenza 200 e logo PNG 200/34.470 byte.
- 2026-07-18 azioni menu card e callout mobile:
  - eliminata la finestra di 800 ms che poteva intercettare il primo tap intenzionale su una voce; il click sintetico di rilascio viene bloccato per soli 180 ms;
  - il menu completa il long press sia su `pointerup` sia su `pointercancel`, usato dai browser che tentano di aprire il context menu nativo;
  - `contextmenu` viene annullato in capture su card/menu nei dispositivi coarse/no-hover e il callout/selezione sono disabilitati anche sul pannello flottante;
  - ignorati esclusivamente i rimbalzi iniziali di focus/scroll entro 250 ms dall'apertura; `data-bs-auto-close=outside`, mentre gli handler di stato/eliminazione chiudono esplicitamente il menu;
  - test Edge touch con 24 card: sequenza `show/shown`, menu ancora visibile dopo il rilascio, voce azione individuata e sequenza di chiusura dell'handler; nessun evento DB di cambio stato prodotto dal test; cache `mobile-board15`.
- 2026-07-20 fix mobile Attivazioni Horeca, Assistenza LDApp e login:
  - Attivazioni Horeca e dettaglio ticket hanno layout mobile verticale, controlli touch e azioni a piena larghezza;
  - Assistenza LDApp trasforma la tabella ticket in schede etichettate sugli schermi stretti e rende filtri/intestazioni utilizzabili da smartphone;
  - il lookup cliente conserva `registry_id` quando viene scelto un risultato e non rilancia una ricerca sull'etichetta completa; aggiunto recupero sicuro dell'ID dall'etichetta, sempre validato dal backend;
  - la card login non si restringe e non nasconde piu' i link inferiori su viewport mobile, incluso `Crea un nuovo account`;
  - cache CSS aggiornata a `mobile14`; verificati template Jinja, login via test client, sintassi JavaScript, selezione lookup e `git diff --check`.
- 2026-07-20 revisione lista e dettaglio Assistenza LDApp:
  - la lista iniziale non usa piu' la tabella dettagliata: ogni ticket e' una scheda interamente cliccabile con barra `numero - stato - aggiornamento` e seconda riga limitata ad autore/Visitatore e oggetto;
  - dimensioni tipografiche e spaziature sono state aumentate per la lettura da smartphone;
  - il dettaglio espone `Rispondi` nell'intestazione e apre una modale con messaggio e allegati; lifecycle di pulsante, testo, handler e form viene inizializzato su `shown.bs.modal` e ripulito su `hidden.bs.modal`;
  - cambio stato mantenuto nel dettaglio con elenco di stati tradotti e pulsante `Salva stato`; lo stato `Attivato` resta disponibile soltanto per i ticket Horeca;
  - cache CSS aggiornata a `mobile15`; verificati compilazione Jinja e `git diff --check`.
- 2026-07-20 dashboard Developer e analytics prima parte:
  - aggiunti blueprint `/developer`, route `/developer/dashboard` e menu DB-driven `Developer > Dashboard`, entrambi riservati al ruolo `dev` tramite peso `999` anche lato backend;
  - la dashboard mostra visitatori unici, visite totali, registrati totali e conteggi per ciascun ruolo attivo, segnalando anche eventuali utenti senza ruolo attivo;
  - introdotto `AppVisitor`/`app_visitors` con migration `5f60718293a4`, applicata al DB; le statistiche visite decorrono dall'attivazione del sistema;
  - analytics first-party aggregati: cookie casuale persistente salvato solo come SHA-256, sessione visita di 30 minuti, nessun IP, user-agent, URL o collegamento account memorizzato, esclusione bot nota e rispetto `DNT`/`Sec-GPC`;
  - cookie `HttpOnly`, `SameSite=Lax`, `Secure` su HTTPS anche dietro `X-Forwarded-Proto`; il cookie analytics va descritto nell'informativa privacy/cookie;
  - test end-to-end: prima visita `0 -> 1`, refresh senza incremento, DNT non tracciato, dashboard renderizzata come dev, menu verificato e dati test rimossi; cache CSS `mobile16`.
- 2026-07-20 storico e spese assegni clienti:
  - la modifica anagrafica dell'assegno non puo' piu' cambiare direttamente lo stato; le transizioni passano da `POST /cassa/api/checks/<id>/events` con validazione del percorso operativo;
  - aggiunta modale `Stato e storico` con timeline, data evento, banca, spese bancarie, note e penale cliente; il lifecycle del pulsante viene inizializzato su `shown.bs.modal` e ripulito su `hidden.bs.modal`;
  - ogni transizione persiste un `CashCheckEvent`; le spese bancarie generano nella stessa transazione una vera `CashExpense` con pagamento `bank`, flag aziendale `*`, categoria `Spese bancarie assegni` e collegamento `cash_expense_id`;
  - il passaggio a `protested` calcola lato server una penale cliente del 10% del valore assegno con arrotondamento monetario `ROUND_HALF_UP`; la spesa bancaria resta distinta dalla penale;
  - percorsi supportati includono `received -> deposited -> bounced -> deposited -> protested/cashed`, oltre a spostato, anticipato e ritirato; gli stati terminali limitano le transizioni disponibili;
  - migration `60718293a4b5_add_check_event_expenses.py` applicata: aggiunto FK evento-spesa e backfill tecnico per i 27 assegni senza eventi; ora 51/51 assegni hanno almeno un evento, senza ricostruire transizioni storiche non conoscibili;
  - test end-to-end temporaneo: `received, deposited, bounced, deposited, protested`, due spese Agenda da 12,34/20,00, penale protesto 10,00 su assegno 100,00, cleanup completo; vecchio cambio stato verificato HTTP 400; Alembic current/head `60718293a4b5`;
  - asset aggiornati a `check-history1` e `mobile17`; verificati Jinja, JavaScript, Python e `git diff --check`.
- 2026-07-21 pubblicazione bozze eventi su Meta:
  - le bozze social gia' generate possono essere pubblicate separatamente su Facebook e Instagram dalla pagina `/events/social-posts`;
  - Facebook pubblica le locandine come foto non pubblicate collegate a un unico post, oppure un post con link quando non sono disponibili immagini;
  - Instagram pubblica una singola immagine o un carosello fino a 10 locandine, attendendo il completamento dei container prima di inviarli;
  - esito, ID esterno, permalink, data ed eventuale errore vengono conservati per singolo canale nel payload della bozza; un canale gia' pubblicato non viene duplicato durante un nuovo tentativo;
  - i task automatici ora effettuano realmente l'invio quando l'auto-pubblicazione e le credenziali del relativo canale sono configurate.
- 2026-07-21 mailing list:
  - implementata la voce `Strumenti > Mailing List` su `/mailing-list/`, mantenendo il peso di accesso 100;
  - gestione iscritti con consenso, stato attivo/disiscritto e token pubblico non prevedibile per la disiscrizione;
  - creazione bozze campagna con scelta dell'account SMTP configurato e invio asincrono individuale tramite Celery;
  - storico aggregato destinatari/inviati/errori e dettaglio tecnico per singola consegna, senza esporre gli indirizzi degli altri destinatari;
  - migration `b5c6d7e8f9a0_add_mailing_list.py` aggiunge iscritti, campagne, consegne e aggiorna la route del menu.
  - fix scrolling: tutto il contenuto della pagina e' ora racchiuso nel contenitore flessibile `page-scroll`, con scorrimento touch inerziale e overscroll contenuto.
- 2026-07-24 mailing list multiple e cluster clienti:
  - aggiunte liste distinte con appartenenze deduplicate; le liste di sistema `Clienti` e `Utenti APP` sono alimentate rispettivamente dalle anagrafiche TeamSystem e dagli utenti registrati;
  - i clienti sono filtrabili per coppia categoria-sottocategoria usando i codici come chiave stabile e le descrizioni importate per l'interfaccia; gli utenti sono filtrabili per ruolo attivo;
  - le campagne sono associate a una singola lista e inviano solo ai relativi membri attivi, rispettando lo stato globale di disiscrizione;
  - migration `d7e8f9a0b1c2_add_multiple_mailing_lists.py`.
- 2026-07-25 stabilizzazione invio mailing list:
  - i destinatari vengono congelati in `MailingDelivery` al salvataggio della bozza, quindi il conteggio e' disponibile prima dell'accodamento;
  - l'invio elabora consegne persistite `pending/failed`, aggiorna ogni esito singolarmente e chiude sempre la campagna in `sent/failed`;
  - le connessioni SMTP usano un timeout configurabile `MAIL_SMTP_TIMEOUT` con default 30 secondi; il task registra come fallite le consegne pendenti in caso di errore non gestito;
  - una campagna senza destinatari non viene accodata;
  - la campagna reale `Promo Spritz`, rimasta bloccata in `sending` prima della correzione, e' stata recuperata in stato `failed` ed e' nuovamente inviabile;
  - test end-to-end temporaneo verificato: snapshot di un destinatario, invio riuscito, timeout simulato, chiusura corretta degli stati e cleanup completo.
  - per la fase di test, le campagne `sent/failed` espongono `Azzera invio`: elimina gli esiti precedenti, ricrea lo snapshot dei destinatari correnti e riporta la campagna in `draft`; il reset e' bloccato durante `queued/sending`.
  - test reset verificato con consegna inviata ricreata come `pending`, conteggi/date azzerati, protezione dello stato `sending` e cleanup completo.
  - fix worker: il link di disiscrizione viene composto da `PUBLIC_BASE_URL` con fallback `https://ldapp.ldenoteca.it`, senza dipendere da un request context Flask; eliminato l'errore `Unable to build URLs outside an active request`.
  - la tabella campagne espone ora `Dettaglio errori` per destinatario, con classificazione leggibile (configurazione link, autenticazione/connessione SMTP, destinatario rifiutato o errore generico) e messaggio tecnico completo.
  - test worker fuori da request context verificato con link pubblico corretto, consegna `sent` e cleanup completo.
  - logging dedicato attivo con `get_logger("mailing_list")`: creazione/sincronizzazione liste, preparazione/reset/accodamento campagne, avvio worker, tentativi e risultati per destinatario, riepilogo e traceback finiscono sia in `mailing_list.log` sia in `main.log`;
  - `send_account_mail()` usa anche `get_logger("mail_accounts")` e registra connessione e risposta SMTP in `mail_accounts.log`/`main.log`, senza password o token;
  - il task Celery mailing usa `log_task(mailing_logger)` invece del logger generico `tasks`;
  - la UI specifica `Accettate SMTP / errori`: lo stato `sent` certifica l'accettazione da parte del server SMTP, non la consegna finale nella casella; bounce, spam e quarantena richiedono riscontri successivi;
  - test temporaneo verificato per percorso riuscito e fallimento SMTP simulato: eventi presenti in entrambi i log, traceback registrato e cleanup DB completo.
- 2026-07-27 albero filtri clienti mailing list:
  - sostituito il multiselect piatto con un albero accessibile di 6 categorie leggibili e 62 sottocategorie uniche derivate dai dati reali (`HO.RE.CA.`, `BAR`, `RISTORANTI`, ecc.);
  - ogni categoria ha checkbox padre e ramo espandibile; il padre seleziona/deseleziona tutte le figlie ed entra nello stato nativo `indeterminate` quando ne e' selezionata soltanto una parte;
  - aggiunti comandi `Seleziona tutto`/`Deseleziona tutto`, conteggio dinamico delle sottocategorie selezionate e conteggi clienti per voce;
  - i codici salvati restano le coppie compatibili `category_code|subcategory_code`; i vecchi filtri non vuoti restano validi;
  - una configurazione storica vuota continua inizialmente a rappresentare tutti i clienti e viene mostrata con tutte le checkbox selezionate; dopo il primo salvataggio `filter_mode=selected` rende esplicita anche una selezione vuota, che produce zero destinatari;
  - asset `static/js/mailing_list.js`, stili in `static/css/style.css`, cache CSS `mobile22` e JS `filters1`;
  - verificati albero DB reale, rendering autenticato, semantica config vuota/parziale, template Jinja, sintassi Python/JavaScript e `git diff --check`.
- 2026-07-28 fondazione campagne mailing evolute:
  - aggiunti i modelli `MailingTemplate`, `MailingCampaignAttachment`, `MailingCampaignSchedule` e `MailingCampaignRun`;
  - `MailingCampaign.template_id` conserva il template sorgente senza vincolare le successive modifiche della campagna;
  - gli allegati conservano metadati e percorso storage privato; la gestione fisica dei file e la UI saranno implementate nel prossimo step;
  - le pianificazioni supportano a livello dati `single`, `periodic`, `multiple` e `until`, intervalli in giorni/settimane/mesi, prossima esecuzione, pausa/completamento e contatori;
  - ogni esecuzione ha numero progressivo, origine manuale/programmata/legacy, stato, conteggi, date ed eventuale errore;
  - `MailingDelivery.run_id` collega le consegne all'esecuzione; resta temporaneamente nullable e il vecchio vincolo campagna/destinatario resta attivo finche' il motore di invio non viene convertito, mantenendo compatibile l'app attuale;
  - migration `e8f9a0b1c2d3_add_mailing_campaign_foundation.py` applicata al DB; backfill: campagna storica convertita in run `legacy` con 3 consegne collegate e zero orfane;
  - verificati upgrade, downgrade e nuovo upgrade fino a head `e8f9a0b1c2d3`; test CRUD temporaneo superato per template, campagna, allegato, schedule, run, delivery, relazioni e cascade, con cleanup completo.
- 2026-07-28 riorganizzazione pagina mailing list e gerarchia TeamSystem:
  - la pagina principale mostra soltanto le campagne attive (`draft`, `queued`, `sending`, `failed`) e i pulsanti `Liste di Invio` e `Nuova campagna`;
  - `Liste di Invio` apre una modale XL con scelta/creazione lista, sincronizzazione, filtri, aggiunta manuale e tabella destinatari; i redirect delle operazioni riaprono automaticamente la stessa modale e la lista selezionata;
  - `Nuova campagna` apre una modale XL con form di creazione e gestione di tutte le campagne, incluse quelle completate;
  - entrambe le modali vengono portate nel `body`, aperte tramite istanza Bootstrap e ripristinano esplicitamente pulsanti/testo nei lifecycle `shown.bs.modal`/`hidden.bs.modal`;
  - corretto il mapping import TeamSystem: categoria `22/23` (codice/descrizione), sottocategoria descrittiva `25`; la colonna `26` e' un parametro commerciale e non una descrizione;
  - poiche' nessun presunto codice sottocategoria e' univoco, i filtri usano la coppia affidabile `category_code + subcategory_description`; l'albero mostra 6 categorie e 62 sottocategorie associate senza collisioni;
  - riallineate nel DB 2.026 anagrafiche clienti tramite l'import corretto, senza nuovi record o contatti;
  - cache CSS `mobile23` e JS mailing `layout2`;
  - verificati parser sul CSV reale, gerarchia DB, rendering autenticato, separazione pagina/modali, redirect di riapertura, Jinja, sintassi Python/JavaScript e `git diff --check`.
## 2026-07-28 - Mailing List: modali interattive e storico campagne

- Corretto il livello delle modali Mailing List: `.mailing-management-modal` usa ora `z-index: 12050`, superiore al backdrop applicativo globale (`12040`), evitando che la modale aperta resti coperta e non interagibile.
- Aggiunto nella pagina principale il pulsante `Storico campagne`, con modale dedicata alle campagne completate (`status = sent`).
- Il controller separa ora esplicitamente `active_campaigns` e `sent_campaigns`; il parametro `modal=history` è supportato per la riapertura contestuale.
- Aggiornati i cache key di CSS (`mobile24`) e JavaScript Mailing List (`layout3`).
- Verificati sintassi JavaScript, AST Python, compilazione Jinja e whitespace della diff.
## 2026-07-28 - Gestione campagne: modifica, apertura da riga ed eliminazione

- Le campagne in stato `draft` o `failed` sono apribili facendo clic sulla riga oppure tramite l'azione `Modifica`; la modale viene popolata con lista, oggetto, account e contenuto esistenti.
- Il salvataggio della modifica ricrea lo snapshot dei destinatari sulla lista scelta, azzera i vecchi esiti e riporta la campagna in `draft`.
- Aggiunta l'azione `Elimina`; è esclusa durante gli stati `queued` e `sending` e rimuove tramite le cascade esistenti consegne, run, pianificazione e allegati collegati.
- La modale ripristina form, action, testi e pulsanti nei lifecycle Bootstrap, evitando di ereditare lo stato della campagna modificata.
- Verificati route, AST Python, Jinja, JavaScript, rendering autenticato in sola lettura e `git diff --check`.
- Verifica gerarchia clienti sul DB reale: l'export contiene direttamente associazioni ripetute o semanticamente inattese (ad esempio `FORNITORI` sotto `ALTRO` e `HO.RE.CA.`, `INGROSSO` sotto più categorie); non è stata introdotta una tassonomia inventata. Per correggere semanticamente l'albero serve la matrice categorie/sottocategorie considerata canonica.
## 2026-07-28 - Template e allegati campagne operativi

- La modale campagna espone ora la selezione del template: scegliendo un template vengono copiati oggetto e contenuto, che restano modificabili nella singola campagna; `template_id` conserva il riferimento sorgente.
- Aggiunta la modale `Template campagne` con creazione, modifica ed eliminazione logica dei template; una cancellazione non altera i contenuti già copiati nelle campagne.
- Il form campagna supporta upload multiplo di PDF, JPG/JPEG, PNG, GIF, WEBP, DOC/DOCX e XLS/XLSX, massimo 10 file e 15 MB per file.
- Gli allegati sono salvati in storage privato sotto `instance/mailing_attachments/<campaign_id>`, con nome casuale, metadati DB e controllo anti path traversal; non sono pubblicati sotto `static`.
- In modifica sono visibili gli allegati esistenti e possono essere rimossi; cancellando una campagna vengono rimossi anche i file fisici oltre ai record in cascade.
- `tools/mailing_list.py` aggiunge gli allegati reali al MIME `Message` prima di ogni invio SMTP e tratta un file mancante come errore esplicito della consegna.
- Logging dedicato `mailing_list` aggiunto per CRUD template e rimozioni allegati, nel rispetto della duplicazione su `mailing_list.log` e `main.log`.
- Test reale controllato superato: creazione template, campagna con PDF, persistenza privata, associazione `template_id`, costruzione MIME e cleanup completo senza invio SMTP. Superati anche AST Python, Jinja, sintassi JavaScript e `git diff --check`.
## 2026-07-28 - Chiusura automatica universale dei messaggi flash

- `static/js/base.js` gestisce ora tutti gli alert dentro `#flash-message` in ogni pagina basata su `base.html`.
- Timeout per leggibilità: `success/info` 5 secondi, `warning` 8 secondi, `danger` 12 secondi; la chiusura manuale resta sempre disponibile.
- Il timeout viene sospeso durante hover e focus e riprende all'uscita, evitando la scomparsa mentre l'utente sta leggendo o usando il pulsante di chiusura.
- La chiusura usa l'istanza Bootstrap `Alert`, con fallback alla rimozione DOM; cache key di `base.js` aggiornata a `flash1`.
## 2026-07-29 - Invii ciclici mailing list operativi

- La modale campagna supporta `Invio manuale`, `Invio singolo programmato`, `Invio periodico`, `Numero definito di invii` e `Invii fino a una data`.
- Le modalità cicliche richiedono data/ora iniziale e intervallo in giorni, settimane o mesi; `multiple` richiede il numero di invii, `until` la data/ora finale. Le date inserite sono interpretate in `Europe/Rome` e persistite in UTC.
- `MailingCampaignSchedule` è ora gestito dalle route di creazione/modifica; una pianificazione parte in stato `active` e può essere sospesa o riattivata dalla tabella campagne.
- Celery Beat esegue `config.tasks.dispatch_due_mailing_schedules_task` ogni minuto. Il dispatcher seleziona con lock le pianificazioni scadute, crea un `MailingCampaignRun`, congela i destinatari della singola esecuzione, calcola la prossima ricorrenza e accoda il worker.
- Ogni ciclo conserva consegne e conteggi separati tramite `run_id`; la UI mostra stato, prossima esecuzione, numero di invii accodati e dettaglio storico dei run.
- La cadenza mensile preserva il giorno quando possibile e usa l'ultimo giorno del mese negli altri casi (es. 31 gennaio -> 28/29 febbraio).
- Dopo un fermo dello scheduler viene accodato un solo invio di recupero e la ricorrenza successiva riparte dall'ora effettiva, evitando raffiche di invii arretrati; una pianificazione `until` già oltre il termine viene completata senza spedire fuori finestra.
- Migration `f9a0b1c2d3e4_enable_recurring_mailing_runs.py`: sostituisce l'unicità storica `(campaign_id, subscriber_id)` con `(run_id, subscriber_id)`. Applicata al DB, downgrade e nuovo upgrade verificati; head corrente `f9a0b1c2d3e4`.
- Test reale controllato con SMTP soppresso: due cicli della stessa campagna hanno prodotto due run `sent`, due consegne distinte allo stesso destinatario, rendering UI, pausa/riattivazione, cadenza mensile e creazione `multiple` via route. Cleanup verificato: zero record temporanei.
- Logging del dispatcher e delle esecuzioni usa `get_logger("mailing_list")`/`log_task(mailing_logger)`, quindi confluisce in `mailing_list.log` e `main.log`.
## 2026-07-29 - Analisi preliminare export situazioni contabili `EC_CLI.CSV`

- `tools.importazioni.import_estratti_conto_clienti()` oggi verifica soltanto esistenza/dimensione del file e dichiara esplicitamente che il parser non è implementato.
- Verificato direttamente l'export remoto configurato: `/dati/DISCORETE/estrazioni/export/EC_CLI.CSV`, aggiornato il 29/07/2026 alle 05:01, circa 7.094 KB.
- Il contenuto corrente non espone dati contabili interpretabili: 1.774 record da 4.094 caratteri esatti; l'intero file contiene soltanto tab, spazi, `+` e le cifre `0`, `1`, `6`, `9`. Non sono presenti lettere, separatori decimali, segni negativi, date/documenti leggibili o codici cliente variabili.
- Non è stato creato un modello/import fittizio: serve correggere l'export TeamSystem oppure ottenere il relativo tracciato colonne e un campione valido prima di definire persistenza e visualizzazione.
- Obiettivo confermato per il passo successivo: importazione idempotente delle situazioni contabili, vista comprensibile per cliente e successiva integrazione con campagne di servizio non disiscrivibili.
## 2026-07-30 - Configurazione dinamica file e tracciati importazione

- Aggiunto in `/settings` il tile amministrativo `Tracciati importazione` (peso minimo 900), collegato a `/settings/import-transfer-definitions`.
- La pagina configura i trasferimenti file-based reali: articoli, giacenze, barcode, anagrafiche clienti, anagrafiche fornitori e situazioni contabili clienti; Prestashop/Poleepo restano esclusi perché API-driven.
- Per ogni trasferimento sono selezionabili:
  - il file sorgente lasciato nella cartella export TeamSystem corrente, catalogata localmente oppure tramite `EXPORT_FOLDER_URL/lista_export`;
  - un tracciato presente in `static/tracciati/importazione`.
- La configurazione è persistita in `AppPreference` come JSON con chiave `imports.transfer_definitions`; nessuna nuova migration è necessaria. Se la preferenza o la tabella non sono disponibili, restano attivi i nomi file storici.
- `tools/import_transfer_config.py` centralizza catalogo, validazione anti path traversal, elenco file/tracciati, lettura/salvataggio e risoluzione runtime.
- Gli import di articoli, giacenze, barcode, clienti, fornitori ed estratti conto usano ora il file sorgente configurato; l'import estratti conto risolve e registra anche il tracciato associato.
- Copiato `docs/transport/tracciato_ec_cli.csv` in `static/tracciati/importazione/tracciato_ec_cli.csv`, preservando il file originale.
- Test reale controllato superato: catalogo remoto, catalogo tracciati, rendering autenticato, salvataggio e lettura runtime; l'eventuale preferenza precedente è stata ripristinata. Superati anche AST Python, Jinja, route e `git diff --check`.
- Logging dedicato tramite `get_logger("import_transfer_config")`; salvataggi ed errori di catalogazione confluiscono nel log modulo e in `main.log`.

## 2026-07-30 - Prima versione situazioni contabili clienti

- Implementato l'import reale di `EC_CLI.CSV` usando il tracciato configurabile `tracciato_ec_cli.csv`; il formato testo TeamSystem contiene record fissi da 1.703 byte e 157 campi.
- Aggiunti `CustomerAccountStatementImport` e `CustomerAccountEntry`: ogni import è uno snapshot identificato dall'hash SHA-256 del file, quindi un secondo passaggio sul medesimo export non duplica i dati.
- Ogni movimento conserva cliente, date registrazione/documento/scadenza, numero documento, descrizioni, segno Dare/Avere, importo e payload tecnico minimo.
- `ECS-CODICE` viene normalizzato numericamente per il collegamento a `BusinessRegistry.source_code`.
- Migrazione `ca1b2c3d4e5f_add_customer_account_statements.py` applicata; head DB corrente `ca1b2c3d4e5f`.
- Prima importazione reale completata: 1.788 movimenti, 186 clienti, 186 collegati e zero non collegati; Dare 676.104,36 euro, Avere 115.777,19 euro, saldo movimenti 560.327,17 euro.
- Aggiunto in `/settings` il tile `Situazioni contabili clienti`; la pagina di riepilogo offre ricerca, conteggi, Dare/Avere/Saldo e accesso al dettaglio cronologico per cliente.
- L'import può essere rilanciato dalla pagina; la route ora comunica un'importazione reale e non più una semplice verifica file.
- Lo scaduto non è ancora esposto come saldo definitivo: i campi riepilogativi dell'export risultano a zero e la prima versione evita di simulare una riconciliazione delle partite.
- Logging dell'import tramite `get_logger("importazioni")`, quindi eventi ed errori confluiscono in `importazioni.log` e `main.log`.
- Verificati parser su 157 campi/1.788 record, AST, compilazione Jinja, migrazione, idempotenza, somme contabili, rendering autenticato del riepilogo e del dettaglio, e `git diff --check`.
- Prossimo confronto: valutare leggibilità della pagina e definire la logica corretta di partite aperte/scaduto prima dell'invio automatico obbligatorio ai clienti.

## 2026-07-30 - Dashboard gerarchica credito clienti

- `Situazioni contabili clienti` è stata rimossa dalla dashboard Impostazioni e spostata sotto il menu `Amministrazione`.
- La nuova voce ha peso 40, corrispondente al ruolo `office`; migration `cb2c3d4e5f60_add_customer_credit_menu.py` applicata, head DB corrente `cb2c3d4e5f60`.
- Nuova route principale `/administration/customer-credit`; la vecchia `/settings/customer-account-statements` restituisce 404.
- Il grafico a torta naviga gerarchicamente:
  - `Credito -> Aree`: aggregazione per provincia;
  - selezione area -> zone: aggregazione per comune;
  - selezione zona -> clienti;
  - selezione cliente -> dettaglio movimenti.
- Ogni fetta SVG e ogni voce della legenda sono link reali; breadcrumb e pulsante `Indietro` riportano al livello immediatamente superiore, mentre il dettaglio cliente torna alla zona di origine.
- Province o comuni mancanti restano visibili come `Provincia non definita` e `Comune non definito`.
- Lo `scoperto` è calcolato sommando soltanto i saldi finali positivi dei singoli clienti; eventuali clienti con saldo negativo non compensano l'esposizione degli altri.
- La dashboard è responsive, include legenda scorrevole, tabella leggibile degli stessi dati e totale scoperto del livello selezionato.
- Logging dedicato tramite `get_logger("administration")`, duplicato in `administration.log` e `main.log`.
- Verificati su DB reale: menu/peso/genitore, saldi positivi, rendering autenticato dei tre livelli, drill-down AQ -> CARSOLI -> cliente, ritorno contestuale al grafico, vecchia route rimossa, AST, Jinja, JavaScript e `git diff --check`.

## 2026-07-30 - Import contabile automatico semiorario

- Celery Beat accoda `config.tasks.import_estratti_conto_clienti_task` ogni ora ai minuti `.00` e `.30`, coerentemente con la produzione dell'export TeamSystem.
- Lo scheduler usa la timezone applicativa già configurata `Europe/Rome`.
- Ogni messaggio pianificato scade dopo 25 minuti: se worker/Redis rimangono fermi non vengono processate importazioni arretrate quando è già prossimo o disponibile uno snapshot più recente.
- L'hash SHA-256 già presente mantiene l'import idempotente: se il file non è cambiato non vengono creati snapshot o movimenti duplicati.
- Restano disponibili l'import manuale dalla dashboard e il logging universale in `importazioni.log`/`main.log`.

## 2026-07-30 - Andamento mensile esposizione clienti

- La pagina principale `/administration/customer-credit` include un secondo grafico SVG con l'andamento mensile dello scoperto.
- La serie copre fino a 24 mesi e usa l'ultimo snapshot disponibile di ciascun mese; le 48 importazioni giornaliere non diventano quindi 48 punti visivi.
- Il calcolo resta coerente con la torta: per ogni snapshot vengono prima calcolati i saldi cliente e poi sommati soltanto quelli positivi.
- Il filtro storico è per area/provincia (`AQ`, `RM`, `RI`, ecc.); la precedente selezione per zona era basata su un'indicazione poi corretta.
- Un'area senza esposizione in un mese rimane nella serie con valore zero; con il solo snapshot oggi disponibile il grafico mostra correttamente un unico punto e segnala che la linea crescerà con lo storico.
- Il grafico è responsive, ha assi e griglia, tooltip nativi sui punti e scorrimento orizzontale sui dispositivi stretti.
- Superati AST, compilazione Jinja, sintassi JavaScript e `git diff --check`.
- Il test integrato read-only sul DB reale non è stato completato perché il server PostgreSQL `100.120.25.12` è andato in timeout in due tentativi consecutivi prima della prima query; non sono state eseguite scritture.
- Riorganizzazione UI successiva: `Totale scoperto` è stato spostato a destra nella fascia con snapshot, file e clienti esposti; il grafico mensile occupa ora la colonna destra precedentemente riservata al totale.
- Nei livelli Area/Zona il form del filtro storico conserva i parametri di drill-down tramite campi hidden, evitando di riportare involontariamente alla radice.

## 2026-07-30 - Dashboard Situazione Clienti e aging individuale

- Aggiunta `/administration/customer-credit/customers`: mostra soltanto clienti con saldo positivo, ordinati in modo decrescente per valore del debito.
- In alto nelle dashboard e nel dettaglio cliente sono presenti i pulsanti `Situazione Zone` e `Situazione Clienti`; lo stato attivo è distinto visivamente.
- Ogni riga cliente è interamente cliccabile e apre il relativo estratto conto; tornando indietro si rientra nella dashboard clienti oppure nella zona di origine.
- Il dettaglio cliente espone in alto:
  - KPI Dare, Avere e Saldo dovuto;
  - KPI `Giorni medi di scoperto`, ponderato sui movimenti netti;
  - grafico mensile dell'esposizione del singolo cliente, basato sull'ultimo snapshot di ciascun mese.
- Aggiunto istogramma aging con fasce `0-30`, `31-60`, `61-90`, `91-120`, `oltre 120 giorni`.
- Formula aging verificata: ogni movimento confluisce nella fascia determinata dall'età della data documento (fallback registrazione/scadenza); Dare aumenta e Avere riduce il valore netto della medesima fascia.
- La tabella cronologica dei movimenti resta disponibile sotto gli indicatori.
- Test read-only sul DB reale superato per ordinamento decrescente, uguaglianza saldo/somma aging e rendering autenticato di dashboard, storico, KPI e istogramma. Superati anche AST, Jinja, JavaScript e `git diff --check`.

## 2026-07-30 - Correzione formula aging su cliente Bottone 1950

- Audit puntuale richiesto sul cliente `0001950`: la prima implementazione FIFO/scadenza mostrava erroneamente 12.965,62 euro nella fascia 0-30 giorni.
- Composizione reale degli ultimi 30 giorni per data documento: fatture luglio 3.791,02 euro meno nota credito luglio 36,60 euro = 3.754,42 euro.
- Rimossa l'allocazione FIFO e adottato il saldo netto dei movimenti nella fascia della loro data documento; il totale delle fasce continua a coincidere esattamente con il saldo cliente.
- Risultato Bottone verificato: `0-30 = 3.754,42`, `31-60 = 5.440,25`, `61-90 = 3.734,35`, `91-120 = 4.470,24`, `oltre 120 = 13.218,96`; totale 30.618,22 euro.
- Audit su tutti i 187 codici cliente dello snapshot: zero discrepanze tra saldo, totale aging e somma delle cinque fasce.
- Cinque clienti presentano almeno una fascia netta negativa per effetto di note credito/accrediti; l'istogramma ora supporta valori sotto zero e li distingue graficamente in verde.

## 2026-07-30 - Rilevanza righe TeamSystem, audit Bar Castello 1141

- Il cliente `0001141` risultava erroneamente debitore di 655,92 euro, mentre l'e/c TeamSystem chiude a zero.
- Audit dei sei record: due fatture causale `001` in Dare; due contropartite tecniche causale `096`, Dare e `ECS-NUMRIF=00000`; due riscossioni causale `096` in Avere con riferimento valorizzato.
- Regola verificata: causale `096` + riferimento `00000` non concorre al saldo cliente, indipendentemente dal segno.
- Audit globale: 93 contropartite tecniche Dare per 53.810,52 euro e una Avere da 178,36 euro; due Dare causale 096 con riferimento valorizzato restano correttamente rilevanti.
- Aggiunti a `CustomerAccountEntry` `accounting_reason`, `accounting_reference`, `is_balance_relevant`; migration `cc3d4e5f6071_add_customer_entry_relevance.py` applicata, head DB `cc3d4e5f6071`.
- L'import valorizza i campi e completa idempotentemente i metadati mancanti su uno snapshot con hash già noto; lo snapshot 2 è stato aggiornato su tutte le 1.792 righe senza duplicazione.
- Dashboard, storico, KPI e aging usano solo righe rilevanti. L'e/c mantiene le righe tecniche con badge `riga tecnica esclusa dal saldo`.
- Test reale superato: Bar Castello saldo 0,00 e assente dai debitori; due righe tecniche visibili e marcate; Bottone 1950 invariato con 0-30 pari a 3.754,42 euro.

## 2026-07-31 - Fix azioni menu contestuale bacheca ordini

- Corretto `closeActiveCardDropdown()` in `static/js/kiosk_overview.js`: la chiusura Bootstrap azzerava `activeCardDropdown` tramite `hidden.bs.dropdown` e il codice tentava subito dopo di leggere `restore` sul riferimento ormai nullo.
- L'errore JavaScript interrompeva il click prima della chiamata a `/kiosk/api/order/<id>/set-status`, quindi le azioni `Sposta in` non producevano effetti.
- Il riferimento al dropdown viene ora conservato localmente, lo stato globale viene azzerato prima di `hide()` e il ripristino manuale resta soltanto come fallback quando non esiste un'istanza Bootstrap.
- Cache key di `kiosk_overview.js` aggiornata a `mobile-board16`.
- Verificati `node --check static/js/kiosk_overview.js` e `git diff --check`.

## 2026-08-01 - Editor manuale acquisizione assegni

- La modale `checkScanCropModal` e' stata estesa senza creare un secondo flusso di acquisizione.
- L'editor canvas permette rotazioni rapide a 90/180/270 gradi, rotazione libera tramite trascinamento, selezione con quattro linee ortogonali e selezione prospettica con quattro spigoli indipendenti.
- `POST /cassa/api/checks/scan/crop-preview` accetta anche il payload `transform` con angolo e quattro punti normalizzati; OpenCV applica rotazione, trasformazione prospettica e normalizzazione.
- Il risultato manuale e il ritaglio automatico riuscito vengono prodotti come JPEG 1402x567 px, rapporto fisico 178x72 mm a circa 200 DPI, adatto alla miniatura e alla stampa nel prospetto assegno.
- L'utente genera l'anteprima, la controlla e la conferma; il file risultante riusa il caricamento scansione gia' esistente e resta nello storage privato `instance/check_scans`.
- Asset Agenda versionati con cache key `check-editor1`.
- Verificati sintassi Python/JavaScript, trasformazione sintetica con output reale 1402x567 e `git diff --check`.
- Correzione UX successiva: aggiunto cursore di rotazione continua da -180 a +180 gradi; tutti i comandi usano `setCheckScanEditorAngle()` e segnalano esplicitamente quando la foto non ha ancora terminato il caricamento. Cache key aggiornata a `check-editor2`.
- Correzione contrasto editor: toolbar marrone con pulsanti chiari/azzurri delimitati, titoli e istruzioni scuri sul corpo chiaro, slider ad alto contrasto e azioni footer leggibili. Cache CSS aggiornata a `check-editor3`.
- Formati scansione estesi: PDF, TIFF/TIF, BMP, GIF, PNG, WebP, JPEG e gli altri formati raster riconosciuti da Pillow vengono convertiti in JPEG prima dell'editor; per documenti multipagina viene acquisita la prima pagina. Limite portato a 25 MB.
- Aggiunta dipendenza permissiva `pypdfium2==5.12.1` per il rendering PDF senza programmi esterni; test sintetici PDF/TIFF/BMP/GIF/PNG tutti normalizzati correttamente in JPEG. Cache JS aggiornata a `check-editor4`.

## 2026-08-01 - Filtro device nel quadrante POS

- Nell'intestazione del quadrante POS dell'Agenda e' disponibile una tendina `Tutti i POS` / singolo dispositivo.
- La selezione filtra immediatamente le righe e ricalcola il totale mostrato, così la quadratura puo essere eseguita terminale per terminale.
- L'API dei movimenti POS restituisce anche l'elenco dei device configurati: sono selezionabili anche quelli senza movimenti nella giornata, per i quali il totale filtrato risulta zero.
- Cambiando device viene azzerato l'eventuale filtro circuito precedente; passando a un'altra giornata una selezione non piu disponibile viene riportata automaticamente a `Tutti i POS`.
- Layout adattato anche a smartphone; asset Agenda versionati con cache key `pos-device-filter1`.
- Verificati sintassi Python/JavaScript, parsing Jinja e `git diff --check`.

## 2026-08-02 - Rendering immediato grafici credito clienti

- Diagnosticato il ritardo dei grafici: i dataset erano gia inclusi nella pagina, ma `customer_credit.js` veniva richiesto ed eseguito soltanto dopo Bootstrap CDN e tutti gli script applicativi globali; una risorsa lenta lasciava gli SVG vuoti per molto tempo.
- Il renderer dei grafici viene ora precaricato nell'`head` ed eseguito in modalita `async` appena il contenuto necessario e' presente, senza dipendere dalla catena JavaScript globale.
- Torta e andamento mensile mostrano immediatamente uno stato `Elaborazione...`; a rendering completato l'indicatore scompare, mentre dati mancanti o non validi producono un messaggio visibile invece di un riquadro vuoto.
- Asset pagina versionati con cache key `credit-fast1`.

## 2026-08-02 - Invio estratto conto e sollecito cliente

- Nella scheda situazione cliente sono disponibili in alto a destra `Invia estratto conto` e `Invia sollecito`.
- L'estratto conto usa l'account futuro `CreditManagement`; il sollecito permette email ordinaria tramite `CreditManagement` oppure PEC tramite l'account futuro `PEC`.
- Finché un account non e' configurato/attivo, la modale mostra il canale come non disponibile e impedisce l'invio.
- I destinatari sono esclusivamente recapiti email/PEC appartenenti all'anagrafica collegata; non e' possibile specificare arbitrariamente un indirizzo esterno.
- Il template include cliente, saldo corrente e movimenti rilevanti dello snapshot contabile attuale. Un sollecito e' bloccato quando il saldo non e' positivo.
- Ogni invio richiede conferma, mostra avanzamento/esito e viene registrato in `administration.log` e `main.log`; errori SMTP non espongono credenziali al client.
- WhatsApp e SMS non sono stati implementati. Test read-only del template superato su dati reali, senza invio SMTP; verificati Python, JavaScript, Jinja e `git diff --check`.

## 2026-08-03 - Anteprima e modalita test comunicazioni credito

- L'invio dalla scheda cliente e' ora un flusso esplicito a due passaggi: `Mostra anteprima` e, soltanto dopo, `Invia ora`.
- L'anteprima mostra indirizzo mittente effettivo, account SMTP, destinatario, oggetto e corpo completo; oggetto e contenuto sono modificabili prima della conferma.
- La `Modalita test` disabilita il recapito cliente e accetta un indirizzo esterno per la singola prova, senza salvarlo nell'anagrafica.
- Oggetto e log degli invii di prova vengono marcati `[TEST]`; il server ricalcola comunque lo snapshot e convalida account, canale, saldo e indirizzo prima dell'invio.
- Cambiando canale, destinatario o modalita dopo l'anteprima, questa viene invalidata e deve essere rigenerata, evitando invii con riepiloghi non aggiornati.
- Verificati Python, JavaScript, Jinja e `git diff --check`. Il test integrato read-only con gli account reali non ha raggiunto l'anteprima per una chiusura improvvisa della connessione PostgreSQL; nessun messaggio e' stato inviato.
- Correzione stacking modali: il backdrop globale dell'app (`z-index: 12040`) copriva le finestre Bootstrap standard e ne intercettava i clic. Entrambe le modali estratto conto/sollecito sono ora a `z-index: 12050` con interazione esplicita; cache CSS aggiornata a `credit-modal-stack1`.
- Verificati sul DB gli account `creditmanagement` e `pec`: entrambi attivi, con mittente e server SMTP valorizzati; nessuna credenziale e' stata esposta nel controllo.
- Correzione definitiva focus/stacking: il solo `z-index` non era sufficiente perche' le due modali restavano figlie di `page-shell`, che crea uno stacking context autonomo. `customer_credit_detail.js` sposta ora entrambe in `document.body` prima dell'inizializzazione Bootstrap, applicando il pattern obbligatorio gia documentato per tutte le modali dell'app; cache JS `credit-modal-body1`.
- Recapito a caldo: entrambe le modali includono sempre `Inserisci un indirizzo manualmente`; se l'anagrafica non restituisce email/PEC, l'opzione viene selezionata automaticamente. L'indirizzo vale solo per il singolo invio, non viene salvato e viene mostrato nell'anteprima prima della conferma.
- Il backend convalida nuovamente il recapito manuale e lo accetta anche per clienti non collegati a un'anagrafica, mantenendo invariati i controlli su account, canale e saldo. Test read-only dell'anteprima superato con destinatario manuale, mittente reale valorizzato e nessun invio SMTP. Cache JS `credit-manual-recipient1`.

## 2026-08-01 - Ottimizzazione prestazioni operative

- Eseguito un benchmark autenticato su Agenda e gestione assegni: le query assegni risultano rapide sul volume corrente (60 record, circa 6 ms), mentre il costo percepito derivava soprattutto dal ventaglio di richieste iniziali, dal polling continuo e dal download ripetuto degli asset.
- Gli asset statici versionati con `?v=` ora ricevono `Cache-Control: public, max-age=31536000, immutable`; gli altri asset statici hanno cache breve di un'ora. HTML e API restano esplicitamente `no-store` per non mostrare dati operativi obsoleti.
- Gli script globali prima privi di versione (`scheda_articolo`, `task_status`, `pwa_push`, `app_update`) usano ora `APP_VERSION`, consentendo la cache lunga con invalidazione automatica al deploy.
- Il caricamento delle preferenze runtime e' limitato a una lettura DB ogni 5 secondi per processo, con lock contro richieste concorrenti; i salvataggi dalle Impostazioni continuano ad applicare direttamente la configurazione aggiornata.
- Il polling Agenda e vault e' stato unificato in un ciclo non sovrapponibile ogni 5 secondi e non interroga il server quando la scheda browser e' nascosta.
- I riepiloghi assegni in scadenza/rientro vengono caricati in background dopo i dati principali, rendendo prima utilizzabili comandi, incassi, spese, POS e movimenti.
- Benchmark successivo: gli endpoint operativi caldi restano tra circa 21 e 73 ms; la lista di 60 assegni scende a circa 37 ms. Verificati sintassi Python/JavaScript e `git diff --check`.

## 2026-08-09 - Ripristino import anagrafiche MATRIXWS CLIFOR

- Individuata la causa delle 2.096 false nuove anagrafiche: `500001/1` restituiva clienti, fornitori e record tecnici, mentre `CFCOD` REST era privo del padding a 5 cifre usato dal precedente `exp_cli.csv`.
- Ripristino eseguito dalla baseline `exp_cli.csv` in transazione unica, dopo dry-run e backup JSON: rimossi 2.096 registry contaminati, 1.552 relativi contatti, 79 `CashCustomer` creati e 1.216 alias; ripristinate 1.969 anagrafiche preesistenti.
- Verifica finale: 2.031 registry clienti storici, nessun payload MATRIXWS contaminato, nessun codice senza padding, nessuna riga residua col timestamp della transazione errata e zero differenze sui 1.994 `CashCustomer` riconciliabili con la baseline.
- `tools/importazioni.py` filtra ora soltanto `CF-TIPO=1`, normalizza `CFCOD` a 5 cifre, deduplica prima dell'upsert e rifiuta codici ripetuti con identita' discordanti. Un guard blocca eventuali nuovi import finche' esistono record contaminati.
- Backup locale ignorato da Git: `docs/transport/matrixws_clifor_backup_20260809_232016.json`.
- Chiuso l'accesso pubblico al viewer dei log: `/logs/view` usa ora `login_required` e `role_required(999)`, coerentemente con la dashboard Developer.

## 2026-08-16 - Distribuzione automatica aggiornamenti WebAPK

- Corretto il canale di aggiornamento delle PWA Android: il link al manifest non cambia piu' a ogni release ma mantiene l'URL storico `manifest.json?v=20260522-3`, usato dagli utenti gia' installati.
- Aggiunti al manifest un `id` e uno `scope` espliciti e stabili (`/`), senza cambiare identita', start URL o nome dell'app.
- Il manifest non eredita piu' la cache annuale `immutable` degli asset versionati: viene sempre servito con `no-store/no-cache`, permettendo a Chrome di rilevare e distribuire automaticamente le modifiche al WebAPK e al Web Share Target.
- L'aggiornamento dell'integrazione nel menu Condividi resta gestito dal browser/sistema Android e puo' richiedere il normale ciclo asincrono del WebAPK; non richiede disinstallazione o reinstallazione da parte dell'utente.

## 2026-08-17 - Diagnostica Web Share Target vCard in produzione

- Verificato direttamente `https://ldapp.ldenoteca.it`: la pagina pubblica collega l'URL storico stabile `/static/manifest.json?v=20260522-3` e il server restituisce il manifest aggiornato con HTTP 200.
- Il manifest di produzione contiene `id=/`, `scope=/`, i MIME vCard e l'estensione `.vcf`; le intestazioni effettive sono `no-cache, no-store, must-revalidate, max-age=0`, quindi il deploy e la cache del server non spiegano l'assenza dal menu Condividi.
- La discriminante residua e' Android: se LDApp compare condividendo una foto ma non un contatto, il WebAPK installato conserva i vecchi filtri MIME; se non compare nemmeno per una foto, l'installazione non e' registrata come WebAPK/share target dal browser che l'ha installata.
- Test reale S25: LDApp compare per le foto ma non per i contatti, confermando un WebAPK valido rimasto con i precedenti intent filter multimediali.
- `static/manifest.json` accetta ora anche `text/*`, `application/x-vcard` e `application/octet-stream`, coprendo le varianti con cui rubriche e content provider Android possono esportare un `.vcf`.
- `theme_color` passa da `#2c3e50` a `#2c3e51` (differenza visivamente impercettibile): e' un campo che forza esplicitamente l'aggiornamento del WebAPK, cosi' la nuova APK rigenerata incorpora anche i filtri di condivisione aggiornati.
- Verificato nuovamente il server pubblico il 2026-08-17: `#2c3e51`, `text/*`, `application/x-vcard` e `application/octet-stream` sono effettivamente online; per le installazioni Chrome l'aggiornamento puo' essere richiesto manualmente dalla pagina interna `about://webapks` senza reinstallare o cancellare dati.
- Dopo reinstallazione il WebAPK espone correttamente LDApp per `.vcf`, ma la POST pubblica riceveva `302 /auth/login?next=/pwa/share`: il redirect post-login tornava in GET su un endpoint solo POST e il file condiviso andava perso.
- La ricezione vCard e' ora bifase: `/pwa/share` valida e registra anche una condivisione senza cookie, generando un token monouso casuale di cui viene conservato soltanto SHA-256; il token scade dopo 30 minuti.
- Il redirect porta a una pagina GET recuperabile. Se necessario Flask-Login conserva nel `next` anche il token; dopo l'autenticazione l'intento viene assegnato all'utente, token e scadenza vengono cancellati e l'URL viene ripulito prima dell'anteprima.
- Gli altri tipi di condivisione restano protetti dall'autenticazione; utenti autenticati con ruolo insufficiente continuano a ricevere 403. Aggiunta migrazione `f1a2b3c4d5e6` per rendere temporaneamente nullo `user_id` e memorizzare hash/scadenza del claim.
- Verificati: sintassi Python, head Alembic, SQL PostgreSQL offline, POST multipart anonima, redirect login con token preservato, claim monouso valido e rifiuto del token scaduto.
- Diagnostica successiva su produzione: la POST arrivava e creava correttamente l'intento, ma rispondeva ancora `302`. Tutti i redirect in uscita da `/pwa/share` usano ora `303 See Other`, come richiesto dal pattern ufficiale Web Share Target per trasformare senza ambiguita' la navigazione POST nella pagina GET di destinazione; aggiunto logging privo di PII su autenticazione, numero file, MIME e intent creato.
- Verifica pubblica del 2026-08-17: il deploy `v24` rispondeva effettivamente `303` e creava l'intento anonimo, ma il semplice inoltro della navigazione non risolveva il WebAPK S25. Il worker `v25` implementa quindi il flusso Web Share Target completo: legge il multipart, lo reinvia al backend con header dedicato, riceve la destinazione in JSON e restituisce esso stesso l'unico `303` ad Android. Gli errori diventano testo diagnostico visibile e il log distingue `worker=true/false`; registrazione aggiornata a `mobile13`.
- Confermato il funzionamento della condivisione vCard su S25. Corretta la pagina di associazione mobile: `.contact-import-shell` e' ora il contenitore verticale scrollabile touch, mentre il `page-shell` esterno resta vincolato all'area tra navbar e footer; aggiunto spazio di scorrimento dedicato per il footer sticky nelle due scale mobile.
- Ottimizzata l'apertura dell'import vCard: il claim viene validato, renderizzato e confermato nella stessa richiesta; il token sparisce subito dall'URL tramite `history.replaceState`, eliminando il precedente redirect e il secondo caricamento completo.
- La ricerca cliente del form usa ora `compact=1`: massimo 30 risultati, sole otto colonne necessarie, nessun caricamento di contatti/situazioni contabili e cache per query nel browser. Benchmark sul database configurato: da 10 query/~707 ms a 1 query/~106 ms per `car`, senza duplicati da join.

## 2026-08-17 - Aggiornamenti PWA trasparenti e protezione fondo cassa

- Eliminato ogni reload automatico dal controllo versione e dal cambio di controller del service worker: gli aggiornamenti vengono verificati e scaricati in background senza interrompere la pagina, i form o le modali in uso.
- Il nuovo service worker `v26` non forza piu' `skipWaiting`: resta pronto e si attiva nel normale ciclo di chiusura/riapertura dell'app, senza sostituire risorse durante un'operazione dell'utente.
- Il conteggio fondo cassa conserva in `sessionStorage`, separatamente per giornata, una bozza aggiornata a ogni modifica. Un refresh manuale ripristina quantità e totale; la bozza viene rimossa solo dopo salvataggio o eliminazione confermati dal server.
- La bozza viene scartata se nel frattempo il conteggio salvato sul server e' cambiato, evitando di sovrascrivere dati piu' recenti con valori locali obsoleti.
- Verificate sintassi JavaScript, assenza di reload/attivazioni forzate nel percorso di aggiornamento e integrita' delle patch con `git diff --check`.
- Corretto anche il refresh realtime interno dell'Agenda: il polling delle versioni resta ogni 5 secondi, ma il ridisegno dei dati viene accodato durante modali, input, touch, rotella e scorrimento e applicato una sola volta al termine dell'interazione.
- Le richieste simultanee dovute a versione Agenda e versione vault vengono consolidate nello stesso refresh; oltre allo scroll della pagina vengono preservati gli scroll interni delle tabelle responsive e delle aree modali.

## 2026-08-19 - Storico ordini unificato

- Aggiunta `/route-orders/history`, accessibile dal menu Magazzino con ruolo minimo 30, con ricerca per cliente/codice/testo, intervallo date, giro, stato, origine e stato di invio Slack.
- Lo storico unisce le righe `route_order_board_entries` della console agli ordini operativi `slack_orders`: il collegamento channel/timestamp evita duplicati e rende immediatamente visibili le righe salvate in console ma mai inviate.
- Gli ordini Slack non collegati alla console restano visibili e vengono classificati tramite l'evento di creazione come ordine diretto, `Inserisci ordine` o integrazione Slack.
- Risultati ordinati cronologicamente, paginati a 50 elementi e presentati con tabella desktop e schede mobile ad alta leggibilita; le ricerche eccessivamente ampie vengono segnalate e possono essere ristrette.
- Aggiunta migrazione `a2b3c4d5e6f8` per la voce `Storico ordini` sotto il menu reale `Magazzino`. Verificati AST Python, compilazione Jinja, singola head Alembic, `git diff --check` e risposta HTTP 200 autenticata su dati reali della settimana 10–16 agosto.
- Separato il filtro Cliente dalla ricerca nel testo: il cliente supporta suggerimenti asincroni, selezione esatta per anagrafica e ricerca libera per nome/codice; intervallo date e giro restano combinabili con gli altri filtri.
- Ogni riga desktop e scheda mobile apre un dettaglio ordine scrollabile con cliente, giro, consegna, stato, invio Slack, testo completo, allegati e cronologia disponibile.
- Verificati con sessione autenticata e database configurato lo storico filtrato e i dettagli di entrambe le origini (`console` e `slack`), tutti con risposta HTTP 200.
- Corretta l'interazione della modale dettaglio: viene riagganciata a `document.body` prima dell'inizializzazione e usa il livello applicativo `12050`, sopra il backdrop globale `12040`. Colori di intestazione, corpo, metadati, testo, cronologia e pulsante di chiusura hanno ora contrasto esplicito.

## 2026-08-19 - Agenda full sui mesi storici

- Incassi, spese e movimenti di cassa inviano ora esplicitamente al server la vista `complete` oppure `fiscal`; navigando su giugno la modalita full non dipende piu dal solo cookie di sessione rimasto in memoria.
- Il backend riallinea ogni richiesta full alla chiave vault attiva globale e apre il file PRI dell'anno selezionato, non quello dell'anno corrente.
- Se il vault non e disponibile o non e leggibile, la risposta full fallisce in modo visibile invece di restituire silenziosamente i soli movimenti fiscali e nascondere i flag `+` e `x`.
- Il polling realtime resta a 5 secondi e non e stato modificato. Verificati sintassi Python/JavaScript, integrita patch e caricamento mirato di un giugno storico.
- Corretta anche la ricerca movimenti per cliente/fornitore: il confronto continua a essere parziale e case-insensitive nelle tabelle fiscali e ora viene applicato anche a clienti e fornitori dei movimenti `+`/`x` nel vault per tutto il periodo scelto. Verificato il caso `peschiu` contro `ASS. CULT. "PESCHIU NOSTRU"`.

## 2026-08-23 - Affidabilita importazioni giacenze e monitor task

- Verificata la fonte effettiva degli import file-based: prima `EXPORT_FOLDER`, altrimenti download da `EXPORT_FOLDER_URL`; i nomi configurati restano `ARTICOLI.CSV`, `GIACENZE.CSV`, `CODBAR.CSV` ed `EC_CLI.CSV`. Le anagrafiche usano invece MATRIXWS REST `500001`.
- Individuato un disallineamento temporale: il task giacenze delle 04:10 risultava riuscito ma `GIACENZE.CSV` veniva pubblicato intorno alle 09:10. La sincronizzazione ora controlla le giacenze ogni 5 minuti e gli articoli due minuti dopo, evitando la dipendenza da un unico orario giornaliero.
- L'import giacenze ora legge e valida l'intero archivio prima di modificare il database, somma le righe ripetute per articolo/deposito e sostituisce la tabella in una sola transazione. Eliminato l'`input()` interattivo incompatibile con Celery.
- Il download remoto non materializza piu preventivamente l'intero file tramite `response.text`, conserva sul temporaneo il `Last-Modified` remoto e il parser giacenze lavora in streaming per contenere la memoria.
- Lo storico giacenze registra file, timestamp sorgente, articoli importati, totali NEG/WWW e righe aggregate; un esito positivo diventa quindi verificabile.
- Gli stati Redis senza `updated_at` vengono classificati come residui terminali, non come processi attivi; il comando del monitor rimuove errori e residui senza revocare worker reali. TTL dei nuovi stati attivi ridotto a due ore e rinnovato a ogni avanzamento.
- Giacenze e articoli usano un lock Redis di importazione: una nuova esecuzione viene ignorata se la precedente e' ancora attiva, mentre i task rimasti in coda scadono prima del ciclo successivo.
- La giacenza non viene piu riscritta integralmente: il confronto applica soltanto nuovi articoli, quantità cambiate e codici non piu presenti. Sorgenti con firma invariata vengono saltate; se il file cambia durante la lettura o lo snapshot si riduce in modo anomalo, l'import viene rinviato senza modificare il database.
- La raccolta e il confronto rimangono separati dalla provenienza dei dati: quando saranno disponibili i servizi MATRIXWS per articoli e giacenze, il lettore file potra essere sostituito mantenendo invariata la sincronizzazione incrementale.

## 2026-09-01 - Area Developer per simulazione ruoli

- Adottata la convenzione `Developer > Test > <nome_ruolo>` per tutte le future funzioni riservate a ruoli specifici: il test riusa la vista reale e non altera ruoli, membership o cliente principale del Developer.
- La migration `c0d1e2f3a5b7` aggiunge `Developer > Test > customer_horeca` e raccoglie `Situazione contabile`, `Fai un ordine` e `I miei ordini`.
- Le pagine ordini ora riconoscono esplicitamente i soli ruoli `customer_horeca` e `dev`. Il primo puo' selezionare soltanto clienti associati; il secondo dispone in alto del selettore filtrabile di tutte le anagrafiche cliente attive.
- La selezione e' rivalidata anche nelle POST: un ID cliente alterato nel browser non consente a un Horeca di operare su altre anagrafiche. Le modifiche e gli ordini creati in simulazione continuano a conservare il vero `user_id` Developer per l'audit.
- Rimosse dalla home del Developer le scorciatoie della vista cliente; restano disponibili ai veri `customer_horeca`, mentre il Developer utilizza il menu di collaudo dedicato.
- Corretto il blocco dell'upgrade precedente: le tabelle PayByLink erano gia' state create da `db.create_all`, ma Alembic risultava ancora su `a8b9c0d1e3f5`. La migration `b9c0d1e2f4a6` e' ora idempotente rispetto a questo stato, valida lo schema esistente e completa menu/revisione senza ricreare o svuotare le tabelle. Verificate entrambe le migration pendenti sul database reale in una transazione interamente annullata.

## 2026-09-01 - Stato ordini per clienti Horeca

- Aggiunta la sezione `I miei ordini` in home e la pagina `/customer-orders/status`, protetta dal ruolo `customer_horeca` e dalle associazioni cliente attive già usate dalla situazione contabile.
- Lo stato mostrato non è più il valore tecnico fermo a `published/changed`: viene letto dall'ordine operativo collegato alla bacheca e tradotto in ricevuto, preparazione, preparato, controllato, in consegna, evaso o annullato.
- Lo storico comprende ordini LDApp e ordini effettivamente registrati/inviati dall'ufficio, deduplicati per ordine Slack e channel/timestamp. Gli ordini Slack isolati sono ammessi soltanto con codice cliente esatto; nessun confronto fuzzy sul nome viene usato nella vista cliente.
- Disponibili intervallo date, selettore per utenti associati a più clienti, dettaglio dell'ordine, allegati e avanzamento visuale. Layout predisposto per desktop, touch standard e smartphone ad alta risoluzione.
- Verificati compilazione Python/Jinja, registrazione della rotta, integrità patch e query read-only sui dati configurati: 11 righe reali restituite senza duplicati e con stato valido.

## 2026-09-02 - Associazione cliente dalla bacheca ordini

- Il menu contestuale delle card in Bacheca ordini espone `Associa a cliente`, compresi gli ordini arrivati da Slack e gli stati terminali.
- La modale ricerca le anagrafiche attive per nome, codice gestionale, partita IVA, codice fiscale o città e usa l'endpoint di associazione già condiviso con la plancia.
- Il salvataggio aggiorna la chiave cliente esatta letta da `I miei ordini`, conserva il testo Slack originale e registra l'evento di audit `customer_link`.
- Per una card raggruppata l'associazione viene applicata a tutti gli ordini inclusi nel gruppo; ricerca e comandi sono utilizzabili anche da touch.

## 2026-09-03 - Promemoria ordine per i clienti del giro

- Celery Beat controlla ogni 15 minuti i passaggi del giorno successivo e, dalle 10:00 Europe/Rome, invia un solo promemoria push per utente, cliente, giro e data. Ora e timezone sono configurabili con `CUSTOMER_ROUTE_REMINDER_HOUR` e `CUSTOMER_ROUTE_REMINDER_TIMEZONE`.
- Il calcolo riusa calendario settimanale, bisettimanale, doppio passaggio, periodi e variazioni una tantum della plancia. Clienti senza giro, senza ruolo `customer_horeca`, senza push attive, con ordine gia' presente o con stato `salta_giro` vengono esclusi.
- La notifica offre `Fai ordine adesso`, che apre il form cliente con la data del giro preselezionata, e `Salta il giro`, che apre una conferma autenticata prima di aggiornare `route_order_board_entries`.
- Un controllo finale impedisce di saltare il giro se nel frattempo e' arrivato un ordine. Le scelte effettive vengono registrate nel promemoria; l'invio dell'ordine continua a pubblicare su Slack e porta la plancia a `ordine_fatto` tramite il flusso esistente.
- Aggiunta la migration idempotente `d0e1f2a3b4c5`; verificati compilazione Python/Jinja, service worker, registrazione delle nuove route e singola head Alembic.
- 2026-09-04: completata la gestione molti-a-molti utente/cliente con permessi per associazione (`Solo amministrazione`, `Solo gestione ordini`, `Amministrazione e gestione`). Situazione contabile, ordini, storico e promemoria applicano i relativi permessi lato server; la pagina impostazioni gestisce associazioni multiple e cliente predefinito. La migration `e1f2a3b4c5d6` converte i vecchi ruoli preservando l'accesso completo degli `owner`.
- 2026-09-05: deploy e collaudo della gestione utenti-clienti completati con esito positivo. Associazioni multiple, scelta del cliente e separazione tra permessi amministrativi e gestione ordini risultano operative; il punto non e' piu' tra le attivita' sospese.
- 2026-09-05: chiuso il task bonifico integrato senza PISP a pagamento. Dalla situazione contabile il cliente puo generare un QR EPC/SEPA con beneficiario, IBAN, importo netto e causale dei documenti selezionati, salvare o condividere i dati e poi comunicare il bonifico allegando la contabile. LDApp non accede al conto del cliente, non memorizza credenziali bancarie e non introduce commissioni; riconciliazione e stato restano nel flusso contabile gia esistente.

## 2026-09-07 - Correzioni Agenda assegni e versabile

- La scadenza degli assegni emessi viene salvata anche se l'operazione usa il flag `*`.
- Riaprendo una spesa in variazione, anche con pagamenti multipli, banca, numero e data assegno vengono ripristinati.
- Gli assegni emessi con scadenza compaiono nel riquadro `Assegni rientranti oggi` dalla data prevista.
- Un incasso aziendale cash con flag `*` marcato fuori cassa aumenta il versabile senza aumentare il contante fisico.
- Per gli assegni ricevuti la distinzione tra versabile e postdatato usa la data di scadenza rispetto al cutoff bancabile, senza richiedere il flag `**`.
- Riaprendo in variazione un pagamento bancario a fornitore, la banca salvata viene nuovamente selezionata sia nelle operazioni singole sia in quelle con pagamenti multipli.
- Corretto il salvataggio del fornitore nei pagamenti singoli, incluso il bonifico: il frontend invia esplicitamente `supplier` e l'API accetta `customer_label` come fallback per compatibilita' con le versioni JavaScript rimaste in cache.

## 2026-09-08 - Inserimento rapido ordine dalla bacheca

- Aggiunto il pulsante `+` nell'intestazione della bacheca ordini.
- La nuova modale consente di scegliere `Diretto` o un giro, cercare il cliente, inserire ordine e allegati e modificare la consegna.
- L'associazione a un'anagrafica e' facoltativa: senza selezione, il testo digitato nel campo cliente diventa il nome visualizzato dell'ordine.
- Per le anagrafiche generiche `90. TAL DEI TALI` e `103. LD BEVERAGE`, il nome visualizzato viene preso dalla prima riga non vuota della descrizione; la riga viene usata come intestazione senza essere duplicata nel corpo del messaggio.
- Selezionando un giro viene proposta la sua prossima data effettiva; selezionando `Diretto` viene proposta la data odierna.
- L'ordine viene pubblicato sul canale Slack corretto, registrato in `SlackOrder`, auditato e mostrato subito nella bacheca.
## 2026-09-22 - Attivazione importazioni operative MATRIXWS e listino cliente

- I task ordinari e schedulati di articoli, barcode e giacenze ora usano MATRIXWS (`500004/1`, `1006/1`, `1002/1`); anche le anagrafiche vengono importate via `500001/1`.
- L'import articoli aggiorna prezzo 1, prezzo 3, costo e aliquota IVA quando restituiti; se manca `M-PREZZO(3)`, mantiene il prezzo legacy. Il batch diagnostico disponibile non conteneva ancora quel campo.
- L'import clienti mappa `CF-PRLIST|100002|`: codice 1 -> prezzo 1; codice 3 -> prezzo 3; vuoto/altro -> prezzo 3. Se il campo è assente dalla risposta complessiva, non sovrascrive le preferenze già presenti.
- Gli snapshot articoli/barcode vuoti o inferiori all'80% dei dati correnti (quando il catalogo contiene almeno 100 righe) vengono bloccati prima della scrittura.
- Il database operativo non è stato modificato da questo intervento; occorre deploy del codice. La migration `j4d5e6f7a8b9` deve essere presente nell'ambiente.
## 2026-09-23 - Diagnostica 1011 e confronto EC_CLI

- Aggiunto al pannello MATRIXWS il test read-only `1011/1 - Situazioni contabili clienti`, con versione `20260100` coerente con il servizio verificato.
- Il worker confronta la risposta completa del batch con `EC_CLI.CSV` e con il relativo tracciato: conteggi, campi mancanti nel batch, campi senza equivalente nel file e presenza dei campi necessari all'import attuale.
- Il confronto è diagnostico e non modifica database o importazioni operative.
- Il primo test ha superato il limite generico di 15 minuti: `1011/1` elabora un archivio molto più grande. Il profilo usa ora 60 minuti di polling worker e la UI attende altri 5 minuti oltre quel limite.
- Il timeout osservato dopo circa un minuto era invece il read timeout della singola chiamata `/batch/response`. Il read timeout dedicato a `1011/1` viene ora passato esplicitamente al worker; il client globale mantiene il comportamento originale per gli altri test, incluso `1000`.
- MATRIXWS diagnostica 1011: l'avvio asincrono del batch viene accodato al worker insieme al polling, così le richieste HTTP non scadono mentre TeamSystem prepara il batch. Il confronto EC_CLI resta read-only.

## 2026-10-01 - Rubrica clienti nel contesto grafico condiviso

- `templates/registry/registry_book.html` e `templates/registry/contact_import_review.html` usano le classi pagina standard e la cache CSS aggiornata.
- `static/css/registry_tools.css` adotta i token `--ld-*` per superfici, testo, bordi, accenti, dimensioni touch e tipografia della rubrica, delle schede cliente e del flusso di importazione contatti.
- La modale di associazione contatto usa la modale standard spostabile/ridimensionabile; su touch mantiene controlli e pulsanti a larghezza piena e palette coerente con il tema.

## 2026-10-01 - Bacheca ordini nel contesto grafico condiviso

- `templates/route_orders/board.html` usa `ld-page`/`ld-page-standard` e sostituisce la palette hardcoded di plancia, pannelli, tabelle, ordini, stati e controlli con i token `--ld-*`.
- Le modali della bacheca usano `ld-modal-standard`, con superfici e tipografia coerenti e azioni a larghezza piena su touch; il dettaglio cliente mantiene la vista fullscreen.

## 2026-10-02 - Scala responsive uniforme per Home e modali

- Rimosse le moltiplicazioni cumulative che portavano i pulsanti della Home a font enormi sui dispositivi touch ad alta densita', causando sovrapposizioni con le icone.
- `static/css/style.css` usa ora un solo fattore `--ld-ui-scale`, calcolato dalla viewport CSS e limitato con `clamp`; font, padding, gap, icone e touch target vengono scalati proporzionalmente senza usare il device pixel ratio.
- `static/css/ld_modal.css` riusa lo stesso fattore per la tipografia mobile; le varianti low-resolution restano compatibili senza un secondo percorso di moltiplicazione.
- Aggiornati i versioning CSS in `templates/base.html` per invalidare la cache sui dispositivi gia' installati.

## 2026-10-02 - Correzione compatibilita' Samsung della scala Home

- Eliminata la divisione `vw` usata per ricavare un numero CSS: i browser Samsung ricevono ora fasce esplicite (`0.92`, `1`, `1.08`, `1.12`) in base alla viewport.
- Le vecchie regole touch ad alta risoluzione della Home vengono neutralizzate con selettori piu' specifici e con i token condivisi, evitando che padding, font e icone restino giganti su viewport CSS ampie.
- Versioning CSS aggiornato a `responsive-scale2`.

## 2026-10-02 - Home uniforme tra iPhone e Samsung S25

- Rimossa dalla scala globale la variante touch ad alta risoluzione che applicava una seconda interfaccia gigante ai telefoni con viewport CSS ampia.
- I dispositivi touch seguono ora lo stesso profilo mobile dell'iPhone; l'unica differenza resta il fattore `--ld-ui-scale` definito nel blocco responsive comune.
- Aggiornato il versioning a `responsive-scale3`.
## Contatti: modale unica Rubrica e Plancia (2026-10-07)

- Rubrica clienti/fornitori e Plancia ordini (giro e diretti) includono la stessa modale e lo stesso controller per inserimento manuale, importazione vCard e rubrica dispositivo quando supportata dal browser. Tema e scala comuni; modale sopra navbar e backdrop, contenuto scorrevole su smartphone.
- Nuovi contatti salvati tramite API Registry condivisa. Modifica dei telefoni legacy della Plancia conserva endpoint e altri recapiti tramite adattatore. Riapertura e recupero dagli errori ripristinano correttamente campi e pulsanti.
- Importazione vCard accetta anche fornitori: conserva destinazione, ricerca nella rubrica corretta e ritorna alla relativa rubrica dopo conferma. Nessuna migration.
- Verifiche: 24 casi browser su template/controller reali, due temi, mobile/desktop, picker disponibile/non disponibile, VCF, salvataggio, riapertura, errori e adattatore legacy; due test API per destinazioni cliente/fornitore. Rubrica nativa resta subordinata alle capacita' del browser; su iPhone disponibile il flusso vCard. Verifica sui dispositivi fisici dopo deploy.
## Bacheca ordini: configurazione stati e cambio stato multiplo (2026-10-08)

- Nuovo comando Stati (ingranaggio su smartphone): modale comune al motore grafico per nome, ordine, codice dei nuovi stati, reaction Slack, visibilita' e stato finale. Estesa la tabella OrderStatus esistente; nessuna migration. API GET/PUT /kiosk/api/status-config con login e peso ruolo minimo 30, coerente con le operazioni della Plancia.
- Codici esistenti immutabili, reaction normalizzate e non duplicate, codice massimo 30 caratteri coerente con SlackOrder.status. Salvataggio atomico. Stati esistenti non eliminati; colonne visibili con ordini non nascondibili. Acquisito resta iniziale, visibile e non finale. Reaction cambiate usate nei prossimi cambi, senza riscrivere messaggi precedenti. Configurazione riletta al refresh periodico, senza ricostruire colonne se invariata e conservando i dati dopo un errore transitorio.
- Seleziona (checkbox su smartphone) abilita selezione delle schede, Seleziona visibili, Svuota e Operazioni. Come richiesto, sola operazione massiva: cambio stato. Schede raggruppate includono tutti gli ordini, selezione conservata al refresh/filtri e ripulita per ordini non piu' presenti. Conferma esplicita con conteggio, API singola riusata in sequenza, esiti parziali visibili e retry limitato ai fallimenti. Drag disabilitato durante selezione; chiusura della modale bloccata durante l'esecuzione.
- Stati finali da DB rispettati per chiusura/visibilita' giornaliera, indicatori consegna, riprogrammazione/giri e ricerca ordini aperti Slack; riapertura cancella closed_at. Corretto confronto dei timestamp UTC con la data locale vicino a mezzanotte. Downgrade verso stato senza reaction rimuove quelle superiori. Errori di sync Slack segnalati come warning dopo salvataggio locale; logica cumulative/upgrade reaction esistente conservata.
- Verifiche: 7 test API/DB SQLite isolato e Slack simulato (persistenza, permessi, validation/atomicita', reaction, finale custom, riapertura, warning), 13 test regressione allegati; 8 casi browser reali con due temi e 320/360/430/1440px per configurazione, ordine, escape label, riaperture, gruppi, refresh, risultato parziale e retry; 8 casi catena iframe/viewport mobile compatta a 320/360/390/430px. Screenshot smartphone/desktop ispezionati, sintassi JS e diff check passati. Nessuna modifica effettuata su DB o messaggi Slack di produzione; dopo deploy verificare emoji personalizzate e selezione sui dispositivi reali.
## Bacheca: creazione e cancellazione colonne accessibili (2026-10-08)

- Nuova colonna spostata nel footer fisso della configurazione, sempre accessibile anche su smartphone; nuova riga portata in vista e campo nome focalizzato. L'aggiunta precedente era in fondo alla lista scorrevole.
- Elimina colonna disponibile sulle righe: la rimozione viene applicata soltanto con Salva, Annulla la ripristina. API riceve deleted_codes espliciti, verifica assenza di ordini anche per colonne nascoste, e cancella OrderStatus nella stessa transazione del resto della configurazione. Ordini ed eventi storici non vengono eliminati.
- Stati personalizzati vuoti eliminabili. Codici richiamati dai flussi esistenti (acquisito/listato/controllato/evaso e cancellazione) protetti dalla cancellazione, con motivo visibile; restano configurabili nome, ordine e reaction. Colonne occupate richiedono prima lo spostamento degli ordini tramite cambio stato massivo. Cache JS tools2.
- Verifiche: 9 test API/DB isolato passati, incluse creazione->cancellazione custom, rifiuto colonne occupate/protette e nessuna cancellazione ordini; 8 casi browser due temi e mobile/desktop passati, pulsante Nuova colonna nel footer, eliminazione esplicita/salvataggio e ricostruzione colonne. Sintassi JS/diff check passati. Da verificare sui dispositivi dopo deploy.
## Prima bozza bacheca fornitori e telefoni Plancia (2026-10-08)

- Letta via API GET la bacheca Trello Scarichi - Ufficio (https://trello.com/b/XHlOYUhZ/scarichi-ufficio): otto liste e campioni di schede/etichette. Nessuna modifica/importazione di schede Trello. Colonne iniziali: In Arrivo, In Attesa dei Lotti, Da Caricare, Caricamento in Magazzino, Prezzi da inserire, Anomalie da Gestire, Ultimate, da completare (VITO).
- Nuova /supplier-orders/board nella sezione gia' esistente Ordini fornitori, con link da gruppi/giacenze e menu Bacheca fornitori (peso 40). Stesso motore grafico/tema delle bacheche, colonne scorrevoli e navigazione per colonna, ricerca locale, schede manuali con titolo, fornitore Rubrica facoltativo, arrivo previsto, riferimento e note/anomalie. Modifica, spostamento tramite selettore o drag desktop, archiviazione e ripristino. Nessun collegamento Slack o sincronizzazione Trello; regole specifiche/configurazione colonne da definire nel prossimo confronto.
- Modelli indipendenti SupplierBoardColumn/SupplierBoardCard; estese route supplier_orders.py con API lettura e POST/PUT schede. Validazione fornitore attivo kind=supplier, campi/date/stato e ruolo >=40. Query nomi fornitori limitata ai campi necessari, senza caricamento delle altre relazioni Rubrica.
- Migration m8b9c0d1e2f3 (parent l7a8b9c0d1e2): due tabelle, indici, otto colonne iniziali e voce menu. Richiede flask db upgrade al deploy, prima del riavvio/apertura della nuova pagina. Nessuna migrazione eseguita in produzione da Codex.
- Telefoni: letto in produzione AR SOLITO BAR SNC, registry 2957. Un contatto telefonico attivo Maria Elena Piacentini, numero finale 7412, confermato dall'utente come mancante; anche _phone_contacts di produzione lo restituiva. Il riepilogo mobile nascondeva l'intera cella Contatti: ora i numeri chiamabili sono direttamente nel riepilogo di entrambe le viste Giro/Diretti, con nome/numero distinti e accessibilita' dei link (rimosso aria-hidden). Nessuna modifica ai dati o all'import contatti. CSS Plancia phones2.
- Verifiche: 5 test API/DB isolato (CRUD, fornitore valido/non cliente, date/input, permessi, archivio/ripristino, upgrade/downgrade e menu/otto colonne), 10 casi browser due temi e 320/360/430/768/1440px, screenshots desktop/mobile ispezionati; telefoni visibili e contenuti nelle celle in entrambe le viste su 320/360/430/1440px, 24 casi regressione modale contatti condivisa passati. Sintassi JS/diff check passati. Dopo deploy+migration rivedere la bozza e verificare il numero sul dispositivo reale.


## 2026-10-15 — Albero Home, badge Attività e rami collassabili

- Home carica fino a cinque famiglie complete, con principale e sottoattività autorizzate, incluse le completate pinnate. Il limite non taglia i rami.
- Titoli dei nodi con figli sono pulsanti accessibili (aria-expanded): aprono/chiudono il ramo in Home e nell’area Attività. Stato conservato durante polling e aggiornamenti della pagina corrente.
- Menu Attività: badge iniziale lato server e aggiornamento ogni 30 secondi, anche per operativi; somma attività aperte visibili e avvisi di esito non letti della lavorazione corrente. Mantiene gli altri conteggi nei menu antenati.
- Endpoint GET /activities/api/badge autenticato, senza modifiche schema. Asset attività6 / menu support2.
- Verifica: 41 test Python (13 albero + 28 attività/esiti), quattro suite Node (albero/collasso, badge/aggregazione, creazione, service worker), sintassi JS/Python, Jinja incluso navbar, head Alembic unico e logging dedicato/aggregato: OK. QA visiva browser resta da eseguire per il limite Edge già documentato.
- Nessun deploy effettuato. Per queste sole modifiche aggiornare codice e riavviare web; resta necessaria la migrazione y0b1c2d3e4f5 se non ancora applicata per le implementazioni precedenti.


## 2026-10-15 — Notifiche per tutti gli eventi delle attività

- Ogni evento crea avvisi transazionali per incaricati e destinatari dell’esito: creazione, presa in carico/rilascio, completamento/non necessario, annullamento/riapertura, modifica, sottoattività e allegati/foto aggiunti o rimossi. Stessi criteri utente/ruolo esatto/peso minimo, ruoli attivi e deduplicazione per evento/utente. Le sottoattività avvisano anche gli incaricati della principale.
- I cambi destinatari notificano vecchio e nuovo insieme di utenti. Retry idempotenti, no-op, errori e rollback non generano avvisi duplicati o orfani.
- Push accodate dopo risposta riuscita e commit; recupero periodico già esistente in caso di broker/VAPID indisponibili. Testo specifico per evento con autore e nota/esito, senza derivare l’azione dallo stato corrente.
- Home e Attività mostrano “Notifiche attività”; badge include tutti gli avvisi non letti. Restano consultabili e inviabili anche gli avvisi di cicli precedenti. La ricevuta dà lettura del ciclo corrente, senza nuovi permessi di modifica; un destinatario rimosso non accede ai cicli successivi. Link e URL push rispettano questa visibilità.
- Nessun backfill degli eventi storici privi di avviso, nessuna nuova migrazione. Asset attività7. Al deploy riavviare web e worker notifiche; mantenere Beat attivo per recupero periodico. Le migrazioni precedenti fino a y0b1c2d3e4f5 restano necessarie se ancora da applicare. Nessun deploy eseguito da questa sessione.
- Verifica: 48 test Python (28 attività/esiti, 13 albero, 7 nuovi eventi), 5 suite Node (creazione, albero/collasso, badge, notifiche UI, service worker), sintassi, Jinja, head Alembic unico e logging dedicato/aggregato: OK. QA visiva e push su dispositivo reale non eseguite; limite Edge già documentato.


## 2026-10-15 — Modale tabellare codici fornitore

- In Gestisci prodotti, “Definisci codice fornitore / descrizione” apre una modale dedicata al posto della fisarmonica con selezione a tendina.
- Tabella: descrizione prodotto (con descrizione PDF facoltativa), codice interno/matrice con elenco varianti, codice fornitore facoltativo e Salva per riga. Una riga per matrice, coerente con la condivisione dei dati tra varianti. Salvataggio tramite endpoint product-settings esistente, senza modifiche backend/schema.
- Passaggio fra modali serializzato dopo hidden.bs.modal, entrambe montate nel body; ritorno al gruppo corrente senza reload intermedio. Handler e pulsanti ripristinati alla riapertura, chiusura bloccata durante salvataggio e conferma per scartare modifiche reali non salvate. Il salvataggio di una riga conserva gli altri campi modificati.
- Tabella con scorrimento orizzontale su schermi piccoli, colori e dimensioni del tema condiviso; asset settings2.
- Verifica: suite Node dedicata (raggruppamento varianti, codice vuoto, salvataggio, errori, modifiche pendenti, chiusura/riapertura), 7 test Python workflow ordini, sintassi JS, Jinja/ID univoco e git diff --check: OK. Verifica visiva nel browser non eseguita per il limite Edge già documentato.
- Nessuna migrazione o deploy eseguito. Aggiornare codice e riavviare web per attivare questa modifica.


## 2026-10-16 — Spese contanti fuori cassa e totale versabile

- Verifica produzione eseguita solo in lettura: giornata 15/10/2026 (cash_day 237), pagamento spesa 125, contanti, flag *, fuori cassa, EUR 86,40. Il versabile giornaliero calcolato era EUR 497,35; con la correzione locale sugli stessi dati è EUR 410,95. Nessun movimento, chiusura o snapshot di produzione modificato dalla sessione.
- Formule Python e SQL rapide: le spese contanti aziendali fuori cassa (* e **) riducono versabile giornaliero/residuo e saldo progressivo; non riducono cassetto, incasso fisico o quadratura. Le spese in cassa continuano a essere sottratte una sola volta.
- Progressivo SQL e dettaglio versabile allineati (riga negativa “Spesa contanti fuori cassa”).
- Snapshot: soglia minima 3 e marcatore esplicito off_cash_versabile_calculation_version=1 nei totali. Revisioni alte di snapshot vecchi non bastano a considerarli aggiornati. Le basi del progressivo prive del marcatore vengono ignorate e ricostruite dai movimenti; preview/report archiviati obsoleti ricalcolano i totali correnti senza riscrivere il vault.
- Verifica: 18 test Python di cassa, 8 casi Node report, diff --check: OK. Coperti flag, metodi, spesa mista dentro/fuori cassa, depositi intermedi, centesimi, saldo negativo, progressivo e snapshot vecchi/nuovi, dettaglio e giornata chiusa.
- Nessuna nuova migrazione. Per attivare aggiornare il codice e riavviare web; deploy non eseguito in questa sessione. Dettagli: docs/cash_off_cash_expenses.md.


## 2026-10-19 — Registrazione: errori visibili e salvataggio affidabile

- Riprodotto localmente un blocco: DateField senza Optional rifiutava la data di nascita vuota, benché non fosse dichiarata obbligatoria. register.html non mostrava alcun errore di validazione: invii non validi sembravano non fare nulla.
- Data di nascita ora esplicitamente facoltativa. Riepilogo e messaggi vicino ai campi (in italiano, incluso CSRF scaduto), conservazione dei dati non sensibili, istruzioni sui campi obbligatori/password e link recupero password.
- Spazi esterni normalizzati nei dati; email normalizzata e confronto senza distinzione maiuscole/minuscole per registrazione e login. Lunghezza email limitata ai 150 caratteri del modello; duplicati gestiti nel modulo. Nessun account preesistente modificato.
- Utente/ruolo customer/richiesta Horeca/ticket salvati atomicamente prima dell’email. Un guasto SMTP o della configurazione mittente non annulla l’account e la richiesta resta nella coda staff; errori DB annullano l’intera transazione con messaggio comprensibile.
- Rimossa la registrazione dell’HTML completo della pagina tramite log_task per register: diagnostica auth con soli nomi dei campi falliti, identificativi e tipi di errore; nessuna password, token o dato del form nei nuovi log.
- Log produzione letti esclusivamente in forma aggregata: nessuna eccezione di registrazione registrata nei log recenti consultati. Il vecchio flusso non tracciava gli errori di validazione; non è quindi possibile attribuire con certezza i casi segnalati. Nessun utente creato e nessuna email reale inviata in produzione.
- Verifica: 14 test isolati con modulo/template reali, DB SQLite e SMTP simulato; coperti data vuota/valida/non valida, errori visibili e dati conservati, email duplicate/lunghe, login normalizzato, Horeca e fallimenti SMTP/mittente/DB, ruolo mancante, CSRF e logging senza valori sensibili. Sintassi Python/Jinja e diff --check: OK. Verifica visiva browser non eseguita (limite Edge già noto).
- Nessuna migrazione; aggiornare codice e riavviare web. Deploy non eseguito in questa sessione. Dettagli: docs/registration.md.

## 2026-10-19 — Migrazione grafica Impostazioni e modali
- Estesa a tutte le pagine sotto `templates/settings/` la shell grafica condivisa con token dell’app (`settings-page` / `ld-page-standard`) e standardizzato il componente modale `ld-modal-standard`.
- Aggiunti `static/css/settings_ui.css` e `static/js/settings_ui.js`, caricati dal layout per le rotte `/settings`: layout responsive, colori e dimensioni basati sui token tema, montaggio modali direttamente nel `body` e ripristino dello stato dei pulsanti submit all’apertura/chiusura.
- Ruoli e Autorizzazioni: la modale “Nuovo ruolo” e tutte le modali della pagina usano il nuovo componente e il contenitore non intercetta più l’area della pagina; rimosso il punto di fragilità dei modali legati allo stacking/overflow della schermata.
- Verifica: nessun test automatizzato eseguito in questo intervento. Revisione statica del diff e dei riferimenti a CSS/JS; nessuna migrazione DB.
- 2026-10-19 follow-up: apertura della modale “Nuovo ruolo” collegata a un handler esplicito dopo il mount nel `body`, con fallback Bootstrap attivo (`backdrop`, tastiera, focus); forzata la separazione z-index backdrop/modale e rinnovato il cache-buster degli asset settings.


## Soglie autorizzative associate ai ruoli (2026-10-19)

- I controlli delle route, delle viste, dei prezzi e delle notifiche usano ora il peso corrente del ruolo minimo richiesto (staff, office, admin, dev o customer), con risoluzione centralizzata in `tools/role_required.py`. La mappatura legacy 20/30/40/100 e 500+ viene gestita solo dal resolver centrale; tutti i controlli applicativi che prima confrontavano direttamente numeri sono stati convertiti a nomi di ruolo.
- Visibilità dei menu e soglie persistite delle attività risolvono i valori legacy attraverso il ruolo corrispondente corrente, così una modifica del peso del ruolo si riflette nei controlli. Le soglie delle attività operative usano la mappatura dei ruoli customer/staff/office/admin/dev.
- Verifica statica: parsing AST dei 43 moduli Python interessati e `git diff --check`, entrambi superati.


## Correzione soglia del menu per ruolo associato (2026-10-19)

- Le voci menu salvano ora `minimum_role_id` e la visibilità confronta il peso corrente dell’utente col peso corrente del ruolo selezionato. La modale usa l’ID ruolo e non accetta pesi liberi; i menu esistenti vengono associati dal valore storico tramite la migrazione `z1c2d3e4f5a6`.
- Risolto il percorso residuo in `tools/app_factory.py` che filtrava ancora menu e sotto-menu con `Menu.weight <= user_role_weight`; ora carica i menu visibili e filtra con la soglia associata.
- Verifiche statiche: parsing dei moduli Python modificati, `node --check` sul JS menu e `git diff --check`.


## Accessi configurabili per funzione (2026-10-19)

- Aggiunti tile Impostazioni, schermata e API per scegliere soglia minima dinamica o ruoli ammessi per ogni endpoint protetto con `@role_required`. Le soglie usano sempre il peso aggiornato del ruolo selezionato; gli endpoint mantengono i default se non configurati.
- Aggiunta migrazione `z2d3e4f5a6b7_function_access_policies`. Il caricamento navbar usa un percorso compatibile con lo schema precedente alla migrazione menu per evitare che la nuova colonna FK lasci il menu vuoto durante il rollout.


## Diagnostica HTTP 500 post-deploy (2026-10-19)

- Riproduzione locale: app factory avvia e registra 527 route; `/settings/` redirige al login. Le route pubbliche `/` e `/auth/login` rispondono 500 in questo ambiente perché il DB locale è vecchio/non contiene lo schema aggiornato; non è stato possibile leggere il DB o i log di produzione.
- Resa più tollerante la lettura della policy: ogni eccezione DB durante il caricamento di `FunctionAccessPolicy` ripiega sui permessi del decoratore. Necessario acquisire il traceback del 500 live per identificare eventuali cause specifiche dell’istanza.
## Funzioni Agente (2026-10-20)

- Implementate le tre funzioni annotate: switch listino Horeca/Enoteca; riepilogo contabile dei clienti assegnati con apertura delle partite aperte; rubrica contatti limitata agli stessi clienti, in sola lettura.
- L'ambito è applicato lato server anche a URL/API e foto dei contatti. Sono incluse assegnazioni individuali e per zona. I tre collegamenti sono disponibili nella Home degli utenti Agente.
- Test mirati: 12 passati (`test_warehouse_price_filters`, `test_agent_customer_assignments`, `test_agent_portal`). Nessuna migrazione nuova; per gli ambienti va già applicata `z3e4f5a6b7c8_agent_customer_assignments`.

## Migliorie portale agente (2026-10-20)

- Listino prodotti con passaggio Tabella/Catalogo e immagini, valori zero distinti dai mancanti; placeholder danneggiati in IVA e prezzi sostituiti con trattino corretto.
- Situazione clienti allineata all’aggregazione contabile per cliente/codice e `registry_id`, inclusi saldi negativi; totale scoperto, ricerca nome/codice/città, filtro solo saldi positivi e accesso diretto alla scheda cliente.
- Rubrica agente: ricerca e assegnazione di anagrafiche esistenti della rubrica aziendale al singolo agente, poi condivise in entrambe le viste; validazione server-side e protezione duplicati. Nessuna nuova migrazione.
- Verificati 14 test mirati, parsing Jinja/JavaScript e registrazione route app factory.

## Bacheca ordini fornitori: allegati e attività all'arrivo (2026-10-23)

- Le card mostrano i file allegati caricati, oltre al PDF ordine generato. Nella modifica della scheda, i nomi dei file hanno colori leggibili sullo sfondo del dialog.
- In “Merce arrivata”, ogni attività standard consente di includere separatamente gli allegati della scheda e il PDF prodotto da Crea ordine. La modale si apre direttamente dalla bacheca, senza navigare alla pagina Attività. La creazione personalizzata ha titolo, descrizione, incaricati, destinatari e selezione indipendente dei file; scrivere nei campi la attiva automaticamente.
- Le sezioni hanno highlight con colori diversi. Corretto il submit: i selettori CSS venivano passati alla funzione che cerca ID, causando errori sia nella selezione automatica sia nella preparazione dell’invio; il recupero errori ora riattiva sempre pulsanti e campi.
- L'API accetta soltanto file appartenenti alla scheda selezionata e ne copia il contenuto tra gli allegati delle attività; il controllo idempotenza include titolo, descrizione e file. Nessuna migrazione.
- Verifica: `tests/test_activities.py` (24 test) superato, compresi personalizzata, copia indipendente, retry e rifiuto di allegati di altre schede; `node --check` sui due script UI e `git diff --check` superati. Verifica browser non eseguita.

## 2026-12-01 - Aggiunta pacchi dentro l'ordine festivita

- Il comando Aggiungi ordine e nella scheda dell'ordine: accoda pacchi alla stessa scheda, senza creare un nuovo ordine in bacheca. Nuovo pacco da zero oppure copia modificabile di una composizione prototipo/proposta/variazione, cercabile anche su altre schede e su schede archiviate.
- Sorgente compatta separata dal dettaglio articoli; la composizione d'origine non viene mutata. Non si copiano cliente, consegne o progressivi. Ordine approvato: variazione approvata con riallineamento fabbisogno; prototipo/proposta: nuova versione coerente con lo stato in definizione. Conserva pacchi esistenti, preparati e consegne.
- Aggiunta protetta dalla revisione corrente. Nessun modello o migrazione nuova; cache asset holiday8. Aggiornati docs/holiday_orders.md e project_map.md.
- Verifiche: 37 test Python holiday_orders e 12 suite Node, inclusa test_holiday_add_order.mjs; controlli sintassi JS superati. QA visiva non eseguita per il limite browser gia documentato. Nessuna modifica DB operativo o deploy.

## 2026-12-01 - Bacheca ordini festivita con agenda consegne

- La vista desktop riserva una colonna laterale alla lista ordini, ordinata per data consegna richiesta e collegata ai filtri di ricerca/festivita. Clic su riga apre la scheda; sono visibili prossima destinazione e stati da preparare, in lavorazione, pronti alla consegna e completati. Su viewport stretti la lista va sotto la bacheca.
- Il completamento si registra al raggiungimento del totale consegnato, con data locale Europe/Rome persistita e barrata nella lista. Se l'ordine approvato viene ampliato, riapre e azzera la data. Migrazione za1b2c3d4e5f aggiunge completed_on e valorizza gli ordini storici completi quando sono disponibili gli eventi.
- Verifiche: 39 test Python holiday_orders e test Node dedicato alla lista/statusi/date; sintassi JS, head Alembic singolo e diff check OK. QA visiva non eseguita. Nessun deploy o aggiornamento DB operativo eseguito.

## 2026-12-01 - Riepilogo approvvigionamenti e ricerca articoli

- Aggiunto pulsante Approvvigionamenti nella testata, con riepilogo accorpato per codice catalogo e, per prodotti manuali senza codice, per descrizione. Totali distinti Da ordinare/In arrivo, dettaglio degli ordini contributori; schede archiviate escluse. Riepilogo calcolato dai dati di disponibilita gia inclusi nella bacheca, senza nuova route o migrazione.
- Gli editor di composizioni e Aggiungi ordine ricercano attivamente in `/search/lista_articoli` includendo prodotti senza giacenza. La scelta compila codice e descrizione; la descrizione resta modificabile e puo essere compilata manualmente per prodotti personalizzati.
- Documentazione in docs/holiday_orders.md e project_map.md. Aggiornata cache asset a holiday11. Verifica automatica non eseguita in questa modifica; deploy non eseguito.

## 2026-12-02 - Contrasto e destinazioni per tipo pacco festivita

- Bacheca e modali festivita: testi secondari, queue, tabelle, risultati ricerca e badge ora usano colori leggibili sulle superfici chiare; cache asset aggiornata a holiday12.
- Le destinazioni di consegna possono riferirsi al tipo della composizione proposta. Ogni tipo si divide tra piu righe/indirizzi; scheda e avanzamenti mostrano il nome del pacco. Validazione server-side delle quantita per tipo, anche al cambio di proposta. Le righe storiche senza tipo restano valide.
- Modello e migrazione `zb1c2d3e4f5a` aggiungono `package_type_key`. Verifiche automatiche ancora da eseguire; nessun upgrade DB operativo o deploy effettuato.

## 2026-12-02 - Titoli bianchi e guida consegne festivita

- Titolo della bacheca, intestazioni colonne, contatori e titoli di tutte le modali festivita impostati in bianco sui rispettivi fondi scuri.
- Nell'editor destinazioni aggiunta guida con esempio cesti/valigette, selezione tipo resa esplicita, pulsante rinominato in Aggiungi destinazione e riepilogo quantita allocate per tipo. Cache asset holiday13.
- Aggiornata docs/holiday_orders.md. `node --check static/js/holiday_fulfillment.js` e `git diff --check` superati; suite test non eseguite. Nessuna modifica al DB operativo.

## 2026-12-02 - Trasferimento destinazioni festivita alla plancia Ordini

- I sottotitoli della bacheca festivita sono arancio leggibile sul fondo scuro e quello cliente nelle modali e celeste; cache asset aggiornata a holiday15.
- Per le righe Consegna della scheda festivita, Metti in consegna crea o riusa la scheda cliente nella plancia Ordini. Include composizione e quantita dei pacchi, luogo e data, riferimenti, cliente e recapito. Mostra i giri attivi associati al cliente, gestisce la scelta se sono multipli e impedisce duplicati tramite FK sulla destinazione.
- Migrazione `zc1d2e3f4a5b` aggiunge il riferimento nullable alla scheda della plancia. Richiede `flask db upgrade`; nessun upgrade operativo eseguito. Sintassi Python/JS, mapping SQLAlchemy e `git diff --check` superati; suite test non eseguite.

## 2026-12-02 - Giri estemporanei per consegne festivita

- Il pulsante Metti in consegna apre la scelta del giro: preseleziona un giro associato al cliente quando presente e mostra comunque tutti i giri attivi, marcando quelli estemporanei. Non cambia l'appartenenza permanente ai giri.
- La plancia Ordini include le schede di consegna estemporanea per clienti non associati al giro selezionato; restano incluse anche con il filtro Solo clienti con ordine.
- Aggiornata docs/holiday_orders.md. Sintassi Python/JS, mapping SQLAlchemy e `git diff --check` superati; suite test non eseguite. Nessun nuovo schema o modifica DB.


## Layout etichette: secondo campione fisico (2026-12-05)
- Margine finale portato a 4 mm; il testo parte a 3,4 mm dal bordo iniziale, 2 mm più avanti rispetto al primo campione. Prezzo e pannello riga 4 condividono una singola linea nera da 0,5 mm.
- Testi nelle aree rosse bianchi con ombreggiatura nera; font/dimensioni richiesti in anteprima e raster: Gill Sans Ultra Bold Condensed 12 pt, Berlin Sans FB Demi 20 pt, Rockwell Extra Bold 22 pt.
- Verifica font server: i tre font commerciali non sono installati su Ubuntu. Il raster diretto usa fallback DejaVu Sans Condensed Bold / DejaVu Sans Bold / DejaVu Serif Bold; per una resa identica servono i font con licenza sul server. Campione corretto inviato alla Brother: richiesta IPP print-7; verifica fisica in attesa.


## Etichetta ridotta per tolleranza taglio (2026-12-05)
- Renderer e anteprima scalano uniformemente al 95% e centrano la grafica sul formato nastro invariato (70 x 25,4 mm), aumentando il margine su tutti i lati senza deformare il layout.
- Campione inviato alla Brother: richiesta IPP print-8; utente riferisce che la riduzione non si nota; verifica fisica non superata. Cache asset etichette aggiornata a labels7.


## Stampa etichette da Prezzi rapidi (2026-12-05)
- Prezzo ridotto da 22 a 21 pt nel renderer e nell anteprima.
- Nei risultati Prezzi rapidi e disponibile Stampa Etichetta. La modale carica i 5 campi della scheda associata alla famiglia; se assente lascia i campi vuoti. Suggerisce Standard/Catalogo tramite le parole chiave e consente di cambiare modello e scegliere 1 o 2 copie.
- Il submit salva o aggiorna ProductLabel e ProductLabelArticle, poi invia un PNG diretto alla Brother via CUPS lp; errore di stampa mostra che la scheda e stata salvata. Accesso staff/agenti come Prezzi rapidi. Nessuna nuova migrazione.
- Host e queue stampante configurabili con LABEL_PRINTER_HOST e LABEL_PRINTER_QUEUE (default 192.168.1.125:631 e print). Il taglio resta manuale; 2 copie sono un unico job. Suite di test non eseguite. Deploy non eseguito. git diff check superato.

## Correzione modale stampa etichette (2026-12-05)

- La modale quick-label restava dietro il backdrop Bootstrap: `style.css` imposta il backdrop globale a z-index 12040, mentre la modale non standard rimaneva a 1055. Assegnato z-index 12050 a `.quick-label-modal.modal` e aggiornato il cache-buster del CSS a `prices-label-modal1`.
- Verifica statica dei livelli CSS e aggiornamento docs; nessun invio di stampa o deploy eseguito.

## Utility articoli assenti da MatrixWS e indicatore Prezzi rapidi (2026-12-16)

- Developer > Utility > Articoli non più in gestionale confronta uno snapshot MatrixWS validato con l'archivio attivo e propone archiviazione con storico, fusione verso un codice presente oppure cancellazione definitiva con anteprima dei riferimenti. Snapshot e azioni sono registrati; operazioni vincolate o fusioni in conflitto si annullano senza confermare modifiche.
- `models.py` esclude gli articoli archiviati dalle query ORM ordinarie; l'import MatrixWS li cerca anche tra gli archiviati e li riattiva quando ricompaiono. Migrazione `zm1a2b3c4d5e` crea campi, audit, snapshot e menu Developer > Utility.
- Prezzi rapidi non mostra più il comando Stampa etichetta per riga. L'indicatore sticky in alto mostra il listino effettivo del profilo e resta aggiornato con la risposta della ricerca.
- Documentazione: `docs/article_reconciliation.md`, `docs/quick_prices.md`. Nessuna azione su ERP o database di produzione. Non eseguiti test automatici; migrazione non applicata e deploy non eseguito.
- Follow-up migrazione: PostgreSQL rifiutava il nome del vincolo FK su `article_maintenance_actions.run_id` (oltre 63 caratteri). Accorciati e allineati i nomi dei nuovi vincoli nei modelli e nella migrazione; con DDL transazionale l'upgrade fallito dovrebbe essere stato annullato. Da ripetere `flask db upgrade` dopo aver aggiornato il codice.
- Diagnosi scansione MatrixWS: i log Developer remoti non hanno registrato la richiesta e il journal Gunicorn non mostra errori. Il task di import articoli del 16/12 ha letto 12.128 righe in circa 77 secondi; la nuova scansione sincrona superava probabilmente la soglia del web/proxy. Spostata la scansione in un task Celery con polling API protetto; gli errori MatrixWS/validazione sono restituiti alla pagina, i traceback tecnici restano in `logs/tasks.log`. Riavvio web e worker necessario.
- Lista candidati: mostra codice, descrizione e descrizione aggiuntiva in campi espliciti, origine `anagrafica LDApp` e assenza dal feed MatrixWS 500004/1 con data/ora della scansione. Asset `details1`.
- Contrasto Utility articoli: le superfici bianche non usano più il testo globale bianco; campi, placeholder, indicatori di provenienza, riepilogo e azioni hanno colori locali ad alto contrasto. Messaggi su sfondo scuro mantengono testo chiaro; cache CSS `contrast1`.
