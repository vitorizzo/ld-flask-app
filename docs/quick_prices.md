# Prezzi rapidi

## Scansione e scelta annata (2026-12-14)

- Un barcode esatto recupera tutte le annate/versioni della famiglia dell'articolo,
  con la convenzione di Informazioni articoli (codice prima del primo trattino,
  articolo base e codici base-*). Funziona da fotocamera, lettore e digitazione.
  Tutte le associazioni reali vengono considerate, con precedenza id_art sul codice
  legacy; duplicati rimossi e wildcard nei codici trattate letteralmente.
  Un barcode riconosciuto cerca solo nelle famiglie trovate.
- Il messaggio invita a scegliere annata/prodotto dai risultati: ogni riga mantiene
  prezzo/listino autorizzato. La stampa etichette si gestisce nella pagina dedicata;
  non ci sono pulsanti di stampa sulle righe. Un indicatore sticky in alto mostra
  sempre il listino effettivo del profilo (Ho.re.ca., enoteca o costo interno per i
  ruoli autorizzati), aggiornato anche dopo ogni ricerca. La paginazione rende
  disponibili famiglie con oltre 20 versioni.
- Per i ruoli con più listini autorizzati, l'indicatore in alto apre il selettore;
  la scelta aggiorna il profilo e ricarica i risultati con il prezzo del nuovo listino.
  I ruoli senza scelta multipla continuano a vedere il listino assegnato.
- Resolver condiviso in tools/article_barcodes.py con la ricerca archivio etichette;
  nessuna modifica a listini, barcode, giacenze o autorizzazioni.


## Accesso operativo da Home e dispositivo (2026-12-05)

