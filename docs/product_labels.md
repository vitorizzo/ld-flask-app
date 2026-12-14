# Stampa Etichette

## Scansione con scelta annata (2026-12-14)

- La ricerca articoli condivisa con Prezzi rapidi espande il barcode alle annate
  della famiglia, come Informazioni articoli. Si sceglie esplicitamente la riga
  col codice/descrizione desiderati prima di caricare l'editor; prezzo3 e codice
  restano quelli dell'articolo selezionato. Nessuna stampa o selezione automatica.
- Messaggio Barcode riconosciuto: scegli l'annata/prodotto. Altre annate/risultati
  e Risultati precedenti consentono di consultare tutte le pagine da 20 righe.
  Camera, lettore e digitazione usano lo stesso percorso di ricerca.
- Anche lo scanner nell'archivio recupera etichette collegate a un'altra annata
  della famiglia. L'archivio conserva il prezzo dell'articolo gia' scelto, come prima.
- tools/article_barcodes.py risolve tutte le associazioni con precedenza id_art;
  nessuna modifica a dati o schema. Asset JS labels-vintages1/prices-vintages1.


## Accesso e uso

Strumenti -> Stampa etichette, URL `/developer/etichette`, accesso staff e ruoli superiori. La schermata mostra **Stampa Etichette** e **Prepara le etichette e le invia alla stampante.**

1. Cerca per nome, codice o barcode: ricerca attiva con debounce, Invio e lettore USB. Il pulsante Scansiona riusa ZXing/scanner condiviso; se la libreria non e' disponibile restano digitazione e lettore. X pulisce la ricerca e ripristina il focus senza cancellare l'editor. Dopo selezione i risultati spariscono; richieste in corso e risposte obsolete non li fanno ricomparire.
2. Compila le quattro righe, prezzo3 suggerito, copie e layout. Archivio etichette ha ricerca dinamica, lettore/scanner barcode e X; selezionando una proposta copia solo le quattro righe e mantiene il prezzo3 suggerito dell'articolo. I risultati si nascondono e le risposte obsolete vengono scartate. Il barcode trova schede gia' collegate agli articoli; le vecchie etichette prive di collegamento restano ricercabili per testo.
3. Premi **Stampa etichetta**: la scheda viene salvata e lo snapshot entra nella coda privata. Con pagina aperta/visibile la coda procede e si aggiorna automaticamente: etichetta, copie, In coda / In stampa / Errore. Una voce scompare solo dopo completamento IPP confermato senza errori. Il taglio resta manuale.

## Indipendenza da Excel e P-touch

La funzione corrente non usa file XLS, LBX, cartelle NAS o P-touch Editor. Rimossi export e download, le relative route e il generatore BIFF8; xlwt non e' piu' una dipendenza runtime. Le vecchie URL `/export/<layout>.xls` e `/template/<layout>.lbx` restituiscono 404.

Archivio etichette, schede, collegamenti articoli, aziende e parole chiave restano nel DB. `config/label_seed.json`, migrazione iniziale e documenti sorgente conservano la provenienza del DB iniziale; non vengono letti a ogni stampa. Nessun dato storico cancellato e nessuna nuova migrazione per questo passaggio.

## Dati e concorrenza

- ProductLabel: scheda condivisa per famiglia. La famiglia rimuove solo un suffisso finale -NN; ProductLabelArticle collega esplicitamente l'articolo selezionato.
- LabelPrintItem: snapshot privato testi/prezzo/layout/copie, status, job_id, printer_host, printer_queue, printer_state, error e submitted_at. Copie 1-999 e limite totale 50.000. Le schede condivise non vengono eliminate al completamento.
- Revisione obbligatoria e claim persistente prima di Print-Job. POST /api/queue/process interroga i job gia' inviati e avvia il prossimo queued; operazioni concorrenti coordinate con lock DB, proprietario verificato. Nessun reinvio automatico dopo errore. Job attivi non modificabili/rimuovibili. Recupero con Riprova solo dopo conferma esplicita e quando non esiste un job ancora potenzialmente attivo.
- Nessun retry automatico di stampa. In caso di timeout o risposta illeggibile l'esito resta non verificato: controllare la stampante prima di un nuovo invio. L'accettazione IPP non certifica l'uscita fisica.

## Layout e trasporto

