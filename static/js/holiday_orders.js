(() => {
 'use strict';
 const $=id=>document.getElementById(id), esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const fields={title:'holidayTitle',phone:'holidayPhone',holiday:'holidayOccasion',reference:'holidayReference',order_text:'holidayText',notes:'holidayNotes'};
 let data={cards:[],columns:[],sections:[]}, editing=null, busy=false, generation=0, dragId=null, workflow, sectionUi, deliveryUi, customerUi, dialogs, generalBaseline;
 let formLocks=[],auditUi,auditOpening=false;
 function setFormBusy(value){
  if(value&&!formLocks.length){formLocks=['holidayModal','holidayGeneralModal','holidayProposalModal','holidayHistoryModal','holidayQuantityModal','holidayAddOrderModal','holidayProcurementModal'].flatMap(id=>[...$(id).querySelectorAll('input,textarea,select,button')]).map(el=>[el,el.disabled]);formLocks.forEach(([el])=>el.disabled=true);}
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
  $('holidayColumns').innerHTML=data.columns.map(c=>`<div class="kiosk-col" data-column="${c.id}"><div class="kiosk-col__head"><div class="kiosk-col__title">${esc(c.name)}</div><span class="kiosk-col__count">${cards.filter(row=>row.column_id===c.id).length}</span></div><div class="kiosk-col__body">${cards.filter(row=>row.column_id===c.id).map(card=>`<article class="order-card supplier-card" data-card="${card.id}" tabindex="0" aria-label="Apri ${esc(card.title)}" draggable="${!matchMedia('(pointer: coarse)').matches}"><div class="holiday-card-caption"><h2>${esc(card.title)}</h2>${card.customer?`<div class="supplier-card-meta">${esc(card.customer)}</div>`:''}</div>${card.phone?`<div class="supplier-card-meta">${esc(card.phone)}</div>`:''}${card.holiday?`<span class="holiday-badge">${esc(card.holiday)}</span>`:''}${HolidayFulfillment.deliverySummary(card)}${card.reference?`<div class="supplier-card-meta">Rif. ${esc(card.reference)}</div>`:''}${card.order_text?`<p>${esc(card.order_text.slice(0,240))}${card.order_text.length>240?'…':''}</p>`:''}<p class="holiday-card-progress"><strong>Preparate ${card.prepared_count} di ${card.quantity}<br>Consegnate ${card.delivered_count} di ${card.quantity}</strong></p>${card.is_archived?'<span class="badge bg-secondary">Archiviata</span>':''}<div class="supplier-section-badges">${SupplierBoardSections.badges(card)}</div><div class="supplier-card-footer"><label class="visually-hidden" for="holidayMove${card.id}">Sposta ${esc(card.title)}</label><select id="holidayMove${card.id}" class="form-select" data-move="${card.id}">${columns(card.column_id)}</select></div></article>`).join('')||'<div class="kiosk-empty">Nessun ordine</div>'}</div></div>`).join('');
  $('holidayDeliveryQueue').innerHTML=HolidayDeliveryQueue.render(cards);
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
 function generalPayload(){
  return {...Object.fromEntries(Object.entries(fields).map(([field,id])=>[field,$(id).value])),...customerUi.payload(),deliveries:deliveryUi.payload(),column_id:Number($('holidayColumn').value)};
 }
 function resetGeneral(card){
  for(const [field,id] of Object.entries(fields))$(id).value=card?.[field]||'';
  customerUi.reset(card);deliveryUi.reset(card);$('holidayColumn').innerHTML=columns(card?.column_id||data.columns[0]?.id);
  $('holidayGeneralTitle').textContent=card?'Modifica scheda':'Nuova scheda ordine';
  $('holidayGeneralError').textContent='';generalBaseline=JSON.stringify(generalPayload());
 }
 const generalDirty=()=>JSON.stringify(generalPayload())!==generalBaseline;
 function updateHeader(){
  if(!editing)return;
  $('holidayModalTitle').textContent=editing.title;
  $('holidayModalCustomer').textContent=editing.customer?editing.customer+(editing.customer_code?' \u00b7 '+editing.customer_code:''):'Cliente da definire';
  $('holidayArchive').textContent=editing.is_archived?'Ripristina ordine':'Archivia ordine';
  $('holidayGeneralSummary').innerHTML='<details class="holiday-order-info"><summary>Dati ordine e destinazioni</summary>'+[editing.holiday,editing.reference,editing.phone].filter(Boolean).map(v=>'<p>'+esc(v)+'</p>').join('')+(editing.order_text?'<p class="activity-description">'+esc(editing.order_text)+'</p>':'')+(editing.notes?'<p class="activity-description">'+esc(editing.notes)+'</p>':'')+HolidayFulfillment.deliverySummary(editing)+'</details>';
 }
 function applyCard(card,resetWorkflow=true){
  editing=card;const found=data.cards.some(row=>row.id===card.id);
  data.cards=found?data.cards.map(row=>row.id===card.id?card:row):[card,...data.cards];
  resetGeneral(card);updateHeader();sectionUi.reset(card);if(resetWorkflow)workflow.reset();render();
 }
 function issue(message){
  const target=sectionUi.editing()?$('supplierSectionEditorError'):$('holidayError');
  target.classList.remove('text-success');target.textContent=message;target.scrollIntoView({block:'nearest'});
 }
 function canNavigate(){if(busy)return false;if(sectionUi.dirty()){issue('Salva prima le modifiche alle sezioni della scheda.');return false;}return true;}
 function open(card){
  if(busy)return;editing=card;SupplierBoardSections.hideHints();resetGeneral(card);updateHeader();sectionUi.reset(card);workflow.reset();$('holidayError').textContent='';dialogs.open('detail');
 }
 function newCard(){if(busy)return;editing=null;resetGeneral(null);dialogs.open('general');}
 async function saveGeneral(){
  if(busy)return;let payload;
  try{customerUi.validate();payload=generalPayload();if(!payload.title.trim())throw Error('Inserisci il titolo della scheda.');}
  catch(error){$('holidayGeneralError').textContent=error.message;return;}
  const creating=!editing;if(editing)payload.revision=editing.revision;
  customerUi.cancel();
  setFormBusy(true);$('holidayGeneralSave').textContent='Salvataggio…';
  try{
   const result=await api('/holiday-orders/api/board/cards'+(editing?'/'+editing.id:''),{method:editing?'PUT':'POST',body:JSON.stringify(payload)});
   applyCard(result.card);setFormBusy(false);if(creating)dialogs.replace('detail');else dialogs.back();
  }catch(error){$('holidayGeneralError').textContent=error.message;}
  finally{setFormBusy(false);$('holidayGeneralSave').textContent=editing?'Salva scheda':'Crea scheda';}
 }
 async function saveSections(){
  if(busy||!editing)return;if(sectionUi.editing()){issue('Applica o annulla prima il testo della sezione.');return;}
  setFormBusy(true);
  try{const result=await api('/holiday-orders/api/board/cards/'+editing.id,{method:'PUT',body:JSON.stringify({revision:editing.revision,sections:sectionUi.payload()})});applyCard(result.card);$('holidayError').textContent='Sezioni salvate.';$('holidayError').classList.add('text-success');}
  catch(error){issue(error.message);}finally{setFormBusy(false);}
 }
 async function archive(){
  if(!editing||!canNavigate())return;setFormBusy(true);
  try{const result=await api('/holiday-orders/api/board/cards/'+editing.id,{method:'PUT',body:JSON.stringify({revision:editing.revision,is_archived:!editing.is_archived})});applyCard(result.card);setFormBusy(false);dialogs.back();reload();}
  catch(error){issue(error.message);}finally{setFormBusy(false);}
 }
 async function move(id,columnId){
  if(busy)return;const card=data.cards.find(row=>row.id===id);if(!card)return;
  busy=true;
  try{await api('/holiday-orders/api/board/cards/'+id,{method:'PUT',body:JSON.stringify({column_id:columnId,revision:card.revision})});await reload();}
  catch(error){$('holidayFeedback').textContent=error.message;render();}
  finally{busy=false;}
 }
 document.addEventListener('DOMContentLoaded',()=>{
  auditUi=BoardCardHistory.create({prefix:'holidayAudit',url:()=>'/holiday-orders/api/board/cards/'+editing.id+'/history'});
  customerUi=HolidayCustomer.create({api});
  deliveryUi=HolidayFulfillment.deliveriesEditor({getCard:()=>editing});
  sectionUi=SupplierBoardSections.create({api,getData:()=>data,reload,configure:false,
   cardIds:{supplierCardModal:'holidayModal',supplierCardSave:'holidaySave',supplierCardArchive:'holidayArchive'}});
  dialogs=HolidayDialogs.create({ids:{detail:'holidayModal',general:'holidayGeneralModal',history:'holidayHistoryModal',proposal:'holidayProposalModal',quantity:'holidayQuantityModal',addOrder:'holidayAddOrderModal',procurement:'holidayProcurementModal',audit:'holidayAuditModal'},
   canHide(name){
    if(busy)return false;
    if(name==='proposal'&&workflow.isEditing()){if(!window.confirm('Scartare la versione non salvata?'))return false;workflow.cancelDraft();}
    if(name==='addOrder'&&workflow.addOrderDirty()&&!window.confirm('Scartare il nuovo pacco non salvato?'))return false;
    if(name==='quantity'&&workflow.quantityDirty()&&!window.confirm('Scartare la modifica di quantità non salvata?'))return false;
    if(name==='general'&&generalDirty()&&!window.confirm('Scartare le modifiche alla scheda?'))return false;
    if(name==='detail'&&sectionUi.dirty()&&!auditOpening){if(!window.confirm('Scartare le modifiche alle sezioni?'))return false;sectionUi.reset(editing);}
    return true;
   },
   onShown(name){
    if(name==='audit'){auditOpening=false;auditUi.shown();}
    if(name==='detail')$('holidayAuditOpen').onclick=()=>{if(!busy&&editing){auditOpening=true;dialogs.open('audit');}};
    if(name==='detail'){$('holidaySave').disabled=sectionUi.editing();$('holidaySave').textContent='Salva sezioni';$('holidaySave').onclick=saveSections;$('holidayArchive').disabled=false;$('holidayArchive').onclick=archive;$('holidayEditCard').onclick=()=>{if(canNavigate()){resetGeneral(editing);dialogs.open('general');}};}
    if(name==='general'){$('holidayGeneralSave').disabled=false;$('holidayGeneralSave').textContent=editing?'Salva scheda':'Crea scheda';$('holidayGeneralSave').onclick=saveGeneral;}
    if(['history','proposal','quantity','addOrder'].includes(name))workflow.shown(name);
   },
   onHidden(name){
    if(name==='audit')auditUi.hidden();
    if(name==='detail')$('holidayAuditOpen').onclick=null;
    if(name==='detail'){$('holidaySave').onclick=null;$('holidayArchive').onclick=null;$('holidayEditCard').onclick=null;}
    if(name==='general'){customerUi.cancel();$('holidayGeneralSave').onclick=null;resetGeneral(editing);}
    if(['history','proposal','quantity','addOrder'].includes(name))workflow.hidden(name);
   },
   onEnd(){editing=null;workflow.clear();sectionUi.closeEditor();customerUi.cancel();}
  });
  workflow=HolidayWorkflow.create({getCard:()=>editing,api,isBusy:()=>busy,metadataDirty:()=>sectionUi.dirty(),setBusy:setFormBusy,quantityRoot:$('holidayQuantityEditor'),addOrderRoot:$('holidayAddOrderEditor'),
   setCard:card=>applyCard(card,false),openDialog:(name,title)=>{if(!canNavigate())return;$({history:'holidayHistoryTitle',proposal:'holidayProposalTitle',quantity:'holidayQuantityTitle',addOrder:'holidayAddOrderTitle'}[name]).textContent=title;dialogs.open(name);},backDialog:(name,title)=>{if(title)$('holidayHistoryTitle').textContent=title;dialogs.back();}});
  HolidayColumns.create({api,reload});
  $('holidayNew').onclick=newCard;$('holidayRefresh').onclick=reload;$('holidayProcurementOpen').onclick=()=>{$('holidayProcurementSummary').innerHTML=HolidayProcurement.render(data.cards.filter(card=>!card.is_archived));dialogs.open('procurement');};$('holidaySearch').oninput=render;$('holidayFilter').onchange=render;$('holidayArchived').onchange=reload;
  $('holidayTabs').onclick=event=>{const tab=event.target.closest('[data-tab]');if(tab)$('holidayColumns').querySelector(`[data-column="${tab.dataset.tab}"]`).scrollIntoView({behavior:'smooth',block:'nearest',inline:'start'});};
  $('holidayColumns').onclick=event=>{const card=event.target.closest('[data-card]');if(card&&!event.target.closest('select,label'))open(data.cards.find(row=>row.id===Number(card.dataset.card)));};
  $('holidayDeliveryQueue').onclick=event=>{const row=event.target.closest('[data-queue-card]');if(row)open(data.cards.find(card=>card.id===Number(row.dataset.queueCard)));};
  $('holidayColumns').onkeydown=event=>{if(event.target.matches('[data-card]')&&['Enter',' '].includes(event.key)){event.preventDefault();open(data.cards.find(row=>row.id===Number(event.target.dataset.card)));}};
  $('holidayColumns').onchange=event=>{if(event.target.matches('[data-move]')){event.target.disabled=true;move(Number(event.target.dataset.move),Number(event.target.value));}};
  $('holidayColumns').ondragstart=event=>{const card=event.target.closest('[data-card]');if(!card||event.target.closest('select')||busy){event.preventDefault();return;}dragId=Number(card.dataset.card);event.dataTransfer.setData('text/plain',String(dragId));};
  $('holidayColumns').ondragend=()=>dragId=null;
  $('holidayColumns').ondragover=event=>{if(dragId&&event.target.closest('[data-column]'))event.preventDefault();};
  $('holidayColumns').ondrop=event=>{const column=event.target.closest('[data-column]');if(column&&dragId){event.preventDefault();move(dragId,Number(column.dataset.column));dragId=null;}};
  reload();
 });
})();
