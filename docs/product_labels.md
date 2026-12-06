# Etichette — prima bozza Developer

## Attivazione

La correzione contrasto Prezzi rapidi è isolata nel commit **99cabe4**, già pushato prima di questa bozza e priva di migrazioni.

La bozza etichette si trova in **Developer → Etichette — bozza**, URL `/developer/etichette`, anche dalla Dashboard Developer. Accesso pagina/API/export solo dev, senza override delle policy. Prima dell'uso installare i requisiti aggiornati (`xlwt==1.3.0`), applicare `flask --app app db upgrade` fino a `zg5b6c7d8e9f` e riavviare il web. Non è stato eseguito alcun deploy, upgrade del DB operativo o invio a stampante.

## Fonti effettivamente lette

- `docs/transport/Etichette da stampare.xlsm`: Foglio1 con 1.710 record e campi riga_1/riga_2/riga_3/riga_4/prezzo, data, layout, check e duplicato. Nessun codice articolo. Catalogo!A5:A124 contiene 120 parole chiave, con marchi e nomi di prodotto mescolati. Gli accenti sono integri: i simboli anomali della prima lettura erano dovuti alla codifica del terminale.
- Formula layout: cerca le parole del Catalogo nelle righe 1, 2 e 3, con ricerca di sottostringa non sensibile alle maiuscole. La bozza usa la stessa semantica, normalizzando anche gli accenti, e mostra le parole che hanno determinato il risultato. Riga 4 non viene usata per classificare.
- `Layout_Catalogo.xls` e `Layout_Normale.xls` sono BIFF8/OLE, foglio Foglio1, intestazioni esatte `riga_1`, `riga_2`, `riga_3`, `riga_4`, `prezzo`, `Data_inserimento`, `Check`. Prezzo numerico, formato valuta euro a due decimali. I campioni hanno rispettivamente 331 e 1.363 righe dati; non coincidono con l'intero archivio aggiornato dell'XLSM.

Nessun file originale è stato modificato. `config/label_seed.json` conserva le righe storiche (provenienza source_row) e le 120 parole, estratte dai valori salvati dell'XLSM. Non include macro e formule da eseguire. Le copie di stampa non sono ricavate dall'Excel: le sceglie l'operatore.

## Dati e collegamento articoli

- `ProductLabel`: codice famiglia univoco, quattro righe, prezzo manuale Decimal(12,4), revisione e timestamp. `ProductLabelArticle` collega esplicitamente l'articolo selezionato al record etichetta via FK.
- La famiglia rimuove **solo un suffisso finale -NN**, per esempio `CF123-19` e `CF123-24` → `CF123`. Non rimuove parti interne, suffissi testuali o quattro cifre. La validità di questa regola sui codici reali va confermata con l'utente: non deduce che ogni suffisso numerico sia certamente un'annata.
- Se esiste già la famiglia, propone tutti i dati e permette l'aggiornamento prima dell'aggiunta alla lista. La modifica incrementa revision; un salvataggio su revisione vecchia restituisce 409, senza creare una voce di coda. Creazioni contemporanee della famiglia sono protette dall'univocità DB.
- Se non esiste, propone descrizione/descrizione aggiuntiva dell'articolo come testi da sistemare e il prezzo3 attuale con fallback legacy. Non inventa annata/formato/marchio e non calcola un listino3 dal prezzo1. Se il prezzo è assente, l'input rimane vuoto ed è obbligatorio compilarlo prima di aggiungere la voce.
- `LabelArchive`: 1.710 righe storiche consultabili tramite ricerca attiva e applicazione esplicita al prodotto scelto. Nessun abbinamento automatico per somiglianza: nel file mancano codici articolo. I due prezzi mancanti restano null, non diventano zero. I testi sono consultabili senza alterare gli originali.

## Catalogo LD

`LabelCatalogCompany` gestisce le aziende effettive; `LabelCatalogKeyword` ha testo, chiave normalizzata univoca, azienda opzionale e stato attivo. Le 120 parole iniziali sono attive e senza azienda associata. Non vengono trasformati automaticamente nomi di prodotto in aziende inventate.

