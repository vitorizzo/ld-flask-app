# Stampa Etichette

## Accesso e uso

Developer -> Stampa etichette - bozza, URL `/developer/etichette`, accesso solo dev. La schermata mostra **Stampa Etichette** e **Prepara le etichette e le invia alla stampante.**

1. Cerca per nome, codice o barcode: ricerca attiva con debounce, Invio e lettore USB. Il pulsante Scansiona riusa ZXing/scanner condiviso; se la libreria non e' disponibile restano digitazione e lettore. X pulisce la ricerca e ripristina il focus senza cancellare l'editor. Dopo selezione i risultati spariscono; richieste in corso e risposte obsolete non li fanno ricomparire.
2. Compila le quattro righe, prezzo, copie e layout. Il prezzo iniziale e' prezzo_3 corrente dell'articolo selezionato, anche quando si riusa una scheda salvata; zero e' valido, assenza lascia il campo vuoto. L'archivio nel DB permette di proporre altre etichette senza collegamenti automatici. Salva etichetta e aggiungi alla lista conserva una scheda famiglia e una voce privata con snapshot.
3. Nella propria lista si possono aggiornare le copie, rimuovere una voce oppure premere Stampa per inviare lo snapshot alla Brother via IPP. La lista rimane disponibile dopo l'invio; rimuovere la voce dopo il riscontro fisico. Il taglio resta manuale.

## Indipendenza da Excel e P-touch

La funzione corrente non usa file XLS, LBX, cartelle NAS o P-touch Editor. Rimossi export e download, le relative route e il generatore BIFF8; xlwt non e' piu' una dipendenza runtime. Le vecchie URL `/export/<layout>.xls` e `/template/<layout>.lbx` restituiscono 404.

Archivio etichette, schede, collegamenti articoli, aziende e parole chiave restano nel DB. `config/label_seed.json`, migrazione iniziale e documenti sorgente conservano la provenienza del DB iniziale; non vengono letti a ogni stampa. Nessun dato storico cancellato e nessuna nuova migrazione per questo passaggio.

## Dati e concorrenza

- ProductLabel: scheda condivisa per famiglia. La famiglia rimuove solo un suffisso finale -NN; ProductLabelArticle collega esplicitamente l'articolo selezionato.
- LabelPrintItem: lista privata per utente, con snapshot di testi/prezzo/layout/copie. Modifiche successive alla scheda non riscrivono le voci gia' preparate. Copie intere 1-999, massimo 50.000 in lista.
- Salvataggi, modifica/rimozione e stampa richiedono la revisione corrente. `POST /api/queue/<id>/print` verifica proprietario e revisione, poi incrementa/committa la revisione prima dell'effetto esterno. Un replay con la stessa revisione restituisce 409 senza inviare un altro job. La voce rimane in lista anche dopo errore.
- Nessun retry automatico di stampa. In caso di timeout o risposta illeggibile l'esito resta non verificato: controllare la stampante prima di un nuovo invio. L'accettazione IPP non certifica l'uscita fisica.

## Layout e trasporto

Renderer `tools/product_label_raster.py`: PNG a 320 dpi, pagina 70 x 25,4 mm, grafica scalata al 95% e centrata; raster ruotato per la Brother VC-500W. Prezzo con punto per migliaia, virgola per decimali e due cifre.

Standard: fondo bianco, righe 1-3 nere, aree prezzo/formato rosse con bordi neri. Catalogo: fondo nero, righe 1-3 bianche e bordi delle aree rosse bianchi. Riga 4 verticale ruotata di 180 gradi rispetto alla prima versione. Anteprima coerente con i due layout; i font disponibili sul terminale possono differire da quelli server.

Font richiesti dai modelli originari: Gill Sans Ultra Bold Condensed, Berlin Sans FB Demi e Rockwell Extra Bold. Se mancanti, fallback DejaVu; gill include DejaVu Sans Bold perche' sul server il Condensed non e' installato. Verificati 12 accenti italiani sulle tre famiglie; evitato il fallback Aileron di Pillow che sul server mostrava quadratini.

`tools/label_ipp.py` esegue un Print-Job senza lp o CUPS locale. Host/coda da LABEL_PRINTER_HOST e LABEL_PRINTER_QUEUE, default 192.168.1.125:631 e print. Un nome semplice viene risolto come /printers/print; risorse esplicite /ipp/print o /printers/print sono mantenute. Verifica read-only sul server: /print inesistente, gli altri due percorsi accettati; URI pubblicizzata ipp://192.168.1.125:631/ipp/print. Nessun redirect o retry automatico; controllati HTTP, IPP, request-id e stato job immediato.

Prezzi rapidi continua a usare lo stesso renderer/trasporto, con la propria modale e autorizzazione staff/agenti. Log product_labels dedicato e aggregato main; pagina/API no-store e gia' escluse dal service worker.

## Attivazione e verifiche

Aggiornare codice e riavviare web. Nessuna nuova migrazione o dipendenza; la precedente zh6c7d8e9f0a va applicata se manca l'aggiornamento del menu Developer.

Ultima verifica: 25 test Python etichette/IPP/raster, suite Node Developer e modale rapida, sintassi Python/Jinja e diff check. Coperti ricerca/stale/clear, scanner setup/cleanup, anteprima, lista privata, snapshot/copie, revisioni/replay e errori, download legacy rimossi e seed idempotente. Scanner su dispositivo, QA visiva e stampa fisica da verificare dopo attivazione; nessun job reale inviato in questo intervento.

Ultima prova fisica esplicitamente richiesta in precedenza: una copia Catalogo di prova, IPP job 21 accettato, stato immediato 5. Il successivo fix font e' stato verificato con raster sul server, senza invii aggiuntivi.
