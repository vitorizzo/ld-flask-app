# Diagnosi listino 3 MatrixWS — 2026-12-05

## Aggiornamento verificato 2026-12-09

La diagnosi del 5 dicembre riportata sotto e' storica. Nei log correnti M-PREZZO(3) risulta restituito (`prezzo_3_returned=true`), e il DB contiene 8.050 prezzo3 su 12.412 articoli. Non e' stata eseguita una nuova chiamata Matrix in questa sessione: evidenze da DB/log e dal flusso di import letto nel repository.

### Aggiornamenti saltati senza conflitti visibili

Il task operativo usa `import_articoli_matrixws`, che su descrizione o aggiuntiva discordante incrementa il contatore conflicts ed esegue continue prima dei prezzi. Non registra ImportRun/ImportConflict e non usa le regole ImportConflictResolution del vecchio import file. La verifica del DB mostra che gli ultimi ImportRun appartengono ancora a ARTICOLI.CSV del 22 settembre, non agli import Matrix correnti.

Ultimo log letto (9 dicembre, 16:46:03 nel log): 12.111 righe, 8.046 invariate, 4.063 conflitti, 2 scartate, zero creazioni/aggiornamenti. Il risultato e' success=true anche con tutti questi articoli saltati. Cio' spiega prezzi/descrizioni non riallineati senza corrispondenti conflitti nell'utility.

L'utility ha anche due problemi indipendenti:

- Filtro predefinito in import_conflicts.js: CODICE_RIASSEGNATO_O_DESC_DISCORDANTE. Il DB ha invece 4.097 pending DESCRIZIONE_DIVERGENTE: il filtro li esclude tutti. Sono 38 payload distinti, ripetuti in import storici.
- I payload DESCRIZIONE_DIVERGENTE sono flat (`cod_art_csv`, `descrizione_csv`, `match_db`), mentre renderer e resolver si aspettano `cod_art`, `csv`, `db`. Togliere il filtro non basta a risolverli: vanno supportati esplicitamente.

### Caso GA26005 -> GA02603

Entrambe le anagrafiche esistono e hanno descrizione ASPARAGI SOTT'OLIO 260gr, aggiuntiva L'ORO DELLA TERRA:

| Campo | Vecchio GA26005 | Nuovo GA02603 |
| --- | --- | --- |
| id_art locale | 5080 | 12211 |
| Prezzo legacy | 8,90 | 8,90 |
| Prezzo 3 | assente | 8,90 |
| Prezzo 1 | assente | 7,50 |
| Costo | assente | 5,50 |
| IVA | assente | 10 |

Il matching Matrix avviene solo per cod_art. id_art e' assegnato dalla sequenza locale, non letto come identificativo stabile ERP. Un codice nuovo crea una nuova riga e il vecchio non viene eliminato o riconciliato. Nei pending storici esistono gia' conflitti per questa coppia, nascosti dal filtro e con il payload non supportato.

Riferimenti verificati per FK: vecchio con 2 import_inventario, 2 rettifiche_inventario e 1 product_label_articles; nuovo con 1 giacenza e 1 product_label_articles. Entrambi i link etichette puntano allo stesso ProductLabel22, gia' basato su GA02603. Inventari/rettifiche hanno anche campi legacy articolo_id non vincolati da FK, da considerare insieme a id_art.

Per la fusione confermata dall'utente, il candidato canonico e' GA02603: prima trasferire i riferimenti inventariali (ID e codici legacy), riconciliare il doppio collegamento etichetta preservando Label22 e i dati storici, poi eliminare la sola vecchia anagrafica. Non si deve estendere la deduzione di ricodifica a prodotti diversi soltanto perche' hanno descrizioni uguali.

### Intervento da attuare

Estendere il percorso esistente: aggiornamento prezzi separato dalla scelta descrittiva; run/conflitti persistenti e regole applicate nell'import Matrix; utility per tutti i tipi/payload; riconciliazione ricodifiche con audit e trasferimento riferimenti, senza cancellazioni alla cieca. In questa sessione e' stata eseguita solo la diagnosi: nessun import, modifica prezzi/articoli, fusione, chiamata Matrix o aggiornamento dati operativi.

---

Verifica richiesta perché articoli con prezzo nel gestionale risultano senza prezzo 3 nell'app. Analisi del codice locale e controlli in sola lettura sul server operativo, revision e064e7b. Nessuna importazione, modifica articoli/prezzi/configurazione Matrix o rinnovo secret.

## Evidenze operative

Database `articoli`: 12.404 righe; `prezzo_1` valorizzato su 8.095, `prezzo_3` su **zero**; `prezzo` legacy valorizzato su 12.194. Per 210 articoli mancano sia prezzo 3 sia legacy. La UI usa il resolver centrale, che restituisce prezzo 3 se presente e altrimenti il valore legacy; il widget non causa l'assenza del prezzo nel database.

