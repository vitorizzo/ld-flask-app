# Ordini festività

La bacheca `/holiday-orders/board` gestisce più ordini distinti per lo stesso cliente. Ogni scheda usa il titolo dell'ordine come intestazione e il cliente come sottotitolo. Il cliente viene cercato nella Rubrica e collegato tramite `customer_id`; il recapito resta un campo della scheda.

## Scheda operativa e dati generali

La scheda si apre sull'elenco dei pacchi ordinati, con quantità, composizione, budget e preparate. In caso di variazioni vengono mostrate anche le quantità già preparate con versioni precedenti, senza confonderle con le composizioni residue. Lavorazione, disponibilità e consegne restano accessibili dalla scheda operativa.

«Modifica scheda» apre una modale dedicata a titolo, cliente, recapito, festività, riferimento, note, testo ordine e destinazioni. Il campo cliente cerca attivamente per nome, codice, partita IVA o codice fiscale tramite la ricerca compatta della Rubrica; scegliere un risultato per collegarlo. Il titolo non viene sostituito scegliendo il cliente. La selezione di un cliente inattivo o di un fornitore viene rifiutata dal backend; un collegamento preesistente resta consultabile anche dopo una disattivazione.

Ogni riga dei pacchi ordinati ha «Modifica quantità»: scegliere Aggiungi o Togli pacchi, indicare un numero intero e confermare. La modale mostra prima il nuovo totale del tipo scelto e dell'ordine. La conferma aggiorna l'ordine direttamente, con una nuova versione conservata nello storico: per un ordine già approvato viene registrata una variazione approvata; per un prototipo o una proposta in definizione resta una versione in bozza.

I pacchi equivalenti (nome, contenuto e budget) vengono raggruppati in un'unica riga, anche se parte è stata preparata con una versione precedente. La modifica riguarda quel tipo e conserva i pacchi già preparati, le sostituzioni utilizzate e il budget specifico del tipo storico. Si possono aggiungere altri pacchi anche di un tipo presente solo tra quelli già preparati; non si possono togliere confezioni già preparate. È possibile azzerare un tipo se ne restano altri nell'ordine; per annullare tutto usare la colonna Annullati.

La riduzione non può portare il totale sotto le quantità assegnate alle destinazioni: prima ridurre le assegnazioni nella Modifica scheda. Le aggiunte restano da destinare. Il fabbisogno e il badge delle mancanze vengono ricalcolati: i pezzi aggiuntivi vanno verificati, le eccedenze sulle riduzioni vengono rilasciate nella contabilità dell'ordine con storico.

I nomi cliente delle vecchie schede restano conservati fino alla selezione esplicita di un'anagrafica: la migrazione non abbina nomi potenzialmente omonimi. Una scheda ancora embrionale può restare senza cliente. Se si digita un nuovo nome, va selezionato un risultato prima di salvare.

«Prototipi» e «Storico proposte» aprono viste separate; da lì si crea o copia una versione in una modale di composizione. Una sola modale è aperta alla volta. Alla chiusura si ritorna alla vista precedente; modifiche non salvate vengono segnalate prima di scartarle. «Salva sezioni» nella scheda operativa salva soltanto le sezioni, mentre i dati generali si salvano con «Salva scheda» nella relativa modale.

## Prototipi e proposte

1. Creare e salvare la scheda ordine.
2. Aprire «Prototipi» e «Nuovo prototipo», oppure «Storico proposte» e «Nuova proposta». Indicare il numero totale delle confezioni e il budget per confezione, per esempio 50 confezioni da 70 euro.
3. Definire una o più composizioni: nome, numero di confezioni, prodotti e quantità per singola confezione. Codice prodotto facoltativo; descrizione obbligatoria per le righe inserite.
4. Salvare la versione. «Crea nuova versione da questa» consente di cambiare numero, budget e prodotti mantenendo lo storico.
5. Quando il cliente approva una proposta, aprirla nello «Storico proposte» e usare «Registra approvazione cliente». Il prototipo non è approvabile: deve diventare una proposta. L'operatore registra l'approvazione ricevuta; non viene inviato un messaggio al cliente.

Le versioni salvate non vengono riscritte. L'approvazione sostituisce la precedente versione approvata e supera le altre bozze; solo la proposta approvata alimenta la preparazione e il fabbisogno.

## Mancanze e variazioni

Da un ordine approvato si crea una variazione. Le composizioni della nuova versione coprono soltanto le confezioni non ancora preparate. Il numero totale indicato resta quello dell'ordine, comprese le confezioni già preparate.

