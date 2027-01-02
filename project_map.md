## 2027-01-02 - Disposizione inserimento inventario

- La griglia .inv-entry in templates/inventario.html e static/css/inventario.css limita immagine e varianti all’altezza dei campi su desktop. selectArticle in static/js/inventario.js usa il prefisso prima del trattino come /search/riepilogo_varianti e ordina le varianti per rilevata decrescente e codice a parità.

## 2027-01-02 - Inserimento inventario da tastiera

- static/js/inventario.js usa requestSubmit per Invio e associa gli errori locali e server ai controlli visibili del form inventario. routes/inventario.py restituisce field oppure form_errors. Stili in static/css/inventario.css e vincoli in templates/inventario.html.

## 2027-01-02 - Quantità inventario

- tools/inventory_quantity.py ricalcola le quantità per routes/inventario.py. static/js/inventario.js sincronizza il campo formula e i controlli in templates/inventario.html. Migrazione af71c9d2b830 aggiunge formula_quantita nullable a inventario_righe e inventario_righe_versioni. Per coefficienti multipli il rispettivo cpp o ppc è NULL. Test in tests/test_inventory_quantity.py.

## 2027-01-02 - Filtro utente inventario

- POST /inventario/righe in routes/inventario.py accetta user_filter (ID), restituisce utenti del singolo inventario e data_ora dei movimenti. templates/inventario.html e static/js/inventario.js gestiscono i tre filtri solo nella vista Movimenti.

## Gestione inventario (2027-01-02)

- In routes/inventario.py la ricerca GET /inventario/articoli usa tools/article_barcodes.py come Prezzi rapidi e restituisce 20 risultati per pagina, barcode e coefficienti di confezionamento. Il salvataggio verifica inventario, data, deposito e articolo. Il dettaglio include i nomi utente nella query delle righe.
- templates/inventario.html, static/js/inventario.js e static/css/inventario.css gestiscono ricerca, scanner condiviso, annate, quantità e sette modali Bootstrap montate sul body. Chiudendo una finestra secondaria si torna al dettaglio. La selezione file invia il consenso alla sostituzione solo alla conferma.

## Link di pagamento Nexi con cliente e pratica contabile (2026-12-30)

- `AdministrationPaymentLink` ora si associa a un cliente e a una singola `CustomerPaymentCase`. Il campo cliente della pratica è facoltativo solo per `payment_link`, così un pagamento senza associazione resta in coda finché l'ufficio collega il cliente.
- `tools/payment_link_status.py` applica callback e riconciliazione periodica idempotenti. `tools/nexi_xpay.py` legge ReportPaymail del flusso classico; v2 usa Order Status API. Callback/report validano MAC/token, riferimento, importo e valuta.
- `routes/administration.py`, `templates/administration/payment_links.html` e `static/js/administration_payment_links.js` gestiscono ricerca, associazione, filtri e stato. Riepilogo link in `templates/partials/customer_payment_links.html`, incluso nel dettaglio contabile e nel portale cliente. `routes/customer_account.py` e `templates/customer_account/office_cases.html` espongono la pratica alla coda e al badge ufficio.
- `config/celeryconfig.py`, `config/tasks.py` e `tools/celery_contexts.py` schedulano la verifica ogni cinque minuti. Non aggiorna il saldo gestionale. Migrazione `zn2b3c4d5e6f_payment_link_customers.py`; istruzioni in `docs/payment_links.md`.

## Deploy produzione (2026-12-17)

- Dopo ogni push su `main`, eseguire via SSH `bash /home/tecno/sincronizza-app.sh` come utente `tecno` sul server `100.120.25.12`. Lo script fa pull di `origin main`, esegue `setup_env.sh` e riavvia `ld-flask-app.service`, `celery-worker.service` e `celery-beat.service`.
- Dopo l'esecuzione verificare head remoto, stato `active` dei tre servizi e HTTP 200 su `https://ldapp.ldenoteca.it`. Lo script non applica migrazioni DB.
- Se il push contiene una migration, leggere la migration e la revisione DB, poi eseguire sul server `git pull --no-rebase origin main`, `bash setup_env.sh` e `venv/bin/flask --app app.py db upgrade`. Solo dopo l'upgrade lanciare `sincronizza-app.sh` per il riavvio e la verifica standard. L'upgrade ordinario è a carico di Codex; fermarsi solo davanti a migrazioni distruttive o condizioni non sicure.
- Esecuzione del 2026-12-17: server già allineato al commit `dd96233`; dipendenze presenti, riavvio completato, tre servizi `active`, home HTTP 200.

## Utility articoli non più in gestionale (2026-12-16)

- `tools/article_reconciliation.py` legge e valida lo snapshot MatrixWS, crea un confronto paginato e gestisce archiviazione, fusione e cancellazione con audit. `config/tasks.py` esegue la lettura MatrixWS in Celery; `routes/developer.py` espone avvio/stato task e le API protette al ruolo Developer. `templates/developer/article_reconciliation.html` e `static/js/article_reconciliation.js` implementano polling, ricerca e azioni con conferma/impatto, mostrando codice, descrizioni, origine LDApp e risultato MatrixWS 500004/1.
- `Articoli.archived_at` e il listener ORM nascondono gli articoli archiviati; `tools/importazioni.py` li riconosce e riattiva al ritorno nel feed. Migrazione `zm1a2b3c4d5e_article_reconciliation.py` crea colonne/tabelle e menu Developer > Utility. Procedura e limiti in `docs/article_reconciliation.md`.

## Prezzi rapidi: listino sempre visibile (2026-12-16)

- `tools/quick_prices.py` risolve il nome leggibile del listino autorizzato; `templates/search/quick_prices.html` e `static/css/quick_prices.css` mostrano un indicatore sticky aggiornato da `static/js/quick_prices.js`. Rimosso il pulsante Stampa etichetta dalle righe; la funzione resta nella pagina Stampa etichette. Dettagli in `docs/quick_prices.md`.

## Import articoli, conflitti e retry MatrixWS (2026-12-15)

- `docs/import_errors_20261215.md`: diagnosi log; 326 errori per `.strip()` su descrizione facoltativa null, con rollback dell'import. Poleepo invalid client/secret è stato esplicitamente rimandato. Schedule e credenziali non toccate.
- `tools/importazioni.py`: parser null-safe per testo opzionale, preserva valori numerici zero; `ConflictContext` evita query N+1 e deduplica i conflitti durante l'import. `tools/article_conflict_workflow.py` gestisce fingerprint semantici, regole recenti, istruzioni per campo, ricodifiche da mantenere separate, merge esplicito, revisioni e audit.
- `routes/settings.py`, `static/js/import_conflicts.js`, `templates/settings/import_conflicts.html`: conteggi unici, risoluzione istruita e deduplica amministrativa con audit. Cache service worker v36 esclude le API sensibili conflitti.
- Pulizia DB eseguita il 15/12: 3.932 pending -> 37 distinti; rimosse 3.895 copie identiche, backup completo sul server in `.codex_tmp/conflict_dedup_20261215T142030051351Z`, 28 audit. Verificati 165 risolti e 7.722 regole preservati, 0 copie residue. Nessuna modifica ad articoli/prezzi.
- `tools/matrixws_client.py` e `tools/preferences.py`: retry configurabili e limitati al polling sicuro del medesimo UUID; mai ripetuto l'avvio di un batch ambiguo. Nessuna variazione cron.
- Test: 28 unittest Python, test Node UI conflitti e service worker passati; profilo sintetico percorso import. Codice in attesa di deploy/restart web+worker; nessuna migrazione schema. Cocktail in pausa.

## Fusione esplicita e messaggi leggibili conflitti (2026-12-15)

- `tools/article_conflicts.py:merge_articles` ora permette descrizioni diverse quando l'utente sceglie Fondi: trasferisce riferimenti sul codice nuovo e conserva anagrafica/prezzi attuali del nuovo codice. Restano i controlli su confezionamento, etichette diverse, chiavi esterne e collisioni.
- `static/js/import_conflicts.js` conferma chiaramente la scelta e avvisa delle descrizioni discordanti; errori API mostrati nel feedback.
- `templates/settings/import_conflicts.html`: contrasto esplicito su testo, campi, messaggi, errori JSON e successo, cache JS `conflicts4`. Nessun DB operativo modificato; test non eseguiti in questo intervento.

## Reset pendenti e importazione di confronto (2026-12-15)

- Produzione al commit `7d427e6`. I 77 conflitti pending sono stati marcati `skipped` con 77 audit `RESET_PENDING`; backup record e azioni con checksum: `/home/tecno/ld-flask-app-working/.codex_tmp/article_conflict_reset_20261215T182814922249Z`. Non cancellati risolti né regole.
- Import MatrixWS successiva (ImportRun 678): 12.128 righe; 12.126 invariate, nessuna creazione/aggiornamento, 2 saltate; zero codici duplicati o righe invalide; prezzo3 presente. Generati nuovamente 77 casi unici (70 descrizioni, 7 ricodifiche), prova che il conteggio riflette il confronto attuale tra feed e anagrafiche.

## Pannello conflitti e foto lotti bacheca fornitori (2026-12-15)

- `templates/settings/import_conflicts.html`: foreground/background espliciti e ad alto contrasto per istruzioni, select e pulsanti del pannello azioni; cache client `conflicts5`.
- `static/js/supplier_board.js`: `lotPhotos` viene renderizzato solo in `#supplierCardLotPhotos` dentro la scheda aperta, non nel frontespizio delle card. Template asset cache `lot-photos-detail1`.
- Verifica Node: `tests/test_import_conflicts.mjs` e `tests/test_supplier_history_ui.mjs` passano; quest'ultimo verifica assenza foto nella bacheca e presenza nel dettaglio.

## Ricettario selettivo, preparazioni e costi cocktail (2026-12-15)

- tools/cocktail_catalog.py: preview_recipe/read_preview con token firmato a 1 ora, salvataggio esplicito da anteprima, omonimi distinti senza sovrascrivere IBA. tools/cocktails.py: esclusione seed da AppPreference, prepared_recipe, dosi personalizzabili e costing.
- tools/cocktail_planning.py: valori base per sinonimi/dosi, aggiunta ghiaccio opzionale, piani ingredienti/prodotti, quote e formati dimensionali, lookup Articoli e prezzi autorizzati dal resolver centrale. Costing Decimal: consumo, per-cocktail, confezioni aggregate/arrotondate, costi incompleti espliciti. Persistenza AppPreference cocktails.defaults/plan.<id>/hidden.<id>, revisioni e lock; nessuna migrazione.
- routes/cocktails.py: nuovi GET /preview, DELETE /recipes/<id>, GET/POST /defaults, POST /plan, GET /products (tutti sotto /developer/cocktails), guard dev non configurabile/no-store, errori 400/409/502/503. Index espone defaults/piani/fonti autorizzate; calculate accetta anteprima firmata e prodotti.
- static/js/cocktail_planner.js: modale ingranaggio con lifecycle/busy, ricerca/selezione esplicita prodotti, quote/formati/prezzi e salvataggio piani. cocktails.js: anteprima vs archivio, delete, dosi e prodotti, risultati/print dei costi; template e CSS aggiornati, cache cocktails4. Nessuna scrittura a prodotti/stock/ordini.
- tests/test_cocktail_planning.py e test_cocktail_planner.mjs con regressioni cocktail/catalogo/client/cache. Fixture visuale locale .codex_tmp/test_cocktail_planning_ui.py (Edge senza risultati DOM nella sessione); documentazione corrente docs/cocktails.md.

## Foto ricettario cocktail (2026-12-15)

- tools/cocktail_catalog.py: normalizzazione image_url da strDrinkThumb e validazione URL HTTPS drink del provider; recipe_photo recupera metadata per ricette note, con lookup ID o nome esatto per quelle iniziali, senza scritture DB.
- routes/cocktails.py: GET /developer/cocktails/photo con guard dev e no-store. templates/functions/cocktails.html e static/js/cocktails.js: figura con alt/attribuzione, stato e fallback, metadata cache per pagina e abort/generazione al cambio cocktail. CSS responsive foto/testo e stampa 40 mm, asset cocktails3.
- Test catalogo/client estesi a foto nuove/pregresse/locali, validazione URL, accesso, cambio selezione/load/error e cleanup. Nessuna nuova tabella/migrazione/dipendenza; note in docs/cocktails.md.

## Ricerca barcode con annate per prezzi/etichette (2026-12-14)

- tools/article_barcodes.py: barcode_family_filter risolve tutte le associazioni tramite id_art canonico o cod_art legacy e genera il filtro base/base-* con escape dei caratteri LIKE, secondo la convenzione di Informazioni articoli.
- tools/quick_prices.py usa il resolver per entrambe le viste prezzi e il lookup articoli delle etichette; metadata barcode_search e paginazione, listini/IVA/permessi invariati. routes/product_labels.py:archive usa lo stesso filtro sulle associazioni ProductLabelArticle per recuperare schede delle altre annate.
- static/js/quick_prices.js e product_labels.js: invito a scegliere l'annata dai risultati; ricerca etichette estesa a pagine precedenti/successive. Template con cache prices-vintages1/labels-vintages1; scanner.js e Informazioni articoli invariati.
- Test Python e Node estesi a espansione famiglia, precedenza canonica, wildcard, famiglie estranee, 25 annate/paginazione e selezione esplicita. Nessuna migrazione/dipendenza; procedure in docs/quick_prices.md e docs/product_labels.md.

## Archivio cocktail e provider online (2026-12-12)

- tools/cocktail_catalog.py: adapter TheCocktailDB search/lookup, normalizzazione con misura originale, conversioni/frazioni e q.b. non inventati; timeout/host fisso/limite risposta. Persistenza JSON condivisa in AppPreference con prefisso cocktails.recipe., deduplica e riuso senza chiamata remota. tools/cocktails.py combina catalogo iniziale e archivio DB senza cache di processo; calcolo esteso alle unita manuali.
- routes/cocktails.py aggiunge GET /online e POST /download sotto /developer/cocktails, stessi guard dev e no-store; errori CatalogError 502 e SQLAlchemy 503/rollback. tools/preferences.py definisce cocktails.api_key come segreto/config COCKTAILDB_API_KEY (default sviluppo 1).
- cocktails.html/js/css: ricerca online automatica su zero risultati locali e pulsante dedicato, selezione Scarica/salvataggio, fonte e dose originale/note, unita manuali; abort/generazione/cache ricerca limitata alla pagina e serializzazione download. Asset cocktails2, esclusione PWA gia' coperta dal prefisso esistente.
- tests/test_cocktail_catalog.py verifica parsing/provider/archive/permessi/errori/rollback e riuso nei calcoli; test_cocktails.mjs esteso al flusso online. Nessuna nuova tabella/migrazione/dipendenza; dettagli e condizioni fornitore in docs/cocktails.md.

## Calcolo cocktail - bozza (2026-12-12)

- routes/cocktails.py: GET /developer/cocktails e POST /calculate, login e soglia dev live non configurabile, no-store e logger dedicato. Registrato da tools/app_factory.py.
- tools/cocktails.py: catalogo JSON locale e calcolo Decimal, target/disponibilita, conversioni dimensionali, dosi manuali q.b., ingredienti limitanti, spesa/avanzi e copertura dei dosati. Nessuna scrittura DB/ERP o API esterna.
- config/cocktail_recipes.json: quattro ricette iniziali con dosi numeriche/null per q.b., istruzioni italiane e URL fonte IBA. Nessun CRUD nella bozza.
- templates/functions/cocktails.html, static/js/cocktails.js e static/css/cocktails.css: ricerca/selezione, ricetta, disponibilita e unita, risultati invalidati agli input, abort/generazione, stampa browser/PDF, tema/scala e mobile comuni.
- migrations/versions/zl0a1b2c3d4e_cocktails_draft_menu.py: voce Developer Calcolo cocktail - bozza dopo zk9f0a1b2c3d; link Dashboard Developer. Destinazione Strumenti/staff al rilascio. Service worker v35 esclude pagina protetta dalla cache.
- tests/test_cocktails.py e tests/test_cocktails.mjs: calcoli, input, unita/q.b., permessi/policy, migrazione/template, client/errori/stale/stampa. Cache verificata nella suite test_activity_service_worker.mjs; limiti e procedura in docs/cocktails.md.

## Import articoli: conflitti e ricodifiche guidate (2026-12-09)

- tools/importazioni.py:import_articoli_matrixws persiste ImportRun/conflitti, consulta regole per campo descrittivo, importa prezzi/costo/IVA anche con conflitti; partial e contatori pendenti. Propone RICODIFICA_ARTICOLO per coppie univoche con vecchio codice assente dal batch, senza cancellazioni automatiche.
- tools/article_conflicts.py: normalizzazione payload flat legacy ed esclusione prezzi storici dalle decisioni descrittive; merge_articles trasferisce riferimenti tramite introspezione FK e campi legacy, deduplica etichetta identica, conserva valori nuovi e blocca incompatibilita con rollback.
- routes/settings.py:next_conflict espone payload normalizzato; resolve_conflict supporta MERGE esplicito, conserva audit nei conflitti risolti e chiude tutte le segnalazioni della stessa coppia. static/js/import_conflicts.js e templates/settings/import_conflicts.html mostrano tutti i tipi e azioni specifiche per ricodifica.
- tests/test_article_import_conflicts.py: 9 test SQLite isolati per aggiornamento prezzi indipendente, regole, deduplica, proposta ricodifica, riferimenti legacy/etichette, rollback, API/audit e protezione dai prezzi storici. Nessuna migrazione o fusione operativa automatica.

## Diagnosi import articoli e ricodifiche (2026-12-09)

- config/tasks.py:import_articoli_task -> tools/importazioni.py:import_articoli_matrixws. Guard descrizioni con continue blocca anche i prezzi; manca persistenza ImportRun/ImportConflict e applicazione regole presenti nel vecchio import file.
- static/js/import_conflicts.js: filtro iniziale limitato a CODICE_RIASSEGNATO_O_DESC_DISCORDANTE; routes/settings.py:resolve_conflict e renderer accettano solo payload cod_art/csv/db, non il flat DESCRIZIONE_DIVERGENTE del vecchio import.
- GA26005/id5080 e GA02603/id12211 duplicati verificati, con riferimenti inventari/rettifiche sul primo, giacenza sul secondo e identico ProductLabel22. Articoli.id_art e' una sequenza locale, non una chiave ERP stabile per riconoscere ricodifiche.
- Evidenze read-only e piano di estensione dell'architettura esistente in docs/matrixws_price3_diagnostic.md, aggiornamento 09/12. Nessun runtime o dato operativo modificato nella diagnosi.

## Inoltri Slack e rimozione giri (2026-12-09)

- tools/slack_processor.py:_extract_message_text legge anche attachments di inoltro Slack (is_msg_unfurl/is_share), preserva testo/caption, evita fallback/preview generici e duplicazioni. Mapping del canale di destinazione tramite DeliveryRoute invariato.
- routes/kiosk.py:kiosk_api_delete_delivery_route ora staff, lock/rollback/JSON; disattivazione se riferimenti SlackOrder/RouteOrderBoardEntry/CustomerOrder/CustomerRouteOrderReminder, altrimenti pulizia DeliveryScheduleRule/DeliveryOverride/DeliveryRouteCustomer e cancellazione SQL del giro senza NULL alle FK ORM.
- tests/test_slack_delivery_routes.py: 7 test integrazione parser e lifecycle giri, affiancati alla suite stati kiosk. Nessuna nuova migrazione/schema.
- Riscontro produzione read-only: canali Tivoli/Pescara-Chieti e bot gia' corretti; inoltri text vuoto spiegano gli eventi ignorati, righe Plancia spiegano il delete fallito. Nessuna mutazione operativa durante la diagnosi.

## Catalogo: cascata aziende/keyword (2026-12-07)

- routes/product_labels.py: disattivazione azienda aggiorna tutte le keyword associate; delete elimina keyword prima dell'azienda in unica transazione. Risposta/log con affected_keywords e lock azienda nelle nuove associazioni.
- static/js/product_labels.js: conferma azienda con numero keyword e reset editor delle keyword eliminate in cascata; template con cache labels-catalog4.
- tests/test_product_labels.py/.mjs: disattivazione/eliminazione collegate, rollback su errore, dati estranei e snapshot preservati, conferma e cleanup. Nessuna modifica schema o nuova migrazione.

## Azioni aziende/parole chiave (2026-12-07)

- routes/product_labels.py: catalog/<kind>/<id> supporta PATCH per nome/testo/associazione/stato e DELETE, conservando endpoint e accesso staff. Validazione atomica dei campi, delete azienda bloccato se referenziata da keyword.
- static/js/product_labels.js: tre icon button con title/aria-label per entrambe le liste, editing dei form per ID, annullamento, conferma delete e refresh/classificazione. Form keyword conserva associazioni inattive gia' presenti senza permettere nuovi collegamenti inattivi.
- templates/product_labels/index.html e static/css/product_labels.css: form Salva/Annulla modifica, azioni compatte accessibili e cache labels-catalog3. Nessuna modifica DB/schema.
- tests/test_product_labels.py/.mjs: modifica senza duplicare, stati, cancellazioni/riferimenti, invalidi/conflitti/permessi, icone/conferma e snapshot conservati.

## Classificazione automatica layout (2026-12-07)

- tools/product_labels.py: classify combina nomi aziende attive e parole chiave abilitate nelle righe 1-3, normalizzando accenti/case e deduplicando i match. Nessuna modifica schema.
- static/js/product_labels.js: updateClassification automatico con fingerprint testi/debounce/abort/generazione; fill, input, catalogo e rientro pagina aggiornano l'anteprima, prezzo/copie non azzerano il layout e le forzature sono preservate.
- routes/product_labels.py: POST /api/queue aggiunge automatic_layout al risultato, mantenendo layout effettivo distinto. templates/product_labels/index.html descrive aziende/parole e usa cache JS labels-auto1.
- Test Python/Node su aziende senza keyword, normalizzazione/disattivazione, snapshot/forzature, anteprima automatica e stale; nessun cambiamento ai job gia' in coda.

## Rilascio etichette a staff (2026-12-07)

- routes/product_labels.py: staff_access applicato a pagina, archivio/articoli, coda/stampa/processo e catalogo, con ruolo staff live e criteri configurabili standard. Coda resta privata.
- templates/product_labels/index.html: lookup search.quick_prices_data al posto dell'API Developer; static/js/product_labels.js: messaggio staff e cache labels-staff1.
- migrations/versions/zk9f0a1b2c3d_release_label_printing_to_staff.py, parent zj8e9f0a1b2c: weight/minimum_role_id menu e policy product_labels allineati a staff. Nessuna modifica alle autorizzazioni delle altre funzioni.
- tests/test_product_labels.py: accesso completo staff/office/dev, soglia live, esclusione profili inferiori, datasource operativo e migrazione criteri. Prezzi rapidi gia' staff/agenti, regressioni confermate.
- new_chat_codex.md: esplicitata la promozione coerente da bozza Developer a funzione operativa con ruolo corretto.

## Navigazione Bacheche e Strumenti (2026-12-07)

- migrations/versions/zj8e9f0a1b2c_reorganize_board_and_label_menus.py, parent zi7d8e9f0a1b: nuova radice Bacheche con Bacheca Ordini Fornitori (/supplier-orders/board), Bacheca Pacchi Aziendali (/holiday-orders/board) e Bacheca Ordini Clienti (/kiosk/kiosk-ordini). Soglia padre dai ruoli live dei figli, permessi/route figli invariati, categoria esistente riusata.
- Stampa etichette (/developer/etichette) ora in Strumenti senza bozza, autorizzazione backend dev conservata. /supplier-orders resta in Strumenti come Ordini fornitori, secondo chiarimento utente; spostata solo la bacheca effettiva.
- templates/developer/dashboard.html senza collegamento etichette; templates/product_labels/index.html con intestazione Strumenti. Documentazione di accesso etichette aggiornata.
- Verificati idempotenza, downgrade/upgrade, categoria preesistente e conservazione permessi/route su SQLite; head unica zj8e9f0a1b2c. Richiede upgrade DB e riavvio web dopo aggiornamento codice.

## Archivio barcode e coda IPP persistente (2026-12-06)

- LabelPrintItem in models.py e migrations/versions/zi7d8e9f0a1b_label_print_job_status.py: stato, job ID e contesto stampante, errore e istante invio; parent zh6c7d8e9f0a. Backfill vecchie voci in errore da verificare, nessuna ristampa automatica.
- tools/product_label_queue.py: macchina stati/claim, interrogazione IPP, rimozione solo al completamento confermato senza errori, prossimo queued e recupero invii interrotti. Chiamata dal nuovo POST /developer/etichette/api/queue/process; polling della pagina visibile, dati persistenti tra aperture.
- tools/label_ipp.py: get_label_job e parsing job-state/reasons/message, senza invii durante lettura stato. Job non trovato o timeout non sono successo.
- routes/product_labels.py: archivio unisce schede native e storico; barcode attraverso ProductLabelArticle e Barcode con priorita' id_art. Mutazioni di job attivi bloccate; code per utente.
- templates/product_labels/index.html e static/js/product_labels.js: scanner/clear archivio, copia righe senza sostituire prezzo3, risultati nascosti, Stampa etichetta, coda stati/copie/errori e polling con pausa/ripresa; CSS badge e cache labels-queue2. Test Python/Node ampliati.

## Gestione etichette nativa (2026-12-06)

- templates/product_labels/index.html e static/js/product_labels.js: Stampa Etichette; ricerca con lista nascosta dopo selezione, cancellazione richieste, lettore/ZXing e X pulizia; archivio e catalogo DB conservati. Script scanner condiviso, lifecycle pagina, cache labels-native1.
- routes/product_labels.py: rimossi export XLS e download LBX; nuovo POST /api/queue/<id>/print protetto dev, proprietario/revisione, snapshot e copie, claim revisione prima di IPP e nessun retry automatico. Lista mantenuta dopo invio/errore, log dedicato/main e no-store.
- tools/product_labels.py: rimossa export_xls; requirements.txt senza xlwt. Renderer e trasporto IPP esistenti condivisi con Prezzi rapidi. Seed storico resta per migrazioni/DB iniziale, sorgenti originarie non richieste dal runtime stampa.
- tests/test_product_labels.py/.mjs: stampa snapshot, permessi, replay/errore, download rimossi, ricerca/clear/stale/scanner e conservazione dati; documentazione corrente in docs/product_labels.md.

## Menu Developer: stampa etichette (2026-12-06)

- migrations/versions/zh6c7d8e9f0a_developer_label_menu_names.py (parent zg5b6c7d8e9f): nasconde/disattiva /developer/prezzi-rapidi e rinomina /developer/etichette in Stampa etichette - bozza; downgrade ripristina le voci precedenti.
- templates/developer/dashboard.html: rimosso collegamento Prezzi rapidi di prova e aggiornato nome etichette. Prezzi rapidi operativo e route esistenti conservati.
- Richiede flask --app app db upgrade e riavvio web dopo aggiornamento codice.

## Fallback Unicode per accenti etichette (2026-12-06)

- tools/product_label_raster.py: per famiglia gill usa anche /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf quando il Condensed manca. Risolve il fallback Aileron incorporato di Pillow che sul server rendeva gli accenti come quadratini.
- tests/test_product_label_raster.py: regressione Condensed assente/Bold presente e verifica 12 glifi italiani distinti dal simbolo mancante nelle tre famiglie. Conferma anche con raster generato sul server e ispezionato, senza nuove stampe o deploy.

## Prezzo iniziale articolo e Catalogo nero (2026-12-06)

- tools/quick_price_labels.py: quick_label_data sostituisce il prezzo della scheda con il prezzo_3 corrente dell'articolo; None vuoto e zero mantenuto.
- tools/product_label_raster.py e static/css/product_labels.css: Catalogo nero, tre righe bianche senza riquadri, aree rosse prezzo/formato con bordi bianchi; Standard invariato. Template con cache labels10.
- tests/test_product_labels.py e tests/test_product_label_raster.py: regressioni prezzo corrente contro scheda salvata, assenza/zero, colori fondo/testi/bordi e Standard.
- Prova singola Catalogo inviata dal server con sorgenti locali in memoria: IPP job 21, stato immediato 5. Nessun deploy o aggiornamento dati ERP eseguiti.

## Risorsa IPP e nome coda (2026-12-06)

- tools/label_ipp.py distingue destinazione CUPS semplice (print -> /printers/print) e risorsa esplicita (/ipp/print preservata); URL HTTP e printer-uri usano lo stesso percorso.
- Verifica reale read-only dal server: /print inesistente, /printers/print e /ipp/print accettati, URI pubblicizzata ipp://192.168.1.125:631/ipp/print. Nessun job di stampa generato.
- tests/test_label_ipp.py: test aggiornato per nome coda e nuovi casi percorsi espliciti/escaping. Configurazione corrente compatibile senza cambiamenti.

## Trasporto stampa IPP e recupero modale (2026-12-06)

- tools/label_ipp.py: encoding Print-Job e parser risposta IPP con requests gia' presente; timeout, nessun retry/redirect, esiti incerti espliciti.
- tools/quick_price_labels.py: renderer e invio diretto all'host/coda esistenti, eliminati lp/subprocess/file temporanei. LabelPrinterError importata dal trasporto e mantenuta disponibile alla route.
- routes/search.py: errore dopo salvataggio senza falsa affermazione di mancata partenza; saved/revision invariati.
- static/js/quick_prices.js e CSS: Ricarica scheda funzionale con GET prima di nuova conferma, alert ad alto contrasto; template con cache aggiornata.
- tests/test_label_ipp.py: sette casi trasporto isolato; tests/test_quick_price_label_modal.mjs copre recupero e revisione. Dettagli in docs/product_labels.md e docs/quick_prices.md.

## 2026-12-06 - Correzione orientamento riga 4

- Correzione esplicita utente: 180 gradi rispetto alla verticale originale, non inclinazione di 10 gradi. CSS rotate(180deg) del solo testo e raster a 270 gradi invece dei 90 originali; pannello invariato. Cache CSS labels9 nei due template.
- Test raster e suite Node modale/etichette passati; nessuna stampa fisica o deploy eseguiti. Nessuna migrazione; aggiornare codice e riavviare web.

## Modale e layout etichette (2026-12-06)

- static/css/quick_prices.css: form flex con body scorrevole e footer fisso nel contenitore.
- static/js/quick_prices.js e product_labels.js: valuta italiana in anteprima e span del testo laterale; invio prezzo italiano normalizzato nel flusso rapido.
- static/css/product_labels.css e tools/product_label_raster.py: inclinazione testo riga 4 di 10 gradi rispetto alla verticale, contenuto nel pannello; template con asset aggiornati.
- tests/test_product_label_raster.py: valuta italiana, angolo e formato pagina; suite Node modale e Developer aggiornate.

## Fix apertura etichetta da Prezzi rapidi (2026-12-06)

- static/js/quick_prices.js: showLabel condivisa tra inizializzazione modale e handler click dei risultati; eliminato ReferenceError che impediva l'apertura.
- templates/search/quick_prices.html: versione asset prices-label-click1.
- tests/test_quick_price_label_modal.mjs: regressione click, caricamento riepilogo/anteprima, lifecycle, riapertura ed errore API. Nessuna modifica backend o schema.

## Etichette — bozza Developer (2026-12-05)
- La modale di stampa da Prezzi rapidi in `static/css/quick_prices.css` usa z-index 12050, sopra il fondale globale z-index 12040; `templates/search/quick_prices.html` assegna un cache-buster CSS dedicato per rendere immediata la correzione.
- `tools/product_label_raster.py` prepara il raster 320 dpi ruotato per IPP, con fascia prezzo/pannello riga 4 separati e allineati, bordati 0,5 mm; margine finale 3 mm e testo rientrato 1 mm. Verificato invio diretto IPP; taglio manuale richiede Swipe-To-Cut e conferma prima del job successivo.
- Modelli Brother P-touch VC-500W inclusi in `config/product_label_templates`, scaricabili tramite route Developer. Anteprima con proporzioni 70 x 25,4 mm e differenza Catalogo/Standard; gli export BIFF8 sono le sorgenti dati gia collegate nei `.lbx` e mantengono i nomi attesi sul NAS.

- `models.py`: ProductLabel/ProductLabelArticle, LabelCatalogCompany/LabelCatalogKeyword, LabelArchive, LabelPrintItem. Famiglie per suffisso finale -NN, link FK agli articoli, master con revisione e lista privata con snapshot/copie/layout. Migrazione `zg5b6c7d8e9f_product_labels_draft.py`, seed `config/label_seed.json` da XLSM (1.710 righe/120 parole, nessuna azienda dedotta).
- `tools/product_labels.py`: validazione/prezzo Decimal, classificazione prima tre righe con parole DB, export BIFF8. `routes/product_labels.py`: blueprint `/developer/etichette` registrato in app_factory, dev non configurabile, API articolo/archivio/catalogo/coda e due file XLS; log product_labels/main. Nessuna scrittura dei prezzi degli articoli.
- `templates/product_labels/index.html`, `static/js/product_labels.js`, `static/css/product_labels.css`: ricerca attiva, editor inline con dati riutilizzabili, archivio Excel da collegare esplicitamente, anteprima, copie/lista, aziende/parole chiave. Menu DB e Dashboard Developer. Worker v34 bypass cache; dipendenza xlwt, test Python/Node e rilettura export con xlrd. Specifiche e limiti in docs/product_labels.md; contrasto prezzi consegnato separatamente in 99cabe4.

