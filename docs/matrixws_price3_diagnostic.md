# Diagnosi listino 3 MatrixWS — 2026-12-05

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