Esempio: 50 ordinate, 30 preparate e 10 consegnate. Una variazione può dividere le 20 residue in 10 confezioni originali e 10 con un prodotto sostitutivo. I prodotti utilizzati nelle prime 30 restano nel fabbisogno storico. Dopo l'approvazione, il fabbisogno residuo segue le due nuove composizioni.

Se nel frattempo la preparazione avanza, una bozza costruita sulle vecchie quantità residue non è approvabile: occorre crearne una nuova con le quantità aggiornate. Una bozza non modifica l'ordine approvato.

Il riepilogo prodotti distingue totale dell'ordine, quantità nelle confezioni già preparate e quantità per le confezioni residue. Le disponibilità per l'ordine sono confermate dall'operatore, senza confronto automatico con le giacenze, prenotazioni, scarichi o creazione di ordini fornitore. I prodotti sono inseriti nelle composizioni manualmente.

## Disponibilità, mancanze e sostituzioni per pezzi

Alla prima approvazione i prodotti residui risultano «Da verificare». «Tutti i prodotti presenti» conferma in una volta le quantità residue, preservando le sostituzioni già registrate. Per gestire una mancanza, aprire il prodotto e registrare i pezzi che passano da uno stato all'altro: Disponibili, Da ordinare, In arrivo, Arrivati, Da sostituire, Sostituito con. È possibile anche riportare una quantità a Da verificare per rettificare una dichiarazione.

Per «Sostituito con» indicare descrizione del prodotto alternativo, codice facoltativo e numero di pezzi. Questo stato conferma che i pezzi alternativi sono fisicamente presenti, in sostituzione di altrettanti pezzi originali. Se il sostitutivo non è ancora disponibile, lasciare i pezzi in Da sostituire o In arrivo.

Esempio: servono 30 torroni gianduia. Registrare 5 Disponibili e 25 Da ordinare; spostare 20 da Da ordinare a In arrivo e 5 a Da sostituire. All'arrivo, passare 10 da In arrivo ad Arrivati e 10 a Sostituito con torrone al caffè. Passare i 5 Da sostituire a Sostituito con torrone bianco. Tutti i 30 pezzi sono coperti e il badge In attesa di prodotti scompare automaticamente.

Gli spostamenti conservano le quantità, sono serializzati dalla revisione della scheda e hanno uno storico con data e quantità. La preparazione richiede pezzi pronti sufficienti per la composizione selezionata: li consuma nella contabilità dell'ordine, conservando anche quali sostituzioni sono state impiegate. I contatori di preparazione non avanzano confermando la sola disponibilità. Le proposte approvate non vengono riscritte da questi passaggi operativi.

«Registra passaggio dei pezzi» mostra l'esito accanto al prodotto. Se ci sono modifiche alla scheda da salvare, dati mancanti o un errore del server, il messaggio viene portato in vista e i valori inseriti restano disponibili per riprovare. Dopo il salvataggio il prodotto rimane aperto con le quantità aggiornate. Per i pezzi già Da ordinare viene suggerito In arrivo; per quelli In arrivo viene suggerito Arrivati. È possibile scegliere un altro stato, purché diverso dalla sorgente.

Un'approvazione successiva riallinea le disponibilità al nuovo fabbisogno residuo: le eccedenze vengono rilasciate prima dagli stati pendenti, poi dai prodotti pronti non impiegati; gli aumenti richiedono una nuova verifica. Le confezioni già preparate e le sostituzioni usate restano nello storico.

## Destinazioni suddivise per pacchi

La precedente data generica è sostituita nell'editor da righe Consegne e ritiri. Ogni riga specifica numero pacchi, data consegna richiesta (anche da definire), luogo e modalità Consegna o Ritiro. Esempio: 20 ritirati in magazzino, 20 consegnati alla sede centrale, 20 alla succursale, con date distinte. Aprire «Modifica scheda» e salvare le destinazioni con «Salva scheda».

Le destinazioni possono essere parziali durante la definizione dell'ordine; la scheda indica quanti pacchi restano da destinare. Non possono superare il numero dell'ordine conosciuto. Una nuova proposta che riduce il totale non è approvabile finché le destinazioni non sono state adeguate.

## Preparazione e consegna

«Aggiungi preparate» incrementa la composizione selezionata della proposta approvata. «Registra consegna» e «Registra ritiro» aggiornano la destinazione selezionata e il totale dell'ordine. I progressivi sono visibili anche sulla scheda in bacheca: ad esempio «Preparate 30 di 50», «Consegnate 10 di 50»; il totale consegnato include i ritiri.

