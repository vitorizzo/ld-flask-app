# Importazioni: diagnosi e piano di correzione — 15/12/2026

## Ambito e stato

Su richiesta dell'utente, sviluppo cocktail sospeso dopo il commit `008f1c9`.
La diagnosi iniziale qui sotto e' stata seguita dalle correzioni software e dalla
deduplica DB descritte nell'appendice. Poleepo e' stato rimandato dall'utente.

Accesso produzione via SSH in sola lettura: log e contatori Redis (GET/SCAN/HGETALL/
ZRANGEBYSCORE); query aggregate PostgreSQL con `transaction_read_only=on` e
statement timeout. Nessun avvio import, chiamata Matrix/Poleepo, rinnovo secret,
reset contatori, modifica preferenze o riavvio di servizi. Non e' stata avviata
la factory Flask operativa per la diagnosi.

Snapshot DB: **15/12/2026 14:54:30 Europe/Rome**. Checkout server `008f1c9`.
I conteggi sono fotografati, non contatori aggiornati in tempo reale.

## 1. Causa principale confermata: descrizione aggiuntiva nulla

Il commit `d55c8a6` del 09/12/2026 16:56:40 ha introdotto in
`tools/importazioni.py:import_articoli_matrixws` il conteggio delle coppie
descrizione/aggiuntiva per proporre ricodifiche:

```python
source_description_counts = Counter(
    (p["descrizione"].strip(), p["descrizione_aggiuntiva"].strip())
    for p in parsed_rows.values())
```

Ma `_parse_matrixws_article_row` usa `_clean_registry_text` per M-DESCRAGG:
il campo assente, null, vuoto o composto da spazi diventa **None**, che e' valido
per una descrizione aggiuntiva facoltativa. Il nuovo confronto assume invece
una stringa obbligatoria. Una sola riga con aggiuntiva vuota causa
`AttributeError: 'NoneType' object has no attribute 'strip'`.

Il traceback live punta a importazioni.py righe 1639/1640 (Counter/generatore).
Esiste una seconda chiamata non protetta allo stesso campo nella chiave calcolata
dentro il ciclo articoli: correggere solo il primo punto sposterebbe il crash.

Il fallimento avviene dopo il fetch Matrix e il flush di ImportRun, ma **prima
del ciclo di aggiornamento prezzi**. L'handler fa rollback: non si salvano ne'
articoli/prezzi ne' run/conflitti di quel tentativo. Lo storico importazioni
registra invece l'esito negativo in una transazione separata.

### Cronologia e impatto verificati

- Ultimo import articoli riuscito: **09/12 ore 16:46:03**.
- Primo crash None.strip: **09/12 ore 17:02:26**, subito dopo la correzione.
- **326** errori con questa firma dal primo crash allo snapshot; piu' un HTTP 500
  articoli precedente alla modifica, il 09/12 ore 11:45:55 (`BATCH_NOT_FOUND`).
- Dal 10 dicembre nessun import articoli riuscito nel DB/log letto.
- Nelle ultime 24 ore: **57 avvii articoli, 57 fallimenti**; 11 richieste scadute
  in coda sono conteggiate a parte e non sono import eseguiti.
- Ultimo esempio di log: 15/12 ore 14:45:48, 12.128 righe ricevute, 2 scartate,
  prezzo3 presente, zero created/updated/unchanged: crash prima del ciclo.
- DB attuale: 12.412 articoli, 8.050 prezzo3 presenti. Ultima ImportRun persistita
  ancora la 333 del 22/09 (ARTICOLI.CSV); 4.097 conflitti legacy pending. Nessuna
  run Matrix nuova e' sopravvissuta al rollback dal rilascio del 9 dicembre.
- Giacenze: 4.387 codici, 27 senza corrispondente Articoli. L'assenza di aggiornamenti
  del catalogo puo' aggravare queste mancanze, ma non e' dimostrato quando ciascun
  codice sia diventato orfano: non attribuire tutti i 27 casi a questa regressione.

Lo storico dal 09/12 al momento dello snapshot distingue i flussi:

| Flusso | Riusciti | Falliti |
|---|---:|---:|
| Articoli | 38 (tutti prima del crash) | 327 |
| Giacenze | 371 | 4 |
| Barcode | 214 | 8 |
| Anagrafiche | 223 | 0 |
| Estratti conto clienti | 317 | 0 |

Questi conteggi sono gli eventi DB, non le righe duplicate fra log dedicato,
log main e wrapper task. Redis conserva gli errori per 7 giorni: l'aumento nel
monitor e' la somma di fallimenti ripetuti reali, non un semplice residuo grafico.

