# Link di pagamento Nexi

## Emissione e associazione

Da Amministrazione > Link di pagamento si può generare un PayByLink autonomo e
associare facoltativamente un cliente cercandolo per nome o codice. La selezione
del cliente non dipende dall'indirizzo usato per la consegna email; il link può
anche essere copiato e inviato fuori dall'app. Un link già emesso può essere
associato dalla sua riga, senza generarne uno nuovo.

La pagina principale mostra link attivi, scaduti e pagati, con filtri per stato
e testo, cliente associato, ultimo controllo Nexi e pratica contabile. Il saldo
del cliente continua a derivare dall'estratto gestionale: la conferma Nexi
apre una pratica per l'ufficio e non rettifica automaticamente l'estratto.

## Stato Nexi e ufficio contabile

Le notifiche Nexi firmate aggiornano lo stato immediatamente. Un task Celery
periodico riconcilia inoltre i link non pagati: usa ReportPaymail per il flusso
classico e Order Status API per XPay v2. Le risposte sono validate per firma,
riferimento, importo e valuta. Errori di lettura conservano l'ultimo stato e
registrano l'esito del controllo per la pagina amministrativa.

Una conferma di pagamento apre una sola pratica `payment_link` nella coda
Servizio clienti > Pagamenti, con stato `awaiting_accounting`. La coda e il
badge ufficio la rendono visibile all'ufficio contabile, che completa la
registrazione con il normale flusso. Se il link non ha un cliente, la pratica
resta associabile dalla pagina del link prima della registrazione.

Il report classico Nexi copre i link per data di creazione e può restituire al
massimo 1000 righe per richiesta; la sincronizzazione segnala il limite e non
accetta uno stato ambiguo. Non viene letta la casella email
`pagamenti@ldenoteca.it`: le API Nexi forniscono gli esiti e le email non sono
usate come fonte di stato.

## Modello dati e deploy

Migrazione `zn2b3c4d5e6f_payment_link_customers.py` aggiunge il cliente e la
pratica contabile ai link, l'ambiente di emissione e i campi di controllo.
`CustomerPaymentCase.registry_id` è nullable solo per i link non ancora
associati; un vincolo impedisce pratiche senza cliente per gli altri tipi.

Riferimenti di codice: `tools/payment_link_status.py`, `tools/nexi_xpay.py`,
`config/tasks.py`, `config/celeryconfig.py`, route amministrazione e area
customer account.