L'interfaccia consente aggiunta aziende, aggiunta/modifica/associazione di parole, disattivazione e riattivazione di entrambi. Disattivare un'azienda esclude le relative parole dalla classificazione futura. Le parole senza azienda continuano a classificare autonomamente. Possibile forzatura Standard/Catalogo per la singola voce, utile per verificare i falsi positivi delle sottostringhe già usate nell'Excel.

## Lista ed esportazione

`LabelPrintItem` è una lista persistente **per utente**, con codice articolo, ID etichetta, snapshot delle quattro righe/prezzo/layout, copie, revisione e timestamp. I dati già in lista non cambiano quando vengono aggiornati template o catalogo. Copie intere 1–999 per voce; limite 50.000 copie complessive ed esportate. Aggiornamento copie e rimozione usano revisione e verificano l'utente proprietario.

Due export separati: `/export/catalogo.xls` e `/export/normale.xls`, con i nomi dei file originali. Ogni copia viene espansa in una riga, senza una colonna quantità non presente nei tracciati. Scrittura di XLS BIFF8 reale con xlwt, nessuna rinomina di CSV/XLSX. Le colonne Data_inserimento/Check rimangono vuote; le quattro righe sono stringhe letterali (anche quando iniziano per `=`), il prezzo è un numero con il formato valuta originale.

Il download **non svuota la lista e non dichiara stampata la voce**: va aperto nel programma esterno, scelto il layout corrispondente e verificata la stampa. La rimozione dalla lista è esplicita. Non ci sono integrazione diretta con la stampante, installazione automatica dei layout o una prova fisica di stampa. L'anteprima web mostra le proporzioni e i blocchi principali dei modelli, senza certificare i font locali o la stampa fisica.

## Modelli Brother P-touch forniti

I due `.lbx.zip` in `docs/transport` sono archivi ZIP contenenti i modelli nativi Brother P-touch Editor 5.4 per la stampante VC-500W. Sono stati mantenuti come `.lbx` in `config/product_label_templates` e sono scaricabili dalla schermata Developer, dietro autenticazione. Il modello Catalogo ha banda rosso scuro con testo bianco nelle righe 1-3; il modello Standard usa testo nero. Entrambi hanno riga 4 verticale a destra, prezzo grande nella fascia inferiore, nastro di 70 x 25,4 mm (198,5 x 72 pt) e campi unione `riga_1`, `riga_2`, `riga_3`, `riga_4`, `prezzo`.

I modelli mantengono la sorgente dati gia configurata: `\\NAS-GALASSIA\discorete\Etichette\XLS_Export\Layout_Catalogo.xls` e `...\Layout_Normale.xls`, foglio `Foglio1$`. Gli export dell'app usano quegli stessi nomi, foglio e intestazioni, e ripetono ogni record per il numero copie. Per usare l'unione preimpostata, salva il download `.xls` nella cartella di rete indicata; in alternativa apri il `.lbx` e collega manualmente l'export scaricato in P-touch Editor. L'anteprima web riproduce proporzioni, blocchi colore, orientamento della riga 4 e contrasto delle due varianti, ma i font locali e il driver possono modificare la resa. Non e stata certificata una stampa fisica.

## Prova raster e correzione layout

`tools/product_label_raster.py` disegna i campi su una pagina PNG a 320 dpi per la VC-500W, poi ruota il raster in coordinate IPP portrait: la prova ha mostrato che cambiare `orientation-requested` da 4 a 5 non cambia il risultato, mentre ruotare i pixel come reverse-landscape produce l'orientamento corretto. La grafica ha area superiore bianca, fascia prezzo inferiore rossa e pannello laterale riga 4 rosso. Il bordo adiacente fra prezzo e pannello è una singola linea nera da 0,5 mm. Il margine finale è 4 mm; il testo parte a 3,4 mm dal bordo iniziale, 2 mm più avanti rispetto al primo campione. I campi usano i font/dimensioni definiti nei `.lbx`: Gill Sans Ultra Bold Condensed 12 pt, Berlin Sans FB Demi 20 pt, Rockwell Extra Bold 21 pt; testo bianco con ombreggiatura nera nelle aree rosse. Il server Ubuntu non ha questi tre font: il raster IPP usa DejaVu Sans Condensed Bold / DejaVu Sans Bold / DejaVu Serif Bold come fallback; l'anteprima web usa i font richiesti se presenti sul terminale. La resa tipografica fisica va quindi rivalutata quando il font esatto è disponibile sul server.

