(() => {
"use strict";
const el = id => document.getElementById(id);
function escapeCell(value) {
    const node = document.createElement("span");
    node.textContent = value ?? "";
    return node.innerHTML.replaceAll('"', "&quot;");
}
const input = el("inv-search-input");
const list = el("inv-search-list");
const status = el("inv-status");
const detail = el("modaleDettaglioInventario");
const edit = el("modaleModificaMovimentoArticolo");
const activeId = () => el("inventario-id-attivo").value;
const modalFor = node => bootstrap.Modal.getOrCreateInstance(node);
document.querySelectorAll(".inventory-modal, #popup-alert-container").forEach(node => document.body.append(node));

let navigation = 0;
detail.addEventListener("hide.bs.modal", () => ++navigation);
function openChild(node, ticket) {
    if (ticket !== navigation || !detail.classList.contains("show")) return;
    const source = document.activeElement;
    const body = detail.querySelector(".modal-body");
    const scroll = body.scrollTop;
    node.addEventListener("hidden.bs.modal", () => {
        modalFor(detail).show();
        body.scrollTop = scroll;
        if (source.isConnected) source.focus({preventScroll:true});
    }, {once:true});
    modalFor(detail).hide();
    modalFor(node).show();
}

// Each opening owns its action and releases it on dismissal.
function bindAction(node, button, label, action, form = null, disabled = false) {
    let busy = false;
    const submit = async event => {
        event.preventDefault();
        if (busy || button.disabled) return;
        busy = true;
        button.disabled = true;
        button.textContent = "Attendere…";
        try {
            if (await action()) {
                busy = false;
                modalFor(node).hide();
            }
        } catch (error) {
            showPopupAlert(error.message || "Operazione non riuscita", "danger", 4500);
        } finally {
            busy = false;
            button.textContent = label;
            button.disabled = !node.classList.contains("show");
        }
    };
    node.addEventListener("hide.bs.modal", event => { if (busy) event.preventDefault(); });
    node.addEventListener("shown.bs.modal", () => {
        button.textContent = label;
        button.disabled = disabled;
        if (form) form.onsubmit = submit;
        else button.onclick = submit;
    });
    node.addEventListener("hidden.bs.modal", () => {
        button.disabled = true;
        button.textContent = label;
        button.onclick = null;
        if (form) form.onsubmit = null;
    });
}

async function postJSON(url, payload) {
    const response = await fetch(url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    const result = await response.json();
    if (!response.ok || !result.success) throw new Error(result.message || result.error || "Salvataggio non riuscito.");
    return result;
}

let timer, pending, page = 1;
function closeResults() {
    clearTimeout(timer);
    pending?.abort();
    list.replaceChildren();
    el("inv-results").hidden = true;
}
function parseQuantity(text) {
    let total = 0, np = 0, nc = 0, ps = 0;
    const sizes = new Set(), packs = new Set();
    for (const term of text.split("+")) {
        const parts = term.trim().split(/[xX×*]/).map(s => s.trim());
        if (parts.length > 3 || parts.some(s => !/^[0-9]+$/.test(s))) return null;
        const values = parts.map(Number);
        if (values.some(n => n < 1)) return null;
        const [a,b,c] = values;
        if (c) { np += a; sizes.add(b); packs.add(c); }
        else if (b) { nc += a; packs.add(b); }
        else ps += a;
        total += values.reduce((x,y) => x*y);
        if (total > 2147483647) return null;
    }
    return {total, np, nc, ps, sizes, packs};
}

function quantityEditor(modal) {
    const field = el(modal ? "modQuantitaInserita" : "quantita_inserita");
    const result = el(field.id + "-result");
    const [np,nc,ps,cpp,ppc,apply] = (modal
        ? ["fcqNumPedane","fcqNumCartoni","fcqNumPezziSciolti","fcqCPP","fcqPPC","fcqCalcolaQuantita"]
        : ["num_pedane","num_cartoni","num_pezzi_sciolti","cpp","ppc","calcola-formula"]).map(el);
    let defaultCpp = 1, defaultPpc = 1, initial;
    function formula(pallets, boxes, units, size, pack) {
        return [pallets && `${pallets}x${size}x${pack}`, boxes && `${boxes}x${pack}`, units]
            .filter(Boolean).join(" + ");
    }
    function render(manual = false) {
        const q = parseQuantity(field.value);
        const mixed = q && (q.sizes.size > 1 || q.packs.size > 1);
        for (const control of [np,nc,ps]) control.readOnly = !!mixed;
        apply.disabled = !!mixed;
        if (!manual) {
            np.value = q?.np || 0;
            nc.value = q?.nc || 0;
            ps.value = q?.ps || 0;
        }
        cpp.textContent = q?.sizes.size ? [...q.sizes].join(" / ") : defaultCpp;
        ppc.textContent = q?.packs.size ? [...q.packs].join(" / ") : defaultPpc;
        if (!modal) {
            el("hidden_cpp").value = Number(cpp.textContent) || defaultCpp;
            el("hidden_ppc").value = Number(ppc.textContent) || defaultPpc;
        }
        const error = "Usa interi positivi, x o * e +. Massimo 2147483647 pezzi.";
        field.setCustomValidity(q ? "" : error);
        result.classList.toggle("text-danger", !q);
        result.textContent = q ? `Totale: ${q.total} pezzi · NP ${q.np} · NC ${q.nc} · PS ${q.ps}` +
            (mixed ? " · Confezioni diverse, modifica direttamente la formula." : "")
            : field.value ? error : "";
        return q;
    }
    function fromControls() {
        if (apply.disabled) return;
        const size = +cpp.textContent, pack = +ppc.textContent;
        const valid = [np,nc,ps].every(f => !f.validity.badInput && Number.isInteger(+f.value) && +f.value >= 0);
        field.value = valid ? formula(+np.value,+nc.value,+ps.value,size,pack) : "";
        render(true);
    }
    field.oninput = () => render();
    for (const f of [np,nc,ps]) f.oninput = fromControls;
    apply.onclick = fromControls;
    for (const span of [cpp,ppc]) {
        span.tabIndex = 0;
        span.setAttribute("role", "button");
        span.onkeydown = event => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                if (!event.repeat) span.click();
            }
        };
        span.onclick = span.nextElementSibling.onclick = () => {
            if (apply.disabled || span.closest("fieldset:disabled")) return;
            const value = Number(prompt("Nuovo valore",span.textContent));
            if (!Number.isInteger(value) || value < 1 || value > 2147483647) return;
            if (span === cpp) defaultCpp = value;
            else defaultPpc = value;
            span.textContent = value;
            clearEntryError(span);
            fromControls();
        };
    }
    return {
        load(m = {}) {
            defaultCpp = m.cpp || 1;
            defaultPpc = m.ppc || 1;
            const old = formula(m.num_pedane,m.num_cartoni,m.num_pezzi_sciolti,defaultCpp,defaultPpc);
            field.value = m.formula_quantita || (old && parseQuantity(old)?.total === m.quantita_inserita
                ? old : m.quantita_inserita ?? "");
            render();
            initial = [field.value,cpp.textContent,ppc.textContent];
        },
        unchanged() {
            return field.value === initial[0] && cpp.textContent === initial[1] && ppc.textContent === initial[2];
        },
        payload() {
            const q = render();
            if (!q) throw new Error(field.validationMessage);
            return {formula_quantita:field.value.trim(), quantita_inserita:q.total,
                cpp:Number(cpp.textContent) || defaultCpp, ppc:Number(ppc.textContent) || defaultPpc};
        }
    };
}
const quantity = quantityEditor(false);
const editQuantity = quantityEditor(true);

const errorSelector = ".inventory-page [data-entry-error]";
function firstEntryError() {
    return document.querySelector(errorSelector);
}
function clearEntryError(field) {
    if (!field.dataset.entryError) return;
    el(field.dataset.entryError)?.remove();
    field.removeAttribute("aria-invalid");
    field.removeAttribute("aria-errormessage");
    delete field.dataset.entryError;
}
function clearEntryErrors() {
    document.querySelectorAll(errorSelector).forEach(clearEntryError);
}
function markError(field, message) {
    clearEntryError(field);
    const note = document.createElement("div");
    note.id = field.id + "-error";
    note.className = "inventory-error";
    note.setAttribute("role", "alert");
    note.textContent = message;
    field.dataset.entryError = note.id;
    field.setAttribute("aria-invalid", "true");
    field.setAttribute("aria-errormessage", note.id);
    (field.closest(".input-group, label") || field).after(note);
}

function resetCampiArticoloCompleto() {
    clearEntryErrors();
    closeResults();
    input.value = status.textContent = el("cod_art").value = el("barcode").value = "";
    quantity.load();
    el("contenitore-immagini-articolo").replaceChildren();
    el("riepilogo-articolo-wrapper").hidden = true;
}

function selectArticle(item) {
    const draft = el("cod_art").value ? "" : el("quantita_inserita").value;
    resetCampiArticoloCompleto();
    input.value = item.code;
    status.textContent = [item.name, item.detail, item.barcode].filter(Boolean).join(" · ");
    el("cod_art").value = item.code;
    el("barcode").value = item.barcode;
    quantity.load({cpp:item.cpp, ppc:item.ppc, formula_quantita:draft});
    el("quantita_inserita").focus();
    pending = new AbortController();
    const {signal} = pending;
    const code = encodeURIComponent(item.code);
    const load = async (path, render) => {
        try {
            const response = await fetch("/search/" + path, {signal});
            if (!response.ok) throw new Error();
            const data = await response.json();
            if (!signal.aborted) render(data);
        } catch {
            if (!signal.aborted) showPopupAlert("Alcuni dettagli articolo non sono disponibili.", "warning");
        }
    };
    load("immagine_articolo/" + code, data => {
        creaCaroselloImmagini(data.img_urls || []);
        for (const button of el("contenitore-immagini-articolo").querySelectorAll(".carousel-btn")) {
            button.type = "button";
            button.setAttribute("aria-label", button.classList.contains("prev") ? "Immagine precedente" : "Immagine successiva");
        }
    });
    load("riepilogo_varianti/" + code + "?inventario_id=" + activeId(), data => {
        const tbody = el("riepilogo-articolo-table").tBodies[0];
        tbody.replaceChildren();
        el("inv-parent-code").textContent = item.code.split("-")[0];
        data.varianti.sort((a, b) => b.rilevata - a.rilevata || a.cod_art.localeCompare(b.cod_art, "it", {numeric:true}));
        for (const row of data.varianti) {
            const tr = tbody.insertRow();
            for (const value of [row.cod_art,row.giacenza,row.rilevata,row.differenza]) tr.insertCell().textContent = value;
            tr.lastChild.className = Number(row.differenza) ? "text-danger" : "text-success";
        }
        el("riepilogo-articolo-wrapper").hidden = false;
        tbody.closest(".inv-variants-scroll").scrollTop = 0;
    });
}

async function search(target = 1, enter = false) {
    closeResults();
    const q = input.value.trim();
    if (!q || !activeId()) return;
    pending = new AbortController();
    const {signal} = pending;
    status.textContent = "Ricerca in corso…";
    try {
        const response = await fetch("/inventario/articoli?" + new URLSearchParams({q,page:target}), {signal});
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (signal.aborted) return;
        const items = data.items;
        if (enter && data.barcode && items.length === 1 && !data.more) return selectArticle(items[0]);
        if (enter && !data.barcode && items[0]?.code === q) return selectArticle(items[0]);
        page = target;
        status.textContent = !items.length ? "Nessun articolo trovato." :
            data.barcode ? "Barcode riconosciuto. Seleziona articolo e annata." : "Seleziona un articolo.";
        for (const item of items) {
            const button = document.createElement("button");
            button.type = "button";
            const title = document.createElement("strong");
            title.textContent = item.code + " · " + item.name;
            button.append(title, [item.detail,item.barcode].filter(Boolean).join(" · "));
            button.onclick = () => selectArticle(item);
            list.append(button);
        }
        el("inv-results").hidden = !items.length;
        el("inv-pages").classList.toggle("d-none", page === 1 && !data.more);
        el("inv-page").textContent = "Pagina " + page;
        el("inv-prev").disabled = page === 1;
        el("inv-next").disabled = !data.more;
    } catch {
        if (!signal.aborted) status.textContent = "Ricerca non riuscita. Premi Invio per riprovare.";
    }
}
input.oninput = () => {
    const value = input.value;
    if (el("cod_art").value) resetCampiArticoloCompleto();
    else closeResults();
    if (input.value !== value) input.value = value;
    status.textContent = "";
    if (value.trim()) timer = setTimeout(() => search(), 220);
};
el("inv-prev").onclick = () => search(page - 1);
el("inv-next").onclick = () => search(page + 1);
el("inv-lookup").onkeydown = event => {
    const current = event.target;
    if (event.key === "Enter" && current === input) {
        event.preventDefault();
        if (el("cod_art").value) el("quantita_inserita").focus();
        else search(1, true);
    } else if (event.key === "Escape") {
        event.preventDefault();
        closeResults();
        if (!el("cod_art").value) status.textContent = "";
        input.focus();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (current === input) list.firstChild?.focus();
        else if (list.contains(current)) {
            if (event.key === "ArrowDown") current.nextSibling?.focus();
            else (current.previousSibling || input).focus();
        }
    }
};
if (window.ZXing && window.initScanner) initScanner("scan-button","inv-search-input");
else el("scan-button").onclick = () => showPopupAlert("Scanner non disponibile. Digita il codice a barre.", "warning");
window.addEventListener("pagehide", () => window.stopScanner?.());
const editForm = el("formModificaMovimento");
async function openMovement(inv, id, nested) {
    const ticket = ++navigation;
    try {
        const response = await fetch(`/inventario/dati_movimento/${inv}/${id}`);
        const {dati_movimento:m} = await response.json();
        if (ticket !== navigation || (!nested && (activeId() !== String(inv) || document.querySelector(".modal.show")))) return;
        if (!m) throw new Error();
        editForm.dataset.inventarioId = inv;
        editForm.dataset.idMov = id;
        el("formCalcoloQuantita").classList.add("d-none");
        el("modCodiceArticolo").value = m.cod_art || "";
        el("modDescrizioneArticolo").value = m.descrizione || "";
        editQuantity.load(m);
        if (nested) openChild(edit, ticket);
        else modalFor(edit).show();
    } catch { showPopupAlert("Movimento non disponibile.", "danger"); }
}
el("modCalcolaFormula").onclick = () => el("formCalcoloQuantita").classList.toggle("d-none");
bindAction(edit, editForm.querySelector("[type=submit]"), "Salva modifiche", async () => {
    if (editQuantity.unchanged()) return true;
    const {inventarioId, idMov} = editForm.dataset;
    await postJSON(`/inventario/modifica_dati_movimento/${inventarioId}/${idMov}`, editQuantity.payload());
    if (activeId() === inventarioId) caricaUltimiInseriti(inventarioId);
    if (detail.dataset.inventarioId === inventarioId) aggiornaTabellaMovimenti(inventarioId);
    showPopupAlert("Movimento salvato.");
    return true;
}, editForm);

const dateModal = el("modaleModificaData");
function apriModaleModificaData(id, date) {
    el("nuovaDataInventario").value = date.split("-").reverse().join("-");
    el("inventarioIdPerModificaData").value = id;
    modalFor(dateModal).show();
}
bindAction(dateModal, el("salvaDataInventario"), "Salva", async () => {
    const id = el("inventarioIdPerModificaData").value;
    const nuova_data = el("nuovaDataInventario").value;
    if (!nuova_data) throw new Error("Seleziona una data valida.");
    await postJSON("/inventario/modifica_data/" + id, {nuova_data});
    popolaSelectInventari(id);
    aggiornaTabellaInventariEseguiti();
    return true;
});

const filesModal = el("modalSelezioneFile");
let selectedFile, importId, replaceImport;
filesModal.addEventListener("hidden.bs.modal", () => {
    selectedFile = importId = null;
    el("tabella-file-export").tBodies[0].replaceChildren();
});
bindAction(filesModal, el("btnConfermaFile"), "Importa", async () => {
    const inventario_id = importId, filename = selectedFile;
    if (!filename) return false;
    if (replaceImport) {
        if (!confirm("Sovrascrivere i dati importati per questo inventario?")) return false;
    }
    await postJSON("/inventario/importa_inventario", {inventario_id,filename,replace:replaceImport});
    aggiornaTabellaInventariEseguiti();
    showPopupAlert("Importazione completata.");
    return true;
}, null, true);

function showPopupAlert(message, category = "success", duration = 2800) {
    const container = el("popup-alert-container");
    const box = document.createElement("div");
    box.className = "alert alert-" + category;
    box.textContent = message;
    container.replaceChildren(box);
    setTimeout(() => box.remove(), duration);
}
const flashMessage = showPopupAlert;

document.addEventListener("DOMContentLoaded", () => {
    const selectInventario = document.getElementById("inventario-select");
    const btnNuovoInventario = document.getElementById("nuovo-inventario-btn");
    const contenitoreNuovo = document.getElementById("crea-inventario-container");
    const campoDataInventario = document.getElementById("data-inventario-attiva");
    const campoDepositoInventario = document.getElementById("dep-inventario-attivo");
    const hiddenInventarioId = document.getElementById("inventario-id-attivo");
    const gruppoData = document.getElementById("inventario-data-group");
    const fieldset = document.getElementById("fieldset-inserimento");

    document.querySelectorAll(".inventory-page input:not([type=date]), .inventory-modal input[type=number]").forEach(el => {
        el.addEventListener("focus", function() {
            this.select();
        });
    });

    function abilitaInserimento(data, dep, id) {
        if (campoDataInventario) {
            campoDataInventario.value = data;
        }
        if (campoDepositoInventario) {
            campoDepositoInventario.value = dep;
        }
        if (hiddenInventarioId) {
            hiddenInventarioId.value = id;
        }
        const hiddenDataInv = document.getElementById("data_inventario");
        if (hiddenDataInv) {
            hiddenDataInv.value = data; // non serve lo split, è già yyyy-mm-dd
        }
        const hiddenDep = document.getElementById("deposito");
        if (hiddenDep) {
            hiddenDep.value = dep;
        }
        gruppoData.style.display = "block";
        fieldset.disabled = false;

        caricaUltimiInseriti(id);
        aggiornaTabellaInventariEseguiti();

    }

    document.querySelector("#tabella-movimenti tbody")
      .addEventListener("click", async (e) => {
        const btn = e.target.closest(".btn-storico");
        if (!btn || btn.disabled) return; // ignora se non è un bottone valido

        const idMov = btn.dataset.id;

        // chiamiamo la funzione che carica e apre la modale
        await caricaEApriStorico(idMov);
      });



    const form = el("form-inventario");
    const amount = el("quantita_inserita");
    const counts = ["num_pedane","num_cartoni","num_pezzi_sciolti"].map(el);
    const countError = "Inserisci un numero intero da 0 a 2147483647.";
    const articleError = "Cerca e seleziona un articolo dall’elenco.";
    const inventoryError = "Seleziona di nuovo l’inventario.";
    const amountError = "Inserisci una quantità, ad esempio 2x6 + 3.";
    form.noValidate = true;
    form.addEventListener("input", event => {
        if (event.target === input) clearEntryError(input);
        if (event.target === amount || counts.includes(event.target)) {
            for (const f of counts) if (f.validity.valid) clearEntryError(f);
            if (amount.validity.valid) clearEntryError(amount);
        }
    });
    form.addEventListener("keydown", event => {
        if (event.key !== "Enter" || event.isComposing ||
            (event.target !== amount && !counts.includes(event.target))) return;
        event.preventDefault();
        if (!event.repeat && !fieldset.disabled) form.requestSubmit(el("inv-save"));
    });
    function validateEntry() {
        clearEntryErrors();
        if (!activeId() || !el("data_inventario").value || !el("deposito").value)
            markError(selectInventario, inventoryError);
        if (!el("cod_art").value) markError(input, articleError);
        const invalidCounts = counts.filter(f => !f.validity.valid);
        for (const f of invalidCounts) markError(f, countError);
        if (!invalidCounts.length && !amount.validity.valid)
            markError(amount, amount.value.trim() ? amount.validationMessage : amountError);
        return firstEntryError();
    }
    function serverErrors(data) {
        const fields = {
            inventario_id_attivo: selectInventario, deposito: selectInventario, data_inventario: selectInventario,
            cod_art: input, barcode_articolo: input, descrizione_articolo: input,
            quantita_inserita: amount, formula_quantita: amount, hidden_cpp: el("cpp"), hidden_ppc: el("ppc"),
            ...Object.fromEntries(counts.map(f => [f.id, f]))
        };
        for (const [name, messages] of Object.entries(data.form_errors || {})) {
            const field = fields[name];
            if (field) markError(field, Array.isArray(messages) ? messages.join(" ") : messages);
        }
        if (data.field && fields[data.field]) markError(fields[data.field], data.message);
    }
    form.onsubmit = async event => {
        event.preventDefault();
        if (fieldset.disabled) return;
        const invalid = validateEntry();
        if (invalid) return invalid.focus();
        const total = quantity.payload().quantita_inserita;
        const payload = new FormData(form);
        payload.set("quantita_inserita", total);
        payload.set("submit","1");
        fieldset.disabled = selectInventario.disabled = el("crea-inventario-btn").disabled = true;
        try {
            payload.set("csrf_token", await getCsrfToken());
            const response = await fetch(form.action, {method:"POST",body:payload,headers:{"X-Requested-With":"XMLHttpRequest"}});
            const data = await response.json();
            if (!data.success) {
                serverErrors(data);
                if (firstEntryError()) return;
                throw new Error(data.message);
            }
            resetCampiArticoloCompleto();
            caricaUltimiInseriti(activeId());
            aggiornaTabellaInventariEseguiti();
            showPopupAlert(data.message);
        } catch (error) {
            showPopupAlert(error.message || "Errore durante l’inserimento.", "danger");
        } finally {
            fieldset.disabled = selectInventario.disabled = el("crea-inventario-btn").disabled = false;
            const invalid = firstEntryError();
            if (invalid) invalid.focus();
            else if (!el("cod_art").value) input.focus();
        }
    };
    selectInventario.onchange = async () => {
        const id = selectInventario.value;
        resetCampiArticoloCompleto();
        fieldset.disabled = true;
        hiddenInventarioId.value = "";
        gruppoData.style.display = el("ultimi-inseriti-wrapper").style.display = "none";
        if (!id) return;
        try {
            const {inventario:inv} = await postJSON("/inventario/get_dati_inv", {inv_id:id});
            if (selectInventario.value === id) abilitaInserimento(inv.data_inventario, inv.deposito, id);
        } catch { showPopupAlert("Inventario non disponibile.", "danger"); }
    };
    if (selectInventario.value) selectInventario.onchange();
    else aggiornaTabellaInventariEseguiti();

    btnNuovoInventario.addEventListener("click", () => {
        contenitoreNuovo.classList.toggle("d-none"); // mostra/nasconde la sezione
    });


    document.getElementById("crea-inventario-btn").addEventListener("click", () => {
        const data = document.getElementById("data-nuovo-inventario").value;
        const deposito = document.getElementById("dep-nuovo-inventario").value;
        if (!data) {
            alert("Seleziona una data valida.");
            return;
        }

        fetch("/inventario/crea", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ data_inventario: data, deposito: deposito})
        })
        .then(res => res.json())
        .then(data => {
            if (!data.success) {
                alert("Errore nella creazione dell'inventario.");
                return;
            }

            const option = document.createElement("option");
            option.value = data.id;
            option.dataset.data = data.data;
            option.dataset.deposito = data.deposito;
            option.dataset.export_inventario = data.export_inventario;
            option.dataset.fix_movements = data.fix_movements;
            option.selected = true;
            option.textContent = `Inventario del ${data.data} - deposito ${data.deposito}`;

            const firstOption = selectInventario.querySelector("option[value='']");
            if (firstOption) firstOption.remove();

            const esisteGia = [...selectInventario.options].some(o => o.value == data.id);
            if (!esisteGia) {
                selectInventario.appendChild(option);
            } else {
                option.remove();
            }

            selectInventario.value = data.id;
            selectInventario.onchange();

            if (data.gia_esiste) {
                flashMessage("Inventario già esistente per la data selezionata. Riutilizzato.", "info");
            } else {
                flashMessage("Nuovo inventario creato con successo!", "success");
            }

            contenitoreNuovo.classList.add("d-none"); // nasconde la sezione
        })
        .catch(err => {
            console.error("Errore nella creazione dell'inventario:", err);
            alert("Si è verificato un errore durante la creazione del nuovo inventario.");
        });
    });

    el("pulisci-form").onclick = () => { resetCampiArticoloCompleto(); input.focus(); };
});
async function caricaEApriStorico(idMov) {
  const ticket = ++navigation;
  try {
    const res = await fetch(`/inventario/versioni/${idMov}`);
    if (!res.ok) throw new Error("Errore nella chiamata backend");
    const risultato = await res.json();
    if (ticket !== navigation) return;
    const storico = risultato.righe;

    const tbody = document.querySelector("#tbody-storico-modifiche");
    tbody.innerHTML = "";

    for (const s of storico) {
      // recupera username
      const username = await usernameById(s.utente_id);
      if (ticket !== navigation) return;
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${s.timestamp}</td>
        <td>${escapeCell(username)}</td>
        <td class="text-end">${s.quantita_inserita}<div class="small text-break">${escapeCell(s.formula_quantita)}</div></td>
        <td class="text-end">${s.num_pedane || ''}</td>
        <td class="text-end">${s.cpp || ''}</td>
        <td class="text-end">${s.num_cartoni || ''}</td>
        <td class="text-end">${s.ppc || ''}</td>
        <td class="text-end">${s.num_pezzi_sciolti || ''}</td>
      `;
      tbody.appendChild(tr);
    };


    if (ticket !== navigation) return;
    el("modaleStoricoModificheLabel").textContent = "Storico modifiche · " + (storico[0]?.articolo || idMov);
    openChild(el("modaleStoricoModifiche"), ticket);

  } catch (err) {
    console.error("Errore nel caricamento storico:", err);
    alert("Impossibile caricare lo storico delle modifiche.");
  }
}

async function usernameById(id) {
  try {
    const res = await fetch(`/inventario/username_by_id/${id}`);
    if (res.ok) {
      const userData = await res.json();
      return userData.username || "";
    }
  } catch (err) {
    console.warn("Errore fetch username:", err);
  }
  return "";
}

function caricaUltimiInseriti(inventarioId) {
    fetch(`/inventario/ultimi_inseriti/${inventarioId}`)
        .then(res => res.json())
        .then(data => {
            if (String(inventarioId) !== activeId()) return;
            const wrapper = el("ultimi-inseriti-wrapper");
            const tbody = document.getElementById("ultimi-inseriti-body");

            if (!data.success || !data.righe.length) {
                wrapper.style.display = "none";
                tbody.innerHTML = "";
                return;
            }

            tbody.innerHTML = "";
            data.righe.forEach(riga => {
                const tr = document.createElement("tr");
                tr.dataset.movimentoId = riga.id;       // utile per rimozione rapida
                tr.innerHTML = `
                    <td>${escapeCell(riga.cod_art)}</td>
                    <td>${escapeCell(riga.descrizione)}</td>
                    <td class="text-end">${riga.quantita}</td>
                    <td class="text-end">
                        <button class="btn btn-sm btn-warning btn-modifica-mov me-1"
                                data-inventario-id="${inventarioId}"
                                data-id-mov="${riga.id}"
                                data-cod="${escapeCell(riga.cod_art)}"
                                data-desc="${escapeCell(riga.descrizione)}"
                                data-quant="${riga.quantita}">
                            Modifica
                        </button>
                        <button class="btn btn-sm btn-danger btn-elimina-mov"
                                data-inventario-id="${inventarioId}"
                                data-movimento-id="${riga.id}">
                            Elimina
                        </button>
                    </td>
                `;

                tr.style.cursor = "pointer";
                tr.addEventListener("mouseenter", () => tr.classList.add("table-active"));
                tr.addEventListener("mouseleave", () => tr.classList.remove("table-active"));


                tr.onclick = event => {
                    if (!event.target.closest(".btn-elimina-mov")) openMovement(inventarioId, riga.id, false);
                };
                tbody.appendChild(tr);
            });
            tbody.querySelectorAll(".btn-elimina-mov").forEach(btn => {
                btn.addEventListener("click", async (e) => {
                    e.stopPropagation();

                    const inventarioId = btn.dataset.inventarioId;
                    const movimentoId = btn.dataset.movimentoId;


                    if (!confirm("Sei sicuro di voler eliminare questo movimento?")) return;

                    try {
                        const res = await fetch(`/inventario/elimina_movimento/${encodeURIComponent(inventarioId)}/${encodeURIComponent(movimentoId)}`, {
                            method: "DELETE",
                            headers: { "Accept": "application/json" }
                        });

                        if (!res.ok) {
                            const text = await res.text();
                            console.error("Errore eliminazione:", res.status, text);
                            alert("Errore durante l'eliminazione. Controlla i log.");
                            return;
                        }

                        // Rimuovi la riga dalla tabella (se presente)
                        const tr = btn.closest("tr");
                        if (tr) tr.remove();
                    } catch (err) {
                        console.error("Fetch delete error:", err);
                        alert("Errore di rete durante l'eliminazione.");
                    }
                });
            });

            wrapper.style.display = "block";
        })
        .catch(err => {
            console.warn("Errore nel caricamento degli ultimi articoli inseriti:", err);
        });
}

let movimentiController = null;


function aggiornaTabellaMovimenti(inventarioId) {
    if (!inventarioId) {
        console.warn("aggiornaTabellaMovimenti: ID non definito, chiamata ignorata.");
        return;
    }

    if (movimentiController) {
        movimentiController.abort();   // ❗ Cancella la fetch precedente
    }
    movimentiController = new AbortController();
    const signal = movimentiController.signal;

    const descFilterEl = document.getElementById("desc_filter");
    const codFilterEl = document.getElementById("cod_filter");


    const userFilter = el("user_filter");
    const selected = userFilter.value;
    const selectedLabel = userFilter.selectedOptions[0]?.text;
    const showMessage = message => {
        const tbody = el("tabella-movimenti").tBodies[0];
        tbody.replaceChildren();
        const cell = tbody.insertRow().insertCell();
        cell.colSpan = 8;
        cell.className = "text-center";
        cell.textContent = message;
    };

    fetch("/inventario/righe", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            inventario_id: inventarioId,   // ✅ CORRETTO
            desc_filter: descFilterEl ? descFilterEl.value.trim() : "",
            cod_filter: codFilterEl ? codFilterEl.value.trim() : "",
            user_filter: selected
        }),
        signal
    })
        .then(res => res.json())
        .then(data => {
            const tbody = document.querySelector("#tabella-movimenti tbody");
            if (!tbody || signal.aborted) return;

            tbody.innerHTML = "";

            if (!data.success) throw new Error(data.error);
            userFilter.replaceChildren(new Option("Tutti gli utenti", ""),
                ...data.utenti.map(u => new Option(`${u.nome || "Utente"} · #${u.id}`, u.id)));
            userFilter.value = selected;
            if (userFilter.selectedIndex < 0) {
                userFilter.add(new Option(selectedLabel, selected, false, true));
            }
            if (!data.righe.length) return showMessage("Nessun movimento trovato.");

            const righePromises = data.righe.map(async (r) => {
                const tr = document.createElement("tr");

                try {

                    const utente = r.utente_id == null ? "—" : `${r.username || "Utente"} · #${r.utente_id}`;

                    const storicoBtnHtml = `
                        <button
                            class="btn btn-sm btn-outline-info btn-storico"
                            data-id="${r.id}"
                            ${r.has_versions ? "" : "disabled"}
                        >
                            <i class="bi bi-search"></i>
                        </button>
                    `;

                    tr.innerHTML = `
                        <td>${escapeCell(r.cod_art)}</td>
                        <td>${escapeCell(r.descrizione || '')}</td>
                        <td class="text-end">${r.quantita}</td>
                        <td class="text-end">${escapeCell(r.barcode || '')}</td>
                        <td class="text-end">${escapeCell(utente)}</td>
                        <td>${escapeCell(r.data_ora)}</td>
                        <td class="text-center">${storicoBtnHtml}</td>
                        <td class="text-end">
                            <button class="btn btn-sm btn-info btn-modifica-movimento me-1" data-id_mov="${r.id}">Modifica</button>
                            <button class="btn btn-sm btn-danger btn-elimina-movimento" data-id_mov="${r.id}">Elimina</button>
                        </td>
                    `;

                    tbody.appendChild(tr);

                } catch (err) {
                    console.error(`Errore nel recupero utente per movimento ID ${r.id}:`, err);
                }
            });

            Promise.all(righePromises).then(() => {

                tbody.querySelectorAll(".btn-modifica-movimento").forEach(btn => {
                    btn.onclick = () => openMovement(inventarioId, btn.dataset.id_mov, true);
                });

                tbody.querySelectorAll(".btn-elimina-movimento").forEach(btn => {
                    btn.addEventListener("click", e => {
                        const idMov = btn.dataset.id_mov;

                        const modale = document.getElementById("modaleDettaglioInventario");
                        const inventarioId = modale ? modale.dataset.inventarioId : null;

                        if (!inventarioId) {
                            console.error("Elimina movimento: inventarioId non trovato!");
                            return;
                        }

                        if (!confirm("Vuoi eliminare il movimento selezionato?")) return;

                        fetch(`/inventario/elimina_movimento/${inventarioId}/${idMov}`, {
                            method: "DELETE"
                        })
                            .then(res => res.json())
                            .then(data => {
                                if (!data.success) {
                                    alert("Errore nell'eliminazione del movimento.");
                                    return;
                                }

                                aggiornaTabellaInventarioAggregato(inventarioId);
                                aggiornaTabellaMovimenti(inventarioId);
                            });
                    });
                });
            });

        })
        .catch(err => {
            if (err.name === "AbortError") {
                // Richiesta annullata dal debounce → ignora completamente
                return;
            }
            if (!signal.aborted) showMessage("Impossibile caricare i movimenti.");
            console.error("Errore nel caricamento righe movimenti:", err);
        });
}