La preparazione non può superare la quantità prevista per la composizione o i prodotti pronti. La consegna non può superare le confezioni preparate né quelle assegnate alla destinazione. Gli incrementi vengono registrati in `holiday_order_progress`, con riferimento alla destinazione per le consegne. Luogo, data e modalità di una destinazione con consegne registrate vengono conservati: per il residuo si possono aggiungere altre destinazioni. Questa fase espone incrementi positivi; una UI di rettifica degli avanzamenti non è ancora prevista.

Le colonne della bacheca restano spostabili manualmente; l'approvazione o gli incrementi non cambiano automaticamente la colonna. Le schede archiviate devono essere ripristinate prima di aggiungere versioni o avanzamenti.

## Colonne e sezioni della scheda

«Configura colonne» permette di creare, rinominare, riordinare ed eliminare colonne vuote. Le cancellazioni vengono applicate solo con «Salva colonne». Una colonna con ordini, anche archiviati, non è eliminabile; deve restare almeno una colonna. Le modifiche concorrenti della configurazione vengono rilevate prima del salvataggio.

La migrazione `z7c8d9e0f1a2` aggiunge «In definizione» come prima colonna e «Annullati» come ultima colonna finale, conservando le colonne e gli ordini precedenti. Se una di queste colonne era già stata aggiunta manualmente, non viene duplicata. Gli ordini si spostano nelle colonne con i comandi già presenti; lo spostamento in «Annullati» non cancella la scheda o lo storico.

Le schede hanno cinque sezioni: In attesa di prodotti, Completati, In lavorazione, Fatturazione e Consegna. I pulsanti all'interno della scheda aprono l'editor formattato condiviso con la bacheca fornitori. Applicare il testo, poi salvare la scheda. Le sezioni con informazioni mostrano un badge in bacheca con anteprima su hover/focus/tocco; i testi sono inclusi nella ricerca. Il badge In attesa di prodotti è calcolato sulle mancanze del fabbisogno approvato: compare anche per i pezzi non verificati e scompare quando le quantità sono coperte. Le note manuali della sezione vengono conservate anche quando il badge scompare.

Le note delle sezioni non aggiornano contatori, fatture o stati delle colonne. Il badge automatico delle mancanze usa un codice stabile di categoria, indipendente dal nome visualizzato. Le azioni del workflow richiedono di salvare prima eventuali modifiche a sezioni, destinazioni o dati della scheda.

## Implementazione e attivazione

- `HolidayOrderProposal`: versione con quantità totale, budget decimale, composizioni JSON, stato, base già preparata e preparate per composizione.
- `HolidayOrderCard.delivered_count`: progressivo consegne.
- `tools/holiday_orders.py`: validazioni, approvazione, progressivi e fabbisogno.
- `POST /holiday-orders/api/board/cards/<id>/workflow`: `proposal`, `approve`, `progress`. Accesso office, revisione obbligatoria e lock sulla scheda per serializzare le operazioni.
- Azione `quantity`: proposal_id e composition_key identificano il tipo, direction è add/remove e quantity il numero di pacchi. Crea una nuova versione senza riscrivere gli snapshot; composition_type produce un'identità stabile del tipo e il DTO espone type_key per raggruppare le versioni. Nessuna nuova tabella o migrazione per questo comando.
- Migrazione `z6b7c8d9e0f1` dopo `z5a6b7c8d9e0`. Aggiornare il codice, eseguire `flask db upgrade`, riavviare web. Gli ordini preesistenti restano presenti con consegnate zero e senza proposte.
- Verifiche: `python -B -m unittest discover -s tests -p test_holiday_orders.py` e `node tests/test_holiday_workflow.mjs`.
- Per colonne e sezioni: `node tests/test_holiday_columns.mjs` e `node tests/test_holiday_sections.mjs`. Attivazione dell'estensione con `flask db upgrade` fino a `z7c8d9e0f1a2` e riavvio web. Il downgrade di questa estensione elimina le sezioni ma conserva le colonne aggiunte, per non perdere ordini o personalizzazioni.
- `tools/holiday_fulfillment.py`: destinazioni, passaggi di pezzi, conferma disponibilità, consumo nelle confezioni e riallineamento dopo variazione. `static/js/holiday_fulfillment.js` espone editor destinazioni, schede prodotti e comandi operativi.
- Azioni workflow aggiunte: `supply` e `confirm_supplies`; per `progress` di consegna è obbligatorio `delivery_id`. Modelli `HolidayOrderDelivery`, `HolidayOrderSupply`, `HolidayOrderSupplyEvent`.
- Attivazione corrente: `flask db upgrade` fino a `z8d9e0f1a2b3` e riavvio web. La migrazione preserva contatori e date precedenti: le consegne pregresse diventano una destinazione «Da definire (consegne pregresse)», compilabile una volta; una vecchia data senza consegne resta visibile finché viene associata a quantità e luogo. Non viene inventata una disponibilità per i prodotti residui: l'operatore deve verificarli.
- Test aggiuntivo UI: `node tests/test_holiday_fulfillment.mjs`. Il downgrade rimuove le nuove allocazioni e il loro storico, mantenendo i dati dei precedenti contatori e della data legacy.
- Migrazione corrente `z9e0f1a2b3c4`: aggiunge `customer_id` con FK alla Rubrica e amplia il nome cliente a 255 caratteri. Non modifica titoli o collegamenti delle schede esistenti. Attivare con codice aggiornato, `flask db upgrade` e riavvio web. Il downgrade conserva la lunghezza ampliata per non troncare i nomi già salvati.
- `holiday_customer.js` riusa `/registry/api/registries?kind=customer&compact=1`; `holiday_dialogs.js` serializza modali e ritorni. Test UI aggiuntivi: `test_holiday_customer.mjs`, `test_holiday_dialogs.mjs`, `test_holiday_card_view.mjs`, `test_holiday_card_controller.mjs`, `test_holiday_proposal_dialogs.mjs` sotto `tests/`.