### Riproduzione isolata

`.codex_tmp/reproduce_article_null_20261215.py` usa il vero parser/import, fixture
SQLite temporanea, Matrix e Redis simulati e registrazione storico simulata.

| M-DESCRAGG sintetico | Parser | Import | Prezzo DB prima/dopo | Run salvate |
|---|---|---|---|---:|
| null | None | errore None.strip | 9,00 / 9,00 | 0 |
| stringa vuota | None | stesso errore | 9,00 / 9,00 | 0 |
| soli spazi | None | stesso errore | 9,00 / 9,00 | 0 |
| Brand | Brand | successo | 9,00 / 12,50 | 1 |

La regressione e' quindi confermata anche senza invocare un servizio esterno.
I test precedenti usavano un'aggiuntiva valorizzata e non coprivano questo caso.

## 2. Altri errori: cause distinte

### Giacenze e barcode Matrix

Errori sporadici, con import riusciti successivi. La diagnostica distingue:

- HTTP 500 **AlreadyLocked**, in avvio oppure in lettura di un batch.
- HTTP 502 con proxy_message **TeamPortal**.
- BATCH_NOT_FOUND sull'import articoli del 09/12 prima del rilascio.

Ultime 24 ore: giacenze 54 riusciti/2 falliti su 56 avvii, barcode 32 riusciti/2
falliti su 34 avvii. Ultime giacenze riuscite il 15/12 ore 14:46:11; barcode
riuscito alle 14:31:06 dopo il fallimento delle 13:31.

Il client gia' gestisce HTTP 500 BATCH_NOT_FINISHED come attesa: non va confuso
con gli errori sopra e non va aggiunto un retry indiscriminato a tutti gli HTTP 500.
Con un UUID gia' noto si puo' valutare retry limitato della lettura dello stesso
batch; dopo un avvio ambiguo senza UUID non si deve creare automaticamente un
altro batch senza una strategia verificata di riconciliazione.

### Ordini Poleepo

55 errori consecutivi osservati nei log dalle **01:15 del 15/12**, fino alle
14:45:48: `The client id or client secret is invalid`. Il traceback passa da
`import_poleepo_orders_task` a `PoleepoConnector.access_token` e richiesta
`/oauth/access_token`. Non e' il parser articoli e non e' un errore SQL.

Da verificare base URL/account e la provenienza delle credenziali effettive
(ShippingIntegration.credentials prima dei fallback applicativi). Il messaggio
e' un rifiuto del servizio; non dimostra da solo se siano scadute, revocate,
errate o riferite a un ambiente diverso. Nessuna credenziale letta in chiaro,
modificata o provata durante questa diagnosi. Non affermare che tutta la
sincronizzazione Poleepo sia ferma: e' verificato il fallimento dell'import ordini.

## 3. Pianificazione e scadenze in coda

Preferenze Celery effettive lette nel DB, revisione **31**, heartbeat coerente:

- articoli e giacenze ogni 15 minuti, ore 6–22, entrambi su `*/15`;
- barcode ogni 30 minuti, ore 6–22;
- anagrafiche a 0 e 30, ore 6–22.

Le frequenze in DB prevalgono sui default del file. `imports_paused=true` nel
documento non significa che questi task siano attualmente sospesi: le singole
schedulazioni sono enabled e `pause_reason` le valuta per prime. Nessun flag
e' stato cambiato durante la diagnosi.

Le opzioni di scadenza degli articoli/giacenze restano 240 secondi anche con cron
a 15 minuti (`effective_schedule` modifica expires solo per gli intervalli).
Nelle ultime 24 ore ci sono 11 articoli e 12 giacenze scaduti in coda.
Durate medie rilevate: articoli circa 94s, giacenze 64s, barcode 57s. Le partenze
coincidenti e il contesto gestionale serializzato sono un rischio di accodamento,
ma non provano da soli la causa di ogni scadenza: correlare cronologia/code prima
di cambiare frequenze o aumentare timeout. Non usare l'allungamento dei timeout
per mascherare il crash applicativo.

## 4. Secondo caso del parser da proteggere

Prova locale sintetica su `_parse_matrixws_article_row`:

| Input prezzo3/costo/IVA | Risultato attuale |
|---|---|
| numero 0 | None |
| stringa "0" | Decimal(0) |
| null | None |

Il controllo `str(raw or "").strip()` considera falsy lo zero numerico, pur avendo
il flag has_* attivo. Non e' la causa dei 326 crash e non e' stato dimostrato
che il feed live stia inviando zeri numerici; e' un difetto riproducibile da
coprire per evitare di cancellare valori zero nel ripristino degli aggiornamenti.

