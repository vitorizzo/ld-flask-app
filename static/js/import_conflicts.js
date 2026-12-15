let currentConflict = null;
let busy=false, generation=0;

// Puoi impostare un default oppure leggere da querystring (?type=...)
// Se vuoi, possiamo anche farlo dinamico con una select in pagina.
const DEFAULT_TYPE = "";

function qs(name) {
  const url = new URL(window.location.href);
  return url.searchParams.get(name);
}

const TYPE = qs("type") || DEFAULT_TYPE;

const elType = document.getElementById("conflict-type");
const elKeyBox = document.getElementById("key-box");
const elKey = document.getElementById("conflict-key");
const elCompare = document.getElementById("compare-box");
const elCsvFields = document.getElementById("csv-fields");
const elDbFields = document.getElementById("db-fields");
const elActions = document.getElementById("actions");
const elStatus = document.getElementById("status-line");
const elDebug = document.getElementById("debug-out");
const elPosition = document.getElementById("conflict-position");
const elTotal = document.getElementById("conflict-total");
const elDuplicates = document.getElementById("conflict-duplicates");

// Bottoni
const btnKeepCsv = document.getElementById("btn-keep-csv");
const btnKeepDb = document.getElementById("btn-keep-db");
const btnAlwaysCsv = document.getElementById("btn-always-csv");
const btnAlwaysDb = document.getElementById("btn-always-db");
const btnSkip = document.getElementById("btn-skip");
const btnMerge = document.getElementById("btn-merge");
const btnSeparate=document.getElementById('btn-separate');
const btnFields=document.getElementById('btn-fields');
const btnDedup=document.getElementById('btn-dedup-conflicts');
const btnRefresh=document.getElementById('btn-refresh-conflicts');
const instructions=document.getElementById('conflict-instructions');
const fieldMode=document.getElementById('field-mode');
function setBusy(value){busy=value;[btnKeepCsv,btnKeepDb,btnAlwaysCsv,btnAlwaysDb,btnSkip,btnMerge,btnSeparate,btnFields,btnDedup,btnRefresh].forEach(b=>{b.disabled=value;});}

function setStatus(msg, state = "info") {
  elStatus.textContent = msg || "";
  elStatus.dataset.state = state;
}

function setTypeLabel(text, icon = "fa-solid fa-triangle-exclamation") {
  elType.innerHTML = `
    <i class="${icon}"></i>
    <span>${escapeHtml(text)}</span>
  `;
}

function setDebug(obj) {
  // Lasciato pronto: se vuoi sempre vedere il json, togli d-none.
  elDebug.textContent = JSON.stringify(obj, null, 2);
}

function setMetrics({ pendingCount = "-", currentPosition = "-", duplicateCount = "-" } = {}) {
  elTotal.textContent = pendingCount ?? "-";
  elPosition.textContent = currentPosition && pendingCount ? `${currentPosition}/${pendingCount}` : "-";
  elDuplicates.textContent = duplicateCount ?? "-";
}

function clearUI() {
  currentConflict = null;
  elCsvFields.innerHTML = "";
  elDbFields.innerHTML = "";
  elCompare.style.display = "none";
  elActions.style.display = "none";
  elKeyBox.style.display = "none";
  elKey.textContent = "";
  instructions.replaceChildren();
}