function debounce(fn, delay = 300) {
    let timer = null;
    return function (...args) {
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(this, args), delay);
    };
}


function aggiornaTabellaInventariEseguiti() {
    fetch("/inventario/lista_inventari")
        .then(res => res.json())
        .then(data => {
            const tbody = document.querySelector("#tabella-inventari-eseguiti tbody");
            tbody.innerHTML = "";

            data.inventari.forEach(inv => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${inv.id}</td>
                    <td>${inv.data}</td>
                    <td>${escapeCell(inv.deposito)}</td>
                    <td class="text-end">${inv.num_righe}</td>
                    <td class="text-center">${inv.export_inventario ? '<i class="bi bi-check-lg text-success" title="Esportato"></i>' : '<i class="bi bi-x-lg text-danger" title="Non esportato"></i>'}</td>
                    <td class="text-center">${inv.fix_movements ? '<i class="bi bi-check-lg text-success" title="Corretto"></i>' : '<i class="bi bi-x-lg text-danger" title="Non corretto"></i>'}</td>
                    <td>
                        <button class="btn btn-sm btn-warning btn-modifica me-1" data-id="${inv.id}" data-data="${inv.data}">Modifica</button>
                        <button class="btn btn-sm btn-danger btn-elimina" data-id="${inv.id}">Elimina</button>
                        <button class="btn btn-sm btn-info btn-importa" data-id="${inv.id}">Importa</button>
                        <button class="btn btn-sm btn-info btn-rettifica" data-id="${inv.id}">Rettifica</button>
                        <button class="btn btn-sm btn-info btn-esporta-rettifiche" data-id="${inv.id}">Esporta</button>
                    </td>
                `;
                tr.dataset.id = inv.id;
                tr.dataset.data = inv.data;
                tr.dataset.deposito = inv.deposito;

                tr.style.cursor = "pointer";
                tr.addEventListener("mouseenter", () => tr.classList.add("table-active"));
                tr.addEventListener("mouseleave", () => tr.classList.remove("table-active"));

                tbody.appendChild(tr);
            });

            // 🔁 Aggiunta EventListener ai pulsanti dopo che le righe sono state aggiunte
            tbody.querySelectorAll(".btn-modifica").forEach(btn => {
                btn.addEventListener("click", (e) => {
                    e.stopPropagation(); // ✅ evita di aprire la modale dettaglio
                    const id = btn.dataset.id;
                    const data = btn.dataset.data;
                    apriModaleModificaData(id, data);
                });
            });

            tbody.querySelectorAll(".btn-elimina").forEach(btn => {
                btn.addEventListener("click", (e) => {
                    e.stopPropagation();
                    const id = btn.dataset.id;

                    if (confirm(`Sei sicuro di voler eliminare l'inventario #${id}?. Questo comporterà la cancellazione di tutte le righe associate, Procedere?`)) {
                        fetch(`/inventario/elimina/${id}`, {
                            method: "DELETE"
                        })
                        .then(res => res.json())
                        .then(data => {
                            if (data.success) {
                                aggiornaTabellaInventariEseguiti();
                            } else {
                                alert("Errore nell'eliminazione.");
                            }
                        })
                        .catch(err => {
                            console.error("Errore durante l'eliminazione:", err);
                        });
                    }
                });
            });

            tbody.querySelectorAll(".btn-esporta-rettifiche").forEach(btn => {
                btn.addEventListener("click", async (e) => {
                    e.stopPropagation();
                    const id = btn.dataset.id;

                    // 1️⃣ Conferma iniziale
                    if (!confirm(`Procedo con l'esportazione delle rettifiche dell'inventario #${id}?`)) {
                        return;
                    }

                    // 2️⃣ Chiedi la data con la modale Bootstrap
                    const dataScelta = await chiediDataConBootstrap(id);

                    if (!dataScelta) {
                        alert("Operazione annullata: nessuna data selezionata.");
                        return;
                    }

                    // 3️⃣ Invio al backend
                    const response = await fetch(`/inventario/esporta_rettifiche`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ inventario_id: id, data_rettifica: dataScelta })
                    });

                    if (!response.ok) {
                        alert("Errore nell'esportazione delle rettifiche.");
                        return;
                    }

                    alert(`Esportazione completata per la data ${dataScelta}!`);
                });
            });


            tbody.querySelectorAll(".btn-importa").forEach(btn => {
                btn.addEventListener("click", async(e) => {
                    e.stopPropagation();
                    const id = btn.dataset.id;
                    const requestId = ++navigation;

                    // 1️⃣ Check preliminare sul server
                    const checkResponse = await fetch("/inventario/check_import_esistente", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ inventario_id: id })
                    });

                    const checkData = await checkResponse.json();


                    // 2️⃣ Recupera lista file dal server
                    const filesResponse = await fetch("/exported/lista_export");
                    const data = await filesResponse.json();

                    if (requestId !== navigation || document.querySelector(".modal.show")) return; // 👈 DEBUG

                    if (data.error) {
                        alert("Errore: " + data.error);
                        return;
                    }

                    // 3️⃣ Popola tabella nella modale
                    const tbody = document.querySelector("#tabella-file-export tbody");
                    tbody.innerHTML = "";

                    selectedFile = null;
                    importId = id;
                    replaceImport = checkData.exists;

                    data.files.forEach(file => {
                        const tr = document.createElement("tr");
                        tr.innerHTML = `
                            <td>${escapeCell(file.name)}</td>
                            <td class="text-end">${file.size} KB</td>
                            <td class="text-end">${file.mtime}</td>
                        `;
                        tr.addEventListener("click", () => {
                            if (el("btnConfermaFile").textContent === "Attendere…") return;
                            tbody.querySelectorAll("tr").forEach(row => row.classList.remove("table-active"));
                            tr.classList.add("table-active");
                            selectedFile = file.name;
                            document.querySelector("#btnConfermaFile").disabled = false;
                        });
                        tbody.appendChild(tr);
                    });


                    modalFor(filesModal).show();
                });
            });

            tbody.querySelectorAll(".btn-rettifica").forEach(btn => {
                btn.addEventListener("click", async(e) => {
                    e.stopPropagation();
                    const id = btn.dataset.id;

                    // 1️⃣ Check preliminare sul server
                    const checkResponse = await fetch("/inventario/check_fix_esistente", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ inventario_id: id })
                    });

                    const checkData = await checkResponse.json();

                    // 2️⃣ Se esistono già dati, chiedi conferma
                    if (checkData.exists) {
                        const conferma = confirm("Esistono già movimenti di rettifica per questo inventario.\nVuoi sovrascriverli?");
                        if (!conferma) return;
                        const response= await fetch("/inventario/pulisci_fix", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ inventario_id: id })
                        });
                        if (!response.ok) {
                            alert("Errore nel pulire le rettifiche esistenti.");
                            return
                        }
                        const clear_fm= await fetch("/inventario/clear_rettifica", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ inventario_id: id })
                        });
                        if (!clear_fm.ok) {
                            alert("Errore nel reset del flag rettifiche esistenti.");
                            return
                        }
                    }

                    const rettifica = await fetch("/inventario/rettifica", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({inventario_id: id})
                    });
                    if (!rettifica.ok) {
                        alert("Errore di rete o risposta non valida dal server.");
                        return;
                    }

                    const set_fm= await fetch("/inventario/set_rettifica", {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ inventario_id: id })
                        });
                        if (!set_fm.ok) {
                            alert("Errore nel set del flag rettifiche esistenti.");
                            return
                        }

                    const data = await rettifica.json();

                    if (data.success) {
                        aggiornaTabellaInventariEseguiti();
                        flashMessage(`Rettifica completata con successo! (${data.rettifiche || 0} movimenti)`, "success");
                    } else {
                        alert(data.message || "Errore nella rettifica.");
                    }
                });
            });
        });
}