La stampante IPP espone `finishings-supported=none`. Brother documenta il taglio manuale tramite Swipe-To-Cut per la stampa da computer; il taglio automatico e' disponibile soltanto nell'app mobile Color Label Editor. Da Prezzi rapidi gli utenti staff/agenti possono aprire la scheda, modificarla e inviare 1 o 2 copie direttamente alla Brother tramite IPP diretto; il taglio resta manuale. `LABEL_PRINTER_HOST` e `LABEL_PRINTER_QUEUE` possono sostituire i default `192.168.1.125:631` e `print`. Il flusso stampa piu' copie con un unico job: il taglio si esegue dopo l'uscita delle copie.

## Implementazione e verifiche

- Sei modelli in models.py; migrazione `zg5b6c7d8e9f_product_labels_draft.py` dopo zf4a5b6c7d8e, compatibile con tabelle create da create_all e seed idempotente. Downgrade elimina le nuove tabelle e i relativi dati: usarlo solo prima dell'uso operativo o dopo backup.
- `tools/product_labels.py`: normalizzazione, validazioni, classificazione, serializzazione ed export. `routes/product_labels.py`: accesso dev, endpoint articolo/archivio/catalogo/coda/export/template, no-store, conflitti/rollback e log dedicato product_labels/main. Blueprint registrato in app_factory.
- `templates/product_labels/index.html`, `product_labels.js/.css`: editor inline, ricerca attiva con cancellazione risposte obsolete, guardia per dati non salvati, campo disabilitato durante salvataggio/caricamento, anteprima sicura con textContent, quantità e gestione catalogo. Nessuna nuova modale.
- Service worker v34 esclude pagina/API/XLS da cache online e offline; nessuna risposta del precedente utente o ristampa di vecchi file come fallback.
- 25 test Python complessivi: 8 etichette + 17 prezzi/listini. Verificati famiglia/link/revisione, prezzi assenti/zero, rollback, accesso dev, coda privata, attivazione aziende/parole/layout, seed dopo create_all, upgrade idempotente/downgrade/upgrade fresco, export BIFF8 riletto con xlrd (header, tipi, copie, valuta e literal strings).
- Quattro suite Node: nuova UI etichette, prezzi rapidi, installazione e service worker. Verificati ricerca/stale, input mancante, guardia dirty, preview, salvataggio/copertura quantità, classificazioni obsolete, stato dopo errore e rimozione coda. AST/Jinja, singola head Alembic e diff check. Per i test XLS installare xlrd==2.0.2 oltre alla dipendenza runtime xlwt; la lettura delle fonti è stata fatta con openpyxl/xlrd.
- Non certificati: QA visiva reale Windows/Android/iPhone (Edge headless già bloccato dall'ambiente), importazione nel programma etichette e stampa fisica, corrispondenza delle famiglie su tutte le casistiche del catalogo. Primo riscontro richiesto: scelta di un prodotto con annata e un'etichetta storica, 2–3 copie per layout, import nei layout esistenti e controllo del risultato.

Aggiornamento: il renderer e l’anteprima riducono uniformemente l’intera grafica al 95% e la centrano sul nastro 70 x 25,4 mm. Il formato pagina resta invariato. Campione inviato: richiesta IPP print-8; il riscontro fisico e che la riduzione non si nota, quindi non e considerata validata.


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


## Menu Developer aggiornato (2026-12-06)

La voce e il collegamento Dashboard si chiamano ora Stampa etichette - bozza (separatore tipografico nell'interfaccia). Il menu della ricerca prezzi sperimentale viene nascosto/disattivato, e il relativo collegamento Dashboard rimosso. Prezzi rapidi dalla Home continua a funzionare.

Per aggiornare un'installazione esistente: codice aggiornato, flask --app app db upgrade fino a zh6c7d8e9f0a e riavvio web. La migrazione modifica solo i due record menu per route; non elimina funzioni, etichette o dati articoli. Verificati upgrade ripetuto e downgrade/upgrade su SQLite, menu operativo preservato, singola head e parsing Jinja. Migrazione operativa non eseguita nella sessione.