## 5. Piano di correzione iniziale

### P0 — Ripristinare gli articoli senza perdere le funzioni corrette

1. Aggiungere prima test di regressione per M-DESCRAGG assente, null, vuoto, spazi,
   presente, DB null/vuoto equivalenti, batch misto e prima/ultima riga facoltativa.
2. Normalizzare il testo facoltativo nel **parser articoli** e usare una chiave
   descrittiva coerente e null-safe in tutti i confronti/contatori/candidati.
   Non cambiare `_clean_registry_text` globalmente: e' usato anche dalle anagrafiche
   e li' None puo' essere un valore significativo.
3. Preservare prezzi indipendenti dai conflitti, regole descrittive per campo,
   audit e rollback; nessuna fusione automatica. Null e vuoto non devono generare
   conflitti descrittivi artificiali.
4. Coprire numeri zero e stringhe zero, campo assente vs null, valori invalidi,
   valuta/IVA e ricodifiche univoche/ambigue. Correggere il riconoscimento del
   valore numerico presente senza sostituire i mancanti con zeri impliciti.
5. Suite import/conflitti/fusione/stock/pausa; prova su PostgreSQL isolato per
   JSONB e transazioni, oltre a SQLite. Nessun test di import su DB operativo.

### P1 — Rendere il recupero verificabile e non introdurre un collo di bottiglia

- Il primo import ripristinato dovra' gestire migliaia di conflitti che finora
  non ha mai attraversato. Misurare su snapshot sintetico di dimensione realistica
  le query `_find_conflict_rule` e `_add_import_conflict_once`; valutare prelettura
  di regole/pending e lookup in memoria se necessario, preservando la semantica.
  Gli indici live type/status e lookup regole sono presenti: non diagnosticare
  una migration mancante senza evidenza.
- Registrare chiaramente fase, numero righe, durata e riepilogo di aggiornamenti/
  conflitti; errori tecnici distinti dai conflitti da verificare. Non azzerare
  contatori o trasformare fallimenti reali in successi per ripulire il monitor.
- Dopo rilascio concordato, aggiornare codice e riavviare il worker corretto;
  osservare il successivo import ordinario o un solo avvio esplicitamente autorizzato.
  Verificare successo, nuova ImportRun persistita, prezzi di campioni noti e
  secondo passaggio idempotente senza duplicazione dei conflitti.
- Correlare scadenze in coda e pianificazione; eventuale sfalsamento controllato
  via pannello DB-driven, senza cambiare arbitrariamente le preferenze correnti.

### P2 — Risolvere separatamente i problemi esterni

- Matrix: classificazione AlreadyLocked/502/BATCH_NOT_FOUND, eventuale retry
  limitato per operazioni sicure sullo stesso batch, diagnostica e tempi misurati.
- Poleepo: verificare con le informazioni dell'utente credenziali/account/URL
  dell'import ordini. Non e' risolvibile cambiando il parser articoli.

## Artefatti locali e punto di ripartenza

Snapshot sanitizzati non versionati in `.codex_tmp/`:
`import_diagnosis_20261215.json`, `import_db_diagnosis_20261215.json`,
`import_runtime_detail_20261215.json`.

Script diagnostici read-only: `diagnose_imports_20261215.py`,
`probe_import_db_20261215.py`, `probe_import_runtime_20261215.py`;
riproduzione locale `reproduce_article_null_20261215.py`.

La diagnosi sopra fotografa lo stato iniziale; per lo stato attuale vedere
l'appendice seguente.

## 6. Correzioni software e pulizia dei conflitti (15/12/2026)

### Import e prestazioni conflitti

`tools/importazioni.py` ora normalizza l'aggiuntiva facoltativa al confine del
parser articoli, rende null-safe tutte le chiavi usate nel conteggio/matching e
preserva zero numerico nei campi decimali. Non modifica il cleaner condiviso con
le anagrafiche. `ConflictContext` pre-carica conflitti pendenti e regole per
evitare query per ogni singolo articolo; il profilo sintetico 12.000 articoli /
4.000 conflitti ha misurato 5 SELECT per passata e seconda passata senza nuovi
aggiornamenti.

### Istruzioni utente e storico

`tools/article_conflict_workflow.py` e gli endpoint/UI impostazioni permettono:

- istruzione per singolo campo descrittivo, scegliendo CSV o DB, oppure una regola
  condizionale/permanente; la regola piu' recente applicabile prevale;
- ricodifica da mantenere separata, skip del singolo caso o merge solo su scelta
  esplicita. Il merge usa il percorso transazionale esistente;