const debouncedFilter = debounce(() => {
    const id = detail.dataset.inventarioId;
    if (id && detail.classList.contains("show")) aggiornaTabellaMovimenti(id);
}, 300);

document.getElementById("desc_filter").addEventListener("input", debouncedFilter);
document.getElementById("cod_filter").addEventListener("input", debouncedFilter);


el("user_filter").addEventListener("change", () => aggiornaTabellaMovimenti(detail.dataset.inventarioId));

// Click su riga inventario -> apre modale
document.querySelector("#tabella-inventari-eseguiti tbody").addEventListener("click", function (e) {
    const riga = e.target.closest("tr");
    if (!riga || e.target.closest("button")) return;

    ++navigation;
    el("tabella-movimenti").tBodies[0].replaceChildren();
    el("tabella-inventario-aggregato").tBodies[0].replaceChildren();
    el("desc_filter").value = el("cod_filter").value = "";
    el("user_filter").replaceChildren(new Option("Tutti gli utenti", ""));
    el("filtri-movimenti").classList.remove("d-none");
    const inventarioId = riga.dataset.id;
    const dataInventario = riga.dataset.data;
    const depositoInventario = riga.dataset.deposito;


    const modaleDett = document.getElementById("modaleDettaglioInventario");

    if (modaleDett) {
        const spanId = document.getElementById("dettaglio-id-inventario");
        const spanData = document.getElementById("dettaglio-data-inventario");
        const spanDeposito = document.getElementById("dettaglio-deposito-inventario");

        if (spanId && spanData && spanDeposito) {
            spanId.textContent = inventarioId;
            spanData.textContent = dataInventario;
            spanDeposito.textContent = depositoInventario;
        }
    }

    // Mostra tabella movimenti di default
    document.getElementById("tabella-movimenti").classList.remove("d-none");
    document.getElementById("tabella-inventario-aggregato").classList.add("d-none");
    document.getElementById("filtro-visualizza").value = "movimenti";

    aggiornaTabellaMovimenti(inventarioId);

    const modaleEl = document.getElementById("modaleDettaglioInventario");
    modaleEl.dataset.inventarioId = inventarioId;

    const modale = modalFor(modaleEl);
    modale.show();

});