## Aggiungere pacchi a un ordine esistente

Il pulsante **Aggiungi ordine** si trova dentro la scheda, accanto all'elenco dei pacchi: crea nuovi pacchi nello stesso ordine e non una nuova scheda in bacheca. L'anteprima mostra il numero aggiunto e il nuovo totale.

Si puo creare il pacco da zero oppure partire da una composizione salvata come prototipo, proposta o variazione. La ricerca trova versioni anche su altre schede, incluse quelle archiviate; mostra prima nome, versione, cliente e titolo, mentre gli articoli vengono caricati dopo la selezione. La composizione copiata e una base modificabile: nome, quantita, budget e articoli possono essere cambiati prima del salvataggio. La sorgente non viene modificata e non vengono copiati cliente, consegne o avanzamenti.

Il pacco viene accodato all'ordine aperto mantenendo i gruppi esistenti, i pacchi gia preparati, le consegne e la scheda cliente. Per un ordine approvato l'aggiunta crea e approva una nuova variazione, riallineando il fabbisogno secondo le regole delle variazioni. Per una scheda in definizione la nuova versione rimane proposta o prototipo, coerentemente con lo stato corrente. L'operazione e protetta dalla revisione della scheda e non richiede una nuova migrazione.

Endpoint interni Office: `GET /holiday-orders/api/board/package-sources?q=...&kind=...` per le sorgenti compatte, `GET /holiday-orders/api/board/package-sources/<proposal_id>/<composition_key>` per la composizione selezionata e l'azione workflow `add_package` per aggiungere il pacco alla scheda corrente.

## Promemoria consegne sulla bacheca

La vista desktop divide lo spazio tra colonne degli ordini e un elenco laterale, filtrato insieme alla bacheca e ordinato per la prossima destinazione non ancora consegnata. Gli ordini senza destinazione/data sono in fondo; quelli completati seguono gli aperti. Ogni riga apre la scheda relativa e mostra cliente, prossima destinazione e stato ricavato dai contatori: Da preparare, In lavorazione, Pronto alla consegna o Completato.

Il completamento scatta quando tutte le confezioni dell'ordine sono consegnate; la data del completamento viene salvata in `holiday_order_cards.completed_on` e mostrata barrata nell'elenco. Se un ordine gia completato riceve altri pacchi, torna aperto e la data viene rimossa finche il nuovo totale non e consegnato. La migrazione `za1b2c3d4e5f` aggiunge il campo e ricava la data per gli ordini storici gia completi dai progressivi di consegna e dalla versione approvata. Su schermi stretti il riepilogo passa sotto la bacheca.

## Approvvigionamenti e ricerca articoli

Il pulsante **Approvvigionamenti** in testata apre il riepilogo degli articoli degli ordini attivi. Le quantita con stato `to_order` sono sommate in **Da ordinare** e quelle con stato `incoming` in **In arrivo**. Il raggruppamento usa il codice articolo quando disponibile; per gli articoli personalizzati senza codice usa la descrizione normalizzata. Il dettaglio di ogni riga mostra quali ordini contribuiscono ai due totali. Le schede archiviate sono escluse.

Negli editor delle composizioni e del comando **Aggiungi ordine**, ogni articolo ha una ricerca nell'archivio (`/search/lista_articoli`, inclusi gli articoli senza giacenza). Selezionare un risultato compila codice e descrizione; la ricerca e facoltativa e la descrizione resta modificabile, quindi si possono inserire prodotti personalizzati non presenti nel catalogo. Il codice selezionato permette di accorpare le mancanze dello stesso articolo tra pacchi e ordini.