- **Home LDApp → Prezzi rapidi** per staff e agenti. URL stabile `/search/prezzi-rapidi`, API `/search/prezzi-rapidi/dati`; stessa autorizzazione staff/agente delle funzioni di catalogo. I clienti non sono abilitati per default. Il listino rimane quello autorizzato per il profilo e non cambia aprendo un collegamento. Flask-Login conserva la destinazione nel parametro `next` quando richiede il login.
- **Aggiungi a Home o desktop**, nella pagina: download autenticato `/search/prezzi-rapidi/collegamento.url` per Windows, copia del link diretto senza parametri di sessione e istruzioni Chrome Android/Safari iPhone. Il file Windows va spostato sul desktop dall'operatore; l'app non può installare un collegamento automaticamente sul terminale.
- Manifest dedicato pubblico `/static/quick-prices-manifest.json`, nome Prezzi LD, identità/avvio `/search/prezzi-rapidi` e scope limitato alla ricerca. Il browser può installare l'accesso dedicato; il pulsante Installa appare solo se viene ricevuto `beforeinstallprompt`, altrimenti restano le istruzioni manuali. Un'installazione LDApp preesistente può impedire il prompt automatico della PWA interna: aprire il link nel browser e usare il menu di aggiunta. Su iPhone usare Safari → Condividi → Aggiungi alla schermata Home. Non viene promesso un prompt universale. Riferimenti: [Apple](https://support.apple.com/it-it/guide/iphone/iphea86e5236/ios), [manifest](https://web.dev/learn/pwa/web-app-manifest), [PWA annidate](https://web.dev/articles/building-multiple-pwas-on-the-same-domain).
- Il manifest LDApp principale conserva URL storico, id `/`, start_url `/`, scope `/`, share_target e icone; aggiunge soltanto l'azione rapida Prezzi rapidi nel menu dell'icona sui sistemi compatibili. Il nuovo blocco manifest di base.html viene sovrascritto solo dalla pagina prezzi operativa. Cache HTTP di entrambi i manifest sempre rivalidata; il manifest dedicato partecipa al calcolo di app_version.
- Servizio condiviso `tools/quick_prices.py`, logger quick_prices/main. Pagina spostata in `templates/search/quick_prices.html`; il percorso Developer mantiene il controllo dev e la vista di prova usando lo stesso servizio, senza duplicare ricerca e prezzi. Nuovo `quick_prices_install.js` per copia e prompt opzionale; service worker v33 esclude sia le route operative sia quelle Developer dalle cache, incluse le risposte offline.
- Verifiche: 17 test Python complessivi, 3 suite Node (ricerca, installazione/clipboard e cache), AST/Jinja/JSON e diff check. Coperti Home per ruoli, API staff/agenti/clienti, link Windows, destinazione dopo login, identità PWA principale invariata, manifest singolo e dedicato della pagina prezzi. QA installazione reale Windows/Android/iPhone e fotocamera resta da eseguire sui dispositivi: il precedente avvio Edge headless è bloccato dall'ambiente.
- Attivazione di questo passaggio: aggiornare il codice e riavviare il web, nessuna nuova migrazione DB. La migrazione precedente zf4a5b6c7d8e è necessaria solo per la voce del menu Developer, già introdotta. Nessun deploy o installazione sui dispositivi eseguiti da Codex.

## Prima prova Developer (stato storico)

La prima funzione sperimentale è nel menu DB **Developer → Prezzi rapidi — prova**, anche dalla Dashboard Developer. URL: `/developer/prezzi-rapidi`. Questi percorsi restano riservati alla soglia `dev`, senza override delle policy configurabili; gli operatori usano ora il percorso operativo sopra.

Ricerca attiva con debounce 220 ms per descrizione, descrizione aggiuntiva, codice e barcode esatto. Catalogo completo anche senza giacenza; nessun caricamento iniziale del catalogo. Risultati da 20, query limitata a 21 righe per stabilire se esiste una pagina successiva, senza conteggio globale né query immagini/giacenze per ogni articolo. Il barcode restituisce tutte le associazioni dirette, privilegiando `id_art` e usando `cod_art` per le righe legacy senza ID. Non espande automaticamente la famiglia di varianti come il vecchio flusso di apertura scheda.

Il listino viene autorizzato una sola volta per richiesta tramite `visible_product_price`; `product_price_value` legge il relativo valore senza ripetere query sui ruoli per ogni risultato. La funzione centrale mantiene i comportamenti precedenti: prezzo 3 con fallback legacy, zero distinto da prezzo mancante, IVA e formato euro applicativi. Nessuna modifica del listino del profilo o dei prezzi. Nessun costo/listino aggiuntivo viene inviato oltre a quello selezionato. Nessuna quantità/formato commerciale viene inventata: si espone la descrizione aggiuntiva importata.

UI responsive nel layout e tema comuni, input pronto, ricerca con Invio/lettore USB, svuotamento, paginazione, messaggi di stato ed errori con retry. Risposte obsolete e richieste annullate non possono ripristinare prezzi precedenti. Testi prodotto inseriti con `textContent`. Fotocamera tramite il modulo scanner ZXing già in uso; nessun nuovo scanner condiviso o modifica delle altre pagine. Se la libreria non carica, la digitazione e il lettore restano disponibili. La fotocamera viene arrestata all'uscita o quando la pagina viene nascosta.

GET `/developer/prezzi-rapidi/dati?q=...&page=...`: risposte `no-store`; service worker v32 esclude pagina e API anche dal fallback offline. Il prezzo aggiornato richiede connessione. Manifest, identità PWA e distribuzione dei collegamenti agli operatori rimangono un passaggio successivo alla valutazione della prova.

Attivazione: aggiornare il codice, eseguire `flask --app app db upgrade` fino a `zf4a5b6c7d8e` e riavviare il web. La migrazione aggiunge soltanto la voce al menu Developer tramite il ruolo DB, è idempotente e non modifica i prezzi. Nessun deploy o upgrade del DB operativo eseguito da Codex.

Verifiche: 7 test Python dedicati più 5 regressioni listini, suite Node ricerca e service worker, sintassi e parsing template. Il tentativo di QA visiva con template/base/CSS/JS reali a 320/430/1440 px è rimasto bloccato dall'avvio di Edge headless (GPU process unusable); nessun risultato visivo certificato. Da verificare sui terminali reali: resa Windows/Android/iPhone, permessi/selezione fotocamera, lettura barcode e tempi di risposta sul catalogo operativo.


## Stampa etichette dalla ricerca
- Ogni risultato della pagina operativa ha Stampa Etichetta. La modale recupera le righe salvate per famiglia articolo; se non trova una scheda, lascia vuote le righe per la compilazione. Il modello predefinito usa le parole chiave del catalogo, ma l'operatore puo scegliere Standard o Catalogo.
- Il submit aggiorna la scheda condivisa, associa l'articolo selezionato e invia 1 o 2 copie alla Brother tramite IPP diretto. I campi sono validati prima del salvataggio; se la stampante rifiuta il job, l'etichetta rimane comunque salvata e la modale mostra l'errore.
- Accesso con la stessa policy staff/agenti dei Prezzi rapidi. La stampa usa LABEL_PRINTER_HOST e LABEL_PRINTER_QUEUE; il taglio resta manuale.


## Correzione apertura modale (2026-12-06)

Il click dei risultati usa ora showLabel nello scope condiviso con l?inizializzazione Bootstrap: la precedente dichiarazione interna al blocco provocava ReferenceError prima dell?apertura. Asset aggiornato a prices-label-click1. Il test tests/test_quick_price_label_modal.mjs verifica click, caricamento campi/anteprima, stato conferma, chiusura, riapertura ed errore API senza inviare stampe reali. Nessuna migrazione; aggiornare codice e riavviare web.


## Aggiornamento layout 2026-12-06

Modale rapida: form flex restringibile, corpo scorrevole e footer visibile. Prezzo nelle anteprime con punto delle migliaia, virgola decimale e due cifre (EUR 1.234,56), coerente con il raster. Il submit rapido normalizza anche input italiano con migliaia. Riga 4 inclinata di 10 gradi in senso orario rispetto alla verticale: solo testo, pannello invariato, contenimento nel raster. Cache asset aggiornate. Test Node modale/etichette/ricerca e due test Python raster passati; prova touch e stampa fisica ancora da eseguire. Nessuna migrazione.


Correzione utente 2026-12-06: la riga 4 va ruotata di 180 gradi rispetto alla verticale originale. Questa indicazione sostituisce i 10 gradi descritti sopra: testo verticale capovolto, senza inclinazione, in anteprima e raster. Cache CSS labels9.


## Invio IPP diretto e recupero errori (2026-12-06)

La stampa rapida usa tools/label_ipp.py e non richiede piu' il comando lp, CUPS locale o file temporanei. Mantiene LABEL_PRINTER_HOST (default 192.168.1.125:631) e LABEL_PRINTER_QUEUE (nome coda print, risolto come /printers/print). Esegue un solo Print-Job con PNG e copie, senza retry automatici o redirect. Il client verifica status IPP, request-id e job-state immediato, oltre allo status HTTP. Un timeout o risposta illeggibile ha esito non verificato: controllare la stampante prima di un nuovo invio. Accettazione IPP non certifica l'uscita fisica.

Gli errori della modale sono alert rosso scuro su fondo rosa chiaro, indipendenti dal tema. Ricarica scheda e' abilitato e rilegge soltanto i dati/revisione; serve poi una conferma Stampa separata. Questo vale per errore dopo salvataggio, conflitto e risposta persa. Il messaggio API non dichiara che la stampa non sia partita in caso di esito incerto.

Verifica isolata: sette test trasporto IPP e due raster; suite Node click/riepilogo/errore/ricarica/revisione/reinvio e ricerca. Nessun job reale inviato nella sessione. Nessuna migrazione o nuova dipendenza. Aggiornare codice e riavviare web; verificare raggiungibilita' della stampante dal server applicativo e stampa fisica.

Riferimenti protocollo: [RFC 8010](https://www.rfc-editor.org/rfc/rfc8010) e [RFC 8011](https://www.rfc-editor.org/rfc/rfc8011).


### Correzione percorso IPP verificata (2026-12-06)

Le richieste Get-Printer-Attributes dal server operativo hanno verificato che /print restituisce IPP client-error-not-found (0x0406); /printers/print e /ipp/print rispondono con successo. La URI dichiarata dalla stampante e' ipp://192.168.1.125:631/ipp/print. Nessun lavoro di stampa inviato durante la diagnosi.

Un LABEL_PRINTER_QUEUE semplice, come print, indica una destinazione CUPS e viene risolto in /printers/print. Un percorso esplicito, come /ipp/print, ipp/print o /printers/print, viene preservato. I default esistenti continuano a funzionare senza modifiche alla configurazione. Il precedente percorso /print era errato. Aggiornare codice e riavviare web; poi Ricarica scheda e Stampa. Test: nove trasporto IPP, due raster e suite Node modale passati; uscita fisica da verificare.


## Prezzo articolo e Catalogo nero (2026-12-06)

All'apertura della modale rapida, il prezzo proposto e' sempre prezzo_3 dell'articolo selezionato, anche se la famiglia ha un prezzo etichetta salvato diverso. Zero resta valido; prezzo3 mancante lascia il campo vuoto. Non viene usato il prezzo legacy e non vengono scritti dati prima del submit. Testi salvati e revisione restano disponibili.

Il Catalogo ora ha sfondo interamente nero, righe 1/2/3 bianche senza riquadri rossi e bordi bianchi sulle aree rosse prezzo/formato. Anteprima e raster coerenti, Standard invariato, riga4 ancora verticale ruotata di 180 gradi. Cache CSS labels10.

Prova esplicitamente richiesta: una sola copia PROVA CATALOGO / LDAPP / TEST STAMPA / 75 cl, prezzo dimostrativo EUR 1.234,56, inviata dal server con sorgenti locali in memoria senza deploy o modifiche DB. Accettata come IPP job 21; stato immediato 5 (elaborazione). Verifica visiva fisica affidata al riscontro utente. Tredici test Python e suite Node modale/Developer passati, raster locale ispezionato. Attivazione app con aggiornamento codice e riavvio web, nessuna migrazione.


## Correzione accenti nel raster (2026-12-06)

La verifica reale del server ha trovato DejaVuSans-Bold.ttf e DejaVuSerif-Bold.ttf, ma non DejaVuSansCondensed-Bold.ttf. Le righe 1/2/3 usavano quindi il font Aileron Regular incorporato in Pillow, che mostrava quadratini al posto degli accenti italiani. Il testo letto dal DB era corretto: nessuna conversione dei dati richiesta.

Aggiunto DejaVu Sans Bold come fallback della famiglia gill prima del font incorporato. Confermati i glifi di 12 lettere accentate minuscole/maiuscole per le tre famiglie, sia nei test locali sia nel renderer corretto eseguito in memoria sul server. Anteprima server prima/dopo ispezionata: accenti leggibili. Quattordici test Python raster/IPP passati. Nessuna installazione font, nuova dipendenza, migrazione, modifica dati o ulteriore stampa fisica. Aggiornare codice e riavviare web; riscontro fisico da completare.


## Schermata Developer nativa (2026-12-06)

Stampa Etichette nel Developer ora stampa direttamente dalla lista privata tramite gli stessi renderer e trasporto IPP dei Prezzi rapidi. Rimossi export XLS/download LBX e dipendenza xlwt; archivio e catalogo DB conservati. Ricerca/scanner e selezione senza lista residua nella schermata Developer. Nessuna modifica alle route o alla modale di Prezzi rapidi. Dettagli aggiornati in docs/product_labels.md.