document.getElementById("filtro-visualizza").addEventListener("change", function () {
    const inventarioId = document.getElementById("modaleDettaglioInventario").dataset.inventarioId;
    console.warn(`inventarioID letto: ${inventarioId}`);
    ++navigation;
    const valore = this.value;

    el("filtri-movimenti").classList.toggle("d-none", valore !== "movimenti");
    if (valore === "movimenti") {
        document.getElementById("tabella-movimenti").classList.remove("d-none");
        document.getElementById("tabella-inventario-aggregato").classList.add("d-none");
        aggiornaTabellaMovimenti(inventarioId);
    } else {
        document.getElementById("tabella-movimenti").classList.add("d-none");
        document.getElementById("tabella-inventario-aggregato").classList.remove("d-none");
        aggiornaTabellaInventarioAggregato(inventarioId);
    }
});

function chiediDataConBootstrap(id) {
    return new Promise((resolve) => {
        const modalEl = document.getElementById('modalDataRettifica');
        const testoEl = document.getElementById('testoDataRettifica');
        const inputEl = document.getElementById('inputDataRettifica');
        const btnConferma = document.getElementById('btnConfermaDataRettifica');

        testoEl.textContent = `Seleziona la data per registrare le modifiche dell'inventario #${id}`;
        const now = new Date();
        inputEl.valueAsDate = new Date(now.getTime() - now.getTimezoneOffset() * 60000);


        const modal = modalFor(modalEl);
        let chosen = null;
        modalEl.addEventListener("shown.bs.modal", () => {
            btnConferma.disabled = false;
            btnConferma.textContent = "Conferma";
            btnConferma.onclick = () => {
                if (!inputEl.value) return inputEl.focus();
                chosen = inputEl.value.replaceAll("-", "").slice(2);
                modal.hide();
            };
        }, {once:true});
        modalEl.addEventListener("hidden.bs.modal", () => {
            btnConferma.onclick = null;
            btnConferma.disabled = true;
            resolve(chosen);
        }, {once:true});
        modal.show();
    });
}
function aggiornaTabellaInventarioAggregato(inventarioId) {
    if (!inventarioId) {
        console.warn("aggiornaTabellaInventarioAggregato: ID non definito, chiamata ignorata.");
        return;
    }


    fetch(`/inventario/inventario_aggregato/${inventarioId}`)
        .then(res => res.json())
        .then(data => {
            if (detail.dataset.inventarioId !== String(inventarioId)) return;
            const tbody = el("tabella-inventario-aggregato").tBodies[0];
            tbody.innerHTML = "";


            data.inventario.forEach(r => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td>${escapeCell(r.cod_art)}</td>
                    <td>${escapeCell(r.descrizione)}</td>
                    <td class="text-end">${r.quantita}</td>
                    <td class="text-end">
                        <button class="btn btn-sm btn-info btn-movimenti me-1" data-cod_art="${escapeCell(r.cod_art)}">Movimenti</button>
                        <button class="btn btn-sm btn-danger btn-elimina-articolo" data-cod_art="${escapeCell(r.cod_art)}">Elimina</button>
                    </td>
                `;
                tbody.appendChild(tr);
            });

            // ✅ Aggiungi i listener solo dopo che i pulsanti sono nel DOM
            tbody.querySelectorAll(".btn-movimenti").forEach(btn => {
                btn.addEventListener("click", e => {
                    const codArt = btn.dataset.cod_art;
                    const inventarioId = document.getElementById("modaleDettaglioInventario").dataset.inventarioId;



                    const ticket = ++navigation;
                    fetch(`/inventario/movimenti_articolo/${inventarioId}/${codArt}`)
                        .then(res => res.json())
                        .then(data => {
                            if (ticket !== navigation) return;
                            const tbodyMov = document.getElementById("tbody-movimenti-articolo");
                            tbodyMov.innerHTML = "";

                            if (data.success) {
                                data.movimenti.forEach(m => {
                                    const tr = document.createElement("tr");
                                    tr.innerHTML = `
                                        <td>${m.data}</td>
                                        <td class="text-end">${escapeCell(m.descrizione)}</td>
                                        <td class="text-end">${escapeCell(m.utente)}</td>
                                        <td>${m.quantita}</td>
                                    `;
                                    tbodyMov.appendChild(tr);
                                });


                                openChild(el("modaleMovimentiArticolo"), ticket);
                            } else {
                                alert("Errore nel recupero dei movimenti.");
                            }
                        });
                });
            });
            tbody.querySelectorAll(".btn-elimina-articolo").forEach(btn => {
                btn.addEventListener("click", e => {
                    const codArt = btn.dataset.cod_art;
                    const inventarioId = document.getElementById("modaleDettaglioInventario").dataset.inventarioId;

                    if (confirm(`Vuoi eliminare tutti i movimenti relativi all'articolo ${codArt}?`)) {
                        fetch(`/inventario/elimina_movimenti/${inventarioId}/${codArt}`, {
                            method: "DELETE"
                        })
                        .then(res => res.json())
                        .then(data => {
                            if (data.success) {
                                aggiornaTabellaInventarioAggregato(inventarioId);
                                aggiornaTabellaMovimenti(inventarioId);
                            } else {
                                alert("Errore nell'eliminazione dei movimenti.");
                            }
                        })
                        .catch(err => {
                            console.error("Errore:", err);
                        });
                    }
                });
            });

        })
        .catch(err => {
            console.error("Errore nel caricamento inventario aggregato:", err);
        });
}

async function getCsrfToken() {
    const res = await fetch('/inventario/get_csrf_token');
    const data = await res.json();
    return data.csrf_token;
}

function popolaSelectInventari(idSelezionato = null) {
    fetch("/inventario/lista_inventari")
        .then(res => res.json())
        .then(data => {
            const select = document.getElementById("inventario-select");
            select.innerHTML = `<option value="" disabled>-- Seleziona inventario --</option>`;

            data.inventari.forEach(inv => {
                const option = document.createElement("option");
                option.value = inv.id;
                option.textContent = inv.data + " · Deposito " + inv.deposito;
                option.dataset.export_inventario = inv.export_inventario;
                option.dataset.fix_movements = inv.fix_movements;
                // Aggiungi dataset extra se serve (es. num_righe, ecc.)
                option.dataset.data = inv.data;

                if (idSelezionato && String(inv.id) === String(idSelezionato)) {
                    option.selected = true;
                }

                select.appendChild(option);
            });

            // Se è stato selezionato, lancia evento di change per aggiornare tutto
            if (idSelezionato) {
                select.dispatchEvent(new Event('change'));
            }
        });
}

})();
