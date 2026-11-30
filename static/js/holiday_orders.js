(() => {
 'use strict';
 const $=id=>document.getElementById(id), esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const fields={title:'holidayTitle',customer:'holidayCustomer',phone:'holidayPhone',holiday:'holidayOccasion',reference:'holidayReference',order_text:'holidayText',notes:'holidayNotes'};
 let data={cards:[],columns:[],sections:[]}, editing=null, busy=false, generation=0, dragId=null, workflow, sectionUi, deliveryUi;
 let formLocks=[];
 function setFormBusy(value){
  if(value&&!formLocks.length){formLocks=[...$('holidayModal').querySelectorAll('input,textarea,select,button')].filter(el=>!el.closest('#holidayWorkflow')).map(el=>[el,el.disabled]);formLocks.forEach(([el])=>el.disabled=true);}
  if(!value){formLocks.forEach(([el,disabled])=>{if(el.isConnected)el.disabled=disabled;});formLocks=[];}
  busy=value;$('holidaySave').disabled=value||sectionUi.editing();$('holidayArchive').disabled=value||sectionUi.editing();
 }
 async function api(url,options={}) {
  const response=await fetch(url,{credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},...options});
  const result=await response.json().catch(()=>({}));
  if(!response.ok||result.ok===false)throw Error(result.error||`HTTP ${response.status}`);
  return result;
 }
 const columns=current=>data.columns.map(c=>`<option value="${c.id}" ${c.id===current?'selected':''}>${esc(c.name)}</option>`).join('');
 function render(){
  SupplierBoardSections.disposeHints();
  const query=$('holidaySearch').value.trim().toLocaleLowerCase(), holiday=$('holidayFilter').value;
  const cards=data.cards.filter(c=>(!holiday||c.holiday===holiday)&&[c.title,c.customer,c.phone,c.reference,c.order_text,c.notes,c.holiday,...(c.sections||[]).flatMap(s=>[s.name,s.text])].some(v=>String(v||'').toLocaleLowerCase().includes(query)));
  $('holidayTabs').innerHTML=data.columns.map(c=>`<button type="button" data-tab="${c.id}">${esc(c.name)} (${cards.filter(row=>row.column_id===c.id).length})</button>`).join('');
  $('holidayColumns').innerHTML=data.columns.map(c=>`<div class="kiosk-col" data-column="${c.id}"><div class="kiosk-col__head"><div class="kiosk-col__title">${esc(c.name)}</div><span class="kiosk-col__count">${cards.filter(row=>row.column_id===c.id).length}</span></div><div class="kiosk-col__body">${cards.filter(row=>row.column_id===c.id).map(card=>`<article class="order-card supplier-card" data-card="${card.id}" tabindex="0" aria-label="Apri ${esc(card.title)}" draggable="${!matchMedia('(pointer: coarse)').matches}"><h2>${esc(card.title)}</h2>${card.customer?`<div class="supplier-card-meta">${esc(card.customer)}</div>`:''}${card.phone?`<div class="supplier-card-meta">${esc(card.phone)}</div>`:''}${card.holiday?`<span class="holiday-badge">${esc(card.holiday)}</span>`:''}${HolidayFulfillment.deliverySummary(card)}${card.reference?`<div class="supplier-card-meta">Rif. ${esc(card.reference)}</div>`:''}${card.order_text?`<p>${esc(card.order_text.slice(0,240))}${card.order_text.length>240?'…':''}</p>`:''}<p class="holiday-card-progress"><strong>Preparate ${card.prepared_count} di ${card.quantity}<br>Consegnate ${card.delivered_count} di ${card.quantity}</strong></p>${card.is_archived?'<span class="badge bg-secondary">Archiviata</span>':''}<div class="supplier-section-badges">${SupplierBoardSections.badges(card)}</div><div class="supplier-card-footer"><label class="visually-hidden" for="holidayMove${card.id}">Sposta ${esc(card.title)}</label><select id="holidayMove${card.id}" class="form-select" data-move="${card.id}">${columns(card.column_id)}</select></div></article>`).join('')||'<div class="kiosk-empty">Nessun ordine</div>'}</div></div>`).join('');
  SupplierBoardSections.bindHints(cards);
 }
 async function reload(){
  const token=++generation;
  try {
   const result=await api('/holiday-orders/api/board'+($('holidayArchived').checked?'?archived=1':''));
   if(token!==generation)return;
   data=result;
   const selected=$('holidayFilter').value, holidays=[...new Set(data.cards.map(c=>c.holiday).filter(Boolean))].sort((a,b)=>a.localeCompare(b));
   $('holidayFilter').innerHTML='<option value="">Tutte le festività</option>'+holidays.map(h=>`<option value="${esc(h)}">${esc(h)}</option>`).join('');
   $('holidayFilter').value=holidays.includes(selected)?selected:'';
   $('holidayNew').disabled=!data.columns.length;
   $('holidayFeedback').textContent=data.columns.length?'':'Nessuna colonna disponibile.';render();
  }catch(error){if(token===generation)$('holidayFeedback').textContent=error.message;}
 }
 function open(card=null){
  if(busy)return;editing=card;
  SupplierBoardSections.hideHints();
  for(const [field,id] of Object.entries(fields))$(id).value=card?.[field]||'';
  $('holidayColumn').innerHTML=columns(card?.column_id||data.columns[0]?.id);
  $('holidayModalTitle').textContent=card?'Modifica ordine festività':'Nuovo ordine festività';
  $('holidayArchive').hidden=!card;$('holidayArchive').textContent=card?.is_archived?'Ripristina ordine':'Archivia ordine';$('holidayError').textContent='';
  deliveryUi.reset(card);
  workflow.reset();
  sectionUi.reset(card);
  bootstrap.Modal.getOrCreateInstance($('holidayModal')).show();
 }
 async function save(archive=false){
  if(busy)return;
  if(sectionUi.editing()){$('holidayError').textContent='Applica o annulla prima il testo della sezione.';return;}
  if(workflow.isEditing()){$('holidayError').textContent='Salva o annulla prima la nuova versione della proposta.';return;}
  const payload=Object.fromEntries(Object.entries(fields).map(([field,id])=>[field,$(id).value]));
  payload.sections=sectionUi.payload();
  payload.deliveries=deliveryUi.payload();
  payload.column_id=Number($('holidayColumn').value);
  if(!payload.title.trim()){$('holidayError').textContent='Inserisci il titolo della scheda.';$('holidayTitle').focus();return;}
  if(editing){payload.revision=editing.revision;payload.is_archived=archive?!editing.is_archived:editing.is_archived;}
  setFormBusy(true);$('holidaySave').textContent='Salvataggio…';
  try {
   await api('/holiday-orders/api/board/cards'+(editing?'/'+editing.id:''),{method:editing?'PUT':'POST',body:JSON.stringify(payload)});
   setFormBusy(false);bootstrap.Modal.getInstance($('holidayModal')).hide();await reload();
  }catch(error){$('holidayError').textContent=error.message;}
  finally{setFormBusy(false);$('holidaySave').textContent='Salva ordine';}
 }
 async function move(id,columnId){
  if(busy)return;const card=data.cards.find(row=>row.id===id);if(!card)return;
  busy=true;
  try{await api('/holiday-orders/api/board/cards/'+id,{method:'PUT',body:JSON.stringify({column_id:columnId,revision:card.revision})});await reload();}
  catch(error){$('holidayFeedback').textContent=error.message;render();}
  finally{busy=false;}
 }
 document.addEventListener('DOMContentLoaded',()=>{
  deliveryUi=HolidayFulfillment.deliveriesEditor({getCard:()=>editing});
  sectionUi=SupplierBoardSections.create({api,getData:()=>data,reload,configure:false,
   cardIds:{supplierCardModal:'holidayModal',supplierCardSave:'holidaySave',supplierCardArchive:'holidayArchive'}});
  HolidayColumns.create({api,reload});
  workflow=HolidayWorkflow.create({getCard:()=>editing,api,isBusy:()=>busy,
   metadataDirty:()=>editing&&(deliveryUi.dirty()||sectionUi.dirty()||Object.entries(fields).some(([field,id])=>$(id).value!==(editing[field]||''))||Number($('holidayColumn').value)!==editing.column_id),
   setBusy:setFormBusy,
   setCard:card=>{editing=card;deliveryUi.reset(card);data.cards=data.cards.map(row=>row.id===card.id?card:row);render();}});
  const modal=$('holidayModal');document.body.appendChild(modal);
  modal.addEventListener('show.bs.modal',()=>document.body.classList.add('holiday-modal-open'));
  modal.addEventListener('shown.bs.modal',()=>{$('holidaySave').disabled=sectionUi.editing();$('holidaySave').textContent='Salva ordine';$('holidaySave').onclick=()=>save();$('holidayArchive').disabled=sectionUi.editing();$('holidayArchive').onclick=()=>save(true);});
  modal.addEventListener('hide.bs.modal',event=>{if(busy)event.preventDefault();});
  modal.addEventListener('hidden.bs.modal',()=>{document.body.classList.remove('holiday-modal-open');editing=null;workflow.clear();sectionUi.closeEditor();$('holidaySave').onclick=null;$('holidayArchive').onclick=null;$('holidaySave').disabled=false;$('holidaySave').textContent='Salva ordine';$('holidayError').textContent='';});
  $('holidayNew').onclick=()=>open();$('holidayRefresh').onclick=reload;$('holidaySearch').oninput=render;$('holidayFilter').onchange=render;$('holidayArchived').onchange=reload;
  $('holidayTabs').onclick=event=>{const tab=event.target.closest('[data-tab]');if(tab)$('holidayColumns').querySelector(`[data-column="${tab.dataset.tab}"]`).scrollIntoView({behavior:'smooth',block:'nearest',inline:'start'});};
  $('holidayColumns').onclick=event=>{const card=event.target.closest('[data-card]');if(card&&!event.target.closest('select,label'))open(data.cards.find(row=>row.id===Number(card.dataset.card)));};
  $('holidayColumns').onkeydown=event=>{if(event.target.matches('[data-card]')&&['Enter',' '].includes(event.key)){event.preventDefault();open(data.cards.find(row=>row.id===Number(event.target.dataset.card)));}};
  $('holidayColumns').onchange=event=>{if(event.target.matches('[data-move]')){event.target.disabled=true;move(Number(event.target.dataset.move),Number(event.target.value));}};
  $('holidayColumns').ondragstart=event=>{const card=event.target.closest('[data-card]');if(!card||event.target.closest('select')||busy){event.preventDefault();return;}dragId=Number(card.dataset.card);event.dataTransfer.setData('text/plain',String(dragId));};
  $('holidayColumns').ondragend=()=>dragId=null;
  $('holidayColumns').ondragover=event=>{if(dragId&&event.target.closest('[data-column]'))event.preventDefault();};
  $('holidayColumns').ondrop=event=>{const column=event.target.closest('[data-column]');if(column&&dragId){event.preventDefault();move(dragId,Number(column.dataset.column));dragId=null;}};
  reload();
 });
})();