## Consegne ripartite per tipo di pacco

Ogni destinazione puo essere collegata a un tipo di pacco della proposta (identificato dalla composizione), oltre che a quantita, data, luogo e modalita. Lo stesso tipo si puo dividere in piu righe, ad esempio 20 cesti in ritiro e 10 valigette divise tra due indirizzi. Scheda e progressivi mostrano il tipo accanto alla destinazione. Il server impedisce di assegnare a un tipo piu pacchi della quantita approvata e ripete il controllo quando viene approvata una nuova proposta. Le destinazioni storiche senza tipo restano leggibili; le nuove destinazioni devono selezionarlo quando esistono pacchi approvati.

La migrazione `zb1c2d3e4f5a` aggiunge `package_type_key` nullable a `holiday_order_deliveries`; non assegna retroattivamente un tipo alle destinazioni esistenti. Attivazione: aggiornare il codice, eseguire `flask db upgrade` e riavviare il servizio.

## Contrasto bacheca festivita

I testi sulla superficie chiara della coda, delle schede, delle tabelle e dei risultati ricerca usano il colore scuro del tema. Le finestre festivita impostano esplicitamente il testo secondario e i controlli, evitando i token globali chiari pensati per sfondi scuri. I titoli di bacheca, colonne e finestre sono bianchi su fondo scuro. Cache asset CSS/JS: `holiday13`.

Nella modale **Modifica scheda**, apri **Consegne e ritiri** e premi **Aggiungi destinazione** per ogni luogo/modalita. Per ogni riga seleziona il tipo di pacco, quantita, data, luogo e **Consegna** o **Ritiro**. Un esempio nella modale mostra come ripartire cesti e valigette tra magazzino, succursale e cliente; il riepilogo indica quanti pacchi di ogni tipo sono gia destinati.

Per una destinazione **Consegna**, dalla scheda ordine festivita usa **Metti in consegna** e poi conferma il giro nella scelta che si apre. Il giro associato al cliente e preselezionato e segnalato; sono selezionabili anche tutti gli altri giri attivi, per consegne estemporanee senza cambiare l'assegnazione permanente del cliente. La scheda festivita deve avere un cliente attivo collegato all'anagrafica. La plancia Ordini crea o riusa la scheda cliente per la data richiesta (oppure per la prossima data prevista dal giro) e aggiunge ai dettagli ordine cliente, tipo e numero dei pacchi, luogo, data richiesta, recapito e riferimenti. La destinazione viene marcata come aggiunta per evitare duplicati. Le consegne estemporanee sono visibili nella plancia del giro scelto anche se il cliente non ne fa parte stabilmente. I ritiri non vengono trasferiti alla plancia consegne.

La migrazione `zc1d2e3f4a5b` collega la destinazione alla scheda di `route_order_board_entries`; attivare con `flask db upgrade` dopo aver aggiornato il codice.


## Nome e presentazione della bacheca

La pagina è denominata **Gestione pacchi aziendali**. La coda laterale usa una superficie arancione a contrasto e fasce-caption per titolo/sottotitolo; anche titolo/cliente delle schede sono raccolti in una fascia. Il comando **Modifica scheda** è evidenziato in arancio.

## Visibilità delle consegne estemporanee

Una consegna trasferita alla plancia Ordini viene registrata sul giro scelto. La plancia carica inizialmente il primo giro attivo alfabetico, quindi per trovare una consegna associata a un altro giro selezionare quel giro dal menu **Giro**. La diagnosi del caso Elthub ha confermato il record sul giro Carsoli (5 pacchi, 6 dicembre); il record era presente e rispettava i filtri API, ma poteva non apparire se era selezionato un giro diverso.

### Pubblicazione nella Bacheca ordini

**Metti in consegna** crea la riga cliente nella Plancia del giro e pubblica il messaggio nel canale Slack associato. La Bacheca `/kiosk` visualizza il record `SlackOrder` generato da quella pubblicazione; una semplice nota salvata in Plancia resta invece non inviata e non compare in Bacheca. Se la pubblicazione fallisce, la riga rimane in Plancia con il comando **Pubblica in Bacheca** per riprovare. Le destinazioni già pubblicate non vengono reinviate. Per il caso Elthub già collegato ma non inviato, aprire la scheda, premere **Pubblica in Bacheca** e poi verificare il giro nella Bacheca.


La colonna dello scadenziario usa una superficie azzurra chiara con intestazione blu; le righe degli ordini restano bianche per mantenere separazione e leggibilita.