- controllo della revisione mostrata per evitare risoluzioni su dati cambiati;
- conteggio casi unici e copie residue, con deduplica amministrativa tracciata.

La risoluzione dei conflitti non modifica i prezzi. Gli esiti vengono conservati
nello storico/audit; le decisioni non producono merge automatici. Le API sensibili
sono no-store anche nel service worker.

### Deduplica DB autorizzata

L'utente ha chiesto di eliminare le copie multiple. Prima della transazione e'
stato creato un backup integrale dei record pending e delle azioni collegate,
insieme a piano e checksum, sul server:
`.codex_tmp/conflict_dedup_20261215T142030051351Z`.

Esito verificato dopo commit:

| Voce | Prima | Dopo |
|---|---:|---:|
| Conflitti pending | 3.932 | 37 |
| Copie rimosse | — | 3.895 |
| Casi distinti | 37 | 37 |
| Pending risolti storici | 165 | 165 |
| Regole conflitto | 7.722 | 7.722 |
| Copie residue | — | 0 |
| Eventi audit deduplica | — | 28 |

Per ogni gruppo e' stato mantenuto il record piu' vecchio; gli audit collegati
sono stati riassegnati al keeper, le copie pending eliminate e un audit contiene
il payload originale. Nessun articolo, prezzo, regola o risoluzione preesistente
e' stato alterato. La pulizia non ha avviato importazioni.

### Retry MatrixWS e verifiche

Il polling del risultato Matrix puo' ripetere una lettura sullo stesso UUID,
con budget e ritardo configurabili (default 2 tentativi, 2 secondi), solo per
errori temporanei/trasporto. Non ripete l'avvio di un batch ambiguo e non ritenta
errori permanenti o `BATCH_NOT_FOUND`. Preferenze cron invariate.

Verifiche: 28 test Python import, workflow conflitti e polling MatrixWS passati;
test Node UI conflitti e service worker passati. Riproduzione parser copre null,
vuoto, spazi e zeri. Profilo prestazioni eseguito su SQLite sintetico; PostgreSQL
isolato non disponibile localmente. Nessuna importazione reale, richiesta Matrix
o credenziale Poleepo provata. Le correzioni software non sono ancora distribuite:
serve aggiornare codice e riavviare web e worker, senza migrazioni schema.

### Correzione successiva: messaggi e fusione con descrizioni diverse

Il feedback utente ha segnalato che i messaggi non erano leggibili e che Fondi
restituiva `Descrizioni diverse`. La validazione in `merge_articles` impediva
la stessa fusione esplicita proposta dalla UI. Ora Fondi trasferisce i riferimenti
al nuovo codice e mantiene descrizioni e prezzi correnti del nuovo articolo;
la conferma mostra i testi discordanti prima dell'azione. Restano gli altri
controlli di integrita' (confezioni, etichette, FK e collisioni).
Il feedback/error JSON usa palette ad alto contrasto e stati distinti.
Questa correzione non e' stata testata in quell'intervento; il checkout server e'
stato poi verificato al commit `7d427e6` prima della nuova importazione.

## 7. Reset dei pendenti e reimport MatrixWS (15/12/2026)

Su richiesta dell'utente, sono stati azzerati i 77 conflitti pending visibili,
archiviandoli come `skipped` per mantenere storico e relazioni di audit. Prima
della transazione e' stato scritto un backup di tutti i record e delle azioni
collegate con manifest SHA-256:
`/home/tecno/ld-flask-app-working/.codex_tmp/article_conflict_reset_20261215T182814922249Z`.
Sono stati aggiunti 77 eventi `RESET_PENDING`. I conflitti gia' risolti e le
regole persistenti non sono stati toccati.

Subito dopo e' stata eseguita una singola importazione con codice del server
`7d427e6`. ImportRun **678**, completata con successo:

| Risultato | Conteggio |
|---|---:|
| Righe MatrixWS | 12.128 |
| Invariate | 12.126 |
| Create / aggiornate | 0 / 0 |
| Saltate | 2 |
| Codici duplicati / righe invalide | 0 / 0 |
| Conflitti rigenerati | **77** (70 descrizioni, 7 ricodifiche) |

Il prezzo3 era presente nel feed. La nuova coda riproduce esattamente 77 casi
dopo il reset: non erano solo copie storiche rimaste in attesa, ma differenze
che il confronto attuale tra MatrixWS e le anagrafiche continua a rilevare.
Stato finale verificato: 77 pending, 201 resolved storici, 85 skipped (8
precedenti piu' i 77 archiviati). Nessuna ulteriore importazione e' stata avviata.
