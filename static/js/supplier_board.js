(() => {
 const $ = id => document.getElementById(id);
 const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let data = {columns:[],cards:[],sections:[]}, editing = null, saving = false, generation = 0, dragId = null, sectionUi;
 let fields, supplierLookup, historyOpen=false, historyGeneration=0, historyPage=0;
 let initialCard=Number(new URLSearchParams(location.search).get('card_id'))||null;
 if(initialCard){const url=new URL(location.href);url.searchParams.delete('card_id');history.replaceState(history.state,'',url);}
 async function api(url, options={}) {
  const res = await fetch(url, {credentials:'same-origin',cache:'no-store',headers:options.body instanceof FormData?{}:{'Content-Type':'application/json'},...options});
  const json = await res.json().catch(()=>({}));
  if (!res.ok || json.ok === false) throw Error(json.error || `HTTP ${res.status}`);
  return json;
 }
 const options = current => data.columns.map(c=>`<option value="${c.id}" ${c.id===current?'selected':''}>${esc(c.name)}</option>`).join('');
 function activityBadges(card){
  const tasks=card.activity_tasks||[];if(!tasks.length)return '';
  return `<div class="supplier-activity-badges" aria-label="Stato attività lanciate">${tasks.map(task=>{
   const done=task.status==='completed',skip=task.status==='not_required',unclaimed=task.status==='pending'&&!task.owner;
   const symbol=done?'✓':skip?'–':unclaimed?'●':'×',state=done?'completed':skip?'not-required':unclaimed?'unclaimed':'incomplete';
   const detail=done?'Eseguita':skip?'Non necessaria':unclaimed?'Non presa in carico':`In corso${task.owner?' · '+task.owner:''}`;
   return `<a class="supplier-activity-badge ${state}" href="/activities?activity=${task.id}" title="${esc(task.title)} · ${esc(detail)}"><span aria-hidden="true">${symbol}</span><span>${esc(task.title)}</span></a>`;
  }).join('')}</div>`;
 }
 function cardAttachments(card){
  const attachments=card.attachments||[];if(!attachments.length)return '';
  return `<div class="supplier-board-attachments" aria-label="Allegati scheda"><strong>Allegati</strong>${attachments.map(file=>`<a href="${esc(file.url)}" download="${esc(file.filename)}" aria-label="Scarica allegato ${esc(file.filename)}">${esc(file.filename)}</a>`).join('')}</div>`;
 }
 function lotPhotos(card){
  const photos=card?.lot_photos||[];
  return photos.length?`<section class="supplier-lot-photos"><strong>Foto dei lotti (${photos.length})</strong><div>${photos.map(photo=>`<a href="${esc(photo.url)}" target="_blank" rel="noopener"><img src="${esc(photo.url)}" alt="${esc(photo.label)}" loading="lazy"><span>${esc(photo.label)} · ${esc(photo.received_on)}${photo.previous_cycle?' · lavorazione precedente':''}</span></a>`).join('')}</div></section>`:'';
 }
 function render() {
  SupplierBoardSections.disposeHints();
  const query = $('supplierFilter').value.trim().toLocaleLowerCase();
  const cards = data.cards.filter(card=>[card.title,card.supplier_name,card.reference,card.notes,...(card.sections||[]).flatMap(section=>[section.name,section.text])].some(value=>String(value||'').toLocaleLowerCase().includes(query)));
  $('supplierColumnTabs').innerHTML = data.columns.map(column=>`<button type="button" data-column-tab="${column.id}">${esc(column.name)} (${cards.filter(card=>card.column_id===column.id).length})</button>`).join('');
  $('supplierColumns').innerHTML = data.columns.map(column=>`<div class="kiosk-col" data-supplier-column="${column.id}"><div class="kiosk-col__head"><div class="kiosk-col__title">${esc(column.name)}</div><span class="kiosk-col__count">${cards.filter(card=>card.column_id===column.id).length}</span></div><div class="kiosk-col__body">${cards.filter(card=>card.column_id===column.id).map(card=>`
   <article class="order-card supplier-card" data-card="${card.id}" tabindex="0" aria-label="Apri ${esc(card.title)}" draggable="${!matchMedia('(pointer: coarse)').matches}">
    <h2>${esc(card.title)}</h2>${card.supplier_name?`<div class="supplier-card-meta">${esc(card.supplier_name)}</div>`:''}
    ${card.expected_date?`<div class="supplier-card-meta">Arrivo: ${esc(card.expected_date.split('-').reverse().join('/'))}</div>`:''}${card.reference?`<div class="supplier-card-meta">Rif. ${esc(card.reference)}</div>`:''}
    ${card.notes?`<p>${esc(card.notes.slice(0,180))}${card.notes.length>180?'…':''}</p>`:''}${card.is_archived?'<span class="badge bg-secondary">Archiviata</span>':''}
    ${card.is_draft?'<span class="badge bg-warning text-dark">Bozza ordine</span>':''}
    <div class="supplier-section-badges">${SupplierBoardSections.badges(card)}</div>
    ${activityBadges(card)}
    ${card.order_pdf_url?`<a class="supplier-card-pdf-link" href="${esc(card.order_pdf_url)}" target="_blank" rel="noopener">PDF ordine allegato</a>`:''}
    ${cardAttachments(card)}${lotPhotos(card)}
    <div class="supplier-card-footer"><label class="visually-hidden" for="supplierMove${card.id}">Sposta ${esc(card.title)}</label><select class="form-select" id="supplierMove${card.id}" data-move="${card.id}">${options(card.column_id)}</select></div>
   </article>`).join('') || '<div class="kiosk-empty">Nessuna scheda</div>'}</div></div>`).join('');
  $('supplierColumnTabs').querySelectorAll('button').forEach(button=>button.onclick=()=>{
   $('supplierColumns').querySelector(`[data-supplier-column="${button.dataset.columnTab}"]`).scrollIntoView({behavior:'smooth',block:'nearest',inline:'start'});
   $('supplierColumnTabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
  });
  $('supplierColumns').querySelectorAll('[data-card]').forEach(element=>{
   const card = data.cards.find(c=>c.id===Number(element.dataset.card));
   element.onclick = event=>{if(!event.target.closest('select,label,a,button'))openCard(card);};
   element.onkeydown = event=>{if(event.target===element && ['Enter',' '].includes(event.key)){event.preventDefault();openCard(card);}};
   element.ondragstart = event=>{if(event.target.closest('select')){event.preventDefault();return;}dragId=card.id;event.dataTransfer.setData('text/plain',String(card.id));};
   element.ondragend = ()=>dragId=null;
  });
  $('supplierColumns').querySelectorAll('[data-move]').forEach(select=>select.onchange=async()=>{select.disabled=true;await moveCard(Number(select.dataset.move),Number(select.value));});
  $('supplierColumns').querySelectorAll('[data-supplier-column]').forEach(column=>{
   column.ondragover = event=>{if(dragId)event.preventDefault();};
   column.ondrop = event=>{event.preventDefault();if(dragId)moveCard(dragId,Number(column.dataset.supplierColumn));dragId=null;};
  });
  SupplierBoardSections.bindHints(cards);
 }
 async function reload() {
  const request = ++generation;
  try {const result=await api('/supplier-orders/api/board'+($('supplierArchived').checked?'?archived=1':''));if(request!==generation)return;data=result;render();$('supplierFeedback').textContent='';if(initialCard){const card=data.cards.find(row=>row.id===initialCard);initialCard=null;if(card)openCard(card);}}
  catch(error){if(request===generation)$('supplierFeedback').textContent=error.message;}
 }
 async function moveCard(id,columnId) {
  try {await api(`/supplier-orders/api/board/cards/${id}`,{method:'PUT',body:JSON.stringify({column_id:columnId,revision:data.cards.find(c=>c.id===id).order_revision})});await reload();}
  catch(error){$('supplierFeedback').textContent=error.message;render();}
 }
 function openCard(card=null) {
  SupplierBoardSections.hideHints();
  editing = card;
  $('supplierCardHistory').hidden=!card;
  $('supplierCardArrival').hidden=!card||card.is_draft||card.is_archived;
  $('supplierCardArrival').dataset.cardId=card?.id||'';
  if($('supplierCardActivityBadges'))$('supplierCardActivityBadges').innerHTML=card?activityBadges(card):'';
  if($('supplierCardLotPhotos'))$('supplierCardLotPhotos').innerHTML=lotPhotos(card);
  $('supplierCardDelete').hidden = !card;
  $('supplierCardEditOrder').hidden = !card?.order_edit_url || card.is_archived;
  if (card?.order_edit_url) $('supplierCardEditOrder').href = card.order_edit_url;
  else $('supplierCardEditOrder').removeAttribute('href');
  $('supplierCardName').readOnly = card?.order_kind === 'generated';
  $('supplierCardPdf').hidden = !card?.order_pdf_url;
  if (card?.order_pdf_url) {
   $('supplierCardPdfOpen').href = card.order_pdf_url;
   $('supplierCardPdfDownload').href = card.order_pdf_url+'?download=1';
  } else {
   $('supplierCardPdfOpen').removeAttribute('href'); $('supplierCardPdfDownload').removeAttribute('href');
  }
  const lines = card?.order_lines || [];
  $('supplierCardOrderLines').hidden = !lines.length;
  $('supplierCardOrderLines').innerHTML = lines.length ? '<h6>Prodotti ordinati</h6>' + lines.map(line => `<p><strong>${esc(line.description)}</strong><br>${esc(line.matrix_code)}${line.subgroup_name ? ' · '+esc(line.subgroup_name) : ''}<br>Da ordinare: <strong>${esc(line.quantity)}</strong> · Giacenza alla creazione: ${esc(line.stock_at_order)}</p>`).join('') : '';
  $('supplierCardTitle').textContent=card?'Modifica scheda':'Nuova scheda fornitore';
  $('supplierCardName').value=card?.title||'';$('supplierCardNotes').value=card?.notes||'';$('supplierCardReference').value=card?.reference||'';$('supplierCardDate').value=card?.expected_date||'';
  $('supplierCardColumn').innerHTML=options(card?.column_id||data.columns[0]?.id);
  supplierLookup.reset(card);
  $('supplierCardError').textContent='';$('supplierCardArchive').hidden=!card;
  $('supplierCardArchive').textContent=card?.is_archived?'Ripristina scheda':'Archivia scheda';
  sectionUi.reset(card);
  fields.reset(card);
  bootstrap.Modal.getOrCreateInstance($('supplierCardModal')).show();
 }
 function historyValue(value){
  if(value===null||value===undefined||value==='')return '—';if(typeof value==='boolean')return value?'Sì':'No';
  if(Array.isArray(value))return value.length?value.map(historyValue).join('\n\n'):'—';
  if(typeof value==='object')return Object.entries(value).filter(([key])=>key!=='id').map(([key,v])=>`${key.replaceAll('_',' ')}: ${historyValue(v)}`).join('\n');
  return String(value);
 }
 async function loadHistory(){
  if(!editing)return;
  const token=++historyGeneration,cardId=editing.id,page=historyPage+1;
  $('supplierHistoryMore').disabled=true;$('supplierHistoryError').textContent='Caricamento…';
  try{
   const result=await api(`/supplier-orders/api/board/cards/${cardId}/history?page=${page}`);
   if(token!==historyGeneration||!historyOpen)return;
   const html=result.events.map(event=>`<article class="supplier-history-event"><strong>${esc(event.action)}</strong><div>${esc(event.actor)} · ${esc(new Date(event.at).toLocaleString('it-IT',{timeZone:'Europe/Rome'}))}</div>${Object.keys(event.changes||{}).length?`<details><summary>Dettagli della modifica</summary>${Object.entries(event.changes).map(([field,change])=>`<div class="supplier-history-change"><strong>${esc(field)}</strong><div><span>Prima</span><pre>${esc(historyValue(change.prima))}</pre></div><div><span>Dopo</span><pre>${esc(historyValue(change.dopo))}</pre></div></div>`).join('')}</details>`:''}</article>`).join('');
   if(page===1)$('supplierHistoryEvents').innerHTML='';
   $('supplierHistoryEvents').insertAdjacentHTML('beforeend',html||(!historyPage?'<p>Nessuna azione registrata dall’attivazione della cronologia.</p>':''));
   historyPage=page;$('supplierHistoryMore').hidden=!result.has_more;$('supplierHistoryMore').textContent='Carica altre azioni';$('supplierHistoryError').textContent='';
  }catch(error){if(token===historyGeneration){$('supplierHistoryError').textContent=error.message;$('supplierHistoryMore').hidden=false;$('supplierHistoryMore').textContent='Riprova';}}
  finally{if(token===historyGeneration)$('supplierHistoryMore').disabled=false;}
 }
 function openHistory(){
  if(saving||!editing||historyOpen)return;
  historyOpen=true;supplierLookup.cancel();
  const cardModal=$('supplierCardModal');
  cardModal.addEventListener('hidden.bs.modal',()=>bootstrap.Modal.getOrCreateInstance($('supplierHistoryModal')).show(),{once:true});
  bootstrap.Modal.getOrCreateInstance(cardModal).hide();
 }
 async function saveCard(archive=false) {
  if(saving || sectionUi.editing())return;
  try{supplierLookup.validate();}catch(error){$('supplierCardError').textContent=error.message;return;}
  if(!$('supplierCardName').value.trim()){$('supplierCardError').textContent='Inserisci il titolo della scheda.';return;}
  saving=true;$('supplierCardSave').disabled=true;$('supplierCardArchive').disabled=true;$('supplierCardError').textContent='';
  try {
  const payload={title:$('supplierCardName').value,notes:$('supplierCardNotes').value,reference:$('supplierCardReference').value,expected_date:$('supplierCardDate').value,column_id:Number($('supplierCardColumn').value),supplier_id:$('supplierRegistry').value?Number($('supplierRegistry').value):null,is_archived:archive?!editing?.is_archived:editing?.is_archived||false,sections:sectionUi.payload(),...(editing?{revision:editing.order_revision}:{})};
   await api('/supplier-orders/api/board/cards'+(editing?`/${editing.id}`:''),{method:editing?'PUT':'POST',body:fields.multipart(payload)});
   saving=false;bootstrap.Modal.getInstance($('supplierCardModal')).hide();await reload();
  } catch(error){$('supplierCardError').textContent=error.message;}
  finally{saving=false;$('supplierCardSave').disabled=false;$('supplierCardArchive').disabled=false;}
 }
 async function deleteCard() {
  if (saving || !editing) return;
  if (!window.confirm(`Eliminare definitivamente la scheda «${editing.title}», le righe e il PDF allegato?`)) return;
  saving=true; $('supplierCardDelete').disabled=true; $('supplierCardSave').disabled=true; $('supplierCardArchive').disabled=true;
  try {
   await api(`/supplier-orders/api/board/cards/${editing.id}`,{method:'DELETE'});
   saving=false;bootstrap.Modal.getInstance($('supplierCardModal')).hide();await reload();
  } catch(error) {$('supplierCardError').textContent=error.message;}
  finally {saving=false;$('supplierCardDelete').disabled=false;$('supplierCardSave').disabled=false;$('supplierCardArchive').disabled=false;}
 }
 document.addEventListener('DOMContentLoaded',()=>{
  fields=SupplierCardFields.create('supplierCard');
  supplierLookup=SupplierCardLookup.create({api,onSelect:item=>{if(!$('supplierCardName').value)$('supplierCardName').value=item.display_name;}});
  if(new URLSearchParams(location.search).get('archived')==='1')$('supplierArchived').checked=true;
  sectionUi=SupplierBoardSections.create({api,getData:()=>data,reload});
  const cardModal = $('supplierCardModal');
  if (cardModal.parentElement !== document.body) document.body.appendChild(cardModal);
  cardModal.addEventListener('show.bs.modal',()=>document.body.classList.add('supplier-card-modal-open'));
  $('supplierNew').onclick=()=>openCard();$('supplierRefresh').onclick=reload;$('supplierFilter').oninput=render;$('supplierArchived').onchange=reload;
  $('supplierCardHistory').onclick=openHistory;
  const historyModal=$('supplierHistoryModal');document.body.appendChild(historyModal);
  historyModal.addEventListener('show.bs.modal',()=>document.body.classList.add('supplier-card-modal-open'));
  historyModal.addEventListener('shown.bs.modal',()=>{historyPage=0;$('supplierHistoryEvents').innerHTML='';$('supplierHistoryMore').hidden=true;$('supplierHistoryMore').disabled=false;$('supplierHistoryMore').textContent='Carica altre azioni';$('supplierHistoryMore').onclick=loadHistory;loadHistory();});
  historyModal.addEventListener('hidden.bs.modal',()=>{historyGeneration++;$('supplierHistoryMore').onclick=null;$('supplierHistoryError').textContent='';historyOpen=false;bootstrap.Modal.getOrCreateInstance(cardModal).show();});
  $('supplierCardModal').addEventListener('shown.bs.modal',()=>{$('supplierCardSave').disabled=sectionUi.editing();$('supplierCardSave').textContent='Salva scheda';$('supplierCardSave').onclick=()=>saveCard();$('supplierCardArchive').disabled=sectionUi.editing();$('supplierCardArchive').onclick=()=>saveCard(true);$('supplierCardDelete').disabled=false;$('supplierCardDelete').onclick=deleteCard;if(sectionUi.editing())$('supplierSectionEditor').focus();});
  $('supplierCardModal').addEventListener('hide.bs.modal',event=>{if(saving)event.preventDefault();});
  $('supplierCardModal').addEventListener('hidden.bs.modal',()=>{supplierLookup.cancel();if(historyOpen)return;document.body.classList.remove('supplier-card-modal-open');sectionUi.closeEditor();editing=null;$('supplierCardSave').onclick=null;$('supplierCardArchive').onclick=null;$('supplierCardDelete').onclick=null;$('supplierCardError').textContent='';});
  reload();
 });
})();