Log del 5 dicembre, ultima importazione letta ore 09:17:44 (timestamp del log): servizio 500004/1, 12.103 righe ricevute, 8.042 invariate, 4.059 conflitti, 2 scartate, zero aggiornamenti e creazioni. `prezzo_3_returned: false`, warning esplicito: `M-PREZZO(3) assente: prezzo legacy preservato; importati gli altri campi disponibili.` Il task viene comunque riportato come success=true.

Chiamata diagnostica nuova al servizio **500004, schema 1, versione 20260001, ditta 1**, operazione read, TabellaCampi vuota, stessa configurazione dell'import. Avviato un solo batch, poi consultato fino a completamento: HTTP 200, status ok, **12.103 righe**. La risposta contiene esattamente:

`M-ALIVA`, `M-CMAGIMP`, `M-CMAGPER`, `M-CODMAG`, `M-COMERCIA`, `M-COMERCIV`, `M-COSTOULA`, `M-CSCIM`, `M-CSCONTO(1)`, `M-DESCRAGG`, `M-DESCRIZIONE`, `M-PREZZO(1)`, `M-RIC(1)`, `M-SCIMP(1)`, `M-SCONTO1(1)`, `M-UM`.

Prezzo 1, costo e aliquota sono presenti/non vuoti in tutte le righe. **M-PREZZO(3) manca completamente**, senza altro campo prezzo/listino equivalente nell'output. Non è un errore di alias del parser della webapp: il servizio interrogato non trasmette il prezzo 3. Questo non verifica direttamente dove il gestionale conservi quel listino o quale configurazione server debba esporlo.

## Percorso applicativo e seconda criticità

- `config/tasks.py::import_articoli_task` richiama effettivamente `import_articoli_matrixws`, anche per gli avvii ordinari/schedulati.
- `tools/importazioni.py::_fetch_matrixws_article_rows` richiede il servizio sopra; `_parse_matrixws_article_row` riconosce già esattamente `M-PREZZO(3)`.
- Quando il campo manca, `has_prezzo_3` è falso: l'import non scrive prezzo_3 o il prezzo legacy. Non viene sostituito automaticamente il prezzo 3 con l'imponibile o con IVA calcolata.
- Separatamente, `import_articoli_matrixws` incrementa conflicts e fa continue se descrizione o descrizione aggiuntiva differiscono. Questo salta **anche il successivo aggiornamento prezzi**, non soltanto le descrizioni. La rimozione dell'assenza del campo lato Matrix da sola non risolverebbe l'aggiornamento dei 4.059 articoli attualmente in conflitto.

## Correzione necessaria e limiti

Prima va esposto il prezzo 3 effettivo nel servizio Matrix 500004/1 con chiave M-PREZZO(3), oppure va verificato un diverso servizio/schema ufficiale contenente quel valore. Non cambiare servizio, versione o campi alla cieca; non calcolare un listino commerciale dal prezzo 1.

Sul lato app va valutata una gestione dei conflitti che separi le descrizioni dai prezzi e renda evidente l'import parziale. Poi verifica del tracciato reale e nuova importazione controllata, con confronto di articoli noti nel gestionale e del database. Questa diagnosi non implementa queste modifiche e non modifica il gestionale: evidenze sufficienti per individuare l'interruzione del flusso, non per certificare una correzione ancora da attuare.

## Correzione implementata il 09/12/2026

L'import MatrixWS aggiorna i prezzi anche quando le descrizioni richiedono una decisione, persiste run/conflitti e rispetta le regole descrittive per campo. L'utility mostra tutti i tipi e interpreta anche i vecchi payload flat; i prezzi storici dei conflitti non vengono applicati.

Le ricodifiche sono proposte per verifica, mai fuse automaticamente: vecchio codice assente dal batch e corrispondenza univoca di descrizione/aggiuntiva. Per GA26005 -> GA02603 e le altre coppie legacy l'utility offre una fusione esplicita, con conferma. La transazione trasferisce riferimenti FK e codici legacy, deduplica il link alla stessa etichetta, conserva i valori ERP del nuovo articolo; differenze incompatibili o vincoli univoci interrompono tutto con rollback. I conflitti conservano audit della fusione.

Verificati 14 test locali isolati (import, API, trasferimenti, rollback e regressioni stock/pausa), oltre alla sintassi JavaScript. Nessun import o merge eseguito sui dati di produzione durante lo sviluppo; nessuna migrazione aggiunta. Dopo il deploy usare l'import ordinario e l'utility conflitti per la fusione confermata.