Renderer `tools/product_label_raster.py`: PNG a 320 dpi, pagina 70 x 25,4 mm, grafica scalata al 95% e centrata; raster ruotato per la Brother VC-500W. Prezzo con punto per migliaia, virgola per decimali e due cifre.

Standard: fondo bianco, righe 1-3 nere, aree prezzo/formato rosse con bordi neri. Catalogo: fondo nero, righe 1-3 bianche e bordi delle aree rosse bianchi. Riga 4 verticale ruotata di 180 gradi rispetto alla prima versione. Anteprima coerente con i due layout; i font disponibili sul terminale possono differire da quelli server.

Font richiesti dai modelli originari: Gill Sans Ultra Bold Condensed, Berlin Sans FB Demi e Rockwell Extra Bold. Se mancanti, fallback DejaVu; gill include DejaVu Sans Bold perche' sul server il Condensed non e' installato. Verificati 12 accenti italiani sulle tre famiglie; evitato il fallback Aileron di Pillow che sul server mostrava quadratini.

`tools/label_ipp.py` esegue un Print-Job senza lp o CUPS locale. Host/coda da LABEL_PRINTER_HOST e LABEL_PRINTER_QUEUE, default 192.168.1.125:631 e print. Un nome semplice viene risolto come /printers/print; risorse esplicite /ipp/print o /printers/print sono mantenute. Verifica read-only sul server: /print inesistente, gli altri due percorsi accettati; URI pubblicizzata ipp://192.168.1.125:631/ipp/print. Nessun redirect o retry automatico; controllati HTTP, IPP, request-id e stato job immediato.

Prezzi rapidi continua a usare lo stesso renderer/trasporto, con la propria modale e autorizzazione staff/agenti. Log product_labels dedicato e aggregato main; pagina/API no-store e gia' escluse dal service worker.

## Attivazione e verifiche

Aggiornare codice, eseguire flask --app app db upgrade fino a zk9f0a1b2c3d e riavviare web. La migrazione mantiene le vecchie voci in Errore con richiesta di verifica: non vengono ristampate automaticamente. Nessun nuovo worker necessario; polling e avvio dei queued mentre la pagina e' visibile. I lavori gia' accettati dalla stampante proseguono anche chiudendo la pagina e vengono ricontrollati alla riapertura.

Ultima verifica: 33 test Python etichette/IPP/raster, suite Node Developer/modale rapida, sintassi/Jinja/head unica e diff check. Coperti archivio barcode/copia senza prezzo, scanner/clear/stale, stati, completamento reale, errori/replay/privacy e migrazione legacy/create_all/idempotenza/downgrade. Nessun job reale inviato in questo intervento; QA dispositivo e stampa reale da completare.

Ultima prova fisica esplicitamente richiesta in precedenza: una copia Catalogo di prova, IPP job 21 accettato, stato immediato 5. Il successivo fix font e' stato verificato con raster sul server, senza invii aggiuntivi.


## Esiti della coda

Get-Job-Attributes distingue pending/held (In coda), processing/stopped (In stampa), canceled/aborted e completamento con errori (Errore). Stato 9 senza job-completed-with-errors elimina la sola voce di coda. Timeout, job non trovato o risposta illeggibile preservano la voce: non si presume il successo e non si reinvia automaticamente. Se il processo si interrompe prima di salvare l'ID del job, dopo 90 secondi la voce diventa Errore e richiede controllo della stampante.

Il server puo' eliminare dalla propria cronologia i job vecchi: alla riapertura una voce non piu' verificabile resta Errore. Verifica read-only sul vecchio job 21: Job #21 does not exist, correttamente trattato come esito incerto. Nessuna nuova stampa prodotta dalla verifica.


## Navigazione aggiornata (2026-12-07)

Stampa etichette e' nel menu Strumenti, senza suffisso bozza; collegamento rimosso dalla Dashboard Developer. L'URL /developer/etichette e le autorizzazioni backend dev restano invariati. La migrazione zj8e9f0a1b2c modifica la navigazione, senza promuovere automaticamente l'accesso ad altri ruoli.

La nuova categoria Bacheche contiene Bacheca Ordini Fornitori, Bacheca Pacchi Aziendali e Bacheca Ordini Clienti. La gestione Ordini fornitori resta separatamente in Strumenti: e' stata spostata la voce Bacheca fornitori, come chiarito dall'utente. Applicare flask --app app db upgrade e riavviare web dopo l'aggiornamento codice.