## Diagnosi flusso prezzo3 MatrixWS (2026-12-05)

- `docs/matrixws_price3_diagnostic.md`: riscontro live read-only servizio 500004/1, prezzo3 assente dall'output e DB operativo senza prezzo_3 valorizzati. `config/tasks.py` usa effettivamente import_articoli_matrixws; parser pronto per M-PREZZO(3), ma campo non trasmesso. I conflitti di descrizione causano inoltre lo skip degli aggiornamenti prezzi. Nessuna correzione runtime o dato gestionale modificato; riavvio dal tracciato Matrix e dalla separazione conflitti/prezzi, come dettagliato in status.md.

## Prezzi rapidi operativi e collegamenti dispositivo (2026-12-05)

- `routes/search.py`: `/prezzi-rapidi`, `/prezzi-rapidi/dati`, `/prezzi-rapidi/collegamento.url` staff/agenti. `templates/home.html` espone l'azione per gli stessi ruoli. `tools/quick_prices.py`: servizio ricerca/prezzi condiviso e logger dedicato/main; `routes/developer.py` delega mantenendo le protezioni della prova.
- `templates/search/quick_prices.html` sostituisce developer/quick_prices.html, con header operativo/prova e partial `_quick_prices_install.html`. `static/js/quick_prices_install.js` gestisce copia e prompt opzionale; download Windows autenticato, guide Android/iPhone. Il motore ricerca/scanner esistente è riusato.
- `static/quick-prices-manifest.json`: identità/avvio Prezzi LD direttamente sulla ricerca; `base.html` aggiunge blocco manifest sovrascrivibile. Manifest LDApp principale conserva identità/avvio/scope/share e aggiunge soltanto shortcut Prezzi. `tools/app_factory.py` rivalida i due manifest e include quello prezzi nel versionamento. Worker v33 esclude le due famiglie prezzi dalla cache anche offline.
- Nessuna nuova migrazione; test quick_prices estesi e nuova suite quick_prices_install.mjs; ruoli Home/API, collegamento Windows, login next, manifest e cache. Stato operativo/limiti dei dispositivi in docs/quick_prices.md e status.md.

## Prova Prezzi rapidi Developer (2026-12-05)

- `routes/developer.py`: GET `/prezzi-rapidi` e `/prezzi-rapidi/dati`, autorizzazione dev non configurabile, catalogo/associazioni barcode, listino del profilo e no-store; logger developer/main. `tools/product_pricing.py`: helper product_price_value per leggere un listino già autorizzato senza ripetere query permessi per ciascun articolo, riusato da visible_product_price.
- `templates/developer/quick_prices.html`, `static/css/quick_prices.css`, `static/js/quick_prices.js`: UI responsive nel layout/tema comuni, ricerca attiva/lettore/scanner ZXing esistente, paginazione, retry e cancellazione richieste obsolete. Collegamento anche in developer/dashboard.html; nessuna modifica alle ricerche esistenti o al manifest PWA.
- Migrazione `zf4a5b6c7d8e_quick_prices_developer_menu.py`: voce menu DB sotto Developer con FK al ruolo dev. Service worker v32 esclude la prova dalla cache online/offline. Test `test_quick_prices.py/.mjs`, regressioni listini e service worker; attivazione, limiti barcode e QA in `docs/quick_prices.md` e status.md.

## Cronologia comune alle tre bacheche (2026-12-04)

- `SupplierCardEvent` esistente conservato; pulsante spostato nel footer di `templates/supplier_orders/board.html`. `BoardCardEvent` in models.py e migrazione `ze3f4a5b6c7d_board_card_history.py`: registro customer/holiday con indice ambito/scheda/id, autore fotografato, UTC, diff JSON e nessuna cascade dalla scheda/utente.
- `tools/board_card_history.py`: serializzazione, autore LDApp/integrazione e record transazionale. `tools/customer_order_history.py`: mapper listener insert/update/delete SlackOrder e materiali SlackOrderEvent, registrati importando SlackProcessor; contesto autore Slack isolato/reset in tools/slack_processor.py. Copre scritture ORM dei flussi collegati, non SQL diretto.
- `routes/kiosk.py`: GET `/api/order-history?ids=...&page=...` protetta staff, gruppo fino a 100 ID, retention dopo delete. `routes/holiday_orders.py`: GET `/api/board/cards/<id>/history` office, snapshot indipendenti e log salvataggi/workflow/colonne/dispatch; distinzione Plancia/pubblicazione Bacheca. Nessun backfill storico.
- `static/js/board_card_history.js`, `static/css/board_card_history.css` e `templates/partials/board_history_modal.html`: viewer condiviso, escaping, paginazione/retry/generazioni. `kiosk_overview.js` gestisce transizione dettaglio/gruppo -> cronologia -> ritorno; `holiday_orders.js` usa HolidayDialogs con vista audit separata da history proposte, preservando sezioni non salvate. Pulsanti nei footer. Asset history2, service-worker v31 esclude le nuove API dalla cache.
- Test nuovi `test_board_card_history.py/.mjs`, `test_kiosk_history_ui.mjs`, controller pacchi/cache estesi e regressioni esistenti. Deploy, limiti ed esiti in `docs/board_card_history.md` e status.md; necessario upgrade Alembic e riavvio web/worker.

## Ricerca e cronologia schede fornitori (2026-12-04)

- `static/js/supplier_card_lookup.js`: ricerca attiva Rubrica supplier/compact, selezione e validazione ID, reset/cancel, risposte obsolete, rimozione e tastiera. Integrato nella scheda da `supplier_board.js` e `templates/supplier_orders/board.html`, stili in `supplier_board.css` (history1).
- `SupplierCardEvent` in models.py e migrazione `zd2e3f4a5b6c_supplier_card_history.py`: eventi persistenti con ID scheda storico, titolo, nome/ID autore, UTC, azione e cambiamenti JSON; nessuna cascade da scheda/utente e nessun backfill storico. Riusa supplier_migration_compat.
- `tools/supplier_card_history.py`: snapshot leggibili e registrazione senza commit autonomi, diff/no-op, logger supplier_orders/main. Chiamato da salvataggi/cancellazione/configurazione sezioni in `routes/supplier_orders.py`, editor bozze/conferma/PDF in `tools/supplier_order_workflow.py`, arrivi/spostamenti automatici in `routes/activities.py` e add_event in `tools/activities.py` per attività direttamente collegate.
- GET `/supplier-orders/api/board/cards/<id>/history?page=`: stessa policy office, 50 eventi/pagina, has_more e no-store; ID storico consultabile anche dopo eliminazione. `supplier_board.js`: modale Cronologia serializzata con scheda e conservazione dei dati non salvati, paginazione, escaping, errore/retry e generazione richieste.
- Test: `test_supplier_card_history.py`, `test_supplier_card_lookup.mjs`, `test_supplier_history_ui.mjs` e regressioni ordini/allegati/attività; istruzioni, limiti e attivazione in `docs/supplier_external_orders.md` e `status.md`. Nessuna nuova dipendenza; necessario upgrade Alembic prima dell'uso.

## Quantità per tipo di pacco (2026-12-01)

- tools/holiday_orders.py: composition_type identifica tipi equivalenti e proposal_data espone type_key; adjust_quantity crea versioni coerenti con preparate, budget, destinazioni e stato approvazione. routes/holiday_orders.py aggiunge quantity all'endpoint workflow esistente; nessun nuovo modello/migrazione.
- holiday_workflow.js: packageRows aggrega tipo/preparate tra versioni e packageSummary espone Modifica quantità. Nuova modale holidayQuantityModal in _dialogs.html, integrata nella navigazione seriale e nel busy/dirty lifecycle di holiday_orders.js. Importi specifici di un tipo storico conservati nel JSON composizione.
- tests/test_holiday_quantity.mjs e test_holiday_card_view.mjs verificano controllo e riepilogo; test_holiday_orders.py copre variazioni, storico, tipo scelto, budget, vincoli e invalidi. Regole operative in docs/holiday_orders.md.

## Scheda festività semplificata e cliente collegato (2026-12-01)

- models.py/HolidayOrderCard: customer_id nullable FK business_registries e snapshot customer String255. Migrazione z9e0f1a2b3c4; nessun abbinamento automatico sui nomi esistenti. routes/holiday_orders.py valida kind/attività e legge nome/codice cliente live con query scalari, in batch sulla bacheca.
- static/js/holiday_customer.js: selezione con ricerca compatta della Rubrica, debounce/generazioni, controllo scelta esplicita e compatibilità nomi legacy. static/js/holiday_dialogs.js: navigazione seriale detail/general/history/proposal senza modali sovrapposte.
- templates/holiday_orders/board.html e _dialogs.html, static/js/holiday_orders.js: titolo/subtitolo cliente, scheda operativa senza form generale, Modifica scheda in modale e salvataggio sezioni separato. holiday_workflow.js: riepilogo pacchi con storico preparate, librerie prototipi/proposte e editor in modali dedicate, lifecycle handler e ritorno dopo salvataggio.
- tests/test_holiday_customer.mjs, test_holiday_dialogs.mjs, test_holiday_card_view.mjs, test_holiday_card_controller.mjs e test_holiday_proposal_dialogs.mjs coprono interfaccia e transizioni; test_holiday_orders.py copre FK/validazioni/migrazione/template e regressioni workflow. Documentazione operativa in docs/holiday_orders.md.

## Feedback passaggio pezzi (2026-12-01)

- static/js/holiday_workflow.js: contesto del prodotto nel comando supply, feedback inline con scroll, pending/errore/conferma, riapertura del prodotto dopo refresh e gestione delle eccezioni del form.
- static/js/holiday_fulfillment.js: area feedback per prodotto, validazione iniziale del passaggio e stato successivo suggerito in base alla sorgente. Template festività aggiorna cache asset a holiday5.
- tests/test_holiday_supply_click.mjs: regressione del click reale attraverso il listener delegato, inclusi blocchi/errori, invio, retry e aggiornamento della scheda. Nessuna nuova migrazione o route.

## Destinazioni e disponibilità ordini festività (2026-11-30)