function escapeHtml(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderFieldRow(label, value) {
  return `
    <div class="conflict-field-row">
      <div class="conflict-field-label">${escapeHtml(label)}</div>
      <div class="conflict-field-value">${escapeHtml(value)}</div>
    </div>`;
}

// payload atteso (esempio):
// payload: { cod_art, csv:{...}, db:{...} }
function renderBoxes(conflict) {
  const payload = conflict.payload || {};
  const csv = payload.csv || {};
  const db = payload.db || {};
  const recoding = payload.old_code && payload.old_code !== payload.cod_art;
  btnMerge.hidden = !recoding;
  btnSeparate.hidden=!recoding;
  btnFields.hidden=fieldMode.hidden=!!recoding;
  [btnKeepCsv, btnKeepDb, btnAlwaysCsv, btnAlwaysDb].forEach(button => { button.hidden = !!recoding; });

  // Tipo conflitto
  setTypeLabel(`Tipo: ${conflict.type || "-"}`);

  // Dato certo (per ora cod_art, ma puoi estenderlo per altri tipi)
  const codArt = payload.cod_art || null;
  if (codArt) {
    elKeyBox.style.display = "block";
    elKey.textContent = recoding ? `${payload.old_code} → ${codArt}` : codArt;
  } else {
    elKeyBox.style.display = "none";
    elKey.textContent = "";
  }

  // Campi: prendiamo l’unione delle chiavi (csv + db), ordinata
  const keys = Array.from(new Set([...Object.keys(csv), ...Object.keys(db)]))
    .sort((a, b) => a.localeCompare(b));
  instructions.replaceChildren();
  const explanation=document.createElement('p');
  explanation.textContent=recoding?'Codici diversi: possono essere ricodifiche, annate o prodotti distinti. Mantieni distinti memorizza la coppia. La fusione è esplicita: trasferisce i riferimenti, rimuove il vecchio codice e conserva descrizioni e prezzi attuali del nuovo codice anche se le descrizioni sono diverse. I valori mostrati sotto sono lo storico, non un nuovo import.':'Scegli per ogni campo Importazione o DB. Solo questi valori vale per questa combinazione; Sempre applica la preferenza ai prossimi import dell’articolo. I prezzi non vengono modificati da queste decisioni.';
  instructions.append(explanation);
  if(recoding){
    for(const [label,article] of [['Articolo sorgente / nuovo attuale',conflict.current_article],['Articolo precedente attuale',conflict.old_article]]){
      const p=document.createElement('p');p.textContent=label+': '+(article?`${article.cod_art} · ${article.descrizione||''} · ${article.descrizione_aggiuntiva||''}`:'non presente');instructions.append(p);
    }
  }else for(const key of keys){
    const label=document.createElement('label');label.className='d-block mb-2';label.textContent=key+' — ';
    const select=document.createElement('select');select.className='form-select';select.dataset.conflictField=key;
    for(const [value,text] of [['','Scegli istruzione'],['KEEP_CSV','Usa importazione'],['KEEP_DB','Mantieni DB attuale']]){const option=document.createElement('option');option.value=value;option.textContent=text;select.append(option);}
    label.append(select);instructions.append(label);
  }

  if (keys.length === 0) {
    elCsvFields.innerHTML = `<div class="p-3 text-muted">Nessun campo disponibile.</div>`;
    elDbFields.innerHTML = `<div class="p-3 text-muted">Nessun campo disponibile.</div>`;
  } else {
    elCsvFields.innerHTML = keys.map(k => renderFieldRow(k, csv[k])).join("");
    elDbFields.innerHTML = keys.map(k => renderFieldRow(k, db[k])).join("");
  }

  elCompare.style.display = "block";
  elActions.style.display = "flex";
}

async function fetchJson(url, opts) {
  const res = await fetch(url, {credentials:'same-origin',cache:'no-store',...opts});

  // Se non è JSON (es. redirect a login -> HTML), lo intercettiamo
  const ct = res.headers.get("content-type") || "";
  if (!ct.includes("application/json")) {
    const text = await res.text();
    // redirect login tipico: HTML con /auth/login?next=...
    if (text.includes("/auth/login")) {
      throw new Error("Non autenticato: apri la pagina e rifai login, poi riprova.");
    }
    throw new Error("Risposta non JSON dal server.");
  }

  const data = await res.json();
  return data;
}

async function loadNext() {
  const own=++generation;setBusy(true);
  clearUI();
  setStatus("Caricamento prossimo conflitto...");

  try {
    const data = await fetchJson(`/settings/next_conflict?type=${encodeURIComponent(TYPE)}`);
    if(own!==generation)return;
    setMetrics({
      pendingCount: data.unique_count ?? data.pending_count,
      currentPosition: data.current_position,
      duplicateCount: data.duplicate_count,
    });
    document.getElementById('conflict-raw-count').textContent=`${data.pending_count||0} segnalazioni fisiche · ${data.unique_count ?? data.pending_count ?? 0} casi distinti. Le copie identiche vengono trattate insieme.`;

    if (!data.ok) {
      setStatus(data.error || "Errore durante il caricamento dei conflitti.", "error");
      setTypeLabel("Errore", "fa-solid fa-circle-exclamation");
      setDebug(data);
      elDebug.classList.remove("d-none");
      return;
    }

    if (!data.conflict) {
      setTypeLabel(`Tipo: ${TYPE || "Tutti"}`, "fa-solid fa-check");
      setStatus("Nessun conflitto rimanente.");
      // facoltativo: mostrare confetti / messaggio
      return;
    }

    currentConflict = data.conflict;

    // Debug opzionale
    // elDebug.classList.remove("d-none");
    // setDebug(currentConflict);

    renderBoxes(currentConflict);
    setStatus(`Conflitto #${currentConflict.id} pronto. I duplicati identici verranno risolti insieme.`);
  } catch (err) {
    if(own!==generation)return;
    setTypeLabel("Errore", "fa-solid fa-circle-exclamation");
    setStatus(String(err), "error");
    elDebug.classList.remove("d-none");
    setDebug({ error: String(err) });
  }finally{if(own===generation)setBusy(false);}
}

async function resolve(action, mode = "CONDITIONAL") {
  if (!currentConflict || busy) return;
  const fields={};
  if(action==='FIELDS'){
    for(const select of instructions.querySelectorAll('[data-conflict-field]')){if(!select.value){setStatus('Scegli un’istruzione per tutti i campi.');return;}fields[select.dataset.conflictField]=select.value;}
  }
  setBusy(true);

  setStatus(`Invio risoluzione: ${action}${mode === "ALWAYS" ? " (sempre)" : ""}...`);

  try {
    const payload = { id: currentConflict.id, revision:currentConflict.revision, action, mode, fields, resolve_identical: true };
    const res = await fetchJson("/settings/resolve_conflict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    // Debug opzionale
    // elDebug.classList.remove("d-none");
    // setDebug(res);

    if (!res.ok) {
      setStatus(res.error || "Errore durante la risoluzione.", "error");
      elDebug.classList.remove("d-none");
      setDebug(res);
      return;
    }

    const duplicateInfo = res.duplicates_resolved ? ` (${res.duplicates_resolved} conflitti identici ripuliti)` : "";
    setStatus(`Risoluzione applicata${duplicateInfo}. Carico il prossimo...`, "success");
    await loadNext();
  } catch (err) {
    setStatus(String(err), "error");
    elDebug.classList.remove("d-none");
    setDebug({ error: String(err) });
  }finally{setBusy(false);}
}

btnKeepCsv.addEventListener("click", () => resolve("KEEP_CSV"));
btnKeepDb.addEventListener("click", () => resolve("KEEP_DB"));
btnAlwaysCsv.addEventListener("click", () => resolve("KEEP_CSV", "ALWAYS"));
btnAlwaysDb.addEventListener("click", () => resolve("KEEP_DB", "ALWAYS"));
btnSkip.addEventListener("click", () => resolve("SKIP"));
btnSeparate.addEventListener('click',()=>resolve('KEEP_SEPARATE'));
btnFields.addEventListener('click',()=>resolve('FIELDS',fieldMode.value));
btnRefresh.addEventListener('click',()=>{if(!busy)loadNext();});
btnDedup.addEventListener('click',async()=>{
  if(busy||!window.confirm('Eliminare solo le copie identiche delle segnalazioni pendenti? Verrà mantenuto un caso per gruppo e un audit recuperabile; nessun articolo sarà fuso o modificato.'))return;
  setBusy(true);
  try{
    const result=await fetchJson('/settings/deduplicate_conflicts',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if(!result.ok)throw Error(result.error||'Deduplica non riuscita.');
    await loadNext();setStatus(`Copie eliminate: ${result.removed}. Restano ${result.remaining} casi distinti.`);
  }catch(error){setStatus(error.message,"error");elDebug.classList.remove("d-none");setDebug({error:error.message});}finally{setBusy(false);}
});
btnMerge.addEventListener("click", () => {
  if (!currentConflict) return;
  const p = currentConflict.payload;
  const oldArticle = currentConflict.old_article;
  const newArticle = currentConflict.current_article;
  const descriptionsDiffer = oldArticle && newArticle &&
    (String(oldArticle.descrizione || '').trim() !== String(newArticle.descrizione || '').trim() ||
     String(oldArticle.descrizione_aggiuntiva || '').trim() !== String(newArticle.descrizione_aggiuntiva || '').trim());
  const descriptionNote = descriptionsDiffer
    ? `\n\nLe descrizioni sono diverse. Saranno mantenute quelle attuali del nuovo codice ${p.cod_art}: ${newArticle.descrizione || ''} ${newArticle.descrizione_aggiuntiva || ''}.`
    : '';
  if (window.confirm(`Confermi la fusione di ${p.old_code} in ${p.cod_art}? I riferimenti saranno trasferiti e la vecchia anagrafica rimossa. Prezzi e descrizioni attuali del nuovo codice saranno mantenuti.${descriptionNote}`)) resolve("MERGE");
});

document.addEventListener("DOMContentLoaded", loadNext);