## Accesso staff al rilascio (2026-12-07)

La funzione operativa in Strumenti e' accessibile a tutto lo staff e ruoli superiori, tramite soglia staff live e normali criteri configurabili. Questo aggiornamento sostituisce la precedente conservazione del vincolo dev durante lo spostamento menu. Pagina e tutte le API etichette sono allineate; la ricerca usa /search/prezzi-rapidi/dati, non la prova Developer. L'URL storico /developer/etichette resta compatibile, senza imporre un ruolo Developer.

Migrazione zk9f0a1b2c3d: voce menu con weight e minimum_role_id del ruolo staff, eventuali policy product_labels allineate. Non occorre modificare manualmente il peso del menu. Prezzi rapidi operativo e' gia' accessibile a staff/agenti; la vecchia prova resta separata in Developer. Aggiornare codice, flask --app app db upgrade e riavvio web. Verifiche: 47 test Python e suite Node, inclusi accessi staff/office/dev, soglie live e esclusione utenti sotto staff.


## Layout automatico da aziende e parole chiave (2026-12-07)

In Automatico, Catalogo viene selezionato quando una delle righe 1-3 contiene il nome di un'azienda attiva oppure una parola chiave attiva, tenendo conto dello stato dell'azienda associata. Maiuscole/minuscole e accenti sono normalizzati; match duplicati vengono mostrati una sola volta. Senza match si usa Standard. Riga4 non interviene nella classificazione.

L'anteprima viene aggiornata automaticamente dopo scelta articolo, copia dall'archivio, modifica testi, modifica catalogo e ritorno alla pagina. Debounce e cancellazione richieste impediscono a risposte obsolete di ripristinare il layout precedente. Prezzo e copie non azzerano la classificazione; una selezione esplicita Standard/Catalogo prevale su Automatico. Verifica layout resta disponibile per riprovare dopo un errore.

Il server riclassifica prima di creare il job di coda e restituisce sia layout effettivo sia automatic_layout; l'anteprima resta coerente anche se l'operatore ha forzato un layout. Le voci gia' in coda conservano il proprio snapshot. Verifiche: 49 test Python e suite Node; nessuna stampa fisica inviata. Aggiornare codice e riavviare web, nessuna migrazione.


## Azioni aziende e parole chiave (2026-12-07)

Ogni riga presenta tre icone: Modifica, Disattiva (Riattiva se non attiva), Elimina. Le icone hanno descrizioni accessibili e tooltip. Modifica carica il form con il record selezionato: Salva modifiche aggiorna lo stesso ID e Annulla modifica torna alla creazione. Rinominare una keyword aggiorna anche la chiave normalizzata; il suo collegamento azienda puo' essere cambiato o rimosso. Modificare un record disattivato non lo riattiva.

Elimina chiede conferma. L'eliminazione di un'azienda elimina anche tutte le parole chiave associate, dopo conferma esplicita. Le parole chiave possono essere eliminate direttamente. Catalogo/anteprima automatici si aggiornano, mentre le etichette gia' preparate in coda conservano i propri snapshot. PATCH e DELETE usano le autorizzazioni staff esistenti. Verifiche: 51 test Python e suite Node, nessuna migrazione. Cache CSS/JS labels-catalog3, aggiornare codice e riavviare web.


## Cascata sulle parole chiave associate (2026-12-07)

Disattiva azienda disattiva anche tutte le keyword associate. Elimina azienda elimina anche le keyword associate, attive o inattive, nella stessa transazione; la conferma mostra il numero di parole coinvolte. Non occorre piu' rimuovere manualmente le associazioni. Questa istruzione utente sostituisce il precedente blocco di eliminazione con riferimenti.

Keyword autonome o associate ad altre aziende restano invariate, come gli snapshot delle etichette gia' preparate. Un errore al commit annulla l'intera operazione, incluse le modifiche alle keyword. L'editor di una keyword eliminata insieme all'azienda viene ripulito. Riattivare un'azienda non riattiva implicitamente le keyword spente: resta disponibile la loro azione Riattiva.

Verificati 53 test Python e suite Node, inclusi rollback ed eliminazione confermata con conteggio. Aggiornare codice e riavviare web, nessuna migrazione. Cache labels-catalog4.