- models.py: HolidayOrderDelivery (quantità, requested_date, luogo, modalità e consegnate); HolidayOrderSupply (bucket quantità per prodotto dell'ordine); HolidayOrderSupplyEvent (storico before/after); HolidayOrderProgress.delivery_id e HolidayOrderSection.code. Migrazione z8d9e0f1a2b3 preserva dati precedenti e aggiunge le nuove strutture.
- tools/holiday_fulfillment.py: salvataggio ripartizioni, trasferimenti quantitativi tra stati, sostituzioni, conferma globale, consumo per composizione e riallineamento dopo approvazione. Chiamato dal workflow esistente sotto lock/revisione della scheda; non modifica giacenze gestionali.
- routes/holiday_orders.py: DTO con destinazioni, prodotti/stati, storico, badge_sections calcolati e contatori. Salvataggio scheda accetta deliveries; workflow aggiunge supply/confirm_supplies e richiede delivery_id per consegna. Attesa prodotti guidata dal codice stabile waiting_products, con note manuali conservate.
- static/js/holiday_fulfillment.js: editor destinazioni e riepilogo bacheca, avanzamenti per luogo, gestione prodotti e sostituzioni; holiday_orders.js integra dirty/busy e holiday_workflow.js i comandi operativi. supplier_board_sections.js accetta badge_sections opzionali, conservando il comportamento fornitori.
- tests/test_holiday_orders.py e quattro suite Node (workflow, fulfillment, sections, columns) coprono casi operativi e migrazione. Procedure e limiti in docs/holiday_orders.md.

## Colonne e sezioni ordini festività (2026-11-30)

- models.py: HolidayOrderSection e HolidayOrderCardSection (testo per categoria/scheda, relazione selectin, univocità card/section). Migrazione z7c8d9e0f1a2 crea e inizializza cinque categorie e aggiunge In definizione / Annullati alle colonne.
- tools/holiday_board_config.py: revisione hash e validazione atomica colonne, eliminazioni esplicite/protezione occupate e sanitizzazione sezioni tramite rich_text esistente. routes/holiday_orders.py: GET/PUT /api/board/columns, sections nel payload bacheca e schede, salvataggio con revisione.
- static/js/holiday_columns.js e templates/holiday_orders/_columns.html: configuratore standard con nuovo/rinomina/riordina/elimina, busy/retry e lifecycle modale. holiday_orders.js integra badge/ricerca e il componente sezioni condiviso.
- templates/holiday_orders/_sections.html: editor sezioni con markup della bacheca fornitori. static/js/supplier_board_sections.js accetta cardIds e configure=false per riusarlo negli ordini festività, con default fornitori conservati; dirty() protegge modifiche alle sezioni dalle azioni workflow.
- tests/test_holiday_orders.py, tests/test_holiday_columns.mjs e tests/test_holiday_sections.mjs: API, migrazioni, template, controller, riaperture e compatibilità componente. Dettagli operativi in docs/holiday_orders.md.

## Proposte e lavorazione ordini festività (2026-11-30)

- models.py: HolidayOrderProposal (versioni, budget Numeric, composizioni e preparate per composizione), HolidayOrderProgress (incrementi persistenti), HolidayOrderCard.delivered_count. Migrazione z6b7c8d9e0f1; i prototipi non sono approvabili e l'approvazione sostituisce la versione attiva.
- tools/holiday_orders.py: validazioni, creazione versioni immutabili, approvazione con verifica prepared_base, preparazione/consegna e fabbisogno che conserva i prodotti già confezionati e ricalcola solo il residuo.
- routes/holiday_orders.py: POST /api/board/cards/<id>/workflow per proposta/approvazione/avanzamento, serializzato con lock scheda e revisione. Payload bacheca esteso a versioni, progressivi e lista prodotti.
- static/js/holiday_workflow.js e holiday_orders.js, template e CSS festività: editor composizioni alternative, storico, approvazione, fabbisogno, incrementi e contatori sulle schede. Modale standard con mount body e lifecycle esistente.
- tests/test_holiday_orders.py e tests/test_holiday_workflow.mjs: backend, migrazioni e controller. docs/holiday_orders.md documenta procedura, attivazione e limiti della prima fase.

## Bacheca ordini festivit? (2026-11-28)

- models.py: HolidayOrderColumn/HolidayOrderCard con colonna, titolo, cliente/recapito, festivit?, data, riferimento, ordine/note, archivio e revisione. Schema indipendente; migrazione z5a6b7c8d9e0 aggiunge quattro colonne iniziali e menu con minimum_role_id office.
- routes/holiday_orders.py registrato da tools/app_factory.py su /holiday-orders: GET /board, GET /api/board, POST /api/board/cards, PUT /api/board/cards/<id>. Decoratore office e controllo concorrenza con revisione/lock.
- templates/holiday_orders/board.html, static/js/holiday_orders.js, static/css/holiday_orders.css: bacheca responsive con CSS condivisi kiosk_overview/supplier_board/ld_modal, filtro festivit? e ricerca, editor standard montato nel body con lifecycle shown/hidden, archivio/ripristino e drag/selettore colonne.
- tests/test_holiday_orders.py: API, permessi, validazioni, conflitti, template, migrazione/seed/menu/downgrade. Prima bozza manuale, funzionamento da concordare successivamente.

## Foto lotti e contesto scheda nelle attivit? (2026-11-28)

- routes/supplier_orders.py: board_data espone lot_photos da tutti gli arrivi, foto e immagini di esito; endpoint protetto office /api/board/cards/<card_id>/lots/<file_kind>/<file_id> per aprirle con verifica appartenenza e no-store.
- static/js/supplier_board.js, static/css/supplier_board.css, templates/supplier_orders/board.html: anteprime lotti nella bacheca e nella modale scheda.
- tools/activities.py: activity_data(detail=True) espone source_context letto dalla scheda collegata (ordine, note, sezioni, righe ordine). static/js/activities.js lo mostra automaticamente, anche per attivit? esistenti. Nessun nuovo modello o migrazione; allegati selezionati nel flusso esistente.
- tests/test_activities.py: regressione completa foto e testo condiviso; dettagli verifiche/attivazione in status.md.

## Arrivo fornitori: colonne, allegati e destinatari attivitÃ  (2026-10-24)

- `routes/activities.py` sposta la scheda in `In Attesa dei lotti` quando l'arrivo include l'attivitÃ  lotti, altrimenti in `Da Caricare`; la revisione scheda viene aggiornata nello stesso commit dell'arrivo.
- `tools/activities.py` riserva la visibilitÃ  globale a Dev. Gli incaricati vedono le attivitÃ  aperte; i destinatari dell'esito (es. Admin) le vedono dopo la chiusura e ricevono la notifica di completamento. Dev continua a vedere tutto senza ricevere avvisi, salvo assegnazione esplicita.
- `static/js/activities.js` chiude il dettaglio dopo il completamento e mostra `AttivitÃ  completata` per le attivitÃ  specifiche. Il dettaglio allegati Ã¨ verificato con un accesso Staff e download PDF.
- Suite `test_activities`, `test_activity_events`, `test_activity_results`, `test_activity_tree`, `test_activity_create.mjs` e controllo sintassi JS verificati; nessuna migrazione.

## Diagnostica immagini MATRIXWS (2026-10-22)

- Il servizio `147/1` estrae in asincrono 7928 righe di documenti vendita con intestazione/corpo, ma il filtro `B-CODCLI` provato in `TabellaCampi` non riduce il risultato; non usarlo come feed cliente finché non è verificato il tracciato Request e il mapping dei tipi fattura. Nessun documento è stato importato o mostrato nell'app. Dettagli in `status.md`.
- Confermata dall'utente la versione corretta `20260003`: chiamata asincrona read-only `101001`/schema `4`, ditta `1`, conclusa con HTTP 200/status globale `ok` ma record interno `error`/`000` senza descrizione né immagini. Anche la prova precedente con `20260000` ha lo stesso esito; il problema non è spiegato dalla versione. Nessuna importazione o modifica in MATRIX. Dettagli in `status.md`.
- routes/settings.py: MATRIXWS_TEST_PROFILES.product_images usa 101001/4, coerente con docs/transport/CONFWS-000.gam; schema 1 e' categorie. Riusato il test asincrono esistente, nessun import immagini aggiunto.
- Prova remota 101001/4: batch completato con HTTP 200 ma record interno status=error/codice000, descrizione vuota, nessun dato prodotto/immagine. Servono contratti CONFWS Request/Response/versione prima del mapping nell'archivio ProductAsset esistente. Dettagli e ripartenza in status.md.
- Anche 100003/1 sincrono in formato standard restituisce error/000 senza descrizione. Contratti non reperiti autonomamente; occorre almeno l'export Salva request di 100003/1. Nessun import immagini implementato o eseguito.
- Successivamente acquisiti template100003_1.json e screenshot Parametri/Response: configurazione versione20260000, output TS Commerce con uid (ID Prodotto/Se ID esistente), base64 (Valore ID Immagine), related. Anche versione configurata restituisce error/000. Valori e mapping verso cod_art non ancora verificati; serve leggere Gestione campi per sorgente/adattatore. Stato dettagliato in status.md.

## Allegati scheda e arrivi fornitori (2026-10-23)

- `routes/supplier_orders.py` serializza gli allegati già presenti della scheda; `static/js/supplier_board.js` li mostra insieme al PDF ordine. `static/js/supplier_card_fields.js` e `static/css/supplier_board.css` mantengono leggibili nomi e collegamenti nel dialog di modifica.
- `routes/activities.py` espone gli allegati caricati e il PDF ordine generato della scheda. Dalla bacheca, `static/js/supplier_board_arrival.js` apre “Merce arrivata” senza navigare alla pagina Attività; offre selezioni per attività, incaricati e file, oltre alla creazione di attività personalizzate. `tools/activities.py` verifica la scheda e copia i contenuti in `ActivityAttachment`. I selettori DOM della modale Attività usano query CSS, il submit recupera anche gli errori nella preparazione e la grafica distingue con colori le sezioni. Nessuna migrazione.

## Invio lotti e visibilità attività (2026-10-20)

- `tools/activities.py` conserva accesso e capacità d’azione per l’owner anche se scade l’assegnazione; i soli destinatari di esito ottengono accesso ai dettagli quando l’attività è chiusa. Home, elenco e upload usano la stessa visibilità. L’area lotti ha un solo flusso foto con etichetta prodotto, mentre gli allegati generici espongono solo documenti. Nessuna migrazione richiesta.

## Correzioni Rubrica Agente e leggibilità contabile (2026-10-20)

- La rubrica agente offre un solo pulsante “Aggiungi contatto” per creare un contatto telefonico condiviso (`RegistryContact`) e associarlo a uno o più clienti assegnati; l’API verifica l’assegnazione di ciascun cliente. La creazione usa un dialog nativo con campi ad alto contrasto, isolato dallo stacking e dai blocchi di interazione Bootstrap. Il contatto è subito visibile nella rubrica aziendale, senza nuove tabelle o migrazioni.
- La situazione clienti agente e il dettaglio contabile caricano `customer_credit_engine.css`, usano i token del tema corrente e hanno etichette mobile accessibili.

## Associazioni Agenti-Clienti (2026-10-20)

- `AgentCustomerZone` e `AgentCustomer` conservano rispettivamente zone intere e clienti aggiunti singolarmente per gli utenti con ruolo attivo `agente`/`agent`; l'assegnazione di zona copre anche le future anagrafiche di quella zona.
- Impostazioni: tile `Associazione Agenti-Clienti` e pagina `templates/settings/agent_customers.html`; API GET/search/PUT in `routes/settings.py`, accessibili da office in su. La ricerca seleziona solo anagrafiche cliente attive; il salvataggio valida tutte le selezioni prima della sostituzione atomica.
- Migrazione `z3e4f5a6b7c8_agent_customer_assignments.py`; test API in `tests/test_agent_customer_assignments.py`. Le due assegnazioni sono configurabili separatamente e il medesimo cliente può essere incluso in zona e in selezione singola.

## Attività ad albero, archivio e modifica (2026-10-15)

- OperationalActivity.parent_id/parent/children e migrazione y0b1c2d3e4f5: FK auto-referenziata RESTRICT, indice e compatibilità create_all. tools/activities.py: lettura discendente con CTE, permessi edit separati dai soli esiti, lock famiglia e blocco dipendenze; avvisi esito estesi agli incaricati principali e alle correzioni dopo chiusura.
- routes/activities.py: PUT /api/<id> per titolo/descrizione/incaricati/destinatari con revisione/audit/notifiche; creazione figlia parent_id/parent_revision e copia selettiva allegati/foto; assignees autorizzato per Staff incaricato della principale. Elenco paginato per alberi completi. Dettaglio espone children/blocked_children/parent_visible/can_edit/can_create_child.
- activity_create.js riusa form e picker per creazione/edit/figlie, mantiene soglie anche personalizzate e serializza transizioni modali; activities.js mostra archivio, modifica, dipendenze e albero con rami completati pinnati. Template activities/index.html e CSS activities5, senza variazioni al tema condiviso. tools/activity_results.py distingue push per correzioni completate.
- tests/test_activity_tree.py (12casi), test_activity_tree.mjs e test_activity_create.mjs esteso. Uso, permessi e deploy in docs/activity_results.md; nessuna nuova dipendenza.

## Esiti attività e allegati; codici fornitore facoltativi (2026-10-15)

- models.py: OperationalActivity.result_min_weight/creation_files_digest, ActivityResultRole/User, ActivityAttachment (blob differito), ActivityResultNotice (evento/utente univoco, lettura/push). Migrazione x9a0b1c2d3e4 compatibile create_all. tools/activities.py separa lettura esiti e permessi incaricati, risolve utenti/ruoli/soglia alla chiusura e crea avvisi nella stessa transazione; tools/activity_files.py riusa validatori fornitori per file privati/digest.
- routes/activities.py: creazione JSON/multipart con destinatari esito obbligatori, GET /api/results e POST /api/results/<id>/read, POST /api/<id>/attachments e GET/DELETE /api/attachments/<id>. Download foto esteso ai soli destinatari di esiti conclusi, mutazioni restano sugli incaricati. activity_create.js riusa due selettori indipendenti; activities.js e home_activities.js mostrano esiti/allegati e stato letto; asset activities4.
- tools/activity_results.py e config.tasks.dispatch_activity_results_task: outbox persistente, invio via helper push esistente senza commit implicito, accodamento dopo chiusura e recupero Beat ogni minuto. Routing notifiche e metadati pannello Celery aggiornati. docs/activity_results.md descrive API, limiti e deploy. tests/test_activity_results.py e test_activity_create.mjs coprono autorizzazioni, file, retry, cicli, dispatch e migrazione.
- tools/supplier_order_workflow.py non impone più supplier_code; PDF già supporta codice vuoto. routes/supplier_orders.py aggiunge POST /groups/<id>/product-settings e campi configurati in GET items. supplier_orders/index.html e supplier_orders.js aggiungono editor facoltativo nel gestore prodotti; supplier_order_editor.js mostra Facoltativo. Nessuna nuova migrazione fornitori; test_supplier_order_workflow.py esteso, cache external2.

## Visibilita e soglia peso attivita (2026-10-14)

- tools/activities.py: sees_all riservato a peso >=900, visible_query unisce utenti, ruoli esatti e target_min_weight confrontato coi ruoli attivi; separato da manager >=40. models.py: OperationalActivity.target_min_weight; migrazione w8f9a0b1c2d3.
- routes/activities.py: APIs elenco/summary aggiungono sees_all, assignees restituisce peso ruoli; creazione/retry validano anche la soglia. Tutte le letture e mutazioni riusano il filtro di visibilita.
- activity_create.js e template attivita: selezione facoltativa peso minimo. activity_recipients.js condivide etichette utenti/ruoli/peso fra activities.js e home_activities.js; asset activities3. tests/test_activities.py copre privacy utenti anche verso ufficio/pesi superiori, Admin/Dev, ruoli esatti, soglie/expiry/unione, foto e migrazione. Regole e deploy in docs/activity_visibility.md.

## Ordini esterni e allegati fornitori (2026-10-14)

- models.py: metadati ordine/pagamento e is_external_order su SupplierBoardCard; SupplierBoardAttachment con contenuto binario differito. Migrazione v7e8f9a0b1c2.
- tools/supplier_card_files.py: parsing JSON/multipart, validazione pagamento, contenuto Office/PDF/immagini, limiti allegati e sostituzione. routes/supplier_orders.py: salvataggio atomico, POST gruppi/<id>/external-orders idempotente, GET download allegati protetto, classificazione manual/generated/external. supplier_order_workflow.py impedisce rigenerazione degli esterni.
- templates/supplier_orders/card_extra_fields.html e static/js/supplier_card_fields.js condividono campi e gestione allegati fra bacheca e modale esterni; supplier_external_orders.js gestisce Rubrica/retry/link alla scheda. supplier_orders.js gestisce filtro persistente e consumo parametri URL; supplier_board.js integra multipart/revisione. Service worker v30 esclude area fornitori dalla cache.
- tests/test_supplier_external_orders.py: pagamento, formati validi/errati, limiti, download/permessi, revisioni/rollback/retry e migrazione preservante/create_all; test_activity_service_worker.mjs esteso. Uso, API e deploy: docs/supplier_external_orders.md.

## Creazione manuale delle attività (2026-10-14)

- models.py: OperationalActivity.description/client_key, ActivityTargetUser (destinatari espliciti); migrazione u6d7e8f9a0b1. tools/activities.py unisce visibilità ruoli e utenti, valida destinatari operativi, crea attività manuali e controlla replay coerenti. routes/activities.py aggiunge GET /api/assignees (filtro ruolo/ricerca utenti attivi,100 risultati) e POST /api (creazione idempotente, supervisori40).
- templates/activities/index.html: pulsante Nuova attività e modale con titolo/istruzioni, checkbox ruoli e utenti, filtro per ruolo. static/js/activity_create.js mantiene selezioni tra filtri e chiave retry; activities.js aggiorna elenco/dettaglio/completamento generico. Asset activities2; tests/test_activities.py copre destinatari combinati, permessi, ricerca, idempotenza e migrazione.

## Area Attività e arrivi fornitori (2026-10-14)

- models.py: SupplierArrival (event_key/snapshot scheda/data/parziale), OperationalActivity (stato/incaricato/revisione/ciclo), ActivityTargetRole, ActivityEvent e ActivityPhoto. Migrazione t5c6d7e8f9a0 crea5 tabelle/menu30; FK scheda/utenti SET NULL preservano storico, vincolo arrivo/tipologia evita duplicati.
- tools/activities.py: query di visibilità per ruoli attivi, supervisione40, serializzazione, macchina stati e creazione delle3 attività all'arrivo. AppPreference activities.supplier_arrival.routing contiene regole/revisione; destinatari fotografati come relazioni ruolo sulle attività. tools/activity_photos.py usa Pillow esistente per normalizzare foto e percorsi privati Flask.instance_path/activity_photos.
- routes/activities.py/activities_bp registrata in app_factory: GET /activities, /api (filtri/paginazione), /api/summary, /api/<id>, POST /api/<id>/actions, GET/PUT /api/routing, GET /api/source-card/<id>, POST /api/supplier-arrivals, POST /api/<id>/photos, GET/DELETE /api/photos/<id>. Login richiesto, controllo ruolo/ownership/revisione per risorse e mutatori; eventi persistenti, annulla/riapri riservati40.
- templates/activities/index.html + static/css/activities.css + static/js/activities.js: elenco raggruppato, dettaglio con azioni/foto/storico, configurazione destinatari e conferma arrivo. Home integra home_activities.js e preview sopra le azioni rapide; board.html/supplier_board.js aggiungono link Merce arrivata e apertura scheda da URL. Modali standard body-mounted con rebind shown/hidden; cache activities1.
- static/service-worker.js v29 esclude completamente area/API/foto dal caching; tests/test_activity_service_worker.mjs verifica rete/offline. tests/test_activities.py10 casi + QA .codex_tmp/test_activities_ui.py14 casi e screenshot_activities.py; deployment/backup descritti in docs/deploy.md. Prima fase: inbox operativa, avvisi push e altre sorgenti da collegare successivamente.

## Bacheca fornitori: colori badge (2026-10-13)

- SupplierBoardSection aggiunge badge_fill/badge_text/badge_border nullable String7; migrazione s4b5c6d7e8f9, valori null = tema corrente. tools/supplier_board_sections.py/section_colors valida/normalizza tre colori indipendenti, preserva campi omessi; routes/supplier_orders.py li espone nel catalogo e nelle sezioni delle schede.
- Configuratore board.html/supplier_board_sections.js: tre color picker, anteprima e reset ai colori del tema; supplier_board.css usa --supplier-badge-fill/text/border con fallback tema. Colori applicati ai badge in bacheca e anteprime del configuratore; cache sections2. test_supplier_board_sections.py aggiunge3 casi, QA browser estesa ai colori.

## Bacheca fornitori: sezioni delle schede (2026-10-13)

- models.py/SupplierBoardSection: catalogo globale nome/ordine/revisione; SupplierBoardCardSection: testo HTML per scheda/sezione, vincolo univoco e cascata. Migrazione r3a4b5c6d7e8 crea supplier_board_sections/supplier_board_card_sections e undici definizioni iniziali; stessa compatibilita' create_all delle migrazioni fornitori precedenti.
- tools/supplier_board_sections.py: whitelist HTML senza attributi, testo semplice per ricerca, validazione/limiti. routes/supplier_orders.py espone GET/POST /api/board/sections e PUT/DELETE /api/board/sections/<id>, catalogo/conteggi nel board, sections nelle schede e salva contenuti con controllo revisione. Permessi40, eliminazione confermata anche dei contenuti archiviati, nessuna modifica PDF.
- static/js/supplier_board_sections.js: editor contenteditable con toolbar e sottoelenchi, bozza locale fino a Salva scheda, configuratore CRUD, popover badge hover/focus/touch e sanitizzazione client. supplier_board.js integra controller, payload, badge e ricerca nei testi; board.html e supplier_board.css usano modali/tema esistenti e vista editor dedicata, cache sections1.
- tests/test_supplier_board_sections.py:8 casi API/sanitizzazione/migrazione; fixture board/group estesi alle nuove tabelle. QA browser .codex_tmp/test_supplier_board_ui.py e anteprime .codex_tmp/screenshot_supplier_sections.py. Attivazione richiede db upgrade, dettagli in docs/deploy.md/status.md.

## Agenda: caricamento versamenti (2026-10-13)

- routes/cassa.py: GET /api/day/<day_date>/deposit-available-checks riusa _calculate_progressive_saldo_versabile_fast per saldo antecedente alla data, senza ricorsione ORM; GET /api/day/<day_date>/deposits carica solo relazioni pertinenti. Stesso helper saldo della preview Agenda, snapshot/aggregati esistenti, nessuna migration.
- static/js/agenda.js/openDepositModal: show immediato, letture banche/assegni/storico parallele, depositLoadGeneration per risposte obsolete, depositLoading/depositReady e ciclo shown/hidden per controlli di conferma. templates/agenda.html aggiorna cache deposit-speed1.
- tests/test_deposit_performance.py: query costanti su storico esteso, dati contabili/confini/snapshot e caricamenti selettivi; tests/test_deposit_modal.mjs verifica asincronia e chiusura/riapertura con risposte controllate.

## Celery per contesti e runtime osservabile (2026-10-13)

- tools/celery_contexts.py: routing statico gestionale/notifiche/spedizioni/background, code ld_gestionale/ld_notifiche/ld_spedizioni/celery; CELERY_CONTEXT_QUEUES_ENABLED default false per transizione. Canonicalizzazione alias import, singleton per import/periodiche e identita' specifica per notifiche/campagne. config/celeryconfig.py task_routes e worker_prefetch_multiplier1; nessuna modifica schema DB.
- tools/celery_runtime.py: script Lua per ammissione/claim/rinnovo/fine, lease e contesto ERP condiviso, reaper di expires, revoche e worker_ready. Chiavi celery:runtime:job:*, due, context:gestionale, stats:<task>:{total,last,window}, skipped:<id>, worker_ready:<hostname>. Finestra eventi24h, totali persistenti in Redis e reset atomico dei soli cumulativi. Lease180s/renew15s; queued expiry coincide con broker, default30min dalla pubblicazione/ETA.
- config/celery_app.py/FlaskContextTask: apply_async prenota prima di pubblicare e forza la destinazione del contesto; skip terminali senza nuovo messaggio, rollback su errore. __call__ aggiorna stato/durata, guarda pausa DB, serializza contesto gestionale e trasferisce vecchie delivery alla coda corretta senza risultato prematuro. init_celery registra i signal handler prima dell'avvio worker; tools/redis_utils.py evita attached per richieste skippate.
- tools/celery_schedule_settings.py/document_rows aggiunge runtime/queue/context alle API esistenti; routes/settings.py espone metrics_reset con ruolo999/revisione e contexts_enabled. celery_tasks.html/css/js mostra skip/durate/stato e reset confermato, distingue Redis non disponibile e routing seriale/parallelismo; cache celery2. Frequenze/stati restano su AppPreference, metriche su Redis.
- deploy/systemd/celery-context@.service per gestionale/notifiche/spedizioni; celery-worker.service background. deploy/install_celery_contexts.sh esegue attivazione con backup, stop normale, verifica worker via tools/check_celery_workers.py e ripiego seriale multicoda. docs/deploy.md documenta privilegi sudo e riavvio di tutti i worker nei deploy successivi. Nessuna nuova dipendenza runtime; fakeredis[lua] nei soli requirements-dev.
- tests/test_celery_runtime.py (21test) + test_celery_schedule_settings.py (10) + test_celery_context_workers.py (1integrazione con due worker reali/broker memory) + test_import_pause.py (3); browser .codex_tmp/test_celery_settings_browser.py e validazione Linux .codex_tmp/validate_celery_deployment.py. Produzione non modificata/attivata; dettagli e ripartenza in status.md.

## Gestione task periodiche Celery da Impostazioni (2026-10-10)

- routes/settings.py: tile Task Celery peso999, GET /settings/celery-tasks, GET /settings/celery-tasks/data, POST /settings/celery-tasks/<name>; login/role_required(999), CRUD degli stati/frequenze e comandi gruppo import. Template settings/celery_tasks.html, static/css/celery_tasks.css e static/js/celery_tasks.js (cache celery1): motore comune, tabella/schede, editor inline, conferma body-mounted e stato applicazione Beat.
- tools/celery_schedule_settings.py: catalogo dalle13 DEFAULT_BEAT_SCHEDULE di config/celeryconfig.py, metadata/alias task, validazione intervallo/cron, persistenza AppPreference.key=celery.periodic_tasks con revision/lock e updated_by/at. Tombstone per eliminazione, restore in pausa. Args/options/task conservati e non accettati come input. Nessuna nuova tabella/migration.
- tools/celery_scheduler.py/PreferenceScheduler: estende PersistentScheduler Celery5.4, reload DB5s, preserva timestamp/conteggi, ricostruisce heap e sincronizza storage; heartbeat Redis celery:schedule_settings:heartbeat TTL30s. DB non leggibile sospende i dispatch finche' recuperato. config/celeryconfig.py seleziona beat_scheduler e max_loop_interval5.
- config/celery_app.py/FlaskContextTask: guarda stati DB prima dell'esecuzione dei task del catalogo e import/diagnostici, incluse varianti barcode/giacenze. Saltati pause/eliminate anche dalla coda; task gia' in corso concluse normalmente. Pausa ambiente MATRIX_FILE_IMPORTS_PAUSED preservata come default iniziale, poi controlli DB e comandi gruppo consentono ripresa dalla UI.
- tests/test_celery_schedule_settings.py:9 casi API/DB/scheduler/worker, piu' test_import_pause.py (3regressioni); browser ripetibile .codex_tmp/test_celery_settings_browser.py (10casi,2temi,mobile/desktop), anteprime .codex_tmp/celery_mobile.png e celery_desktop.png. Primo deploy richiede riavvio web/worker/Beat; modifiche successive dinamiche, senza riavvio. Produzione non aggiornata da questo intervento, pausa import attuale conservata.

## Interruttore pausa import MATRIX/file (2026-10-10)

- tools/import_pause.py: MATRIX_FILE_IMPORTS_PAUSED (true/1/yes/on), elenco esplicito di task di import articoli/giacenze/barcode/anagrafiche/estratti conto e preview/confronto/test MATRIX. Default disattivato; esclusi gli import Poleepo/Prestashop e tutte le altre funzioni Celery.
- config/celeryconfig.py filtra le cinque schedulazioni MATRIX/file quando la pausa e' attiva; config/celery_app.py/FlaskContextTask verifica il flag prima dell'esecuzione, saltando anche task manuali o in coda e ripulendo task_status. Nessuna modifica delle frequenze o dei dati.
- Produzione: flag true in .env.local dal10/10/2026 11:51 Europe/Rome, Beat/worker riavviati e verificati. Ripristino esplicito con flag false e riavvio dei due servizi. tests/test_import_pause.py verifica scheduler, scope, skip e ripristino; dettagli operativi/backup in status.md.

## Comunicazioni contabili: template e allegati PDF (2026-10-09)

- tools/customer_credit_templates.py: CRUD data/validazione campi di testo, persistenza AppPreference.value_json customer_credit.template.<uuid>. routes/administration.py: GET/POST /customer-credit/templates, DELETE /customer-credit/templates/<id>, stessi login/ruoli della comunicazione; modelli condivisi, separati statement/reminder, nessun nuovo schema.
- tools/customer_credit_pdf.py: documento A4 ReportLab da testo con campi automatici e tabella partite aperte aggiornata, multipagina con intestazioni ripetute/footer. POST communications genera preview PDF e token itsdangerous15min vincolato ai dati di invio/snapshot; send verifica token e allega byte identici, corpo mail solo testo accompagnamento.
- templates/settings/customer_account_statement_detail.html e static/js/customer_credit_detail.js: gestione Template nel dettaglio, selettore nell'invio, anteprima PDF/Apri/Scarica e testo mail editabile; body-mounted modali/new-engine, busy/retry/scadenza, handlers shown/hidden e lifecycle blob URL. Cache credit-template1.
- tests/test_customer_credit_templates.py e test_customer_credit_pdf.py + test_customer_account_open_api.py: CRUD/permessi/validation, allegato identico, snapshot/envelope/expiry, generazione failure e multipagina. requirements-dev.txt aggiunge pypdf soltanto per QA; preview browser/PDF intermedi ignorati in .codex_tmp.

## Contabilita' clienti: proiezione partite aperte (2026-10-09)

- tools/customer_account_rows.py/open_account_entries: helper puro condiviso, esclude tecniche e interi documenti a saldo zero con identita' (import,cliente,data,numero,suffisso); preserva importi, parziali, crediti e identita' incomplete. Nessuna modifica schema/dati.
- routes/administration.py: dettaglio, anteprime/comunicazioni e validazione stati; routes/customer_account.py: elenco cliente, validazione pagamenti/bonifici/contestazioni ed edit/retry sullo stesso criterio. Saldi e storico restano sulle righe rilevanti originali.
- tests/test_customer_account_rows.py e test_customer_account_open_api.py: equivalenza saldo, chiusi/tecnici/parziali/identita', paginazione, comunicazioni e blocco selezioni obsolete. Audit read-only in .codex_tmp/kiwi_account_audit.json.

## Situazioni contabili clienti: contratto grafico comune (2026-10-09)

- templates/administration/customer_credit.html, customer_credit_customers.html e templates/settings/customer_account_statement_detail.html: ld-page-standard/customer-credit-page, pannelli ld-panel, tabelle credit-mobile-table con data-label e contenuto cella separato, navigazione/azioni comuni. Nessuna modifica a route o modello contabile.
- static/css/customer_credit_engine.css unico per riepiloghi, dettaglio, grafici, selezione e modali; sostituisce customer_credit.css/customer_credit_detail.css rimossi. Token tema ld-brand-primary/accent/surface/text/radius e sola ld-ui-scale. Cache credit-engine1.
- static/js/customer_credit.js: storico indipendente dalla torta vuota; customer_credit_detail.js: selezione esistente conservata, modali standard con rebind shown/cleanup hidden, busy su richiesta e backdrop body dedicato. Comunicazioni via endpoint esistente, nessun cambiamento al payload.
- Verifica ripetibile browser locale in .codex_tmp/test_customer_credit_engine.py (46 casi,2 temi,mobile/desktop e API di comunicazione simulate). Nessuna migration o operazione sul DB per la migrazione grafica.

## Elenco prodotti: range prezzi (2026-10-08)

- routes/search.py: _warehouse_price_limits valida price_min/price_max; elenco_prodotti_dati filtra il listino autorizzato price_list (prezzo1/prezzo3/costo) prima di paginate, con coalesce prezzo3 uguale al fallback visualizzato. Default listino derivato da visible_product_price; nessun nuovo modello/schema.
- templates/search/elenco_prodotti.html: campi min/max e listino, combinati con filtri esistenti; debounce, reset e invalidazione risposte obsolete. tests/test_warehouse_price_filters.py verifica range inclusivi, fallback/zero/null, permessi e paginazione.

## Workflow ordini fornitori e parser snapshot MATRIXWS (2026-10-08)

- Produzione gia' a q2f3a4b5c6d7,39 configurazioni/31 SKU iniziali. Match seed usa descrizione+descrizione_aggiuntiva come _article_label; schema e conteggi ordini verificati senza deploy applicativo.
- tools/supplier_order_workflow.py: validazione, bozze persistenti, optimistic revision con lock, chiave idempotente, aggiornamento righe e sostituzione atomica PDF. SupplierBoardCard.order_group_id/is_draft/order_revision/order_key/order_confirmed_at; SupplierBoardOrderLine.supplier_code/order_description; SupplierOrderProductSettings(group_id,matrix_code) per impostazioni prodotto. Migrazione q2f3a4b5c6d7 dopo p1, compatibile con db.create_all e seed di riferimento non distruttivo.
- routes/supplier_orders.py: POST /groups/<id>/orders esteso a draft/card_id/revision/client_key/product_details, GET /groups/<id>/order-editor per bozza o ordine esplicito con giacenze aggiornate; DELETE /api/board/cards/<id>. Tutti ruolo40. order_edit_url nella API bacheca; PDF protetto con cache no-store, nascosto per bozze.
- static/js/supplier_order_editor.js controller dedicato, supplier_orders.js mantiene gruppi/configurazione/rename; template index e supplier_orders.css campi SKU/descrizione PDF, Salva bozza e chiudi. supplier_board.js/template comandi edit/elimina e badge bozza. Cache draft1.
- tools/supplier_order_pdf.py stampa solo le righe con quantita' positiva, supplier_code + order_description, mai root come SKU; ReportLab aggiunge pagine quando servono. tests/test_supplier_order_workflow.py verifica persistenza/edit/rollback/retry/concorrenza/schema/seed; test_supplier_order_pdf.py verifica filtro righe e ordini multipagina.
- tools/matrixws_stock_snapshot.py riusato da tools/importazioni.py per import e confronto: ultimo snapshot valido per (articolo,deposito), no somma tra righe duplicate. tests/test_matrixws_stock_snapshot.py: esempi reali ERP, distinti depositi, azzeramenti, negativi e scarti. Serve nuova importazione dopo deploy per correggere dati gia' sommati.

## Migrazioni fornitori: compatibilita' con db.create_all (2026-10-08)

- tools/supplier_migration_compat.py usato dalle revisioni n9c0d1e2f3a4/o0d1e2f3a4b5/p1e2f3a4b5c6: riuso di tabelle solo dopo validazione schema, indici equivalenti e colonne additive se mancanti. Gestisce lo schema materializzato dagli import prima dell'upgrade Alembic, senza perdere dati o stamp manuali.
- Test ripetibile: python -B -m unittest discover -s tests -p test_supplier_migration_compat.py -v. Nessuna nuova revisione: corrette le tre upgrade esistenti, DDL offline invariato.
- Produzione aggiornata con Alembic fino a p1e2f3a4b5c6; colonne PDF presenti e handler board verificato 200, dati sottogruppi conservati. Migrazioni applicate da copia temporanea, senza deploy/restart del codice applicativo aaf8726.

## Bacheca fornitori: stacking modale scheda (2026-10-08)

- supplier_board.js monta supplierCardModal in body, classe supplier-card-modal-open da show a hidden. supplier_board.css: modale12110/backdrop12100, fuori dai contesti di stacking della pagina. Cache modal2 nel template. Verifiche browser includono hit-test reali su campo e pulsante.

## Ordini fornitori: allegato PDF ordine (2026-10-08)

- `tools/supplier_order_pdf.py`: ReportLab, A4 orizzontale/two-column, gruppi configurati, codici matrice e quantita', totale e data; mostra solo prodotti con quantita' positiva e gestisce automaticamente piu' pagine. Reference in docs/transport, nessuna categoria/codice fornitore hardcoded.
- SupplierBoardCard.order_pdf (LargeBinary deferred) / order_pdf_filename. Migration p1e2f3a4b5c6 dopo o0d1e2f3a4b5, compatibile con schede preesistenti. PDF generato in create_group_order prima del commit, errore rollback. Blob caricato solo sul download.
- GET /supplier-orders/api/board/cards/<id>/order-pdf protetto da ruolo40; download=1 per allegato, default inline. API card espone URL/filename, non blob. Controller/template bacheca mostrano allegato e comandi; conferma gruppo offre download (cache pdf1). Dipendenza reportlab==4.4.4.
- Test: test_supplier_group_orders.py e test_supplier_order_pdf.py; verifiche PDF con pypdfium2 gia' presente. Deploy richiede pip install -r requirements.txt e flask db upgrade prima del riavvio.

## Ordini fornitori: creazione ordine da gruppo (2026-10-08)

- SupplierBoardOrderLine in models.py; migration o0d1e2f3a4b5 dopo n9c0d1e2f3a4. Riga storica con matrix_code, description, subgroup_name, quantity e stock_at_order, dipendente dalla scheda e indipendente dalla Rubrica articoli/gruppi.
- `routes/supplier_orders.py`: POST /groups/<id>/orders crea scheda+righe atomicamente, giacenze rilette dal DB. Index espone colonne; API bacheca espone order_lines con selectinload. Nessuna uscita stock o integrazione esterna.
- Template/controller/CSS supplier_orders: Crea ordine, quantita' per matrice a fianco della giacenza, titolo/colonna, validazione e salvataggio; supplier_board mostra righe nella modale scheda. Cache order1. Test: python -B -m unittest discover -s tests -p test_supplier_group_orders.py -v.

## Ordini fornitori: sottogruppi configurabili (2026-10-08)

- SupplierOrderSubgroup (nome/gruppo) e SupplierOrderSubgroupMatrix (matrice/gruppo/destinazione) in models.py. Migration n9c0d1e2f3a4, parent m8b9c0d1e2f3. Assegnazione unica per matrice dentro un gruppo; cancellazione sottogruppo elimina le classificazioni, non gli articoli.
- `routes/supplier_orders.py`: POST /groups/<id>/subgroups, PUT/DELETE /groups/<id>/subgroups/<id>, POST /groups/<id>/subgroup-assignment con codes e subgroup_id nullable. GET items espone subgroups e subgroup_id; espansione varianti eredita classificazione della matrice. Index prepara stock_sections per consultazione.
- Template/controller/CSS supplier_orders: comandi sottogruppi nella modale prodotti, selezione multipla e sezioni in consultazione (cache subgroups1). Nomi non hardcoded; giacenze da Giacenza invariate. Test: python -B -m unittest discover -s tests -p test_supplier_subgroups.py -v.

## Ordini fornitori: freccia fisarmonica (2026-10-08)

- `supplier_orders.css`: chevron dei summary disegnato in CSS, rotazione tramite details[open]; cache engine2 nel template. Nessuna dipendenza Font Awesome per l'indicatore.

## Ordini fornitori: giacenze correnti (2026-10-08)

- `routes/supplier_orders.py`, _stock_map: fonte Giacenza per cod_art, totale giac_neg + giac_www. InventarioExport non e' la fonte della disponibilita' corrente. Raggruppamento/espansione varianti invariato.
- Test ripetibile: `python -B -m unittest discover -s tests -p test_supplier_stock.py -v`. Nessuna migration.

## Ordini fornitori: motore grafico gruppi/giacenze (2026-10-08)

- `templates/supplier_orders/index.html`: ld-page-standard, modali ld-modal-standard e foglio ld_modal.css. `static/css/supplier_orders.css`: token condivisi per colori/misure e profilo data-responsive-mode; tabella desktop, schede gruppo mobile, gestione prodotti mobile in colonna. Cache engine1.
- `static/js/supplier_orders.js`: ripristino submit definizione all'apertura della modale. Route/API e dati invariati. Bacheca fornitori gia' migrata nella bozza precedente; nessuna nuova migration.

## Cassa: versamenti intermedi e riepilogo (2026-10-08)

- `tools/cash_math.py`: apply_intermediate_drawer_totals sottrae gli intermedi dal cassetto atteso e corregge la quadratura; usato da calculate_closure_pure e dal calcolo SQL in `routes/cassa.py`. Saldo progressivo/versabile residuo gia' sottraggono i depositi.
- current_drawer_preview_payload adatta copie dei vecchi snapshot restituiti dalle API preview/closure-snapshot, senza persistenza o doppia sottrazione. `static/js/agenda.js`: versabile residuo e consegnato serale nelle righe, totali completi tra parentesi. Cache intermediates1 in `templates/agenda.html`.
- Test: `python -B -m unittest discover -s tests -p test_cash_intermediate_deposits.py -v` e `node tests/test_cash_report.mjs`. Nessuna nuova migration.

## Bacheca smartphone: testata e comandi compatti (2026-10-06)

- Riscontro utente: la parte fissa sottraeva troppo spazio alle schede. `kiosk_overview.css` dispone ora i quattro comandi su una sola riga (nuovo ordine, Giri, Riprogr., Aggiorna); misura compatta basata su touch_size/scalar comune, superando il min-height dei controlli di pagina soltanto per toolbar e filtri.
- Titolo/data sulla stessa riga; informazioni estese disponibili nel title e visibili su desktop. Ridotti gap, padding pagina/filtri, font della testata e ingombro header colonna; filtri/stati mantengono swipe senza scrollbar visibile. Etichetta Riprogr. su mobile, Riprogramma e nome accessibile completi. Nessuna modifica JS/API; layout desktop preservato. Cache CSS `compact2`.
- Verificato percorso completo /kiosk + iframe con due temi, viewport smartphone alte 660px a 320/360/390/430px: quattro pulsanti con stesso top, testi contenuti, toolbar sotto 70px, almeno 45% della viewport interna riservata alle schede. Passano temi, pagina a piena area e aperture modali; regressione desktop a 1920/2560px passata. Anteprima mobile ispezionata.

## Allegati ordini: origine locale e messaggio principale Slack (2026-10-07)

- `tools/order_attachments.py`: recupero locale condiviso per upload ordini manuali/Plancia, clienti e PWA; `post_order_message` sceglie chat_postMessage senza file o pubblicazione root con file. Usato da `routes/route_orders.py`, `routes/pwa.py` e dal download allegati `routes/kiosk.py`.
- `tools/slack_api.py`, `post_message_with_files`: upload multiplo con initial_comment, metadati files.info e timestamp della share, senza risposta nel thread. ID locali mantenuti, slack_file_id e URL remoti come fallback; kiosk riconcilia allegati e conteggi degli eventi webhook.
- Inserimenti nuovi con allegato sul root; aggiunte successive sul thread esistente. Nessuna migration o modifica dei messaggi Slack storici. Test ripetibile: `python -B -m unittest discover -s tests -p test_order_attachments.py -v`.

## Storico aggiornamenti e log: motore grafico condiviso (2026-10-07)

- `templates/storico_importazioni.html` e `templates/logs_display.html`: ld-page-standard/ld-page-viewport, layout comune `static/css/monitor_pages.css`; fogli specifici `imports_history.css` e `logs_display.css` (engine1). Token tema/scala e layout mobile da data-responsive-mode.
- Storico desktop tabellare e mobile per schede; viewer log adattabile con traceback e badge semantici. Filtri/GET, parsing e route invariati. `static/js/logs_display.js` conserva lo scroll all'ultima riga e limita la pulizia ai raw log. Contenuto raggiungibile su smartphone anche con filtri alti; nessuna gabbia di larghezza fissa.

## Dashboard Developer: motore grafico condiviso (2026-10-07)

- `templates/developer/dashboard.html` usa ld-page-standard e `static/css/developer_dashboard.css` (engine1). Rimossi CSS mobile legacy dal foglio globale; KPI/ruoli/diagnostica seguono tema e scala comune, con layout mobile tramite data-responsive-mode.
- `/developer/dashboard` e `/developer/responsive`, query e autorizzazioni restano invariati. Stato vuoto gestito nel template; nessun JS aggiuntivo.

## Elaborazione sconti: UI e validazione calcoli (2026-10-07)

- `templates/functions/elaborazione_sconti.html` usa ld-page-standard, `static/css/elaborazione_sconti.css` e `static/js/elaborazione_sconti.js` (engine1). Quattro strumenti con esempi, righe dinamiche, totali merce e spiegazione del risultato; tema/scala e profilo mobile condivisi.
- `routes/elaborazioni_sconti.py` mantiene formule ed endpoint/chiavi JSON, aggiunge validazione numerica e risposte 400 leggibili. Il risultato negativo del complemento resta matematicamente invariato e viene spiegato dalla UI come maggiorazione. I calcoli non scrivono dati operativi.
- Test API ripetibile: `python -B -m unittest discover -s tests -p test_discount_calculators.py -v`.

## Eventi: motore grafico condiviso (2026-10-07)

- `templates/events/index.html`, `manage.html`, `social_posts.html` usano `ld-page-standard` e `static/css/events.css` (engine1). La pagina pubblica riusa index.html e riceve lo stesso contratto.
- Le regole Eventi sono rimosse dal CSS globale: foglio dedicato con token tema/scala comune e selettori data-responsive-mode per il layout mobile. Moduli su una colonna, controlli touch condivisi, locandine e anteprime social adattabili. Nessun CSS per modello di dispositivo; nessun cambiamento a route, form, JS o generazione backend delle immagini social.

## Esito task e diagnostica errori MatrixWS (2026-10-07)

- `tools/log_utils.py`, `log_task`: ERROR quando il risultato applicativo contiene success=False/ok=False; INFO distinto per skip e completamento. Restituzione del risultato invariata, eccezioni propagate.
- `tools/matrixws_client.py`, `MatrixWSError.log_diagnostics`: metadati e messaggi d'errore filtrati, senza record importati, secret configurato, Bearer o URL. Richiamato da `tools/importazioni.py` nei fallimenti articoli/giacenze/barcode/anagrafiche. Il polling BATCH_NOT_FINISHED resta transitorio; nessuna modifica a monitor Redis, pianificazione o timeout.
- Verifica ripetibile: `python -B -m unittest discover -s tests -p test_task_error_reporting.py -v`.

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

# PROJECT_MAP.md — v2.4
## Comando diagnostica responsive Developer (2026-10-05)

- `routes/developer.py` espone `/developer/responsive`, autenticata e riservata al peso 999; riusa `current_app.view_functions['home']` per misurare la Home reale senza duplicarne i dati. `templates/home.html` apre il pannello sulla route dedicata; resta compatibile la query `responsive_debug=1`.
- Migration `l7a8b9c0d1e2` aggiunge la voce DB-driven `Developer > Diagnostica responsive`; `templates/developer/dashboard.html` offre lo stesso collegamento. Client Hints con timeout massimo di 2 secondi; misure non inviate al server. Logger aperture: `developer`/`main`.

## Diagnostica e audit motore responsive (2026-10-05)

- `templates/home.html` espone il pannello locale `responsiveDiagnostics` soltanto a Developer (peso >= 999) con query `responsive_debug=1`; `static/js/responsive_diagnostics.js` raccoglie misure browser e dimensioni effettive della Home/shell, con copia esplicita. Overlay fuori dal flusso, nessun endpoint o persistenza aggiuntivi.
- `docs/responsive_engine_audit.md` documenta le interferenze legacy/classi nuove e il contratto da consolidare dopo le misure dei quattro dispositivi. La policy attuale resta temporanea: il criterio generale e' ancora da individuare sulla discriminante reale, senza usare il modello come soluzione definitiva.

## Scala S25 riservata al modello riconosciuto (2026-10-05)

- Il bootstrap inline di `templates/base.html` e `static/js/base.js` applicano il profilo `high-density` a scala `2.3` soltanto alla famiglia Galaxy S25 (`SM-S931/936/937/938`), anche tramite `userAgentData` Client Hints. Il solo DPR alto o la presenza touch non abilita piu' questo profilo: iPhone e Motorola G15 usano `standard` con le fasce viewport CSS esistenti.
- Il profilo esplicito SM-A16 resta `low-resolution` a `.92`. Un Android con user-agent ridotto resta inizialmente standard; se i Client Hints identificano S25/A16 il profilo viene aggiornato. Cache key `base.js`: `device-scale8`.

## Finestra operativa MatrixWS (2026-10-05)

- `config/celeryconfig.py` limita gli avvii automatici MatrixWS alla fascia 06:00-22:59: articoli restano sfalsati ai minuti `2,7,...,57`, giacenze ogni cinque minuti e anagrafiche ai minuti `0,30`; il barcode giornaliero viene eseguito alle 06:20.
- La sospensione riguarda soltanto articoli, giacenze, barcode e anagrafiche. `import-customer-account-statements-half-hourly` resta attivo anche di notte perche' usa il flusso file e non MatrixWS.
- `POST /task_manage/clear_errors` rimuove dal monitor Redis gli stati terminali (`ERROR`/revocati) senza toccare i processi attivi o lo storico persistente delle importazioni, usato per misurare il tasso di errore dopo la modifica.

## Livello finale responsive alta densita' (2026-10-04)

- `templates/base.html` carica `static/css/responsive_profile.css` dopo il blocco `extra_css`, quindi il profilo dispositivo prevale sui CSS specifici di Home e delle singole funzioni.
- Per `html[data-responsive-profile="high-density"] body.app-shell` il foglio applica `--ld-ui-scale` a shell, navbar, logo, hamburger, drawer menu, footer, `.ld-page-standard`, `.ld-action-grid`, controlli form e `.ld-modal`.
- Il profilo alta densita' usa il fattore `2.3`; non ripristina le vecchie media query S25 hardcoded. Le dimensioni calcolate vengono collaudate con fixture Edge headless a viewport mobile.

## Profilo responsive Galaxy S25 (2026-10-04)

- `static/js/base.js` assegna globalmente `ld-high-density-mobile` soltanto alla famiglia Galaxy S25 (`SM-S931`, `SM-S936`, `SM-S937`, `SM-S938`). Interroga inoltre `navigator.userAgentData.getHighEntropyValues(['model', 'platform'])` per i browser Chromium con user-agent ridotto. La classificazione espone nel DOM profilo, viewport e DPR letti dal browser; il DPR e' diagnostico, non decide la scala.
- `templates/base.html` applica lo stesso profilo inline a `<html>` prima del caricamento dei fogli di stile; `responsive_profile.css` seleziona questo attributo root, evitando flash o mancate applicazioni se lo script esterno e' differito/cached. `base.js` aggiorna sia root sia body quando arrivano i Client Hints.
- Nel profilo `high-density` il drawer `.navbar-collapse` usa `--mobile-menu-shift: 100vw`; i link ammettono wrapping e `overflow-wrap`, necessario con la tipografia a scala `2.3`. Standard e low-resolution mantengono il drawer storico `min(76vw, 360px)`.
- Il profilo scelto e' leggibile in `html[data-responsive-profile]` e `body[data-responsive-profile]`. Per `high-density` lo script imposta inline `--ld-ui-scale: 2.3`, impedendo ai breakpoint successivi di annullarlo; `static/css/style.css` mantiene lo stesso valore come fallback. Classi standard, `static/css/ld_modal.css` e asset tematici riusano il token.
- `ld-low-resolution-mobile` resta riservato ai modelli esplicitamente riconosciuti, attualmente SM-A16; tutti gli altri dispositivi non S25 restano nel profilo standard indipendentemente dal DPR. Il rilevamento e' stato rimosso da `static/js/home.js`, per evitare che la scala fosse disponibile soltanto sulla Home.

## Informazioni articoli nel contesto grafico condiviso (2026-10-04)

- `/search/ricerca_x_descrizione` usa `templates/articoli_description.html`, `static/js/search_by_description.js` e `static/css/article_information.css`; la pagina adotta `ld-page`, `ld-page-standard` e `ld-panel`.
- Lo stato navigabile della ricerca e' rappresentato dai parametri URL `filter`, `show_all` e `page`. Ogni caricamento li aggiorna con `history.replaceState`; l'inizializzazione li rilegge prima di chiamare `/search/lista_articoli`, cosi' ritorno dalla scheda, reload e cronologia mostrano filtro e risultati coerenti.
- `/search/scheda_articolo/<cod_art>` resta la scheda unica esistente; pagina, pannelli e modali usano le classi grafiche condivise e i token tema definiti in `static/css/article_information.css`. Endpoint, permessi e logica prodotto non cambiano.

## Modale standard ordine manuale (2026-10-01)

- `templates/partials/manual_order_modal.html` e' il componente unico di inserimento ordine usato dalla Home staff e dalla Bacheca; entrambe le aperture usano ora `ld-modal ld-modal-standard`.
- `static/css/ld_modal.css` contiene gli stili standard estratti da `style.css`, il supporto al form interno scrollabile e il collegamento dei campi ordine ai token tema. `base.html` lo carica globalmente; `kiosk_overview.html` lo carica nel layout Kiosk insieme ai token tema e a `static/js/ld_modal.js`.
- `static/js/manual_order_modal.js` (Home) e `static/js/kiosk_overview.js` (Bacheca) gestiscono il lifecycle esplicito del pulsante/handler di invio; le API ordini restano invariate.
- La palette e la tipografia non sono piu' definite nella variante ordine: `.ld-modal` usa `surface` per corpo/footer, `brand_primary` per il testo sulle superfici chiare, `text` sulla testata primaria e la scala `base_font_size`/`mobile_font_size`. La scala touch segue la Home e include la riduzione low-resolution.
- Su smartphone il footer standard passa a una colonna e i pulsanti sono a tutta larghezza con altezza `mobile_touch_size`; desktop resta invariato.
- `static/css/ui_theme_preview.css` riproduce lo stesso contratto cromatico della modale reale.

## Ruolo Horeca nelle associazioni utente-cliente (2026-10-01)

- `routes/settings.py`, POST `/settings/customer-order-links`: aggiunta/salvataggio/predefinito allineano `UserRole` insieme a `CustomerRegistryMembership` nello stesso commit, chiudendo `customer` e assegnando `customer_horeca` soltanto se non gia' attivo. Gli altri ruoli restano invariati.
- Il ruolo Horeca deve essere configurato prima del salvataggio; anche le associazioni precedenti possono essere corrette con `Salva`. La revoca dell'ultima associazione attiva chiude i ruoli Horeca validi/futuri e ripristina `customer` senza duplicati, nello stesso commit; se restano associazioni attive conserva Horeca. Gli altri ruoli non cambiano e il ruolo base mancante blocca la rimozione prima delle modifiche.
- Lifecycle ed esito sono registrati tramite il logger centralizzato `settings`, anche in `main.log`; nessuna nuova tabella o migration.

## Aspetto grafico condiviso (2026-09-26)

- `tools/ui_theme.py` definisce token, preset, validazione e persistenza del tema applicativo in `AppPreference` (`ui.theme`).
- `routes/settings.py` espone `GET/POST /settings/appearance` e il tile `Aspetto grafico` nella dashboard Impostazioni.
- `tools/app_factory.py` inietta il tema nel contesto Jinja; `templates/base.html` lo applica al guscio globale.
- `static/css/style.css` contiene le classi riutilizzabili `.ld-page`, `.ld-panel` e `.ld-modal`; Home e modale QR sono il primo caso pilota.
- `templates/settings/appearance.html`, `static/css/ui_theme_preview.css` e `static/js/ui_theme_preview.js` espongono anteprime live dello schema pagina e della modale prima del collegamento alle sezioni operative.
- Il tema supporta `navbar_divider`, `footer_divider`, `divider_color` e `divider_width`; `templates/base.html` applica i due divisori al guscio globale tramite attributi data.
- `navbar_divider_style` e `footer_divider_style` selezionano `brush`, `line` o `none`; `brush` usa `bg-bottom-pattern.png` e `bg-top-pattern.png` già presenti nel tema storico.
- `tools/ui_theme.py` conserva ora il tema attivo e i temi nominati in un unico JSON compatibile con il formato precedente; `routes/settings.py` salva gli upload in `instance/ui_theme_dividers` e li serve autenticati.
- `templates/home.html` usa `.ld-page`, `.ld-panel`, `.ld-action`/stili tokenizzati per la Home e `.ld-modal` per QR; le regole finali in `static/css/style.css` collegano colori, raggi, padding e touch target.
- Le regole specifiche del collegamento tema Home sono in `static/css/home.css`; il comportamento QR è in `static/js/home.js`, lasciando `style.css` e `base.html` ai componenti condivisi.
- `static/css/home.css` contiene breakpoint Home dedicati per desktop, touch e smartphone stretti, con precedenza sulle regole legacy generiche.
- Le dimensioni comuni di pagina e griglia azioni sono in `style.css` tramite `.ld-page-standard` e `.ld-action-grid`; Home li compone senza definire valori unici.
- La scala mobile condivisa usa i token `mobile_font_size`, `mobile_touch_size` e `mobile_page_padding`, modificabili da Aspetto grafico e applicabili a tutte le pagine che adottano le classi standard.
- Le regole finali delle classi standard raddoppiano la scala dei pulsanti e delle icone anche quando il tema attivo proviene da una configurazione precedente salvata nel database.
- La stessa scala standard definisce anche larghezza minima dei pulsanti desktop e una maggiorazione ulteriore del 50% per testo e icone su smartphone touch.
- Sui dispositivi touch `.ld-action-grid` forza una colonna a tutta larghezza per mantenere i pulsanti fruibili anche su viewport mobili anomale o ampie.
- Una media query dedicata a viewport strette e bassa densità riduce la scala di testo, icone e touch target sui dispositivi Android low resolution.
- `static/js/ld_modal.js` e le regole `.ld-modal-standard`, ora estratte in `static/css/ld_modal.css`, definiscono il comportamento comune delle modali spostabili e ridimensionabili; la modale QR Home è il primo componente pilota.
- La modale standard assegna sfondo e testo contrastati alla testata e annulla posizione/trasformazione desktop sui touch per mantenerla interamente visibile.

## Timeout MATRIXWS asincrono (2026-09-23)

- `tools/matrixws_client.py` usa fino a 300 secondi per l'avvio `EVWSASYNC` e fino a 180 secondi per la lettura del batch; il server puo' accodare la richiesta prima di restituire il batch UUID.
- `tools/importazioni.py` applica gli stessi limiti agli import operativi di articoli, barcode e giacenze; `routes/settings.py` li applica ai test diagnostici.
- L'analisi dei log di produzione ha distinto il timeout di lettura HTTP dalla connessione: `EVWSSYNC` risponde regolarmente, mentre `EVWSASYNC` supera il vecchio limite di 30 secondi.

## Confronto dati 1011/EC_CLI (2026-09-23)

- `compare_matrixws_customer_statements()` legge le righe valide del file fixed-width usando il tracciato `tracciato_ec_cli.csv` e le confronta con tutte le righe del batch `1011/1`.
- Il confronto normalizza codice cliente, numero documento, date, importi e testo e restituisce sovrapposizioni progressive (chiave completa, identita', codice/data, codice) oltre alla sovrapposizione dei valori per singolo campo.
- Il report conserva solo un campione di 20 righe senza corrispondenza per non gonfiare la risposta diagnostica; non esegue scritture.
- La risposta reale `1011/1` usa etichette descrittive (`CodCli`, `Data Doc.`, `Importo`, ecc.) invece dei nomi tecnici; gli alias univoci vengono risolti nel mapping prima del confronto.

## Diagnostica situazione contabile MATRIXWS (2026-09-23)

- `routes/settings.py` espone il profilo `customer_statements` per `1011/1`, versione `20260100`.
- `config/tasks.py` richiama `compare_matrixws_customer_statements()` al termine del polling; `tools/importazioni.py` confronta la struttura completa del batch con il tracciato/file `EC_CLI.CSV` senza scritture.
- Il risultato compare nella risposta diagnostica sotto `confronto_ec_cli`; la UI del pannello usa automaticamente il profilo aggiunto.
- Il profilo `1011/1` usa un timeout massimo dedicato di 60 minuti, invece del limite generico di 15 minuti, e il polling browser resta aperto fino a cinque minuti oltre il limite worker.
- Il profilo contabile passa al worker un read timeout dedicato di 180 secondi; il client globale non altera il comportamento del test di connessione `1000`.

## Importazioni operative MATRIXWS e listini (2026-09-22)

- `config/tasks.py`: i task già usati dai comandi manuali e da Celery Beat puntano agli import operativi MatrixWS per articoli (`500004/1`), barcode (`1006/1`) e giacenze (`1002/1`). L'import anagrafiche continua a usare `500001/1`.
- `tools/importazioni.py`: `import_articoli_matrixws()` persiste prezzo 1, prezzo 3, costo e aliquota IVA; non sostituisce il prezzo legacy se Matrix omette prezzo 3. Snapshot vuoti/duplicati/anomali sono respinti. Barcode valida il batch prima di rimpiazzare lo snapshot.
- `CF-PRLIST|100002|` valorizza `BusinessRegistry.listino_prezzo` sui clienti: codice 1 -> `prezzo1`, altrimenti -> `prezzo3`; la chiave non presente nella risposta non cancella il dato esistente.
- `tools/product_pricing.py` mantiene la policy di visualizzazione; listino assente o vuoto usa `prezzo3`.
- `routes/search.py` espone la scelta listino nello sheet articolo e la salva su `User.listino_prezzo`; `templates/edit_profile.html` non contiene piu' questa preferenza ed e' una page-shell mobile scrollabile.

## Correzione rendering scheda articolo (2026-09-23)

- `templates/scheda_articolo.html` non deve chiamare `csrf_token()`: l'app non registra quel context processor e la chiamata causava HTTP 500 quando la tendina listino era visibile.
- `routes/search.py` importa esplicitamente `redirect`, necessario alla POST che salva il listino selezionato e ricarica la scheda.
- `tools/product_pricing.py` espone `format_euro()` e `iva_compresa_price()`; la scheda articolo mostra tre decimali e il corrispondente valore IVA compresa per il listino imponibile.

## Prezzi MATRIXWS e listini (2026-09-21)

- `Articoli` aggiunge `prezzo_1`, `prezzo_3`, `costo` e `aliquota_iva`; `j4d5e6f7a8b9` aggiunge inoltre `listino_prezzo` a `BusinessRegistry` e `User`.
- `tools/product_pricing.py` centralizza la policy: anonimo senza prezzo, customer prezzo 3, customer_horeca listino del cliente, staff prezzo 1/3, office+ prezzo 1/3/costo.
- `routes/search.py` applica la selezione alle risposte di scheda, dettaglio e lista articoli. L'import Matrix resta in preparazione finché il servizio 500004 non restituisce anche `M-PREZZO(3)`.

## Adapter import MATRIXWS barcode e giacenze (2026-09-21)

- `tools/importazioni.py` importa barcode da `1006/1` (`AM-CODMAGFOR2`, `WKC-BAR-COD|100237|`) e giacenze da `1002/1` (`M-CODMAGPR`, `M-DEP`, `M-GIACATT`) tramite batch asincroni.
- `config/tasks.py` e `routes/settings.py` espongono task e route separati per la prova operativa; la schedulazione e le route storiche restano file-based fino alla validazione dei conteggi.
- `compare_file_matrixws_sources_task` confronta i tre snapshot in memoria tramite `POST /settings/compare_import_sources_matrixws`; non esegue scritture operative.

## Contratti MATRIXWS barcode e giacenze (2026-09-21)

- `docs/transport/CONFWS-000.xlsx` conferma `1006/1` Estrazione codici a barre e `1002/1` Estrazione giacenze, entrambi attivi in `GALASSIA` con versione `20260001`.
- `routes/settings.py` espone i profili diagnostici `barcodes` e `stock`; le risposte devono ancora essere analizzate prima di sostituire gli import da file.

## Verifica importazione articoli MATRIXWS (2026-09-21)

- `tools/importazioni.py` contiene il parser reale `500004/1`, il recupero asincrono completo e `preview_matrixws_articoli()`, che esegue esclusivamente confronti in lettura con `Articoli`.
- `config/tasks.py` espone `preview_matrixws_articoli_task`; `routes/settings.py` espone `POST /settings/preview_matrixws_articoli` per avviare la verifica nel worker.
- `templates/settings/api_keys.html` abilita il comando di verifica nella modale MATRIXWS quando è selezionato il test articoli.
- Il mapping attuale è `M-CODMAG` → `cod_art`, `M-DESCRIZIONE` → `descrizione`, `M-DESCRAGG` → `descrizione_aggiuntiva`, `M-PREZZO(1)` → `prezzo`; IVA, unità di misura, costi e codici commerciali restano non persistiti finché il modello non verrà esteso.

## Polling test MATRIXWS (2026-09-21)

- `routes/settings.py` espone l'alias `/api-keys/matrixws/test-status/<task_id>` per il polling Celery della diagnostica; `templates/settings/api_keys.html` usa l'alias e ricade sulla route storica se necessario.
- Il polling corrente passa tramite `GET /api-keys/matrixws/test?task_id=...` per evitare problemi di routing sul parametro dinamico; le route dedicate rimangono disponibili per compatibilità.

## Riferimento carte aziendali (2026-09-19)

- `CashExpensePayment.pos_card_id` collega i pagamenti POS a `company_credit_cards`; `i3c4d5e6f7a8` migra i movimenti esistenti e Agenda visualizza il nome corrente.

## Ambiente XPay PayByLink (2026-09-16)

- Il Pay-by-Link amministrativo usa l'API Back Office Nexi `POST /ecomm/api/bo/richiestaPayMail`, con Alias nel campo `apiKey`, MAC SHA1 e timestamp; `tools/nexi_xpay.py` seleziona l'endpoint sandbox/produzione.

- `tools/nexi_xpay.py` normalizza i valori dell'ambiente inclusi i sinonimi italiani e seleziona `OffLineServlet` sandbox/produzione in modo deterministico; `templates/settings/api_keys.html` presenta una tendina per evitare valori ambigui.
- `templates/administration/payment_links.html` e `static/js/administration_payment_links.js` aggiornano periodicamente lo storico, separano link attivi e conclusi/scaduti e mantengono la modale leggibile sopra il backdrop globale.

## Carte aziendali (2026-09-19)

- `CompanyCreditCard`/`company_credit_cards` alimenta la configurazione delle carte usate nelle spese POS; `settings.company_cards_index` gestisce CRUD e stato attivo.
- La cancellazione controlla i riferimenti storici tramite `CashExpensePayment.pos_card_label` e impedisce record orfani; Agenda propone soltanto le carte attive.
## PayByLink: fallback API key da preferenze (2026-09-16)

- `routes/administration.py` usa la preferenza cifrata `nexi_xpay.api_key` quando il valore non è ancora presente nella configurazione runtime, evitando che la pagina mostri erroneamente "In attesa delle credenziali".
- `templates/administration/payment_links.html` è stato ricondotto al layout standard `welcome-section page-shell` per rendere visibili correttamente i testi della pagina.
- Il controllo gestisce anche righe legacy con valore in `value_text` e indica chiaramente che Alias/Terminal ID/MAC non sostituiscono la API key richiesta dal PayByLink.
- `tools/nexi_xpay.py` costruisce il link classico `OffLineServlet` con Alias, importo, EUR, URL di ritorno e MAC; la route amministrativa lo preferisce quando Alias/MAC sono configurati e valida le notifiche classiche.
- `templates/administration/payment_links.html` lascia sempre apribile la modale di generazione; eventuali credenziali mancanti sono segnalate dalla risposta della route senza bloccare l'inserimento.
- `static/js/administration_payment_links.js` e `static/css/administration_payment_links.css` applicano il pattern modali del progetto: nodo nel `body`, backdrop sotto (`12040`) e modale sopra (`12050`).

## Selezione anagrafiche nei filtri flusso assegni (2026-09-15)

- `templates/administration/cash_flow.html` collega i campi Cliente e Fornitore all'endpoint di suggerimento dell'archivio e presenta le ragioni sociali selezionabili come nell'agenda.

## Filtri anagrafici flusso assegni (2026-09-15)

- `routes/administration.py` supporta i parametri `customer` e `supplier` sull'API del flusso, applicandoli alle rispettive categorie.
- `templates/administration/cash_flow.html` espone i due campi di ricerca nel form filtri.
## Raggruppamenti flusso assegni (2026-09-15)

- `templates/administration/cash_flow.html` raggruppa lato client i dati giornalieri per giorno, mese, trimestre, quadrimestre o semestre; il cambio tendina ridisegna subito grafico e dettaglio.
## Stati nel prospetto flusso assegni (2026-09-15)

- `routes/administration.py` assegna ai movimenti le categorie `entry_cashed`, `entry_pending`, `expense_returned`, `expense_pending`, usando date di incasso/rientro quando presenti e, per i pendenti, la scadenza prevista.
- `templates/administration/cash_flow.html` visualizza barre piene per i movimenti chiusi e barre chiare a righe oblique per quelli pendenti; il dettaglio filtra per categoria.
## Test e compatibilità lista assegni emessi (2026-09-15)

- `GET /cassa/api/issued-checks` verifica le colonne opzionali delle ricevute e usa una proiezione compatibile quando la migration non è ancora presente, evitando che l'assenza dei metadati blocchi l'elenco.

## Correzione lista assegni emessi (2026-09-15)

- `routes/cassa.py`, `GET /cassa/api/issued-checks`: query base senza join obbligatori; ricerca fornitore/banca tramite `.has()`, per evitare errori di caricamento nella modale su righe legacy o relazioni opzionali.

## Amministrazione - assegni e flusso di cassa (2026-09-15)

- Migration `f8a9b0c1d2e3_move_checks_under_administration.py` ricolloca anche eventuali voci legacy denominate `Gestione Assegni Clienti`/`Gestione Assegni Emessi`, evitando duplicati sulle route canoniche.

- `migrations/versions/e7f8a9b0c1d2_add_administration_checks_reports_menu.py` crea i sottomenù `Gestione assegni` (Assegni emessi, Assegni clienti) e `Prospetti` (Flusso di cassa).
- Le due voci assegni puntano alle route Agenda esistenti `/cassa/agenda/issued-checks` e `/cassa/agenda/checks`, che aprono rispettivamente le gestioni gia' implementate.
- `routes/administration.py` espone `/administration/cash-flow` e `/administration/api/cash-flow`. Il payload giornaliero contiene solo assegni clienti entranti (data ricezione) e assegni emessi uscenti (data giornata contabile), con saldo e singole voci; il limite della bozza e' 366 giorni.
- `templates/administration/cash_flow.html` visualizza filtri, istogramma CSS senza dipendenze esterne e dettaglio della singola barra selezionata, mantenendo separati entrate e uscite.

## Ricevute pagamenti con carta (2026-09-14)

- `models.py`, `CashExpensePayment`: metadati file privati (`receipt_scan_path`, MIME, nome originale, timestamp).
- `routes/cassa.py`: endpoint protetti `/api/expense-payments/<id>/receipt` per upload, lettura e cancellazione; la lista spese espone URL e nome allegato per i POS. Gli aggiornamenti conservano gli allegati per ID pagamento e ripuliscono i file rimossi.
- `static/js/agenda.js` e `templates/agenda.html`: campo ricevuta nei POS singoli e multipli, preparazione prima del salvataggio, upload dopo la creazione e gestione retry/eliminazione.
- Migration `migrations/versions/d6e7f8a9b0c1_add_card_payment_receipts.py`.

## Verifiche contabili avviate dall'ufficio (2026-09-12)

- `routes/administration.py`, `POST /customer-credit/<source_customer_code>/item-status`: la scelta `under_review` crea una `CustomerPaymentCase(case_type='payment_claim')` con allocazioni e audit `office_review_submitted`, collegando gli stati operativi. Riuso della coda/badge Contestazioni partite aperte; protezione delle partite gia' associate e lock delle righe selezionate.
- Dopo il commit viene accodato il task esistente `notify_customer_payment_case_task`. `tools/customer_payment_notifications.py` riconosce l'origine amministrativa dall'audit, mantiene il destinatario `DISPUTES_APP_EMAIL` e l'account `assistance`, e conserva deduplica ed eventi di esito esistenti.
- Il decorator del task usa il logger `customer_payment_notifications`, duplicato nel log aggregato. Un fallimento di accodamento registra `office_notification_queue_failed` e avvisa l'operatore senza perdere la pratica.
- Nessun nuovo modello o migration; gli altri stati manuali non vengono trasformati in pratiche.

## Agenda - interfaccia touch (2026-09-12)

- `static/css/agenda_mobile.css`, incluso dopo `agenda.css`, centralizza la scala touch delle schermate e delle modali: breakpoint fino a 820 px oppure coarse/no-hover, scala maggiorata da 821 px sui touch. Calendario fluido, movimenti a schede, modali fullscreen con corpo scrollabile e footer sempre separato, campi impilati e metodi pagamento a griglia.
- `bindAgendaMobileShell()` in `static/js/agenda.js` aggiorna le variabili CSS VisualViewport, etichetta le celle delle tabelle operative dai rispettivi header anche dopo caricamento e impedisce il salvataggio rapido tramite Invio su input mobile. Fondo cassa e report mantengono le rispettive strutture tabellari.
- Il pannello mobile viene portato nel body a livello 11990; su mobile lo stack modali usa base 12050/backdrop 12040 e il menu contestuale 12150. Alla chiusura del pannello il contenuto torna nella posizione DOM originale e il focus al controllo di apertura.
- Asset UI versionati `touch-agenda1`; nessuna variazione alle API o ai calcoli.

## Ricevute assegni fornitori - preparazione upload (2026-09-12)

- `static/js/check_receipt.js`: preparazione browser delle immagini e della prima pagina PDF, foglio intero con proporzioni conservate, lato massimo 3200 px e compressione JPEG adattiva; PDF.js caricato su richiesta con la versione gia' usata dagli Eventi. Per PDF multipagina viene chiesta conferma della prima pagina.
- `static/js/agenda.js`: prepara e verifica tutte le ricevute tramite `POST /cassa/api/checks/scan/crop-preview` con `source_only=1` prima della POST/PUT pagamento; se l'upload finale fallisce conserva il modulo e l'ID del pagamento per il retry in modifica.
- `routes/cassa.py`: normalizzazione immagini con ridimensionamento e compressione; logging della preparazione e dell'upload ricevuta. Storage e route ricevute assegni emessi restano quelli esistenti. I formati non decodificabili dal browser usano il normalizzatore server con limite di trasporto 25 MB.
- `templates/agenda.html`: carica il preparatore prima di Agenda e aggiorna la cache key `receipt-prepare1`. Nessuna migration.

## Richiesta collaboratori clienti Horeca (2026-09-05)

- Un cliente `customer_horeca` con permesso `administration` o `both` dispone di `Collaboratori attività` nella home e nel menu profilo. Può indicare l'email di un utente LDApp già registrato, scegliere `Solo amministrazione`, `Solo gestione ordini` oppure `Amministrazione e ordini` e inviare la richiesta allo staff.
- La richiesta non concede accessi immediati: crea un ticket `horeca_collaborator_activation`, una richiesta ruolo e il record applicativo `CustomerCollaboratorActivationRequest`, mantenendo lo stato in attesa fino alla verifica dell'ufficio.
- Lo staff usa la stessa sezione delle attivazioni Horeca, dove vede richiedente, collaboratore, attività e permessi richiesti. L'approvazione crea una `CustomerRegistryMembership` non primaria con l'ambito scelto e assegna il ruolo `customer_horeca` quando necessario.
- Il modello resta molti-a-molti: uno stesso utente può collaborare con più clienti e uno stesso cliente può avere più utenti. Le funzioni contabili richiedono il permesso amministrativo, mentre ordini e giro richiedono quello gestionale.
- Il richiedente può annullare una richiesta ancora pendente e consultare sia lo storico sia i collaboratori attivi. L'interfaccia è touch-first per smartphone standard e ad alta risoluzione.
- Migration: `f2a3b4c5d6e7_add_horeca_collaborator_requests.py`.

## Simulazione funzioni per ruolo Developer (2026-09-01)

- Convenzione applicativa: le funzioni riservate a un ruolo vengono raccolte per il collaudo sotto `Developer > Test > <nome_ruolo>`. La vista di test e' la stessa usata dall'utente finale, con un selettore iniziale dell'entita' da impersonare e senza assegnare temporaneamente il ruolo o modificare associazioni reali.
- `migrations/versions/c0d1e2f3a5b7_add_customer_horeca_developer_tests.py` crea `Developer > Test > customer_horeca` con `Situazione contabile`, `Fai un ordine` e `I miei ordini`, tutte con peso `999`.
- Le tre viste ammettono esplicitamente soltanto `customer_horeca` e `dev`: il cliente Horeca resta confinato alle proprie `CustomerRegistryMembership`, mentre `dev` puo' selezionare qualsiasi anagrafica cliente attiva. Gli ID ricevuti via query string o form vengono sempre rivalidati lato server.
- Il selettore cliente e' filtrabile e dimensionato per desktop, smartphone standard e smartphone ad alta risoluzione. Le scorciatoie Horeca della home restano visibili soltanto ai clienti reali; il Developer entra dalle voci di test dedicate.

## Stato ordini clienti Horeca (2026-09-01)

- `GET /customer-orders/status` espone a `customer_horeca` lo storico dell'anagrafica autorizzata tramite `CustomerRegistryMembership`; con più associazioni il cliente può scegliere esclusivamente tra le proprie membership attive. Il ruolo `dev` usa la stessa vista con selettore di un cliente attivo per il collaudo.
- La vista unifica gli ordini inseriti da LDApp, le righe effettivamente inviate dalla console e gli ordini Slack con chiave gestionale esatta. Il collegamento a `SlackOrder` fornisce lo stato operativo reale (`acquisito`, `listato`, `preparato`, `controllato`, `in_consegna`, `evaso`) e deduplica le diverse rappresentazioni dello stesso ordine.
- Per sicurezza non viene usato alcun matching parziale o fuzzy sul nome cliente e non vengono mostrate bozze console non inviate, eventi Slack o note interne dell'ufficio.
- `templates/customer_orders/status.html` mostra filtri data, avanzamento, consegna prevista, dettaglio e allegati; `static/css/style.css` include layout touch per smartphone standard e ad alta risoluzione. La home Horeca espone `I miei ordini` e la pagina di inserimento mostra lo stato reale anche nel riepilogo recente.
- Nessuna nuova tabella ordini è necessaria: vengono riusati i collegamenti e le tabelle esistenti; la sola migrazione aggiunge la gerarchia di menu per il test Developer.

## Collaudo XPay Pagamento Semplice con credenziali MAC (2026-08-31)

- Nexi ha fornito credenziali di collaudo composte da Terminal ID, Alias e chiave MAC. I valori non sono documentati né versionati: vengono inseriti in `Chiavi API > Nexi XPay`, con la chiave conservata cifrata nelle preferenze.
- Queste credenziali appartengono al protocollo XPay classico/Pagamento Semplice, non all'API JSON v2 già predisposta. Il checkout delle partite Horeca usa quindi il form POST firmato verso la cassa Nexi sandbox quando Alias e MAC sono configurati; l'API v2 rimane il fallback e continua a servire il PayByLink amministrativo.
- `tools/nexi_xpay.py` calcola la firma di avvio e verifica la firma di esito senza esporre il segreto. Il Terminal ID resta un riferimento di configurazione perché il tracciato Pagamento Semplice invia l'Alias, non il Terminal ID.
- `routes/customer_account.py` crea un provider distinto (`nexi_xpay_mac`), mantiene selezione e blocco delle partite già esistenti e considera il pagamento confermato soltanto dopo la notifica server-to-server firmata di Nexi. Il rientro del browser non può confermare autonomamente un pagamento.
- La diagnostica registra avvio, rientro browser e notifica S2S con ordine, ambiente, importo ed eventuali codici/messaggi Nexi; MAC, chiave, email e dati di pagamento sono esclusi dai log.
- Gli esiti negativi vengono tradotti in messaggi italiani comprensibili e conservano l'eventuale `codiceEsito`. Le partite restano associate all'azione fallita finché il cliente sceglie `Riprendi pagamento` o `Annulla pagamento`.
- `Riprendi pagamento` verifica autorizzazione, ultimo snapshot, identità/importi delle partite e crea una nuova pratica con un nuovo `codTrans` Nexi; la transazione rifiutata non viene mai riutilizzata. `Annulla pagamento` libera esplicitamente le partite.
- Le partite con un'azione attiva restano selezionabili nella situazione contabile. La barra di selezione descrive lo stato, disabilita le nuove operazioni incompatibili e, quando consentito, espone `Annulla azione precedente` con conferma.
- Endpoint sandbox: `https://int-ecommerce.nexi.it/ecomm/ecomm/DispatcherServlet`; produzione separata e selezionabile solo impostando esplicitamente l'ambiente `production`.
- Nel tracciato web Pagamento Semplice `divisa` deve essere `EUR` (non il codice numerico `978` usato da altri tracciati Nexi) e il form dichiara la codifica ISO-8859-1. `gruppo` e `num_contratto` non vengono inviati perché appartengono al primo pagamento OneClick e comportano l'associazione della carta, funzione estranea al checkout singolo LDApp.

## PayByLink amministrativo Nexi (2026-08-29)

- `/administration/payment-links`, protetta dal ruolo `office` (peso 40), genera PayByLink autonomi e completamente separati dalle partite contabili/HPP Horeca; la relativa voce viene inserita sotto `Amministrazione` dalla migration `b9c0d1e2f4a6`.
- `AdministrationPaymentLink` conserva importo, descrizione, riferimenti/token Nexi cifrato, URL, scadenza e stato; `AdministrationPaymentLinkDelivery` traccia ogni consegna email accodata verso indirizzo libero, utente LDApp o recapito cliente.
- `tools/nexi_xpay.py` implementa `POST /v2/orders/paybylink`; notifica S2S pubblica con verifica token, ordine, importo, valuta, canale ed evento idempotente. Nessun dato carta transita o viene salvato in LDApp.
- `templates/administration/payment_links.html` e relativi asset offrono modale touch/mobile, ricerca destinatari lato server, storico, reinvio e copia con fallback; l'email viene sempre eseguita dal task Celery `send_administration_payment_link_task`.
- La migration `b9c0d1e2f4a6` riconcilia anche gli ambienti nei quali `db.create_all` ha gia' creato le due tabelle mentre `alembic_version` e' rimasta alla revisione precedente: valida colonne, primary key e chiavi univoche, riusa indici equivalenti anche se hanno il nome automatico SQLAlchemy, crea soltanto gli indici mancanti e completa la voce menu senza cancellare dati.

## Comunicazione bonifici clienti Horeca (2026-08-26)

- `routes/customer_account.py`, `tools/customer_payments.py`: sono selezionabili le fatture Dare causale `001` e le note di credito Avere causale `002`, purche' rilevanti per il saldo, documentate e con importo valorizzato. Il totale usa `signed_amount`, quindi le NC compensano le fatture; il server rivalida cliente, snapshot, stato e netto positivo senza fidarsi degli ID inviati dal browser.
- L'identita' operativa della partita e' una chiave composita deterministica ricavata dai dati MATRIXWS (cliente, tipo record, causale, documento/suffisso, rata, date e riferimento); l'ID volatile di `CustomerAccountEntry` rimane solo un puntatore all'ultimo snapshot.
- La comunicazione crea una `CustomerPaymentCase` in `awaiting_accounting`, allocazioni, stato delle partite ed evento audit in una sola transazione. La contabile e' ammessa solo come PDF/immagine riconosciuta dal contenuto, massimo 12 MB, e salvata nell'area privata `instance/customer_payment_evidence`.
- `CustomerPaymentInstructions` contiene intestatario, IBAN, banca, BIC/SWIFT, indirizzo, causale e note centralizzati. Soltanto `dev` puo' modificarli; `customer_horeca` consulta esclusivamente le coordinate attive.
- `templates/customer_account/index.html`, `static/js/customer_account.js`, `static/css/customer_account.css`: selezione fatture, totale live, invio contabile, copia IBAN e pratiche in corso; modali nel `body`, interfaccia touch fullscreen e doppia scala smartphone standard/alta risoluzione. L'IBAN italiano e' visualizzato come `XX X XX XXXXX XXXXX XXXXXXXXXXXX`, conservando per copia e salvataggio il valore canonico; la modale `dev` usa cache key `payments3` e controlli maggiorati.
- Migration: `c4d5e6f7a0b1_add_customer_payment_instructions.py` (successiva alle fondazioni `b3c4d5e6f9a0`).

## Area contabile clienti Horeca (2026-08-25)

- `static/css/customer_account.css`: layout touch completo con schede movimento al posto della tabella, KPI adattivi, controlli/paginazione touch, safe-area e doppia scala standard/alta risoluzione S25; asset richiamato con cache key `payments2`.
- Policy ruoli in `routes/customer_account.py`: sono ammessi esclusivamente `customer_horeca` e `dev` (nome verificato nella tabella `roles`, ID 0); non viene usato `max_role_weight`. Il primo e' limitato alle membership, il secondo puo' selezionare un cliente attivo per collaudare la stessa vista.
- `models.py`: `CustomerRegistryMembership` implementa autorizzazioni molti-a-molti con cliente principale; `CustomerPaymentCase`, `CustomerPaymentAllocation`, `CustomerPaymentEvidence`, `CustomerPaymentEvent` e `CustomerAccountingItemState` costituiscono il workflow pagamenti senza modificare i dati importati da TeamSystem.
- `tools/customer_memberships.py`: risoluzione sicura delle sole anagrafiche autorizzate, scelta del cliente principale e compatibilita' temporanea con `User.customer_registry_id`.
- `routes/customer_account.py`, `templates/customer_account/index.html`, `static/css/customer_account.css`: portale contabile Horeca read-only, selettore multi-cliente, riepilogo e movimenti dell'ultimo snapshot con layout mobile.
- `routes/settings.py`: attivazione Horeca e collegamenti account aggiornano il nuovo modello; `routes/customer_orders.py` usa la stessa risoluzione autorizzativa mantenendo il cliente principale.
- `migrations/versions/b3c4d5e6f9a0_add_customer_account_portal_foundations.py`: nuove tabelle e backfill transazionale delle associazioni esistenti.
- Vincolo di progetto: una pratica alloca importi tramite `source_item_key` deterministica costruita dai campi stabili MATRIXWS. `CustomerAccountEntry.id`, `import_id` e `row_number` non sono mai usati come identita' persistente di una partita.

## Aggiornamento automatico integrazioni PWA Android (2026-08-16)

- `templates/base.html`: il manifest conserva definitivamente l'URL storico `manifest.json?v=20260522-3`; non deve essere versionato a ogni release, perche' Chrome identifica da quell'URL il WebAPK gia' installato e ne aggiorna le integrazioni Android.
- `static/manifest.json`: `id` e `scope` sono ora espliciti e stabili (`/`); il `share_target` aggiornato continua a includere le vCard.
- `tools/app_factory.py`: il manifest e' escluso dalla cache immutable degli asset con `?v=` e viene sempre restituito con direttive `no-store/no-cache`, cosi' Chrome puo' rilevare le nuove funzionalita' senza reinstallazione.
- Verifica produzione 2026-08-17: manifest e header pubblici sono corretti; la comparsa selettiva per foto/contatto consente di distinguere un WebAPK non aggiornato da una semplice scorciatoia/installazione senza share target.
- Test S25: target foto presente e target contatto assente = WebAPK ancora dotato dei vecchi filtri. Il manifest include quindi fallback `text/*`, `application/x-vcard`, `application/octet-stream` e un cambio impercettibile di `theme_color` che forza una nuova generazione WebAPK senza reinstallazione.
- Manifest forzante verificato anche in produzione; diagnostica/aggiornamento manuale Chrome Android disponibile tramite `about://webapks` (Samsung Internet non documenta un comando equivalente).
- `routes/pwa.py`, `tools/contact_imports.py`, `routes/registry.py`: la share vCard funziona anche quando Android non invia il cookie. Il file viene trasformato in intento anonimo temporaneo, protetto da token monouso hashato e scadenza 30 minuti; login e ruolo 30 restano obbligatori prima di vedere o associare il contatto.
- `routes/pwa.py`: ogni uscita dalla POST del Web Share Target usa `303 See Other` (non `302`), evitando che il WebAPK ripeta o consideri fallita la navigazione multipart; log diagnostico registra solo stato auth, conteggio/MIME e id intento.
- `static/service-worker.js`, `templates/base.html`: il worker `v25` gestisce integralmente `POST /pwa/share`: estrae il `FormData`, lo consegna al backend tramite richiesta JSON dedicata e costruisce il `303` finale verso la pagina GET; eventuali errori sono mostrati come diagnostica testuale. Registrazione `mobile13` per attivazione automatica sulle installazioni esistenti.
- `routes/pwa.py`: con `X-LDApp-Share-Worker: 1` restituisce `{ok, redirect_url}` oppure un errore JSON; il comportamento diretto senza worker resta compatibile tramite `303`. Il log indica anche se la consegna proviene dal worker.
- `static/css/registry_tools.css`, `templates/registry/contact_import_review.html`: l'anteprima vCard usa un pannello interno con scroll verticale touch e spazio inferiore calibrato per il comando sticky, sia nella scala mobile standard sia in quella ad alta risoluzione.
- `routes/registry.py`, `tools/contact_imports.py`: il claim dell'intento viene renderizzato e committato nella stessa richiesta, senza redirect/rilettura; la ricerca anagrafiche espone una variante `compact=1` con `load_only`, `raiseload` e limite 30, lasciando invariata l'API completa usata dalla rubrica.
- `templates/registry/contact_import_review.html`: rimuove il token dall'indirizzo con History API, usa la ricerca compatta, annulla richieste concorrenti e memorizza in pagina i risultati gia' cercati.
- `models.py`, `migrations/versions/f1a2b3c4d5e6_allow_claiming_shared_vcards.py`: supporto a intent non ancora assegnati con `claim_token_hash` e `claim_expires_at`; il claim assegna definitivamente l'intento all'utente e rimuove il segreto.

## Dettaglio ordine da push su mobile (2026-08-16)

- `tools/push_notifications.py`, `static/service-worker.js`: il click standard della notifica ordine conduce gia' a `/kiosk/order/<id>`; il contratto push non cambia.
- `templates/kiosk_order_detail.html`, `static/css/kiosk_order_detail.css`: controllo stato touch-first e sticky sotto 680 px, con select e conferma; griglia rapida preservata su desktop.
- `static/js/kiosk_order_detail.js`: aggiornamento atomico dell'interfaccia dopo la POST, blocco dei controlli durante la richiesta, rollback della select e messaggio inline in caso di errore.
- La variante desktop richiede viewport ampia, hover e puntatore preciso; Galaxy S25, tablet e altri dispositivi touch mantengono quindi i controlli mobile anche con layout esteso.
- `static/css/kiosk_order_detail.css` contiene due scale touch coerenti con il resto dell'app: mobile standard fino a 820 px e mobile ad alta risoluzione da 821 px, con tipografia e target quasi raddoppiati.

## Inserimento ordine da smartphone (2026-08-16)

- `templates/route_orders/board.html`: la modale `#directModal` usa campi raggruppati, feedback accessibile e apertura immediata; ricerca cliente con debounce/race protection e invio con validazione e stato inline.
- `static/css/registry_tools.css`: modale ordine fullscreen e scrollabile sui touch, con scala standard fino a 820 px e scala ad alta risoluzione da 821 px.

## Rubrica contatti mobile (2026-08-16)

- `templates/registry/registry_book.html`: rendering strutturato dei punti di contatto con link telefono/email; form con feedback inline e input mode adattato a telefono o email.
- `static/css/registry_tools.css`: fisarmonica leggibile, azioni touch e `#contactLinkModal` fullscreen; doppia scala fino a 820 px e da 821 px per dispositivi ad alta risoluzione.
- `templates/registry/registry_book.html`: integrazione progressiva con `navigator.contacts.select()` (`name`, `tel`, `email`) in secure context; fallback multipiattaforma tramite selezione e parsing locale di file vCard `.vcf`, oltre all'inserimento manuale.
- `tools/vcard_utils.py` / `tools/contact_imports.py`: parsing vCard (telefoni, email e foto incorporata), normalizzazione avatar e gestione privata degli intent di importazione; nessuna persistenza del file `.vcf` originale.
- `templates/registry/contact_import_review.html`: anteprima mobile del contatto condiviso, selezione dei recapiti, ricerca cliente e conferma associazione; doppia scala touch standard/alta risoluzione in `static/css/registry_tools.css`.
- `static/manifest.json` / `routes/pwa.py`: il Web Share Target gia' usato per ordini e allegati riconosce ora anche `.vcf` e instrada le vCard verso la rubrica clienti.
- `migrations/versions/ce5f60718293_add_registry_contact_vcard_imports.py`: foto privata su `registry_contacts` e tabella temporanea `registry_contact_import_intents`.

## Report Agenda e QR home (2026-08-13)

- `static/css/style.css`, `templates/home.html`: la modale QR vive nel `body`, usa apertura Bootstrap esplicita ed e' sopra il backdrop globale (`12050` contro `12040`).
- `static/js/agenda.js`: nel report, il valore `Totale consegnato` deriva esclusivamente dai prelievi titolare di tipo `serale`; il totale complessivo dei prelievi viene incluso tra parentesi nell'etichetta. Nessun totale persistito o calcolo di quadratura e' stato modificato.
- `templates/base.html`, `templates/agenda.html`: cache key aggiornate per CSS e report JavaScript.

## Monitor task e QR home (2026-08-13)

- `templates/home.html`: `appQrModal` viene spostata nel `body` e aperta esplicitamente tramite Bootstrap, evitando modali inattive per stacking/focus del contenitore principale.
- `templates/base.html`: il monitor task e i relativi asset sono globali per tutte le pagine autenticate; cache key dedicata `monitor11`.
- `static/js/task_status.js`, `static/css/task_status.css`, `templates/partials/task_status.html`: barra sempre visibile, conteggi attivi/errori separati, pannello scrollabile su ogni viewport, rendering sicuro e pulizia cumulativa degli errori archiviati.
- `tools/redis_utils.py`: timestamp sugli aggiornamenti, TTL configurabili (`TASK_STATUS_ACTIVE_TTL`, default 24 ore; `TASK_STATUS_ERROR_TTL`, default 7 giorni), classificazione terminale e rimozione selettiva degli errori. Le vecchie chiavi senza timestamp restano riconoscibili come storiche finche' l'utente non le rimuove.
- `routes/status_routes.py`, `routes/task_routes.py`, `tools/task_monitor.py`: API autenticate; gli stati terminali possono essere rimossi senza revocare Celery, mentre lo stop reale usa revoke con terminate senza imporre `SIGKILL`.

## Situazioni contabili MATRIXWS (2026-08-11)

- `1011/1 - Estrazione scadenze` e' stato verificato realmente: la lettura completa sincrona supera il timeout TeamSystem, mentre `EVWSASYNC` + `/www/matrixws/batch/response` restituisce 98.291 righe dopo stati transitori `BATCH_NOT_FINISHED` veicolati con HTTP 500.
- Configurazione CONFWS reale: versione `20260100`, Gestione campi `Vista`, vista `251 - Scadenze per WS`, archivio `WKSCADWS`, Adattatore vuoto e Request senza campi. Non e' quindi possibile limitare il risultato mediante il contratto standard corrente.
- Campi tecnici della Response: `WKSCADWS-DTDOC`, `WKSCADWS-DTSCAD`, `WKSCADWS-NRDOC`, `WKSCADWS-TEFF`, `WKSCADWS-STATO-EFF`, `WKSCADWS-IMPEFF`, `WKSCADWS-CODCF`.
- La Response standard contiene sette campi (`CodCli`, date documento/scadenza, numero documento, importo, tipo/stato effetto) e non puo' alimentare in sicurezza `CustomerAccountEntry`: mancano tipo cliente/fornitore, Dare/Avere, data registrazione, descrizioni, causale e riferimento.
- Il confronto con l'ultimo snapshot file (1.814 movimenti/186 clienti) conferma dataset differenti; l'import `import_estratti_conto_clienti()` resta su `EC_CLI.CSV` finche' un servizio personalizzato non replica il tracciato `MOESEQ-LD`.
- Il futuro client REST contabile dovra' essere asincrono e considerare HTTP 500 + `Exception=BATCH_NOT_FINISHED` uno stato di polling, non un errore definitivo.
- `routes/settings.py`: il test MATRIXWS punta temporaneamente alla copia `500003/1`, versione `20260100`, con Request `WKSCADWS-STATO-EFF = Aperto`, per verificare se il filtro viene applicato dalla vista prima di progettare mapping e import asincrono.
- Il primo test filtrato riceve `ERR_PARAM_REQUEST`; il nome/valore ipotizzato non basta a soddisfare il contratto della scheda Request. La prossima modifica deve essere basata sull'export `Salva request` di CONFWS, non su ulteriori varianti speculative.
- `docs/transport/500003_1.json` mostra il contratto effettivo: unico parametro `WKSCADWS-TIPODIST` e versione `20260001`. La Request va corretta in CONFWS affinche' esponga `WKSCADWS-STATO-EFF`; solo il successivo export potra' essere riportato fedelmente nel diagnostico.
- Verifica CONFWS successiva: selezionare `WKSCADWS-STATO-EFF` nella Request produce sempre `WKSCADWS-TIPODIST`. La vista tratta lo stato come sola uscita e non offre un filtro server sullo stato; per ottenere le sole partite aperte occorre filtrare le 98.291 righe dopo il batch asincrono oppure usare una vista/adattatore personalizzato.

## Accesso persistente (2026-08-08)

- `routes/auth.py`: il login rispetta il campo `Ricordami`; `POST /profile/remember-login` abilita o revoca il remember cookie per l'utente autenticato senza terminare la sessione corrente.
- `templates/partials/navbar.html`: il menu profilo mostra l'azione contestuale `Rimani connesso` / `Non restare connesso` in base al cookie presente sul dispositivo.
- `tools/app_factory.py`: remember cookie annuale a scadenza mobile, HttpOnly e SameSite Lax.

## Integrazione TeamSystem MATRIXWS (2026-08-04)

- Il tile `TeamSystem MATRIXWS` mantiene un pannello diagnostico cumulativo: i test di connessione (`1000/1`), anagrafiche (`500001/1`) e articoli (`500004/1`) restano selezionabili separatamente e i futuri flussi verranno aggiunti senza sostituire quelli esistenti.
- I test avviano `EVWSASYNC` dalla richiesta web e delegano a Celery il polling di `/www/matrixws/batch/response`; HTTP 500 con `BATCH_NOT_FINISHED` e' uno stato transitorio. La modale interroga il task LDApp e mostra al massimo 25 record, senza persistere o importare la risposta.
- Il test articoli e' soltanto diagnostico: `import_articoli()` continua a leggere `ARTICOLI.CSV` e la relativa schedulazione non e' stata modificata.

- `templates/settings/api_keys.html`: la riga API non e' piu' un trigger Bootstrap delegato; un handler apre la configurazione solo dai punti non interattivi, mentre il test MATRIXWS resta isolato. Le modali della pagina sono trascinabili dall'header su desktop e si ripristinano alla chiusura.

### Servizio clienti personalizzato (2026-08-08)

- Il servizio standard read-only `1000/1` e' stato verificato end-to-end con 3.234 anagrafiche restituite.
- La personalizzazione TeamSystem `500001/1` estende la vista CLIFOR con area, zona e cinque codici statistici; le descrizioni non sono ancora esposte.
- `tools/importazioni.py`: `import_anagrafiche()` esegue una sola chiamata `EVWSSYNC` a `500001/1`, poi usa la stessa risposta per i registry clienti e fornitori.
- La partizione e' rigorosa: `CF-TIPO=1` diventa `kind=customer`, `CF-TIPO=2` diventa `kind=supplier` e `CF-TIPO=0` viene ignorato. `CFCOD` e' normalizzato al formato storico a 5 cifre per entrambi; duplicati discordanti bloccano soltanto il relativo ramo prima del commit.
- La chiave univoca dei registry include `kind`, quindi lo stesso codice TeamSystem puo' identificare separatamente un cliente e un fornitore. Solo i clienti alimentano `CashCustomer` e alias.
- Un controllo preventivo interrompe il task se rileva registry MATRIXWS prodotti dalla precedente importazione mista e non ancora bonificati, evitando ulteriori aggiornamenti di `CashCustomer` o alias.
- `routes/logs_display.py`: il viewer `/logs/view` richiede autenticazione e ruolo Developer (`weight >= 999`); i log applicativi non sono piu' consultabili pubblicamente.
- Il task Celery ammette fino a 300 secondi per l'estrazione sincrona e rinnova/persiste automaticamente il secret su HTTP 401. Un eventuale passaggio futuro a `EVWSASYNC` non cambia il mapping o l'upsert.
- `config/celeryconfig.py`: Celery Beat accoda l'import anagrafiche ogni 30 minuti (`.00` e `.30`) con scadenza del messaggio a 25 minuti; entrambi i rami MATRIXWS vengono elaborati interamente dal worker `config.tasks.import_anagrafiche_task`.
- `tools/import_transfer_config.py`: clienti e fornitori non compaiono piu' tra i trasferimenti file configurabili, poiche' non dipendono dagli export `exp_cli.csv`/`exp_for.csv`.
- `models.py` e migration `cd4e5f607182_add_business_registry_matrixws_fields.py`: area, zona, cinque coppie codice/descrizione e indice operativo sul cluster Action (`kind + statistical_code_2`).
- Il riepilogo import espone `missing_required_response_keys` e `fields_to_add_to_response`; i campi descrittivi assenti sono omessi dal mapping, quindi un successivo arricchimento non viene cancellato.
- Il tentativo diagnostico `CFCOD = 11` non e' stato applicato da `500001/1`, poiche' il campo non e' esposto nella Request CONFWS; la UI ha comunque mostrato soltanto i primi 25 record.
- Contratto semplificato verificato: `500001/1` espone direttamente `CF-AREA`, `CF-ZONA`, `CF-CATE`, `CF-SCATE` e `CF-STAT1`...`CF-STAT5`; le descrizioni saranno risolte separatamente tramite servizi dizionario. Il test corrente interroga `3/1` per `Action (02)`, codice `1`.
- Il diagnostico `3/1` gestisce le varianti COBOL di `CODICEX` (grezzo, zero-padded, allineato a destra/sinistra) e `TIPO` in un solo click; continua soltanto dopo `ERR_REC_NOT_FOUND` e si ferma su dati o errori differenti.
- Poiche' tutte le varianti per l'ipotetico `TIPOREC=02` falliscono, il dizionario statistico dovra' essere esposto con un servizio personalizzato derivato da `3/1`, senza Request obbligatoria, prima di fissare la mappatura dei gruppi Monitor/Action/Stato/Peroni.
- `500002/1` e' il servizio personalizzato del dizionario GTAB0500: Request vuota, lettura completa tramite il diagnostico MATRIXWS e Response destinata a `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`, `GT05-DESC`.
- La prima lettura `500002/1` senza filtri non enumera l'archivio e restituisce `ERR_REC_NOT_FOUND`; va verificato che il servizio usi una sorgente tabella/vista enumerabile e non abbia ereditato dal `3/1` una lettura applicativa obbligatoriamente puntuale.
- Le schermate CONFWS confermano la causa: `500002/1` e' `Tabellare` su `GTAB0500-X`/`GTABE`, con Response corretta; nella duplicazione la modalita' sorgente non puo' essere cambiata in Vista.
- La modalita' sorgente non e' modificabile nella duplicazione; `Adattatore` resta vuoto. `500002/1` espone in Request il solo prefisso `GT05-TIPOREC`; il primo tentativo con due spazi e `>=` non ha enumerato la tabella.
- Dopo il fallimento della chiave minima a spazi, il diagnostico `500002/1` ha verificato le codifiche/padding esatte del gruppo Action sul solo campo Request `GT05-TIPOREC`.
- `GT05-TIPOREC` e' stato confermato numerico; il test corrente tenta l'enumerazione dal valore minimo valido `0` tramite operatore `>=`, eliminando padding e chiavi composite dalla diagnosi.
- La prova numerica minima fallisce ancora: la sorgente Tabellare richiede una chiave completa e non e' adatta a estrarre il dizionario. Questo non blocca il flusso principale: `500001/1` fornisce gia' `CF-STAT2` come indice numerico stabile per clusterizzare Action; le etichette descrittive saranno risolte separatamente in seguito.

- `tools/preferences.py`: la categoria `TeamSystem MATRIXWS` nel tile `Chiavi API` espone URL server, ambiente, start, applicativo e secret Bearer; il secret usa `AppPreference.secret_value` cifrato e non viene riproposto nella form.
- Config runtime predisposta: `MATRIXWS_BASE_URL`, `MATRIXWS_ENVIRONMENT`, `MATRIXWS_START`, `MATRIXWS_APPLICATION` (default `MULTI`) e `MATRIXWS_SECRET`.
- `routes/settings.py`: la nuova categoria e' inclusa tra le integrazioni configurabili di `/settings/api-keys`.
- `templates/settings/api_keys.html`: tutte le modali vengono portate nel `body`, ripristinate su `shown.bs.modal`/`hidden.bs.modal` e mantenute sopra il backdrop globale con `z-index: 12050`.
- La prima base del client HTTP e' ora disponibile per il test read-only; restano da individuare Swagger e servizio anagrafiche sull'installazione TeamSystem.

### Test connessione MATRIXWS (2026-08-05)

- `tools/matrixws_client.py`: client REST isolato per MATRIXWS; costruisce l'endpoint `EVWSSYNC`, invia il Bearer soltanto nell'header e mantiene attiva la verifica TLS.
- `POST /settings/api-keys/matrixws/test`: prova read-only basata sulla collection Postman (`CodiceWS 500008`, schema/versione e filtro originali) e restituisce un diagnostico senza secret.
- `templates/settings/api_keys.html`: la riga TeamSystem MATRIXWS espone l'azione `Verifica connessione` e una modale con URL, stato HTTP e corpo della risposta.
- Il test distingue configurazione incompleta, TLS, timeout/connessione, autenticazione, endpoint mancante e risposta applicativa; non esegue operazioni di scrittura.
- `tools/matrixws_client.py`: `renew_secret()` gestisce `GET /www/pg/pg_public/open_public?function=pgsecrenew`; la route di test lo usa una sola volta dopo HTTP 401, persiste il nuovo secret cifrato e ripete la read.
- Il parser di rinnovo accetta campi TeamSystem contenenti `secret` o terminanti in `token`, con vincoli di lunghezza/assenza spazi; gli errori mostrano soltanto lo schema sanitizzato della risposta.
- Formato rinnovo verificato: `auth.headers.Authorization` contiene `Bearer PGAUTH-...`; il client normalizza il prefisso prima della persistenza, evitando un header successivo del tipo `Bearer Bearer ...`.
- `docs/transport/CONFWS-000.xlsx` censisce i servizi attivi di `GALASSIA`: il diagnostico usa `3/1 Estrazione informazioni statistiche (GTAB0500)`; i candidati anagrafici successivi sono `25/1 CFEST08 - READ` e `1000/1 Estrazione clienti/fornitori`.
- `CONFWS-000.gam` conferma che i codici standard sono esportati senza padding (`3`, `25`, `1000`); il test usa il valore esatto `3`. Il catalogo non contiene versione del servizio né tracciati Request/Response, da recuperare aprendo la singola configurazione in CONFWS/Swagger.
- Config reale `3/1` verificata da CONFWS: versione `20260001`; Request su `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`; Response su `GT05-CODICEX`, `GT05-DESC`, `GT05-TIPOREC`. Il diagnostico restringe la read a `GT05-TIPOREC = 02` (`Action`).
- Il client sincrono usa `POST` per default, come prescritto dalla guida Postman TeamSystem, pur potendo riprodurre esplicitamente il GET anomalo della collection se necessario.
- Contratto request reale salvato in `docs/transport/3_1.json`: `Operazione: ""` e un unico record `TabellaCampi` con `GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`; il test lo riproduce letteralmente.
- La route diagnostica forza `GET` con body JSON per replicare la collection Postman; il client mantiene il supporto esplicito sia GET sia POST.
- Il client supporta sia GET sia POST; il diagnostico corrente usa il formato ufficiale standard POST con identificativi numerici, `Operazione: read` e nessuna `Versione`.
- Dopo la verifica positiva di trasporto e autenticazione tramite il servizio standard `1/1`, il diagnostico usa il servizio obiettivo `3/1 Estrazione informazioni statistiche (GTAB0500)` con la struttura esportata da CONFWS (`GT05-TIPOREC`, `GT05-CODICEX`, `GT05-TIPO`).
- La chiave ambiente della route e' case-sensitive e deve usare il nome della risorsa MATRIXWS (`env:galassia` -> URL `/lynfaws/galassia/...`), non la sigla descrittiva maiuscola mostrata nell'amministrazione Lynfa. Connessione e Bearer sono stati verificati con risposta HTTP 200; l'eventuale `ERR_PARAM_REQUEST` dipende dai campi definiti nella scheda Request della configurazione locale CONFWS.
- Nel servizio `3/1`, inviare un record con `GT05-TIPOREC`, `GT05-CODICEX` e `GT05-TIPO` vuoti produce `ERR_REC_NOT_FOUND` (ricerca di una chiave vuota). La lettura diagnostica corrente usa pertanto il formato senza limiti documentato da TeamSystem: `TabellaCampi: []`.
- Poiche' la configurazione locale `3/1` rifiuta anche `TabellaCampi: []` con `ERR_PARAM_REQUEST`, la diagnostica usa tutti i campi obbligatori e una selezione `>` dalla chiave minima `GT05-TIPOREC=02` (Action); gli eventuali gruppi successivi potranno essere filtrati dalla risposta.
- I campi Request di `GTAB0500` sono COBOL a lunghezza fissa: `TIPOREC` 2, `CODICEX` 6, `TIPO` 1. I valori minimi non possono essere stringhe vuote: il diagnostico usa padding a spazi (`CODICEX` 6, `TIPO` 1), coerente con il runtime e con il precedente errore `length = 0`.
- Per una scansione iniziale del file statistico il test usa l'operatore documentato `>=` (`A partire`) sulla chiave minima completa `TIPOREC=00`, `CODICEX=000000`, `TIPO=0`; solo dopo una risposta dati verra' applicato il filtro logico Action.

## Bacheca ordini - azioni menu contestuale (2026-07-31)

- `static/js/kiosk_overview.js`: `closeActiveCardDropdown()` conserva il riferimento corrente prima di nascondere il dropdown; l'evento Bootstrap `hidden.bs.dropdown` non puo' piu' azzerare lo stato globale durante una successiva lettura di `restore`.
- Le azioni `Sposta in` tornano quindi a raggiungere `POST /kiosk/api/order/<id>/set-status`.
- `templates/kiosk_overview.html`: cache key dello script aggiornata a `mobile-board16`.

## Acquisizione manuale immagini assegni (2026-08-01)

- `templates/agenda.html`, `static/js/agenda.js` e `static/css/agenda.css`: la modale di acquisizione integra un editor canvas con rotazioni rapide/libera, quattro linee di taglio e quattro spigoli prospettici.
- Le coordinate sono conservate normalizzate e inviate come unico payload geometrico, indipendentemente dalla modalita' UI scelta.
- `routes/cassa.py`: `_manual_crop_check_image()` ruota l'immagine, applica la prospettiva e genera un JPEG 1402x567 px (178x72 mm a circa 200 DPI).
- Lo stesso endpoint protetto `/cassa/api/checks/scan/crop-preview` gestisce anteprima automatica e manuale; il salvataggio definitivo continua a usare `/cassa/api/checks/<id>/scan` e lo storage privato esistente.
- La rotazione e' controllabile tramite pulsanti, trascinamento sul canvas e cursore continuo -180/+180; i comandi condividono `setCheckScanEditorAngle()`.
- L'acquisizione accetta PDF e formati raster supportati da Pillow; `_read_valid_check_scan()` normalizza sempre la prima pagina/frame in JPEG. I PDF sono renderizzati con `pypdfium2`, senza dipendenza da Poppler o licenze copyleft forti.

## Regola prioritaria modali

Le modali nuove o modificate devono inizializzare esplicitamente il bottone di conferma su `shown.bs.modal` e ripulire lo stato su `hidden.bs.modal`.
Nel codice esistente il solo stato iniziale del DOM non è affidabile perché spesso lascia il bottone disabilitato al primo uso.

## Repository source of truth

Repo:
https://github.com/vitorizzo/ld-flask-app

Branch:
main

Fonte di verità:
ultimo commit del branch main.

---

## File di coordinamento chat

- `new_chat.md` — manifesto per flusso ChatGPT con file incollati / RAW
- `new_chat_codex.md` — manifesto per flusso Codex locale con lettura diretta repository
- `project_map.md`

## Situazioni contabili clienti

- Modelli snapshot: `CustomerAccountStatementImport` e `CustomerAccountEntry` in `models.py`.
- Migrazione: `ca1b2c3d4e5f_add_customer_account_statements.py`.
- Parser/import TeamSystem: `tools.importazioni.import_estratti_conto_clienti()`, configurato tramite `tools/import_transfer_config.py`.
- Automazione: Celery Beat accoda `config.tasks.import_estratti_conto_clienti_task` ai minuti `.00` e `.30` di ogni ora (`Europe/Rome`); i messaggi scadono dopo 25 minuti per evitare recuperi obsoleti.
- Il parser legge dinamicamente il tracciato binario TeamSystem a record da 300 byte e usa le posizioni 1-based definite dal file.
- Import idempotente tramite SHA-256 dell'export; ogni snapshot mantiene sorgente, tracciato, conteggi e movimenti.
- Collegamento clienti tramite normalizzazione numerica di `ECS-CODICE` e `BusinessRegistry.source_code`.
- Interpretazione corrente: `ECS-SEGNO=D` addebito, `A` accredito; il saldo visualizzato è Dare meno Avere.
- `CustomerAccountEntry` conserva `accounting_reason`, `accounting_reference` e `is_balance_relevant`; migrazione `cc3d4e5f6071_add_customer_entry_relevance.py`.
- Regola TeamSystem verificata: causale `096` con `ECS-NUMRIF=00000` identifica una contropartita tecnica. La riga resta visibile nell'e/c ma non concorre a saldo, dashboard, storico o aging.
- UI amministrativa: `/administration/customer-credit` e dettaglio `/administration/customer-credit/<source_customer_code>`.
- Seconda dashboard: `/administration/customer-credit/customers`, elenco dei clienti con saldo positivo ordinato per debito decrescente; i pulsanti `Situazione Zone`/`Situazione Clienti` collegano le due viste.
- Blueprint e aggregazioni: `routes/administration.py`; template dashboard `templates/administration/customer_credit.html`.
- Grafico interattivo repository-native: `static/js/customer_credit.js` e `static/css/customer_credit.css`, senza dipendenze CDN aggiuntive.
- La pagina principale include anche una serie storica mensile fino a 24 mesi: per ogni mese usa l'ultimo snapshot disponibile ed è filtrabile per area/provincia.
- Layout dashboard: il totale scoperto del livello corrente è nella fascia metadati snapshot; la colonna destra della riga principale ospita il grafico mensile, mentre la torta resta a sinistra.
- La navigazione usa la gerarchia `Credito -> Aree (province) -> Zone (comuni) -> Clienti`; breadcrumb e pulsante indietro conservano il contesto.
- La voce `Situazioni contabili clienti` è figlia del menu `Amministrazione`, con peso `office` 40; migrazione menu `cb2c3d4e5f60_add_customer_credit_menu.py`.
- Il tile precedentemente esposto in `/settings` e le vecchie route `/settings/customer-account-statements*` sono stati rimossi.
- Lo scoperto aggregato somma soltanto i saldi cliente positivi, così i clienti a credito non compensano quelli esposti.
- Analisi cliente:
  - storico esposizione: ultimo snapshot di ciascun mese, fino a 24 mesi;
  - aging: saldo netto `Dare - Avere` nella fascia temporale del singolo movimento;
  - età dalla data documento, con fallback data registrazione/scadenza;
  - KPI giorni medi ponderato sui movimenti netti e fasce `0-30`, `31-60`, `61-90`, `91-120`, `oltre 120`.
- Grafici dettaglio: `static/js/customer_credit_detail.js` e `static/css/customer_credit_detail.css`.
- I totali scaduti dell'export non sono valorizzati: la prima versione non li presenta come dato definitivo e non avvia ancora invii automatici.

## Eventi

- Pagina eventi interna: endpoint `events.index`, URL `/events/`, template `templates/events/index.html`.
- Il pulsante `Eventi` della home e la voce `Eventi > Calendario Eventi` della navbar puntano entrambi a `/events/`.
- Allineamento menu distribuito dalla migrazione dati `a4b5c6d7e8f9_update_events_calendar_menu_route.py`.

## Gestione assegni clienti - storico e costo

- Ritaglio intelligente: `_smart_crop_check_image()` in `routes/cassa.py` usa OpenCV (`opencv-python-headless==4.10.0.84`) per contorni, quadrilatero e trasformazione prospettica.
- Anteprima protetta `POST /cassa/api/checks/scan/crop-preview`; la modale `checkScanCropModal` confronta originale/ritaglio prima dell'upload definitivo.

- Scansioni: campi `CashCheck.scan_path`, `scan_mime`, `scan_original_name`; storage privato `instance/check_scans/<check_id>`.
- API protette `POST/GET/DELETE /cassa/api/checks/<id>/scan`; formati JPG, PNG e WebP, limite 8 MB, validazione Pillow.
- UI scansione disponibile nella modale assegno e nei pagamenti con assegno singoli/multipli dell'Agenda; gli endpoint incasso restituiscono `check_ids` per associare gli upload.
- Migrazione scansioni: `93a4b5c6d7e8_add_cash_check_scan.py`.

- Stampa costo assegno: generata da `printProfessionalCheckCost()` in `static/js/agenda.js`; layout A4 professionale con tabella cronologica, riepilogo e area finale immagine. Accetta in futuro `image_url`, `scan_url` o `check_image_url` dal serializer; oggi mostra un segnaposto.

- Regola corrente: importi, spese, penali e pagamenti della storia assegno sono solo informativi e non devono creare, modificare o cancellare movimenti Agenda.
- I vecchi `cash_expense_id` restano esclusivamente come compatibilità storica; nessuna nuova operazione dello storico li sincronizza.

- Modello: `CashCheck.settlement_amount`; eventi in `CashCheckEvent` con eventuale `cash_expense_id`.
- API: `routes/cassa.py`, endpoint CRUD eventi `/cassa/api/checks/<id>/events[/<event_id>]` e saldo e stralcio `/settlement`.
- UI: modali `checksManagementModal`, `checkEditModal` e `checkHistoryModal` in `templates/agenda.html`; logica in `static/js/agenda.js`.
- La modifica/cancellazione degli eventi ricostruisce `from_status` e stato corrente in ordine data/id; le spese collegate sono sincronizzate atomicamente.
- Migrazione saldo e stralcio: `718293a4b5c6_add_check_settlement_amount.py`; head corrente: `8293a4b5c6d7_add_cash_check_payments.py`.
- Pagamenti cliente: modello `CashCheckPayment`, API `/cassa/api/checks/<id>/payments[/<payment_id>]`, migrazione `8293a4b5c6d7_add_cash_check_payments.py`.
- Il prospetto stampabile calcola `importo + spese + penali - pagamenti`; se presente mostra anche il residuo sul saldo e stralcio.
- UI separata in sei modali: lista, assegno, storico, evento, pagamento e calcolo costo stampabile.
- `status.md`

Nel flusso Codex locale la lettura avviene direttamente dai file del repository, senza incollare file in chat.

---

## Architettura generale

- Web app: Flask
- DB: PostgreSQL
- ORM: SQLAlchemy
- Migrazioni: Alembic
- Frontend: Jinja2
- Static:
  - /static/js
  - /static/css
  - /static/images
- Logs: /logs
- Tools backend riusabili: /tools
- Blueprint: /routes
- Form: /forms

## Menu applicativi

- albero DB-driven tramite `Menu.parent_id` e `sort_order`, gestito da `/settings/menus`;
- editor gerarchico con drag/drop tra tutti i livelli, placeholder di inserimento, zone figlio vuote e rami collassabili;
- `reorder_menus` salva contestualmente ordine e nuovo `parent_id`, con controllo dei cicli;
- i badge dei menu figli vengono aggregati ricorsivamente sugli antenati visibili; `Servizio clienti` espone la somma di `Assistenza LDApp` e `Attivazioni Horeca`.

## Associazione anagrafiche Agenda

- `CashCustomer` resta l'anagrafica operativa usata da incassi e assegni; `BusinessRegistry` resta l'anagrafica gestionale/importata;
- `CashCustomerRegistryLink` (`cash_customer_registry_links`) persiste l'associazione tra i due archivi, con un solo cliente Agenda per ogni anagrafica gestionale;
- migration `3d4e5f607182_add_cash_customer_registry_links.py` con backfill deterministico per codice cliente e, in fallback, P.IVA univoca;
- il resolver `/cassa/api/customers/resolve-registry` consulta prima il link persistente e non sceglie arbitrariamente in presenza di match multipli.
- il toggle delle spunte righe restituisce `agenda_version`, sincronizzata subito dal frontend per non autoricaricare le liste; i refresh esterni preservano gli scroll operativi.

## Ordini fornitori

- `routes/supplier_orders.py` gestisce gruppi fornitore, articoli espliciti e lookup remoto sul catalogo;
- `templates/supplier_orders/index.html`, `static/js/supplier_orders.js` e `static/css/supplier_orders.css` espongono gestione e consultazione giacenze in modali dedicate;
- la lista gruppi e' tabellare con consultazione per matrice/giacenza e azioni rapide di gestione prodotti, modifica ed eliminazione;
- il gestore prodotti a doppio pannello usa `GET /supplier-orders/groups/<id>/items`, `POST /supplier-orders/groups/<id>/items/batch` e `/supplier-orders/api/articles` per ricerca e associazioni multiple;
- `SupplierOrderMatrixName` (`supplier_order_matrix_names`, migration `4e5f60718293`) conserva il nome personalizzato per gruppo e codice matrice; `POST /supplier-orders/groups/<id>/matrix-name` salva o ripristina il titolo automatico;
- le matrici articolo riconoscono suffissi annata a due o quattro cifre e usano come titolo automatico la descrizione completa della variante cronologicamente piu' recente;
- le modali vengono spostate nel `body` e aperte manualmente sopra il backdrop globale; dopo la creazione `?group_id=<id>&modal=manage` apre automaticamente il gestore prodotti del nuovo gruppo.

---

# MODULO EVENTI

## Stato Architetturale

Modulo DB-driven per pubblicare degustazioni, partecipazioni ad eventi e attivita' varie.

Route:
- `/events/` - consultazione pubblica dei prossimi eventi;
- `POST /events/` - creazione evento, solo `office` in su;
- `POST /events/<id>/update` - modifica evento, solo `office` in su;
- `POST /events/<id>/delete` - eliminazione evento, solo `office` in su.

Blueprint:
- `routes/events.py`, registrato in `tools/app_factory.py` con prefisso `/events`.

Frontend:
- `templates/events/index.html`
- stili in `static/css/style.css`
- pulsante home in `templates/home.html`, visibile a tutti.

Modello:
- `Event` in `models.py`
- `poster_path` opzionale per locandina evento salvata in `static/uploads/events`.

Migrazione:
- `migrations/versions/7a8b9c0d1e2f_add_events.py`
- `migrations/versions/9c0d1e2f3a4b_add_event_poster.py`

Regola permessi:
- tutti possono visualizzare gli eventi pubblicati futuri;
- da `office` in su (`weight >= 40`) possono inserire, modificare, pubblicare/nascondere ed eliminare eventi.

---

# MODULO ORDINI CLIENTI HORECA

## Stato Architetturale

Bozza DB-driven per consentire ai clienti Horeca di inviare ordini dalla home.

Route:
- `/customer-orders/` - pagina cliente per invio ordine, visibile a `customer_horeca` e `dev`; il Developer seleziona il cliente da simulare;
- `/customer-orders/status` - stato ordini della stessa anagrafica autorizzata o simulata;
- `POST /customer-orders/` - creazione ordine cliente;
- `POST /customer-orders/<id>/revise` - aggiunta o sostituzione su ordine gia' inviato;
- `/customer-orders/manage` - ricezione staff degli ordini cliente;
- `/settings/customer-order-options` - configurazione opzioni consegna ordini Horeca, da office in su;
- `/settings/customer-order-links` - associazione account utente ad anagrafica cliente, da office in su.

Blueprint:
- `routes/customer_orders.py`, registrato in `tools/app_factory.py` con prefisso `/customer-orders`.

Frontend:
- `templates/customer_orders/index.html`
- `templates/customer_orders/manage.html`
- `templates/settings/customer_order_options.html`
- `templates/settings/customer_order_links.html`
- stili in `static/css/style.css`
- pulsanti home in `templates/home.html`: `Fai un ordine`, `I miei ordini` e `Situazione contabile` solo per clienti Horeca; `Ordini Horeca` per staff+. Il collaudo `dev` usa `Developer > Test > customer_horeca`.

Modelli:
- `CustomerOrderDeliveryOption`
- `CustomerOrder`
- `CustomerOrderRevision`
- `User.customer_registry_id` come collegamento account-anagrafica cliente.

Migrazione:
- `migrations/versions/8b9c0d1e2f3a_add_customer_orders.py`

Funzioni bozza:
- ordine con testo, foto da camera, allegati file e registrazione vocale via `MediaRecorder`;
- scelta consegna da menu configurabile, con valore aggiuntivo quando richiesto;
- aggancio automatico al giro tramite `DeliveryRouteCustomer`;
- modifiche ordine salvate come revisioni `addition` o `replacement`.

Pubblicazione operativa:
- la creazione da `/customer-orders/` pubblica sul canale Slack configurato nel giro del cliente;
- nello stesso flusso vengono creati/collegati `SlackOrder` e `RouteOrderBoardEntry`, rendendo l'ordine immediatamente disponibile nella bacheca;
- i riferimenti `route_board_entry_id` e `slack_order_id` impediscono la doppia pubblicazione applicativa, mentre `client_msg_id` protegge anche il post Slack;
- gli eventi Slack originati da bot/app non vengono inoltrati alle automazioni Slack, per evitare ricorsioni.
- in cancellazione, i messaggi Slack del bot vengono rimossi; quelli appartenenti ad altri autori vengono conservati ma marcati con commento nominativo nel thread e reaction `:wastebasket:`.
- nella bacheca Kiosk, il menu contestuale card supporta pressione lunga touch/pen anche sulle hot-zone laterali; sui dispositivi coarse il drag HTML5 e' disabilitato e `touch-action: pan-y` mantiene lo scroll verticale senza cancellare il gesto; il menu viene chiuso su azione, perdita focus, interazione esterna, scroll/resize/blur e prima di ogni rerender.
- il polling Kiosk confronta la firma delle card e differisce i cambiamenti mentre un menu e' attivo; le card usano sfondo neutro e cornice derivata dal colore del giro.

---

# MODULO SPEDIZIONI / CORRIERI / POLEEPO

## Stato Architetturale

Modulo creato come hub separato per:
- tracking spedizioni affidate a corrieri
- integrazioni BRT / GLS / DHL
- import ordini esterni da Poleepo

Il modulo e' volutamente separato dalla bacheca ordini Slack/Kiosk, ma prevede riferimenti opzionali verso:
- anagrafiche clienti `BusinessRegistry`
- ordini esterni `ExternalOrder`
- spedizioni `Shipment`

Route principale:
- `/shipping`
- redirect operativo verso `/shipping/shipments`

Route operative:
- `/shipping/shipments` - consultazione tracking spedizioni
- `/shipping/orders` - ordini Poleepo
- `/shipping/accounts` - account corrieri

Blueprint:
- `/routes/shipping.py`

Connettori:
- `/tools/shipping_connectors.py`

Frontend:
- `templates/shipping/shipments.html`
- `templates/shipping/orders.html`
- `templates/shipping/accounts.html`
- `templates/shipping/_nav.html`
- `static/js/shipping_common.js`
- `static/js/shipping_shipments.js`
- `static/js/shipping_orders.js`
- `static/js/shipping_accounts.js`
- `static/css/shipping.css`

Migrazione:
- `migrations/versions/c4d5e6f7a8b9_add_shipping_tracking.py`
- `migrations/versions/d5e6f7a8b9c0_add_courier_accounts.py`
- `migrations/versions/e6f7a8b9c0d1_add_courier_account_validity.py`
- `migrations/versions/f7a8b9c0d1e2_split_shipping_menu.py`

## Modelli coinvolti

- `CourierIntegration`
- `CourierAccount`
- `Shipment`
- `ShipmentTrackingEvent`
- `ExternalOrder`

## Tabelle create

- `courier_integrations`
- `courier_accounts`
- `shipments`
- `shipment_tracking_events`
- `external_orders`

## Menu

La migrazione aggiunge voce menu:
- nome: `Spedizioni`
- route: `/shipping`
- peso: `30`

La voce `Spedizioni` e' un contenitore con tre voci figlie:
- `Consultazione spedizioni` -> `/shipping/shipments`
- `Ordini Poleepo` -> `/shipping/orders`
- `Account corrieri` -> `/shipping/accounts`

La dashboard riepilogativa resta sospesa finche' consultazione, ordini e account non sono stabilizzati.

## Corrieri

Seed iniziale in `courier_integrations`:
- `brt`
- `gls`
- `dhl`
- `poleepo`

I connettori BRT/GLS/DHL sono predisposti ma non ancora collegati alle API reali: servono specifiche endpoint, autenticazione e formato risposta.

## Account corrieri

Gli account corriere sono separati dalle integrazioni generali per supportare piu' credenziali per lo stesso corriere:
- `portal`: spedizioni create dal portale del corriere, ad esempio EasySpedWeb;
- `webservice`: spedizioni create via ecommerce/Poleepo/API.

Tabella:
- `courier_accounts`

Campi principali:
- `courier_code`
- `account_type`
- `name`
- `base_url`
- `username`
- `password_encrypted`
- `valid_from`
- `valid_to`
- `extra_config`
- `is_enabled`

Le password sono cifrate con `tools.crypto.EncryptedString` e `FERNET_KEY`; non sono restituite al frontend, che riceve solo `has_password`.

Le spedizioni possono avere `courier_account_id`; se non presente, il refresh tracking prova gli account attivi del corriere.

La scelta automatica account considera la data spedizione o, se manca, la data ordine/creazione:
- account collegato alla spedizione provato per primo solo se coerente con la validita';
- account con `valid_from`/`valid_to` compatibile preferiti agli account fuori periodo;
- account senza date restano validi come fallback.

## Poleepo

Variabili lette da configurazione:
- `POLEEPO_URL`
- `POLEEPO_PKEY`
- `POLEEPO_PPKEY`

Documentazione usata:
- `https://developers.poleepo.cloud/docs/api/`

Flusso implementato:
- `POST /oauth/access_token`
- `GET /orders`
- `GET /shippings/{id}`
- normalizzazione record verso `ExternalOrder`
- normalizzazione spedizioni Poleepo verso `Shipment`
- import ordini Poleepo paginato con `offset`/`max` fino a esaurimento pagine;
- UI con import incrementale e import storico completo.
- import/sync storici avviati come task Celery in background con avanzamento nel monitor task globale.
- Celery Beat pianifica import ordini Poleepo, sync spedizioni Poleepo e refresh tracking spedizioni aperte.
- il monitor task usa Redis; `tools/redis_utils.py` legge `REDIS_HOST` oppure il fallback da `CELERY_BROKER_URL`.

Stato reale ultimo test:
- chiamata HTTP a Poleepo riuscita;
- autenticazione OAuth riuscita con `POLEEPO_PKEY` come `client_id` e `POLEEPO_PPKEY` come `client_secret`;
- `GET /orders` restituisce ordini reali;
- import iniziale completato con 100 ordini;
- import incrementale corretto: `updated_after` viene inviato in formato UTC/RFC3339 senza microsecondi.

Conclusione operativa:
- codice integrazione Poleepo presente;
- credenziali OAuth validate;
- endpoint `POST /shipping/api/poleepo/import` operativo.
- endpoint `POST /shipping/api/poleepo/sync-shipments` operativo.
- endpoint `GET /shipping/api/external-orders` restituisce `total` e mostra gli ultimi 200 ordini locali.
- lo sync spedizioni supporta modalita' storica con `include_old=true` e `sync_all=true`, processando tutti gli ordini Poleepo locali.
- l'arricchimento BRT aggiorna spedizioni gia' salvate usando il payload tracking: data spedizione, riferimento, destinatario/indirizzo quando disponibili.
- UI spedizioni: lista tracking e dettaglio hanno scroll indipendenti; comandi import spedizioni ordinario/storico sono nella pagina `/shipping/shipments`; filtri disponibili per corriere, account corriere, ciclo attiva/chiusa e stato.

## Tracking BRT

Endpoint tracking provato:
- `GET https://api.brt.it/rest/v1/tracking/parcelID/{parcel_id}`

Uso previsto:
- solo tracking, nessuna creazione spedizione dalla webapp;
- le spedizioni vengono create da Poleepo e importate in LD Flask App;
- il refresh usa l'account corriere BRT `webservice`.
- la lista spedizioni e' ordinata per `shipped_at` decrescente;
- filtri supportati: corriere, stato e ciclo `active/closed`;
- ordini Poleepo ordinati per `ordered_at` decrescente e mostrati con data ordine;
- sync spedizioni Poleepo ordinata/filtrata per `ordered_at`, non per `updated_at`;
- default sync spedizioni: solo ordini negli ultimi 180 giorni;
- spedizioni storiche oltre 180 giorni marcate `expired`/`Storica` e escluse dal filtro `active`;
- il dettaglio spedizione include riepilogo BRT ed eventi tracking con data/ora;
- gli eventi tracking vengono aggiornati in modo idempotente, senza duplicati per stesso evento.

Stato ultimo test:
- Poleepo restituisce `tracking_code` e `parcel_id` da `/shippings/{id}`;
- sincronizzazione spedizioni Poleepo riuscita;
- creati record `Shipment` BRT con `source='poleepo'`;
- `OPTIONS` su endpoint tracking espone WADL con header obbligatori `userID` e `password`;
- chiamata BRT tracking funzionante usando header `userID`/`password`, non Basic Auth;
- eventi tracking BRT salvati in `shipment_tracking_events`.

---

# MODULO SCHEDE PRODOTTO / IMMAGINI PIATTAFORME

## Stato Architetturale

La scheda prodotto e' esposta da:
- `/search/scheda_articolo/<cod_art>`

File principali:
- `routes/search.py`
- `templates/scheda_articolo.html`
- `static/js/scheda_articolo.js`

Modelli coinvolti:
- `Articoli`
- `Immagini` come fallback legacy
- `ProductAsset`
- `ProductPlatformLink`
- `ProductPlatformField`
- `SchedeProdotti`

Il sistema immagini moderno usa `ProductAsset` con:
- `cod_art`
- `asset_type='image'`
- `source_platform`
- `local_path`
- `remote_url`
- `source_external_id`
- `content_hash`
- `mime_type`
- `is_primary`
- `sort_order`

Le immagini importate da Prestashop e Poleepo vengono tracciate con la piattaforma sorgente.
La scheda prodotto mostra badge di provenienza sulle immagini e badge presenza piattaforma.
Le immagini sono raggruppate per `family_key` cosi' le copie dello stesso asset restano correlate tra LDApp e piattaforme pubblicate.
Le preview delle immagini non-LDApp passano da un endpoint proxy di LDApp invece di puntare direttamente a `www.ldenoteca.it`, cosi' il browser non apre il prompt HTTP basic.

## Intervento corrente 2026-06-11

La scheda prodotto e' stata estesa con:
- barra superiore di thumbnail per piattaforma sopra il carousel immagini;
- slot piattaforme: Prestashop, Poleepo, Ebay, Amazon, LDApp;
- immagini legacy e vecchi asset `manual` mostrati nello slot LDApp;
- upload immagine da PC tramite LDApp con `POST /search/scheda_articolo/<cod_art>/images`;
- salvataggio upload in `static/images/products/ldapp/`;
- creazione/aggiornamento record `ProductAsset(source_platform='ldapp')`;
- deduplica per `content_hash` sullo stesso articolo;
- pulsante creazione nuova immagine presente ma disabilitato;
- menu contestuale sulle immagini con voci `Aggiungi a Prestashop/Poleepo/Ebay/Amazon` presenti ma disabilitate;
- drag/drop sugli slot predisposto lato UI, con invio a piattaforme esterne non ancora implementato.
- pubblicazione immagini attiva su Prestashop con `POST /search/scheda_articolo/<cod_art>/images/publish`;
- pubblicazione immagini attiva anche su Poleepo tramite `PoleepoConnector.upload_image()` con endpoint upload configurabile; il connettore prova piu' candidati di path, nome campo file, upload da URL pubblica, PUT binario e infine `PUT /products/{id}` con `images`, ma l'upload resta da verificare sul server Poleepo reale;
- avviata pubblicazione prodotto verso piattaforme:
  - schema iniziale campi per Prestashop e Poleepo in `routes/search.py`;
  - endpoint bozza `GET/POST /search/scheda_articolo/<cod_art>/publish/<platform>/draft`;
  - endpoint publish reale `POST /search/scheda_articolo/<cod_art>/publish/prestashop`;
  - mappatura proposta dai dati LDApp (`Articoli`, `SchedeProdotti`, barcode, giacenza web);
  - salvataggio bozza in `ProductPlatformField` prima dell'invio remoto;
  - UI scheda prodotto con pulsanti `Pubblica su ...` per piattaforme assenti e modale di revisione campi;
  - creazione prodotto Prestashop tramite webservice XML e creazione `ProductPlatformLink` dopo risposta remota;
  - campi lista Prestashop `id_category_default` e `id_tax_rules_group` caricati dal webservice e mostrati come select filtrabili nella modale;
  - liste Prestashop cache in memoria per 30 minuti; `Salva bozza` non ricarica opzioni remote e non crea prodotto remoto.
- azione `Imposta come default` sulla famiglia immagine con `POST /search/scheda_articolo/<cod_art>/images/<asset_id>/primary`;
- rimozione immagini con perimetro esplicito tramite `POST /search/scheda_articolo/<cod_art>/images/delete`;
- delete remoto implementato su Prestashop e Poleepo; Poleepo usa `PoleepoConnector.delete_image()` con fallback configurabile sul path remoto;
- preview immagini remota con `GET /search/scheda_articolo/<cod_art>/images/<asset_id>/preview` e proxy server-side per asset non-LDApp;
- menu contestuale esteso con `Imposta come default` e `Rimuovi immagine`;
- badge visivo `Default` sulla primaria e preview slot piattaforma che privilegia la copia primaria della piattaforma.

La pubblicazione prodotto remota e' attiva per Prestashop solo quando la bozza ha tutti i campi obbligatori. Poleepo ha un primo backend di creazione prodotto, ma resta da validare con un publish remoto reale controllato.
Primo publish reale validato: `BB03308` creato su Prestashop come prodotto `32361`, non attivo (`active=0`), con link locale `ProductPlatformLink` in stato `present`.
Prossimo passo: leggere documentazione Prestashop/Poleepo per completare lo schema campi, gestire creazione di categorie/caratteristiche mancanti, attivazione/disattivazione/eliminazione prodotto remoto e publish prodotto Poleepo.

Aggiornamento 2026-06-23:
- Poleepo e' trattato nel breve periodo come aggregatore verso gli store collegati; nel medio/lungo termine l'obiettivo e' sostituirlo con publish diretto LDApp verso i singoli store.
- Verificato payload reale `GET /products` Poleepo e `OPTIONS /products` con `POST` disponibile.
- Aggiunto primo backend di creazione prodotto Poleepo con `PoleepoConnector.create_product()` su `POST /products`.
- Payload minimo verificato: `sku`, `title`, `price`, `vat_rate`, `quantity`, `active`, `main_category_id`.
- La bozza Poleepo della scheda prodotto ora espone `title`, `vat_rate` e `main_category_id`; la categoria default e' `POLEEPO_DEFAULT_CATEGORY_ID` o fallback `8360` (`NON CATEGORIZZATO`).
- Il bottone `Pubblica` nella modale e' abilitato anche per Poleepo.
- Non ancora eseguito un publish remoto Poleepo reale di test; prima di considerarlo stabile va provato su articolo controllato e va verificata la propagazione agli store gestiti da Poleepo.

Aggiornamento 2026-06-24:
- Publish Poleepo testato dall'utente con creazione remota riuscita, ma con dati ancora minimali.
- Aggiunta azione `Modifica su Poleepo` per prodotti gia' collegati con `ProductPlatformLink.external_id`.
- Nuova route `POST /search/scheda_articolo/<cod_art>/publish/<platform>/update` per aggiornare il prodotto remoto senza ricrearlo.
- Update remoto attivo solo per Poleepo; Prestashop resta da implementare con update XML dedicato.
- Create/update Poleepo usano lo stesso filtro payload minimo verificato, evitando di inviare campi non confermati come `description` e `barcode`.
- La categoria Poleepo (`main_category_id`) non deve essere mostrata come numero muto: la bozza prova a costruire una select `ID - descrizione` dai prodotti Poleepo gia' presenti usando `main_category_path`; se l'ID non e' risolvibile viene evidenziato come `descrizione non disponibile`.
- Il default categoria Poleepo supporta anche `POLEEPO_DEFAULT_CATEGORY_LABEL` per rendere leggibili default numerici configurati, ad esempio `59271`, quando non sono ancora ricavabili dalle API.
- Prossimo step: test reale di modifica su prodotto controllato, poi gestione esplicita attiva/disattiva/elimina remoto e completamento mapping dati.
- La modale di modifica Poleepo deve partire dai valori remoti letti con `GET /products/<id>`, non dai mapping LDApp; i mapping LDApp possono comparire solo come suggerimento quando divergono.
- Per i prodotti nuovi, il titolo Poleepo proposto usa `Articoli.descrizione + Articoli.descrizione_aggiuntiva`, cosi' informazioni identitarie come produttore/tenuta non vengono perse.
- I campi remoti Poleepo non modificabili sono mostrati in sola lettura nella modale per aiutare la mappatura futura: `id`, `type`, `price_with_tax`, `sales`, `main_category_path`, date, immagini, disponibilita' e tag.
- Aggiunta copia immagine da altro prodotto nella scheda articolo:
  - UI in modale dalla toolbar immagini;
  - `GET /search/scheda_articolo/<cod_art>/images/copy-candidates`;
  - `POST /search/scheda_articolo/<cod_art>/images/copy`;
  - copia basata su `ProductAsset`, salvata sul target come asset `ldapp` con metadata di provenienza;
  - se l'immagine sorgente ha solo `remote_url`, LDApp la scarica in `static/images/products/ldapp` e salva un `local_path`, per permettere la successiva pubblicazione su Poleepo/Prestashop;
  - gli asset gia' copiati solo-remoti vengono riparati automaticamente al primo tentativo di pubblicazione immagine;
  - il fallback upload immagini Poleepo usa un PUT interno grezzo su prodotto con `images`, separato da `update_product()` che resta validato sui campi prodotto obbligatori;
  - non copia ancora immagini legacy non migrate a `ProductAsset`;
  - implementato: la modale consente selezione multipla delle immagini sorgente, con checkbox su ogni immagine e comandi `Seleziona tutte` / `Deseleziona tutte`, cosi' per nuove annate si possono copiare tutte le immagini della vecchia annata oppure solo quelle ancora valide;
  - endpoint `POST /search/scheda_articolo/<cod_art>/images/copy` accetta sia il vecchio `asset_id` singolo sia il nuovo array `asset_ids`.
- Da progettare come step successivo: `Crea prodotto da altro prodotto` per nuove annate, probabilmente nella scheda articolo/prodotto e non nella scheda cliente, con copia controllata di dati, bozze piattaforma, immagini e campi descrittivi/tecnici interni.
  - Prima copertura implementata nel flusso esistente `Copia valori da altro prodotto`: quando si copiano valori da un articolo sorgente, LDApp copia anche dati locali collegati.
  - La modale `Modifica su Poleepo` usa una matrice comparativa: immagini in alto, ricerca prodotto padre tra immagini e tabella, tabella campi con colonne `Poleepo`, `LDApp` e `Prodotto padre`; i valori applicabili si scelgono con radio button.
  - La colonna padre viene popolata dopo la ricerca prodotto sorgente; le immagini padre sono selezionabili con checkbox e vengono usate da `Copia dati locali`.
  - `Copia dati locali` trasferisce scheda tecnica (`SchedeProdotti`) se il target non ne ha gia' una, immagini `ProductAsset` selezionate e barcode `Barcode` solo se il target non ha gia' barcode.
- Nella modale `Modifica su Poleepo` e' presente anche `Copia valori da altro prodotto`:
  - `GET /search/scheda_articolo/<cod_art>/publish/poleepo/copy-candidates`;
  - `GET /search/scheda_articolo/<cod_art>/publish/poleepo/copy-values`;
  - vengono proposti solo articoli origine gia' collegati a Poleepo;
  - origine e target devono avere `cod_art` diverso e coppia `descrizione + descrizione_aggiuntiva` diversa;
  - ogni campo editabile viene precompilato col valore remoto dell'origine e mostra accanto il valore letto dall'origine, poi puo' essere variato prima dell'update.
  - il box valore origine viene inserito in modo tollerante sui layout campo annidati, evitando errori DOM `insertBefore`.

## Permessi scheda prodotto

Soglia ruolo:
- `office` = weight `40`

Regole operative:
- utenti con `max_role_weight >= 40` possono vedere provenienza immagini, badge piattaforme e strumenti di gestione immagini;
- utenti sotto `office` vedono solo la gallery immagini, senza badge provenienza e senza badge piattaforme;
- upload immagini LDApp e invio immagini a piattaforme sono consentiti solo da `office` in su;
- pubblicazione prodotto verso piattaforme sara' consentita solo da `office` in su;
- se un articolo non risulta presente su una piattaforma (`ProductPlatformLink` assente o status `absent/error`), non si deve poter inviare/cambiare immagine su quella piattaforma.

---

# MODULO PLANCIA ORDINI / BACHECA SLACK

## Stato Architetturale

La plancia ordini giri e' esposta da:
- `/route-orders/board`

File principali:
- `routes/route_orders.py`
- `templates/route_orders/board.html`
- `routes/kiosk.py` per la bacheca ordini
- `tools/slack_processor.py` per import/normalizzazione messaggi Slack

Modelli coinvolti:
- `SlackOrder`
- `SlackOrderEvent`
- `DeliveryRoute`
- `DeliveryRouteCustomer`
- `RouteOrderBoardEntry`
- `BusinessRegistry`

Gli ordini arrivati da Slack possono avere `SlackOrder.customer_key` derivata dal nome libero del messaggio, quindi non sempre coincidono con `BusinessRegistry.source_code` o `BusinessRegistry.id`.

## Associazione ordini Slack a clienti

Intervento 2026-06-11:
- `/route-orders/api/board` restituisce anche `unmatched_orders`, cioe' ordini del giro/data che non si risolvono su un cliente del giro;
- la plancia mostra un box `Ordini da associare` sopra la tabella clienti quando esistono ordini non agganciati;
- nuovo endpoint `POST /route-orders/api/orders/<order_id>/customer` per associare manualmente un ordine a una anagrafica cliente;
- l'associazione aggiorna `SlackOrder.customer_display` e `SlackOrder.customer_key` usando label e `source_code`/ID del cliente;
- l'operazione viene storicizzata in `SlackOrderEvent(type='customer_link')`;
- la risoluzione ordini della plancia usa `_registry_for_order()` anche per match esatti su `display_name`/`legal_name`, non solo chiavi `source_code`/ID.
- la bacheca ordini espone la stessa associazione nel menu contestuale di ogni card; la ricerca interroga l'anagrafica clienti e, per le card raggruppate, applica il cliente scelto a tutti gli ordini del gruppo senza modificare il testo Slack originale.

## Inserimento rapido dalla bacheca

Intervento 2026-09-08:
- il pulsante `+` nella bacheca apre l'inserimento ordine senza passare dalla plancia;
- la destinazione può essere `Diretto` oppure uno dei giri attivi con canale Slack valido;
- `Diretto` propone la data odierna, mentre un giro propone la prossima consegna calcolata applicando frequenza e variazioni attive;
- la data resta modificabile prima dell'invio;
- il campo cliente accetta un nome libero quando non viene selezionata alcuna anagrafica; in questo caso `SlackOrder.customer_display` e `customer_key` conservano il nome digitato;
- gli ordini associati alle anagrafiche generiche con codice `90` o `103` usano la prima riga non vuota della descrizione come nome cliente, mantenendo invece il codice dell'anagrafica in `customer_key`;
- cliente, testo e allegati riusano il flusso di pubblicazione Slack e creazione `SlackOrder` già in uso.

---

# MODULO AGENDA / CASSA

## Stato Architetturale

Backend matematico e logico separato dalla UI.

Moduli backend principali coinvolti:

- `/routes/cassa.py`
- `/tools/cash_math.py`
- `/tools/check_utils.py`
- `/tools/agenda_flags.py`

---

## File chiave del modulo

### `/routes/cassa.py`

Contiene:
- route pagina agenda
- endpoint CRUD principali del modulo cassa
- preview giornata
- CRUD clienti
- CRUD ecommerce
- CRUD drawer count
- CRUD versamenti
- eliminazione versamenti
- gestione disponibilità assegni per versamento
- lettura assegni in scadenza
- lettura saldo spicci
- endpoint POS e banche

### `/tools/cash_math.py`

Contiene:
- funzione principale `calculate_closure_pure(...)`
- calcolo:
  - versabile giornata
  - versabile residuo
  - saldo versabile progressivo
  - incasso calcolato / totale di giornata
  - delta fondo
  - delta quadratura
  - totale versato oggi
  - totale versato intermedio
  - assegni odierni
  - assegni postdatati
  - assegni in pancia
  - massimo contanti consentito
  - debito contanti da recuperare
- logica bancaria:
  - festività bancarie italiane
  - `next_banking_day(...)`

### `/tools/check_utils.py`

Contiene:
- logica centralizzata di cambio stato assegno
- scrittura eventi in `CashCheckEvent`
- supporto alla storicizzazione degli stati assegno

### `/tools/agenda_flags.py`

Contiene:
- regole centralizzate dei flag agenda
- separazione tra semantica UI e semantica contabile
- supporto alle logiche fiscali / complete lato agenda

---

## Modelli coinvolti

- CashDay
- CashClosure
- CashClosurePos
- CashSale
- CashSalePayment
- CashExpense
- CashExpensePayment
- CashMove
- PosMove
- PosDevice
- PosCircuit
- CashCustomer
- CashCustomerAlias
- CashBank
- CashCheck
- CashCheckEvent
- CashSaleCheck
- CashDeposit
- CashDepositCheck
- CashDrawerCount
- CashDrawerCountLine
- CashEcommerce

Relazioni stabilizzate:
- evitare `lazy="dynamic"` dove interferisce con eager loading
- uso prevalente di `selectinload(...)`

Approccio adottato:
- query pure
- logica matematica separata
- logica assegni/eventi separata
- UI scollegata dai calcoli backend

---

## Stato UI Agenda / Cassa

### Template / static principali

- template agenda: `templates/agenda.html`
- script principale: `static/js/agenda.js`
- css agenda: `static/css/agenda.css`

### Modali attive

- operazione (`opModal`)
- ricerca cliente
- nuovo cliente
- versamenti
- ecommerce
- conteggio fondo

### Modale Operazione

La modale operazione gestisce:

- flag
- importo operazione
- descrizione
- cliente
- fuori cassa
- carrier pagamento

Carrier supportati lato frontend:
- cash
- pos
- bank
- check
- multi

### Logica carrier frontend

Implementata e stabilizzata:

- quadratura rispetto a `opAmount`
- ricalcolo automatico
- blocco salvataggio se la somma carrier non quadra
- reset corretto campi dipendenti
- supporto riga singola e multi-carrier
- gestione device/circuit POS
- gestione banca
- gestione assegni

### Cliente

Gestione cliente presente in UI:

- ricerca progressiva via datalist
- ricerca avanzata in modale
- creazione nuovo cliente

### KPI agenda

KPI attualmente presenti con backend attivo:
- saldo versabile iniziale
- saldo versabile attuale
- versabile odierno / residuo
- fondo iniziale
- fondo finale
- totale di giornata (ex incasso calcolato)
- delta fondo
- delta quadratura
- totale ecommerce
- totale versamenti
- corrispettivi
- incasso consegnato

Per il KPI “Totale di Giornata”:
- se mancano fondo iniziale/finale o corrispettivi il valore resta visibile
- viene però marcato come indicativo/parziale lato UI
- badge stato:
  - corrispettivi
  - fondo cassa

---

## Stato backend CRUD Agenda

### Attivo

- `GET /cassa/api/day`
- `GET /cassa/api/day/<date>/preview`
- `GET /cassa/api/days/active`

### Clienti
- `GET /cassa/api/customers/suggest`
- `POST /cassa/api/customers`

### Incassi / Spese
- `POST /cassa/api/day/<day_date>/sales`
- `GET /cassa/api/day/<day_date>/sales`
- `POST /cassa/api/day/<day_date>/expenses`
- `GET /cassa/api/day/<day_date>/expenses`

### POS / banche
- `GET /cassa/api/pos/devices`
- `GET /cassa/api/pos/devices/<id>/circuits`
- `GET /cassa/api/banks`
- `POST /cassa/api/day/<day_date>/pos_moves`
- `GET /cassa/api/day/<day_date>/pos_moves`

### Movimenti di cassa
- `POST /cassa/api/day/<day_date>/cash_moves`
- `GET /cassa/api/day/<day_date>/cash_moves`
- `GET /cassa/api/coins/balance`

### Drawer count
- `GET /cassa/api/day/<day_date>/drawer-count`
- `POST /cassa/api/day/<day_date>/drawer-count`
- `DELETE /cassa/api/day/<day_date>/drawer-count`

### Ecommerce
- `GET /cassa/api/day/<day_date>/ecommerce`
- `POST /cassa/api/day/<day_date>/ecommerce`
- `DELETE /cassa/api/ecommerce/<id>`

### Assegni / versamenti
- `GET /cassa/api/checks/due`
- `GET /cassa/api/day/<day_date>/deposit-available-checks`
- `GET /cassa/api/day/<day_date>/deposits`
- `POST /cassa/api/day/<day_date>/deposits`
- `DELETE /cassa/api/deposits/<id>`

---

## Logica versamenti — stato attuale

Sono attivi due tipi di versamento:

- `versamento_incasso`
- `versamento_intermedio`

### `versamento_incasso`

Concepito per versare:
- contanti disponibili già “in pancia”
- assegni già detenuti da prima della giornata e versabili entro cutoff bancabile

Logica max contanti:
- basata su saldo versabile attuale
- sottrae assegni ancora in pancia
- mostra warning ma non blocca
- l’eventuale eccedenza genera debito contanti che riduce il versabile residuo mostrato nei KPI

### `versamento_intermedio`

Concepito per versare:
- assegni ricevuti oggi
- contanti anticipati durante la giornata

Logica max contanti:
- basata sul residuo versabile odierno
- sottrae gli assegni odierni ancora ricevuti / non versati
- warning visivo senza blocco
- aggiornamento lato frontend nella modale versamenti

### Eliminazione versamenti

Attiva:
- elimina il record `CashDeposit`
- elimina i collegamenti `CashDepositCheck`
- per gli assegni collegati ripristina lo stato precedente tramite storico eventi
- in caso di versamento solo contanti non sono coinvolti assegni

Nota:
- la cancellazione è pensata per correzione errori di imputazione
- non per gestire eventi successivi di vita assegno (richiami, ripresentazioni, insoluti, ecc.)

---

## Logica assegni — stato attuale

Gli assegni sono ormai trattati come entità con storia.

### Stato assegno
Gestito tramite:
- `CashCheck.status`
- `CashCheckEvent`

### Eventi assegno
Ogni cambio stato rilevante deve essere storicizzato.

Stati effettivamente usati nel flusso attuale:
- `received`
- `moved` / `spostato` (retrocompatibilità da uniformare)
- `deposited`

Altri stati e sottocasi:
- verranno regolamentati nella futura gestione completa assegni
- non fanno parte della chiusura attuale del discorso versamenti

---

## Preview giornata

Endpoint attivo:

`/cassa/api/day/<date>/preview?view=fiscal`

La preview attuale usa solo DB aziendale.

Il risultato include:
- versabile giornata
- versabile residuo
- saldo versabile progressivo
- massimo contanti incasso
- debito contanti incasso
- presenza/assenza corrispettivi
- presenza/assenza fondo iniziale/finale
- flag `totale_giornata_is_partial`

---

## Formula ufficiale attuale

### Contanti fisici
Contanti_fisici =
incassi_cash
− spese_cash
− totale_pos

### Assegni odierni
Assegni_odierni =
Σ assegni ricevuti nella giornata con `due_date <= next_banking_day(giornata)`

### Assegni postdatati
Assegni_postdatati =
Σ assegni ricevuti nella giornata con `due_date > next_banking_day(giornata)`

Il flag `**` resta compatibile con i dati storici, ma la maturazione nel versabile
viene determinata dalla data di scadenza. Un incasso con assegno può quindi
conservare il normale flag `*`.

### Versabile giornata
Versabile_giornata =
Contanti_fisici
+ Assegni_odierni

Gli incassi aziendali cash con flag `*`/`**` concorrono al versabile anche quando
sono marcati fuori cassa; `off_cash` continua invece a escluderli dal cassetto fisico.

### Totale versato oggi
Totale_versato_oggi =
depositi_cash_oggi
+ depositi_assegni_oggi

### Saldo versabile attuale
Saldo_versabile =
Saldo_versabile_precedente
+ Versabile_giornata
+ Assegni_postdatati
− Totale_versato_oggi

### Versabile residuo
Versabile_residuo =
Versabile_giornata
− Totale_versato_intermedio
− Debito_contanti_incasso

### Totale di giornata
Se fondo iniziale e finale esistono:
Totale_giornata =
Contanti_fisici
+ Corrispettivi
− Delta_fondo

Se mancano dati fondo:
Totale_giornata =
Contanti_fisici
+ Corrispettivi

### Delta quadratura
Delta_quadratura =
Incasso_consegnato
− Totale_giornata

---

## Stato reale rispetto alla versione precedente

Correzioni rispetto a v2.3:

- NON è più vero che il backend save `sales/expenses` sia da completare
- i carrier multipli sono supportati lato payload UI/backend
- la gestione versamenti è attiva
- l’eliminazione versamenti è attiva
- la gestione assegni con eventi è entrata nel flusso
- il modulo `cash_math.py` è ormai centrale e deve essere sempre considerato file critico
- `agenda_flags.py` e `check_utils.py` sono file critici da leggere quando si lavora su agenda/cassa

---

# TODO AGENDA

## Priorità alta attuale

- sistemare KPI `Quadratura`
- consolidare formula e significato funzionale di quadratura
- chiarire relazioni tra:
  - totale di giornata
  - corrispettivi
  - incasso consegnato
  - fondo iniziale/finale
  - eventuali dati mancanti

## Priorità successiva

- uniformare naming stati assegni (`moved` / `spostato`, eventuali altri legacy)
- completare gestione storica assegni
- migliorare robustezza cancellazione versamenti su dati legacy sporchi
- eventuale refactor dei controlli di disponibilità contanti tra preview e modale

## Step successivo ma non immediato

- simulazione chiusura completa
- scrittura CashClosure / CashClosurePos
- integrazione Vault
- persistenza saldo versabile progressivo
- gestione completa ciclo vita assegni
- regole per insoluti / richiamati / ripresentati

## Snapshot chiusura e Vault PRI

Per ridurre i tempi di apertura giornata, la preview non deve ricalcolare ricorsivamente il saldo versabile su tutta la storia.

Regola architetturale:

- dati aziendali/fiscali: DB;
- dati privati: vault PRI cifrato;
- snapshot fiscale/AZ: persistito nel DB e utilizzabile anche con vault bloccato;
- snapshot PRI: persistito nel vault annuale cifrato e leggibile solo con vault sbloccato;
- report fiscale: mostra solo snapshot/dati AZ;
- report completo: compone runtime AZ + PRI mantenendo il confine tra le fonti;
- modifiche su giornate chiuse: solo eventi/audit non distruttivi, con `before/after`, utente, data/ora, motivo e impatto sui progressivi;
- se una giornata chiusa viene modificata, gli snapshot dal giorno modificato in avanti vanno marcati/ricalcolati.

Stato implementazione 2026-06-14:

- `CashClosure` contiene i campi per snapshot fiscale/AZ e saldo versabile progressivo finale;
- migrazione `1a2b3c4d5e6f_add_cash_closure_fiscal_snapshot.py` applicata al DB;
- `routes/cassa.py` usa un calcolo progressivo aggregato per la preview al posto della ricorsione storica;
- la preview usa un calcolo giornaliero aggregato e non carica piu' tutte le righe incasso/spesa in eager loading;
- `static/js/agenda.js` carica preview e liste in parallelo nella normale apertura giornata;
- `POST /cassa/api/day/<day_date>/close` salva la chiusura:
  - snapshot fiscale nel DB su `CashClosure`;
  - snapshot PRI/complete nel vault annuale sotto la giornata;
  - `printCompleteDayReport()` lo chiama prima di aprire la stampa;
  - `GET /cassa/api/day/<day_date>/closure-snapshot` riusa lo snapshot quando il report viene riaperto;
  - la preview delle giornate chiuse riusa il payload snapshot quando disponibile.
- audit non distruttivo in corso:
  - tabella `cash_day_audit_events` per create/update/delete sulle entita' cassa;
  - listener SQLAlchemy che registra audit quando la giornata e' chiusa;
  - `_bump_agenda_day_version()` marca stale gli snapshot chiusi dalla data interessata in avanti.
- controllo stato giornata:
  - badge in alto a destra cliccabile per passare `open/closed`;
  - inserimenti su giornata chiusa chiedono conferma e offrono riapertura o passaggio a oggi;
  - i mutatori principali della cassa sono bloccati anche lato backend sulle giornate chiuse.
- bootstrap home:
  - `inject_menus` in `tools/app_factory.py` degrada a `menu_tree: []` se il DB non e' raggiungibile, cosi' la home non va subito in 500.
- agenda template:
  - `templates/agenda.html` e' stato riscritto in UTF-8 dopo un salvataggio con byte non validi che rompevano il render Jinja.
  - i simboli euro e gli accenti rimasti corrotti sono stati normalizzati.
- resta da implementare:
  - UI per mostrare/revertire gli eventi di audit.

- scheda prodotto articoli:
  - la scheda espone la pubblicazione immagini dalle immagini LDApp verso le piattaforme attive dell'articolo;
  - Prestashop ha un upload reale via webservice, mentre gli altri target restano disabilitati fino a implementazione del connettore;
  - il menu contestuale e i drop slot rispettano lo stato `active/supported` per ogni piattaforma.

- impostazioni applicative:
  - nuova pagina hub `/settings`;
  - dashboard iniziale a tile di categoria, con `Utenti` come accesso principale;
  - aggiunti i tile `Banche`, `Circuiti Carte` e `Dispositivi POS` con pagine di gestione dedicate;
  - le aree `Banche`, `Circuiti Carte` e `Dispositivi POS` usano lo stesso pattern del widget utenti: tabella compatta, click riga per modale dettaglio/modifica, form di creazione in modale e azioni rapide di riga;
  - le modali delle aree impostazioni vengono spostate in `document.body` e inizializzate su `shown.bs.modal`/`hidden.bs.modal` per evitare il bug ricorrente di focus/stacking;
  - i POS permettono anche l'associazione dei circuiti;
  - i circuiti carte hanno picker icone in modale e upload logo con preview grafica;
  - il picker icone usa Font Awesome gia' presente nel layout e la modale viene riattaccata al `body` per evitare stacking issues;
  - il logo del circuito non viene azzerato al salvataggio: resta quello esistente finché non si carica un nuovo file;
  - i dispositivi POS presentano i circuiti associati come checkbox invece del multiselect;
  - i record nuovi validano il nome prima dell'insert, per evitare oggetti vuoti lasciati pendenti in sessione;
  - le stesse aree espongono anche azioni esplicite di disattivazione e cancellazione, con blocco se esistono riferimenti storici o associazioni;
  - nuova pagina `/settings/preferences` per configurazioni divise per categoria;
  - nuova pagina `/settings/users` in sola lettura per elenco utenti, ruoli attivi e dati principali;
  - `/settings/users` e' stata resa operativa:
    - click riga utente apre modale dettaglio/modifica;
    - azioni rapide: cambio ruolo, autorizzazioni speciali, reset password, eliminazione;
    - reset password admin usa `PasswordResetToken` con scadenza 24 ore e invio email;
    - autorizzazioni speciali usano `SpecialPermission` e `UserSpecialPermission`;
    - ruoli temporanei riusano `UserRole.valid_from` / `valid_until`.
  - tabella `app_preferences` per persistenza runtime dei parametri;
  - reload runtime delle preferenze ad ogni richiesta dinamica con fallback sui valori base di avvio;
  - editing ruoli nella stessa area impostazioni;
  - `/settings/menus` gestisce la struttura menu con drag&drop, creazione/modifica via modale, azioni rapide inline per ogni riga e restyling dedicato in `static/css/menus.css`;
  - `/settings/import_conflicts` offre risoluzione guidata dei conflitti import con confronto CSV/DB, card dato certo, contatori coda/posizione/duplicati e azioni Usa CSV/Usa DB/Sempre CSV/Sempre DB/Salta;
  - l'import articoli consulta le regole `ImportConflictResolution` e non reinserisce conflitti pending identici gia' in coda;
  - `/settings/api-keys` separa dal vecchio widget configurazione le chiavi e i parametri delle integrazioni esterne:
    - UI tabellare con righe Prestashop, Poleepo, Trello, Slack e VAPID;
    - le tabelle hanno scroll verticale interno per non uscire dal box del widget;
    - azioni per integrazione: modifica in modale, disattiva via override DB vuoto, elimina override DB;
    - creazione/modifica/eliminazione di chiavi custom in `.env.local`, mostrate solo se marcate con commento `LDAPP_DESC`.
  - `/settings/database` gestisce la configurazione `DATABASE_URL`:
    - UI tabellare coerente con gli altri widget impostazioni;
    - campi separati per tipo DB, indirizzo, porta, nome DB, nome utente e password;
    - stringa di collegamento calcolata da form e salvata in `.env.local`;
    - azioni modifica/elimina; le modifiche richiedono riavvio app per applicarsi al motore SQLAlchemy gia' avviato.
  - `/settings/email` gestisce account SMTP codificati e DB-driven:
    - modello `EmailAccount`, con password cifrata tramite `EncryptedString`;
    - account di sistema `general` per reset/notifiche applicative e `assistance` per ticket/attivazioni Horeca;
    - fallback compatibile su `MAIL_*` e `ASSISTANCE_MAIL_*` finche' il relativo account non viene salvato nel DB;
    - elenco compatto degli account e modale unica per creazione/modifica di nome, codice, server, porta, TLS/SSL, username, password, mittente e stato;
    - account aggiuntivi richiamabili dal backend tramite codice con `send_account_mail(code, message)`;
    - configurazione posta in entrata per account: server/porta IMAP, TLS/SSL, username, password cifrata, cartella e flag abilitazione;
    - modali spostate nel `body` prima dell'inizializzazione Bootstrap, con layer dedicato e reset dei pulsanti su apertura/chiusura.
  - Help Desk utente e ticket assistenza:
    - la navbar espone `Help Desk`; `Servizio clienti` resta il menu operativo interno per staff/office;
    - utenti autenticati vedono `Nuova richiesta` e `I miei ticket`, con elenco stato/aggiornamento e accesso alla conversazione;
    - `SupportTicket.public_token` e' un token non prevedibile, distinto dall'ID progressivo, usato per accessi anonimi controllati;
    - il dettaglio ticket consente risposta web e allegati anche senza login quando si possiede il link sicuro;
    - `SupportTicketMessage.source`, `external_message_id` e `in_reply_to` gestiscono origine, deduplica e correlazione RFC;
    - `tools/support_mailbox.py` acquisisce via IMAP risposte e allegati, correla prima gli header RFC e poi `[Ticket #ID]`, e valida il mittente contro l'email del ticket;
    - Celery Beat esegue `config.tasks.sync_support_mailbox_task` ogni 2 minuti; `/settings/email` espone anche sincronizzazione manuale;
    - `SupportTicketMessage.read_by_user_at` e `read_by_support_at` mantengono stati di lettura separati e persistenti;
    - bollino utente sulla voce `Help Desk` e sui ticket con nuove risposte assistenza; bollino staff sulla voce `Assistenza LDApp` e sulle righe con nuovi messaggi cliente;
    - entrambi i conteggi hanno endpoint dedicato e polling frontend ogni 60 secondi; si azzerano solo aprendo il relativo dettaglio dal lato destinatario;
    - le email in uscita includono `[Ticket #ID]`, `Message-ID` e link sicuro alla conversazione;
    - il solo numero ticket non costituisce autorizzazione all'accesso web.
  - `/settings/roles-permissions` separa dal vecchio widget configurazione la gestione ruoli e autorizzazioni:
    - ruoli: creazione, modifica peso/descrizione, eliminazione con ricanalizzazione degli utenti assegnati;
    - autorizzazioni speciali: CRUD su `SpecialPermission.code`/nome/descrizione/stato attivo;
    - cancellazione autorizzazioni: controllo assegnazioni `UserSpecialPermission` e ricanalizzazione verso altro permesso;
    - la pagina mostra anche i riferimenti operativi disponibili: utenti collegati e voci menu con stessa soglia numerica del ruolo.
  - il vecchio widget Configurazione e' stato rimosso dalla dashboard; `/settings/preferences` resta solo come redirect informativo verso `/settings`.
  - entry "Impostazioni" nel menu profilo per gli utenti con peso >= 900.
  - migration audit resa idempotente sui DB dove `cash_day_audit_events` esiste gia', cosi' `db upgrade` non fallisce su `DuplicateTable`.
  - la pagina preferenze ora mostra un warning e non va in 500 se `app_preferences` non e' ancora disponibile nel DB.
  - fix template preferenze: accesso esplicito a `section["items"]` per evitare il conflitto con il metodo `dict.items` in Jinja.
  - le banche (`CashBank`) supportano `logo_path`;
  - la pagina `/settings/banks` permette upload e preview del logo banca;
  - i loghi banca sono salvati in `static/images/banks` e serviti dalla route `settings.bank_logo`;
  - `/cassa/api/banks` restituisce anche `logo_path`.

- chiusura report giornaliero:
  - la route `POST /cassa/api/day/<day_date>/close` aggiorna una `CashClosure` esistente invece di reinserirla;
  - la relazione `CashDay.closure` viene caricata normalmente per evitare falsi negativi sul record gia' salvato;
  - il recupero snapshot usa la stessa relazione caricata, non un `noload`.
  - lo snapshot viene passato attraverso `_json_safe` prima del commit, per evitare errori di serializzazione nel JSONB.
  - il bottone di stampa su giornata chiusa usa lo snapshot gia' salvato e salta la chiamata di chiusura.
  - se la stampa chiude una giornata in modalita' `complete` con vault PRI sbloccato, `/close` restituisce al client il payload completo appena inviato, evitando che la prima stampa usi lo snapshot fiscale privo dei movimenti PRI.
  - su giornate chiuse, `/preview?view=complete` prova a usare la preview salvata nel report completo del vault; se non disponibile, ricalcola live invece di riusare automaticamente lo snapshot fiscale DB.

---

# Versione

Versione: 2.4  
Stato: modulo Agenda/Cassa operativo con CRUD principali attivi, versamenti ed eliminazione versamenti attivi, logica assegni/eventi introdotta, prossimo focus sul KPI Quadratura
- 2026-07-14 cancellazione ordini: la rimozione di uno `SlackOrder` elimina in cascata i relativi `SlackOrderEvent`; su Slack vengono eliminate prima le risposte/allegati dell'app e poi la radice, mentre un thread non interamente eliminabile viene marcato con autore della cancellazione e reaction `:wastebasket:`.
- 2026-07-18 bacheca ordini mobile: il long press intercetta il click sintetico generato al rilascio del dito, impedendo che Bootstrap richiuda immediatamente il menu contestuale; comportamento verificato con Edge/CDP su viewport touch 390x844.
- 2026-07-18 menu card mobile: posizionamento relativo alla `visualViewport` e al centro della card, clamp ai bordi visibili e overflow touch interno; lo scroll del pannello non attiva la chiusura globale.
- 2026-07-18 autenticazione/navbar: ogni nuova registrazione riceve il ruolo base lifetime `customer`; il logo navbar e' non comprimibile e precaricato dal service worker per restare disponibile anche durante problemi di rete nelle pagine assistenza.
- 2026-07-18 menu azioni bacheca mobile: long press finalizzato su `pointerup`/`pointercancel`, context menu nativo bloccato, rimbalzi iniziali focus/scroll filtrati e auto-close limitato agli eventi esterni; i tap intenzionali non vengono piu' assorbiti dalla protezione del rilascio.
- 2026-07-14 attivazioni Horeca: l'associazione account-anagrafica usa `/settings/api/customer-registries/search`, lookup remoto su tutti i clienti attivi per nome, ragione sociale, codice e partita IVA, condiviso tra elenco attivazioni e dettaglio ticket.
- 2026-06-18: POS configurazione ora gestisce validita' temporale dei circuiti/dispositivi e la lettura storica dei movimenti su giornate chiuse.
- 2026-06-18 compatibilita' retroattiva: `pos_circuits` e `pos_devices` vengono letti senza richiedere subito le nuove colonne di validita' quando il DB non e' ancora migrato.
- 2026-06-18 schema POS: i campi di validita' vengono aggiunti automaticamente a `pos_circuits` e `pos_devices` se mancanti, cosi' le pagine di configurazione non bloccano il lavoro quando il deploy precede la migrazione.
- 2026-06-18 POS circuiti/dispositivi: logo in `static/images/pos`, picker icone custom, relazione `PosDevice.circuits` lasciata dinamica senza eager loading.
- 2026-06-18 POS final: logo in `static/images/pos`, icon picker Bootstrap standard, query esplicita dei circuiti per dispositivo.
- 2026-06-18 POS fix UI: il picker icone dei circuiti viene inizializzato in `extra_js` dopo il bundle Bootstrap, e i preview logo passano dalla route `settings.pos_circuit_logo`.
- 2026-06-19 POS fix loghi circuiti: upload e route dedicata usano `current_app.static_folder`, quindi i loghi caricati dalla gestione circuiti finiscono nel path static reale `static/images/pos`.
- 2026-06-19 banche: aggiunto `CashBank.logo_path` con migration `5e6f708192a3`; gestione upload/preview logo in `/settings/banks`, storage in `static/images/banks`.
- 2026-06-19 chiusura report: `api_close_cash_day()` carica/recupera sempre la `CashClosure` esistente prima di creare una nuova riga, rendendo idempotente la ristampa dopo riapertura e modifica giornata.
- 2026-06-19 snapshot report: `CashClosure.fiscal_snapshot` contiene anche `report_payload` fiscale completo; la stampa di una giornata aperta chiude e stampa lo snapshot appena salvato, mentre una giornata chiusa stampa dallo snapshot salvato o lo rigenera se stale. Le chiusure successive vengono marcate stale e ricalcolate in cascata.
- 2026-06-20/22 report/quadratura: correzione snapshot/report validata dall'utente su due giornate reali e sospensione rimossa.
- 2026-06-20 utenti impostazioni: aggiunti `SpecialPermission`/`UserSpecialPermission` con migration `6f708192a3b4`; `/settings/users` ora supporta modali di modifica, cambio ruolo, autorizzazioni temporanee/speciali, eliminazione e reset password 24 ore.
- 2026-06-20 UI impostazioni: `/settings/banks`, `/settings/pos-circuits` e `/settings/pos-devices` sono state uniformate allo stile `/settings/users` con tabelle, modali detail/edit, azioni rapide e fix preventivo focus/stacking modali.
- 2026-07-13 utenti impostazioni: corretto lo stacking delle modali sopra il backdrop globale e serializzata la transizione tra dettaglio e azioni Ruolo/Autorizzazioni/Reset/Elimina per evitare finestre fuori fuoco.
- 2026-07-20 assistenza/attivazioni mobile: `templates/settings/horeca_activations.html`, `support_tickets.html` e `support_ticket_detail.html` condividono le classi responsive `support-*` definite in `static/css/style.css`; la lista ticket diventa a schede su smartphone. `static/js/customer_registry_lookup.js` mantiene stabile l'ID della selezione anagrafica. La login mobile impedisce il restringimento/ritaglio della card e mantiene visibili entrambi i link finali.
- 2026-07-20 lista Assistenza LDApp: `templates/settings/support_tickets.html` espone schede cliccabili sintetiche (numero, stato, aggiornamento, autore e oggetto); `templates/settings/support_ticket_detail.html` concentra cronologia e azioni, con risposta in modale e cambio stato da elenco. Stili condivisi in `static/css/style.css` tramite `support-ticket-item*` e `support-reply-modal`.
- 2026-07-20 modulo Developer/analytics: `routes/developer.py` espone `/developer/dashboard` con peso minimo `999`; `templates/developer/dashboard.html` mostra visite e utenti/ruoli. `tools/visitor_analytics.py`, agganciato ai lifecycle request in `tools/app_factory.py`, registra statistiche aggregate first-party in `AppVisitor` (`app_visitors`) senza IP, user-agent, URL o user_id. Migration/menu: `5f60718293a4_add_developer_analytics.py`, voce `Developer > Dashboard` peso `999`.
- 2026-07-20 assegni clienti: `CashCheckEvent` e' la timeline immutabile delle transizioni; `cash_expense_id` collega l'eventuale spesa bancaria a `CashExpense`. `POST /cassa/api/checks/<id>/events` valida le transizioni, crea evento/spesa in un solo commit e calcola al protesto la penale cliente del 10%. `templates/agenda.html` e `static/js/agenda.js` espongono la modale `Stato e storico`; migration/backfill `60718293a4b5_add_check_event_expenses.py`.
- 2026-07-21 pubblicazione social eventi: `tools/meta_social.py` collega le bozze `SocialEventPost` alle Graph API Meta per post/pagine Facebook e media singoli o caroselli Instagram. `POST /events/social-posts/<id>/publish` consente l'invio manuale per canale; `payload.publication_results` conserva esiti e riferimenti remoti e impedisce duplicazioni. I task in `config/tasks.py` usano lo stesso flusso quando l'auto-pubblicazione e' abilitata nelle preferenze Facebook/Instagram.
- 2026-07-21 mailing list: blueprint `routes/mailing_list.py` su `/mailing-list/`, modelli `MailingSubscriber`, `MailingCampaign` e `MailingDelivery`, invio in `tools/mailing_list.py` tramite account SMTP DB-driven e task `send_mailing_campaign_task`. Ogni messaggio ha destinatario singolo e link pubblico tokenizzato di disiscrizione; migration/menu `b5c6d7e8f9a0_add_mailing_list.py`.
- 2026-07-24 mailing list multiple: `MailingList` definisce origine e filtri, `MailingListMember` collega senza duplicazioni gli indirizzi globali alle liste e `MailingCampaign.mailing_list_id` limita ogni invio alla lista selezionata. Le liste derivate supportano sincronizzazione clienti per cluster `(category_code, subcategory_code)` e utenti per ruolo attivo; migration `d7e8f9a0b1c2_add_multiple_mailing_lists.py`.
- 2026-07-25 invio mailing list resiliente: `tools.mailing_list.prepare_campaign()` congela i destinatari in `MailingDelivery` prima dell'accodamento e rende subito disponibile il conteggio; il worker riprende consegne `pending/failed`, persiste ogni esito e chiude la campagna. `tools.mail_accounts.send_account_mail()` applica `MAIL_SMTP_TIMEOUT` (default 30 secondi); il task Celery converte gli errori non gestiti in stato `failed`.
- 2026-07-25 reset campagne mailing: `POST /mailing-list/campaigns/<id>/reset` e `tools.mailing_list.reset_campaign_delivery_state()` consentono durante i test di cancellare gli esiti `sent/failed`, ricreare le consegne correnti come `pending` e riportare la campagna in `draft`; gli stati attivi `queued/sending` non sono azzerabili.
- 2026-07-25 diagnostica mailing: il worker genera il link di disiscrizione da `PUBLIC_BASE_URL` (fallback `https://ldapp.ldenoteca.it`) anche fuori da request context. `/mailing-list/` carica le consegne fallite delle campagne visibili e mostra categoria, destinatario e messaggio tecnico in `Dettaglio errori`.
- 2026-07-25 logging mailing: route e worker usano `get_logger("mailing_list")`, quindi eventi di liste, campagne e singole consegne confluiscono in `mailing_list.log` e `main.log`; il task usa lo stesso logger nel decorator. `tools.mail_accounts` registra connessione/risposta SMTP in `mail_accounts.log` e `main.log`. La UI distingue le email `Accettate SMTP` dalla consegna finale, non osservabile senza gestione bounce.
- 2026-07-27 filtri mailing clienti: `routes.mailing_list._customer_filter_tree()` aggrega i cluster reali per descrizioni presenti in `category_code/subcategory_code`; `templates/mailing_list/index.html`, `static/js/mailing_list.js` e gli stili `mailing-filter-*` espongono un albero categoria/sottocategoria con checkbox padre tri-state, rami espandibili e selezione globale. `filter_mode=selected` distingue una selezione vuota esplicita dal legacy `{clusters: []}` che significava tutti i clienti.
- 2026-07-28 fondazione campagne mailing: `MailingTemplate`, `MailingCampaignAttachment`, `MailingCampaignSchedule` e `MailingCampaignRun` separano contenuto riusabile, file privati, regola temporale ed esecuzioni. `MailingCampaign.template_id` mantiene il riferimento sorgente; `MailingDelivery.run_id` e' stato aggiunto in compatibilita' transitoria. Migration/backfill `e8f9a0b1c2d3_add_mailing_campaign_foundation.py`, head applicato.
- 2026-07-28 UI mailing a modali: `/mailing-list/` mantiene in pagina solo le campagne attive; `mailingListsModal` contiene liste, albero filtri e destinatari, mentre `mailingCampaignModal` contiene creazione e storico campagne. `tools.importazioni._parse_registry_row()` usa le colonne TeamSystem corrette 22/23 per categoria e 24/25 per i dati di sottocategoria; poiche' il codice 24 non e' univoco, il filtro operativo e' `category_code + subcategory_description`. Modali gestite da `static/js/mailing_list.js`, stili `mailing-management-modal`/`mailing-modal-panel`.
### Mailing List - modali e storico campagne (2026-07-28)

- `templates/mailing_list/index.html`: pulsanti per Liste di Invio, Nuova campagna e Storico campagne; lo storico mostra separatamente gli invii completati.
- `routes/mailing_list.py`: espone alla vista campagne attive e campagne inviate (`sent`) come collezioni distinte.
- `static/css/style.css`: le modali Mailing List hanno uno z-index applicativo superiore al backdrop globale e restano interagibili.
- `static/js/mailing_list.js`: gestisce anche apertura e ripristino contestuale della modale storico.
### Mailing List - modifica ed eliminazione campagne (2026-07-28)

- `routes/mailing_list.py`: nuove route POST `/campaigns/<id>/edit` e `/campaigns/<id>/delete`; modifica consentita per bozze/fallite, cancellazione bloccata durante accodamento/invio.
- `templates/mailing_list/index.html` e `static/js/mailing_list.js`: le righe modificabili aprono la modale campagna precaricata; sono disponibili azioni esplicite `Modifica` ed `Elimina`.
- La modifica rigenera le `MailingDelivery` dalla lista selezionata e riporta la campagna in bozza.
### Mailing List - template e allegati operativi (2026-07-28)

- `routes/mailing_list.py`: CRUD template; validazione, persistenza privata e rimozione degli allegati campagne; lo storage è `instance/mailing_attachments`.
- `templates/mailing_list/index.html`: selettore template, gestione template in modale, upload multiplo e gestione allegati esistenti nel form campagna.
- `static/js/mailing_list.js`: applicazione template, compilazione delle modali di modifica e rendering/rimozione degli allegati.
- `tools/mailing_list.py`: caricamento dei file privati e inserimento nel MIME inviato da `send_account_mail`.
- Modelli e tabelle restano quelli introdotti dalla migration `e8f9a0b1c2d3_add_mailing_campaign_foundation.py`; non è richiesta una nuova migrazione.
### Flash globali (2026-07-28)

- `templates/base.html` rende centralmente i flash in `#flash-message`.
- `static/js/base.js` applica chiusura automatica universale con timeout differenziato per severità e pausa su hover/focus.
### Mailing List - scheduler ciclico (2026-07-29)

- `migrations/versions/f9a0b1c2d3e4_enable_recurring_mailing_runs.py`: rende le consegne univoche per esecuzione e destinatario, consentendo più cicli della stessa campagna.
- `tools/mailing_list.py`: snapshot destinatari per run, invio run-specifico, avanzamento giornaliero/settimanale/mensile e dispatcher delle pianificazioni scadute.
- `config/tasks.py`: `send_mailing_campaign_task` accetta il `run_id`; nuovo `dispatch_due_mailing_schedules_task`.
- `config/celeryconfig.py`: Celery Beat richiama il dispatcher mailing ogni minuto.
- `routes/mailing_list.py`: validazione in timezone `Europe/Rome`, persistenza schedule e pausa/riattivazione.
- `templates/mailing_list/index.html` e `static/js/mailing_list.js`: campi dinamici per manuale/singolo/periodico/multiplo/fino-a-data e riepilogo delle esecuzioni.
### Impostazioni - tracciati importazione (2026-07-30)

- `tools/import_transfer_config.py`: catalogo dei trasferimenti file-based e configurazione JSON `imports.transfer_definitions` in `AppPreference`.
- `routes/settings.py` + `templates/settings/import_transfer_definitions.html`: tile e pagina amministrativa per associare file export e tracciati.
- `static/tracciati/importazione/`: directory dei tracciati selezionabili; contiene `tracciato_ec_cli.csv`.
- `tools/importazioni.py`: risolve dinamicamente i file sorgente configurati mantenendo fallback ai nomi storici.
- Per gli import file-based `routes/esportazioni_teamsystem.py` cerca prima in `EXPORT_FOLDER` e usa `EXPORT_FOLDER_URL` come fallback remoto. Gli archivi correnti sono `ARTICOLI.CSV`, `GIACENZE.CSV`, `CODBAR.CSV` ed `EC_CLI.CSV`; l'import anagrafiche usa MATRIXWS REST `500001`.
- L'import giacenze aggrega le righe per articolo e deposito 0/400 in streaming, valida lo snapshot e aggiorna solo record nuovi, variati o rimossi. Celery Beat controlla le giacenze ogni 5 minuti e gli articoli ai minuti 2/7/12/.../57; firma sorgente, lock Redis, scadenza della coda e controllo anti-snapshot-parziale evitano lavoro inutile e sovrapposizioni.
- Il parser e il diff giacenze sono indipendenti dal trasporto: il futuro adapter MATRIXWS sostituira la risoluzione dell'archivio senza cambiare la logica incrementale o la persistenza.
- `tools/redis_utils.py` assegna ai nuovi stati attivi un TTL rinnovabile di due ore e presenta i record storici senza `updated_at` come residui terminali rimovibili dal monitor senza revoca Celery.

### Prestazioni applicative e Agenda (2026-08-01)

- `tools/app_factory.py`: distingue la cache dei documenti/API da quella degli asset statici; le risorse con versione applicativa sono immutabili per un anno, mentre la configurazione runtime viene riletta dal DB con TTL breve e lock per processo.
- `templates/base.html`: tutti gli script applicativi globali includono `APP_VERSION`, così una nuova distribuzione invalida automaticamente la cache del browser.
- `static/js/agenda.js`: polling versioni Agenda/vault serializzato ogni 5 secondi, sospeso nelle schede nascoste; i pannelli assegni sono caricati fuori dal percorso critico iniziale.

### Aggiornamenti PWA senza interruzioni (2026-08-17)

- `static/js/app_update.js`: rileva e scarica una nuova versione in background, registrandola come pendente senza ricaricare il documento aperto o cancellarne le cache.
- `templates/base.html`: la registrazione del service worker non forza piu' `SKIP_WAITING` e non ricarica la pagina al `controllerchange`.
- `static/service-worker.js`: dalla cache `v26` l'installazione non chiama automaticamente `skipWaiting`; l'attivazione avviene al successivo ciclo naturale dell'app.
- `static/js/agenda.js`: il conteggio fondo cassa non salvato e' mantenuto in una bozza di sessione per giornata e viene ripristinato dopo refresh, se la versione salvata sul server non e' cambiata.
- Il polling realtime continua ogni 5 secondi ma passa da un coordinatore che rinvia i soli aggiornamenti DOM durante un'interazione e consolida variazioni Agenda/vault concorrenti; pagina, pannelli e contenitori scrollabili interni mantengono la posizione.

### Clienti Horeca - promemoria ordine del giro (2026-09-03)

- `tools/customer_route_reminders.py`: individua i passaggi effettivi del giorno successivo, esclude ordini/stati gia' presenti, risolve tutti gli utenti `customer_horeca` associati e invia push idempotenti.
- `models.py` + migration `d0e1f2a3b4c5`: `CustomerRouteOrderReminder` conserva destinatario, cliente, giro, data, invio e azione con vincolo univoco anti-duplicato.
- `config/tasks.py` + `config/celeryconfig.py`: dispatcher in background ogni 15 minuti; invio predefinito dalle 10:00 Europe/Rome, configurabile da ambiente.
- `routes/customer_orders.py` + `templates/customer_orders/skip_route.html`: apertura del form ordine sulla data suggerita e conferma autenticata di `Salta il giro`, con aggiornamento immediato della plancia.
- `static/service-worker.js`: cache `v27` e destinazioni specifiche per ciascuna action della notifica, mantenendo il click principale come accesso a `Fai un ordine`.

### Magazzino - storico ordini (2026-08-19)

- `routes/route_orders.py`: endpoint HTML `/route-orders/history` (ruolo 30) con filtri server-side per cliente, testo, date, giro e stato; vista unificata di console e ordini Slack non duplicati; endpoint JSON read-only `/route-orders/history/detail/<kind>/<id>` per il dettaglio completo.
- `templates/route_orders/history.html`: autocomplete cliente, indicatori inviato/non inviato, paginazione e layout desktop/mobile; righe e schede aprono una modale scrollabile con testo, metadati, allegati e cronologia.
- La modale dettaglio viene spostata sotto `document.body`, ha z-index `12050` sopra il backdrop globale e una palette ad alto contrasto indipendente dagli stili della pagina.
- `migrations/versions/a2b3c4d5e6f8_add_order_history_menu.py`: inserisce `Storico ordini` sotto il menu principale `Magazzino`, creandolo solo come fallback se assente.

### Agenda - filtro quadratura POS per device (2026-08-01)

- `routes/cassa.py`: `GET /cassa/api/day/<day_date>/pos_moves` include `pos_devices`, unione dei device attivi e di quelli presenti nei movimenti storici della giornata.
- `templates/agenda.html`: tendina `#posDeviceFilter` nell'intestazione del quadrante POS.
- `static/js/agenda.js`: sincronizza le opzioni con la giornata, filtra le righe e calcola il totale netto sul device selezionato; `Tutti i POS` ripristina la vista complessiva.
- `static/css/agenda.css`: dimensioni, contrasto e resa mobile del selettore POS.

### Agenda - modalita full nei mesi storici (2026-08-19)

- `routes/cassa.py`: `_agenda_private_day_data()` interpreta `view=complete|fiscal`, riaggancia la chiave vault globale e carica il payload PRI usando l'anno della giornata richiesta; le API sales, expenses e cash moves dichiarano nella risposta se i dati privati sono inclusi.
- `static/js/agenda.js`: prima del caricamento di una giornata riallinea lo stato vault e passa la vista esplicita alle tre API, evitando la degradazione silenziosa che nascondeva i movimenti `+` e `x` nei mesi storici.
- Un errore di lettura del vault in vista full viene mostrato nei quadranti; frequenza e coordinamento del polling realtime non cambiano.
- `GET /cassa/api/search/customer` usa la stessa vista esplicita: la sottostringa inserita viene cercata senza distinzione maiuscole/minuscole sia nei dati fiscali sia nei campi cliente/fornitore delle vendite e spese PRI comprese nell'intervallo selezionato.

### Agenda - fornitore nei pagamenti singoli (2026-09-08)

- `static/js/agenda.js` include `supplier` in tutti i payload di spesa con pagamento singolo, compreso il bonifico bancario.
- `routes/cassa.py` normalizza il beneficiario da `supplier` e, per compatibilita' con client in cache, usa `customer_label` come fallback sia in creazione sia in variazione.
- `templates/agenda.html` aggiorna la chiave di versione dello script Agenda per distribuire subito la correzione.

### Credito clienti - avvio rapido grafici (2026-08-02)

- `templates/administration/customer_credit.html`: preload del renderer, esecuzione asincrona prima degli script globali e indicatori di elaborazione nei contenitori dei due SVG.
- `static/js/customer_credit.js`: chiude gli indicatori dopo il disegno e rende visibili gli stati senza dati o gli errori di parsing.
- `static/css/customer_credit.css`: overlay di caricamento e stato errore per torta e andamento mensile.

### Credito clienti - comunicazioni contabili (2026-08-02)

- `routes/administration.py`: `POST /administration/customer-credit/<source_customer_code>/communications` valida tipo, canale, account e recapito anagrafico; genera il template dallo snapshot corrente e invia tramite `creditmanagement` o `pec`.
- `templates/settings/customer_account_statement_detail.html`: pulsanti e modali per estratto conto e sollecito, con scelta canale/destinatario e riepilogo saldo.
- `static/js/customer_credit_detail.js`: popola i recapiti email/PEC, gestisce disponibilita account, conferma, stato invio ed esito.
- `static/css/customer_credit_detail.css`: presentazione delle modali di comunicazione.

### Credito clienti - preview e test invio (2026-08-03)

- `routes/administration.py`: lo stesso endpoint comunicazioni supporta `action=preview|send`, destinatario anagrafico oppure indirizzo temporaneo di test, oggetto/corpo revisionati e marcatura `[TEST]`.
- `templates/settings/customer_account_statement_detail.html`: switch test, indirizzo temporaneo, riepilogo busta, oggetto modificabile ed editor visuale del corpo.
- `static/js/customer_credit_detail.js`: invalida l'anteprima al cambio dei parametri e separa rigorosamente generazione e conferma dell'invio.
- `static/css/customer_credit_detail.css`: busta riepilogativa, editor del messaggio e modale ampliata durante la revisione.
- Le modali `.credit-send-modal` usano il livello applicativo `12050`, sopra il backdrop globale `12040`, per mantenere attivi campi e pulsanti in entrambi i flussi.
- Prima di creare l'istanza Bootstrap, `static/js/customer_credit_detail.js` riaggancia entrambe le `.credit-send-modal` direttamente a `document.body`; il livello CSS resta una protezione aggiuntiva e non sostituisce questo passaggio.
- Il destinatario puo provenire dall'anagrafica oppure essere inserito a caldo con `manual_recipient/manual_email`; il recapito temporaneo attraversa preview e conferma ma non viene persistito.
- `CustomerRegistryMembership` e' una relazione molti-a-molti utente/cliente. Il campo `role` definisce per ogni singola associazione `administration`, `management` oppure `both`; i vecchi valori vengono normalizzati dalla migration `e1f2a3b4c5d6` senza ridurre gli accessi esistenti.
- `routes/customer_account.py` richiede la capacita' `administration`; `routes/customer_orders.py` e `tools/customer_route_reminders.py` richiedono `management`. Le viste cliente mostrano il selettore quando l'utente dispone di piu' clienti autorizzati per quella funzione.
- `/settings/customer-order-links` consente di aggiungere piu' associazioni, modificarne l'ambito, scegliere il cliente predefinito e revocarle.
- Funzionalita' distribuita e collaudata sul server il 2026-09-05.
- `tools/sepa_qr.py` genera il payload EPC069-12 e il relativo QR PNG usando OpenCV gia presente nel progetto. `POST /customer-account/payments/bank-transfer/qr` rivalida cliente, documenti, azioni pendenti e importo prima di restituire il QR; la situazione contabile offre copia, condivisione, download e passaggio alla comunicazione del bonifico con contabile. Il flusso non crea una pratica di pagamento fino alla comunicazione effettiva e non richiede migration o servizi esterni.
## Importazioni operative MATRIXWS e listini (2026-09-22)

- `config/tasks.py`: i task già usati dai comandi manuali e da Celery Beat puntano agli import operativi MatrixWS per articoli (`500004/1`), barcode (`1006/1`) e giacenze (`1002/1`). L'import anagrafiche continua a usare `500001/1`.
- `tools/importazioni.py`: `import_articoli_matrixws()` persiste prezzo 1, prezzo 3, costo e aliquota IVA; non sostituisce il prezzo legacy se Matrix omette prezzo 3. Snapshot vuoti/duplicati/anomali sono respinti. Barcode valida il batch prima di rimpiazzare lo snapshot.
- `CF-PRLIST|100002|` valorizza `BusinessRegistry.listino_prezzo` sui clienti: 1 -> `prezzo1`, altrimenti -> `prezzo3`; la chiave non presente nella risposta non cancella il dato esistente.
- Il parser prezzi e la policy di visualizzazione restano in `tools/product_pricing.py`; il campo cliente assente/vuoto ricade su `prezzo3`.
- `routes/settings.py` / `config/tasks.py`: test MATRIXWS avviati e completati in background; il worker gestisce anche la chiamata EVWSASYNC iniziale prima del polling per evitare 500 da timeout del proxy.

## Rubrica clienti e contesto grafico

- `templates/registry/registry_book.html`: pagina rubrica, schede cliente e modale contatto condivisa con il contesto `ld-page`/`ld-modal-standard`.
- `templates/registry/contact_import_review.html`: revisione vCard e associazione cliente allineate alla pagina standard.
- `static/css/registry_tools.css`: token grafici centralizzati per superfici, testo, accent color, bordi, font e dimensioni touch degli elementi rubrica.

## Bacheca ordini e contesto grafico

- `templates/route_orders/board.html`: plancia giri/diretti, schede ordine, pannelli, controlli e modali allineati al contesto `ld-page`/`ld-modal-standard` e ai token tema.

## Scala responsive condivisa

- `static/css/style.css`: `--ld-ui-scale` e' il moltiplicatore unico per le pagine standard e le azioni Home; la scala usa la viewport CSS, mentre il pixel ratio non amplifica piu' la UI.
- `static/css/ld_modal.css`: la tipografia mobile delle modali standard segue `--ld-ui-scale`.
- `templates/base.html`: versioning CSS `responsive-scale1` per distribuire la correzione senza cache stale.

## Compatibilita' scala Home Samsung

- `static/css/style.css`: il moltiplicatore responsive usa fasce CSS esplicite e neutralizza le regole legacy touch della Home con i token comuni.
- `templates/base.html`: versioning `responsive-scale2` per distribuire la correzione anche sui dispositivi con cache PWA.

## Profilo mobile uniforme

- `static/css/style.css`: rimossa la vecchia variante ad alta risoluzione con dimensioni hardcoded; tutte le viewport touch usano il profilo mobile comune e il solo `--ld-ui-scale`.
- `templates/base.html`: versioning `responsive-scale3`.
## Modale contatti condivisa Rubrica/Plancia (2026-10-07)

- `templates/registry/_contact_modal.html`, `static/css/registry_contact_modal.css`, `static/js/registry_contact_modal.js`: componente unico con API `LDRegistryContactModal.open({registryId, contact, onSaved})`, import vCard e Contact Picker condizionale. Usato da registry_book e route_orders/board, anche per ordini diretti.
- Creazione via API Registry; opzioni save/phoneOnly per adattare l'editing telefonico legacy della Plancia senza modificare altri recapiti. Chiusura/riapertura annulla il contesto asincrono precedente.
- `routes/registry.py` e contact_import_review: vCard per clienti e fornitori, ricerca/ritorno coerenti con la destinazione. Test ripetibile `python -B -m unittest discover -s tests -p test_contact_import_registry_targets.py -v`.
## Configurazione stati e selezione bacheca (2026-10-08)

- OrderStatus resta la fonte di stati, colonne, ordinamento e reaction. `tools/order_status_config.py` valida la configurazione; `routes/kiosk.py` espone GET/PUT /kiosk/api/status-config (login, ruolo >=30), oltre alla API pubblica di lettura colonne /api/statuses. Nessun nuovo modello o migration.
- `templates/_kiosk_board_tools.html`, `static/js/kiosk_board_tools.js` e `static/css/kiosk_board_tools.css`: modali configurazione/cambio stato multiplo, selezione per ID ordine, gestione gruppi ed esiti parziali. Integrati in kiosk_overview; KioskBoardTools riceve callback per refresh e API singola di cambio stato. Tema/scala comuni e comandi compatti mobile.
- Terminalita' da DB riusata nei filtri kiosk e ricerca ordini aperti SlackProcessor. Chiusura/riapertura e reaction cumulative esistenti; downgrade senza reaction ripulisce livelli superiori. `tests/test_kiosk_status_config.py`: test API con DB isolato e Slack simulato, eseguibili con `python -B -m unittest discover -s tests -p test_kiosk_status_config.py -v`.
## CRUD colonne bacheca (2026-10-08)

- Configurazione /kiosk/api/status-config estesa con deleted_codes espliciti: cancellazione di OrderStatus personalizzati senza ordini nella transazione di salvataggio. Validazione protegge codici dei flussi applicativi e stati occupati, senza cancellare ordini/eventi.
- _kiosk_board_tools.html: Nuova colonna nel footer fisso; kiosk_board_tools.js tools2: focus/scroll nuova riga, Elimina colonna, rimozioni differite fino a Salva e ripristino con Annulla. GET config espone is_protected e conteggio ordini per spiegare i vincoli.
## Bacheca fornitori indipendente (2026-10-08)

- /supplier-orders/board estende routes/supplier_orders.py; GET /api/board, POST /api/board/cards e PUT /api/board/cards/<id> per lettura/creazione/modifica/spostamento/archiviazione. Ruolo minimo 40. Sezione gruppi e giacenze preesistente conservata.
- SupplierBoardColumn e SupplierBoardCard in models.py; migration m8b9c0d1e2f3 dopo l7a8b9c0d1e2 crea tabelle/indici, otto colonne ispirate a Trello Scarichi - Ufficio e menu. Nessun riferimento agli stati clienti, messaggi Slack o automazioni Trello.
- templates/supplier_orders/board.html, static/css/supplier_board.css e static/js/supplier_board.js: pagina ld-page-standard/viewport, layout bacheca condiviso via kiosk_overview.css, ricerca, modale ld-modal-standard, archivio recuperabile, selettore colonna e drag desktop. Fonte dati locale; import Trello e regole operative non implementati nella bozza.
- Test ripetibile: python -B -m unittest discover -s tests -p test_supplier_board.py -v. Deploy richiede flask db upgrade.
- Plancia: mobileSummary in templates/route_orders/board.html include customer.phones con link tel: visibili; static/css/route_order_board.css phones2 gestisce contenimento/contrasto. API contatti invariata.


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


## Autorizzazioni per ruolo live (2026-10-19)

- `tools/role_required.py`: resolver centralizzato per ruolo minimo e helper `meets_minimum_role`; decoratori server basati su nomi di ruolo e confronto con il peso corrente. `tools/auth_manager.py` usa lo stesso resolver.
- Route in `routes/`: soglie numeriche migrate a ruoli nominati; controlli inline di accesso e tile impostazioni confrontano i pesi live.
- `tools/app_factory.py`, `routes/tools.py`, template Home/navbar/tabs: visibilità e menu aggiornati dinamicamente; `role_weight` viene esposto ai template. `tools/activities.py` risolve i destinatari minimi legacy con i ruoli correnti.
- `tools/product_pricing.py` e `tools/push_notifications.py`: accesso ai listini e selezione destinatari push basati su ruolo minimo nominato.


## Soglia ruolo dei menu

- `Menu.minimum_role_id` collega ogni voce al record `Role`; `migrations/versions/z1c2d3e4f5a6_menu_minimum_role.py` converte i valori storici standard. La schermata `templates/settings/menus.html` e `static/js/menu_management.js` scelgono e inviano il ruolo per ID.
- `tools/role_required.py:menu_minimum_weight`, `tools/app_factory.py` e `routes/tools.py` confrontano l’utente col peso live del ruolo associato. Le API menu persistono il riferimento e `routes/settings.py` conta le voci per FK.


## Criteri di accesso alle funzioni (2026-10-19)

- `FunctionAccessPolicy` registra per endpoint protetto una soglia minima collegata a `Role` (peso live) oppure una lista di ruoli ammessi. `@role_required` applica il criterio configurato, mantenendo i default del decoratore fino alla configurazione.
- Il tile “Accessi alle funzioni” in Impostazioni apre la matrice `templates/settings/function_access.html`; la schermata scopre le funzioni protette, consente soglia dinamica, ruoli aggiuntivi o allowlist esatta. Migrazione `z2d3e4f5a6b7_function_access_policies`.


## Diagnostica HTTP 500 post-deploy (2026-10-19)

- Riproduzione locale: app factory avvia e registra 527 route; `/settings/` redirige al login. Le route pubbliche `/` e `/auth/login` rispondono 500 in questo ambiente perché il DB locale è vecchio/non contiene lo schema aggiornato; non è stato possibile leggere il DB o i log di produzione.
- Resa più tollerante la lettura della policy: ogni eccezione DB durante il caricamento di `FunctionAccessPolicy` ripiega sui permessi del decoratore. Necessario acquisire il traceback del 500 live per identificare eventuali cause specifiche dell’istanza.
## Funzioni portale agente (2026-10-20)

- Home agente: link rapidi a Listino prezzi, Situazione clienti agente e Rubrica clienti agente. `tools/product_pricing.py` abilita solo listino Horeca (`prezzo1`) e Enoteca (`prezzo3`); la scelta usa `User.listino_prezzo` e non espone il costo. Elenco in `routes/search.py`.
- `tools/agent_customer_access.py` centralizza i controlli su assegnazioni singole e zone. `routes/agent_portal.py` espone elenco saldi, partite aperte e rubrica contatti in sola lettura; dati, dettagli contabili e foto restano limitati ai clienti assegnati. `templates/agent_portal/` ospita le viste. Nessuna nuova tabella/migrazione, dipende da `z3e4f5a6b7c8`.
- Test in `tests/test_agent_portal.py`, insieme a `tests/test_warehouse_price_filters.py`; eseguire `python -m unittest tests.test_warehouse_price_filters tests.test_agent_customer_assignments tests.test_agent_portal`.

## Interfaccia agente: listino, credito e rubrica (2026-10-20)

- Elenco prodotti: selettore Tabella/Catalogo persistito nel browser; API include immagine locale e la vista catalogo mostra prezzi autorizzati, aliquota e giacenze. Placeholder IVA corretti; formato esplicito distingue importi zero dai valori assenti.
- Situazione agente: aggrega i movimenti contabili assegnati per `registry_id` e codice cliente, mostra anche saldi negativi/zero, calcola scoperto positivo complessivo e consente ricerca per nome/codice/città più filtro scoperti; il nome cliente apre sempre la scheda, anche vuota.
- Rubrica agente: ricerca anagrafiche clienti attive aziendali e aggiunta a `AgentCustomer`; i dati restano nell’anagrafica aziendale condivisa e si rendono disponibili nella vista agente senza duplicazione. Route/API in `routes/agent_portal.py`, UI nella rubrica standard. Nessuna nuova migrazione. Test in `tests/test_agent_portal.py` e `tests/test_warehouse_price_filters.py`.

## Aggiunta pacchi ordini festivita (2026-12-01)

- `tools/holiday_order_sources.py`: ricerca versioni riusabili in modo compatto e lettura puntuale della composizione, inclusi ricerca Unicode e origine cross-card.
- `tools/holiday_orders.py` e `routes/holiday_orders.py`: azione workflow `add_package`, GET sorgenti e dettaglio, permesso Office, revisione/lock della scheda e validazioni. L'aggiunta crea una nuova versione sullo stesso ordine, preserva i preparati e riallinea l'ordine approvato; nessuna migrazione.
- `static/js/holiday_add_order.js`: editor per pacco da zero o copia modificabile, ricerca/debounce, preview del nuovo totale e lifecycle. `holiday_workflow.js` mostra Aggiungi ordine nell'elenco pacchi della scheda e rientra nella scheda dopo il salvataggio. `holiday_orders.js`, `_dialogs.html`, `board.html`, CSS: modal seriale, busy/dirty e cache holiday8.
- `tests/test_holiday_add_order.mjs` copre l'helper scratch e il pulsante nel riepilogo; `tests/test_holiday_orders.py` copre aggiunta approvata, copia sorgente senza mutazione, bozze, ricerca Unicode, invalidi, revisioni obsolete e archivio. Dettagli operativi in `docs/holiday_orders.md`.

## Agenda consegne bacheca festivita (2026-12-01)

- `models.py` aggiunge `HolidayOrderCard.completed_on`; `migrations/versions/za1b2c3d4e5f_holiday_order_completion.py` persiste il giorno di completamento e fa backfill storico da consegne e approvazioni.
- `tools/holiday_orders.py`: imposta il giorno in cui le consegne raggiungono il totale, lo mantiene durante riapprovazioni ancora complete e lo rimuove quando l'ordine approvato si riapre. `routes/holiday_orders.py` espone `completed_on` nella scheda.
- `static/js/holiday_delivery_queue.js`: ordina ordini per data richiesta, mostra destinazione prossima e stato derivato dai contatori; completati con giorno barrato. `holiday_orders.js` collega le righe alla scheda; `board.html` crea colonna laterale; `holiday_orders.css` gestisce layout desktop e impilamento mobile.
- `tests/test_holiday_delivery_queue.mjs` copre ordine, stati, date e escaping; `tests/test_holiday_orders.py` copre data di completamento, riapertura, backfill e template. Procedure in `docs/holiday_orders.md`.

## Approvvigionamenti e ricerca articoli festivita (2026-12-01)

- `static/js/holiday_procurement.js`: aggrega da tutti gli ordini attivi i bucket `to_order` e `incoming`, raggruppando per codice e ripiegando sulla descrizione manuale; include dettagli per ordine. Modal e pulsante sono integrati in `_dialogs.html`, `board.html` e `holiday_orders.js`.
- `static/js/holiday_article_lookup.js`: lookup attivo su `/search/lista_articoli` con stock disabilitato come filtro; seleziona codice/descrizione senza imporre una selezione. `holiday_workflow.js` e `holiday_add_order.js` arricchiscono le righe prodotto mantenendo la descrizione editabile e la modalita manuale.
- `static/css/holiday_orders.css` definisce dropdown ricerca e riepilogo; cache asset `holiday11`. Nessuna modifica di schema o dati. Dettagli in `docs/holiday_orders.md`.

## Consegne festive per tipo e contrasto (2026-12-02)

- `HolidayOrderDelivery.package_type_key` collega ogni allocazione alla composizione identificata da `composition_type`; migrazione `zb1c2d3e4f5a_holiday_delivery_package_type.py` aggiunge la colonna nullable e mantiene compatibili gli storici.
- `tools/holiday_fulfillment.py` calcola le quantita disponibili per tipo e valida le destinazioni; `tools/holiday_orders.py` ripete il controllo all'approvazione. `routes/holiday_orders.py` espone i tipi nel DTO.
- `static/js/holiday_fulfillment.js` permette di associare e distribuire le destinazioni per tipo e mostra l'associazione nei progressivi. `static/css/holiday_orders.css` corregge i contrasti per superfici chiare e modali; `board.html` rinnova la cache holiday12.
- Istruzioni operative e compatibilita storica in `docs/holiday_orders.md`.

## Chiarezza operativa consegne festive (2026-12-02)

- `static/css/holiday_orders.css`: titoli della bacheca e colonne bianchi su fondo scuro; titoli delle modali fissati in bianco anche con variabili colore scure nel corpo.
- `static/js/holiday_fulfillment.js`: istruzioni contestuali ed esempio di ripartizione, selezione esplicita pacco e riepilogo destinazioni per tipo; comando reso esplicito come Aggiungi destinazione.
- `templates/holiday_orders/board.html`: cache asset holiday13. Dettagli d'uso in `docs/holiday_orders.md`.

## Passaggio festivita alla plancia Ordini (2026-12-02)

- `HolidayOrderDelivery.route_board_entry_id` collega una destinazione alla scheda cliente (`RouteOrderBoardEntry`); migrazione `zc1d2e3f4a5b_holiday_delivery_route_entry.py` aggiunge la FK nullable.
- `routes/holiday_orders.py`: endpoint Office crea/riusa la scheda del cliente e aggiunge i dettagli della consegna; verifica giro attivo collegato al cliente, usa la data richiesta o il prossimo giro programmato e rende l'azione idempotente.
- `tools/holiday_fulfillment.py` espone l'associazione nel DTO. `static/js/holiday_fulfillment.js` mostra Metti in consegna, scelta giro, stato completato e dettagli; `static/js/holiday_workflow.js` invia l'azione e aggiorna la scheda.
- `static/css/holiday_orders.css` evidenzia i sottotitoli; `templates/holiday_orders/board.html` aggiorna la cache a holiday15. Uso e prerequisiti in `docs/holiday_orders.md`.

## Scelta libera del giro per consegne festivita (2026-12-02)

- `routes/holiday_orders.py` espone tutti i giri attivi nella scheda, marcando e preselezionando quelli associati al cliente; l'endpoint accetta un giro attivo anche non assegnato al cliente.
- `static/js/holiday_fulfillment.js` mostra il pulsante Metti in consegna per ogni destinazione Consegna e apre la selezione del giro solo su richiesta.
- `routes/route_orders.py` include nella plancia le schede cliente estemporanee del giro, senza creare associazioni permanenti; il filtro Solo clienti con ordine considera anche le note `ORDINE FESTIVITA:`.


## Presentazione e diagnosi bacheca pacchi aziendali (2026-12-02)

- `templates/holiday_orders/board.html`: titolo Gestione pacchi aziendali, caption di pagina e scadenziario; pulsante Modifica scheda arancio; cache CSS/queue JS holiday16.
- `static/js/holiday_orders.js` e `static/js/holiday_delivery_queue.js`: fascia caption titolo/cliente sulle schede e sulle righe del riepilogo consegne. `static/css/holiday_orders.css`: superficie arancione scadenziario e intestazioni a contrasto.
- Diagnosi live read-only: il dispatch Elthub (5 pacchi, 6 dicembre) è presente sul giro Carsoli, con nota marcata e stato ordine fatto. La route API lo include solo quando è selezionato quel giro; senza `route_id` carica il primo giro attivo alfabetico.

## Pubblicazione dispatch festività nella Bacheca (2026-12-02)

- `routes/holiday_orders.py`: il dispatch crea/riusa la riga Plancia e pubblica sul canale Slack del giro; usa gli helper della route ordini per creare/aggiornare `SlackOrder`, che alimenta la Bacheca `/kiosk`. Errori Slack lasciano una bozza riprovabile.
- `tools/holiday_fulfillment.py` espone nel DTO se la riga collegata è pubblicata. `static/js/holiday_fulfillment.js` mostra Pubblica in Bacheca sulle righe in bozza e conferma pubblicazione sulle altre.
- Diagnosi: la vecchia integrazione scriveva `order_note` e `route_board_entry_id`, ma non impostava i riferimenti Slack né `sent_at`, né creava `SlackOrder`; perciò risultava in Plancia ma mancava dalla Bacheca.

- Aggiornamento visivo dello scadenziario in `static/css/holiday_orders.css`: superficie azzurra chiara, barra intestazione blu e righe bianche; cache CSS holiday18.


## Stampa diretta etichette VC-500W
- tools/product_label_raster.py crea il PNG a 320 dpi e lo ruota per IPP. Layout corrente: grafica completa scalata uniformemente al 95% e centrata nel formato nastro 70 x 25,4 mm; bordi condivisi una sola volta da 0,5 mm, testo bianco con ombra nera sulle aree rosse; font impostati come nel modello P-touch con fallback se non presenti sul server.
- I font Gill Sans Ultra Bold Condensed, Berlin Sans FB Demi e Rockwell Extra Bold non risultano installati sul server Ubuntu; al momento il raster diretto usa DejaVu equivalenti approssimativi. Dettagli e limiti in docs/product_labels.md.


## Stampa etichetta da Prezzi rapidi
- routes/search.py espone GET/POST etichette ai ruoli staff/agenti; tools/quick_price_labels.py riusa ProductLabel, ProductLabelArticle e le parole chiave, salva la scheda al submit e invia il raster a CUPS tramite lp.
- templates/search/quick_prices.html, static/js/quick_prices.js e static/css/quick_prices.css aggiungono pulsante, modale modificabile, anteprima, copie 1/2 e modello Standard/Catalogo. Prezzo renderer/preview 21 pt.
- Configurazione stampante via LABEL_PRINTER_HOST e LABEL_PRINTER_QUEUE, con default corrispondenti alla Brother VC-500W verificata. Il taglio resta manuale.
