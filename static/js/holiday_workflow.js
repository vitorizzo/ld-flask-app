/* Versioned compositions and partial packing for each independent customer order. */
window.HolidayWorkflow={create({getCard,setCard,api,setBusy,isBusy,metadataDirty}){
 const root=document.getElementById('holidayWorkflow');
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const money=value=>Number(value||0).toLocaleString('it-IT',{style:'currency',currency:'EUR'});
 const labels={prototype:'Prototipo',proposal:'Proposta',variation:'Variazione',draft:'Da valutare',approved:'Approvata',superseded:'Superata'};
 let draft=null;
 const active=card=>(card.proposals||[]).find(p=>p.id===card.active_proposal_id);
 function groupsTable(groups){return groups.map(g=>`<h6>${esc(g.label)} · ${g.quantity} confezioni</h6><ul>${g.products.map(p=>`<li>${esc(p.description)}${p.code?' · '+esc(p.code):''}: ${esc(p.units)} per confezione</li>`).join('')||'<li>Prodotti da definire</li>'}</ul>`).join('');}
 function render(){
  const card=getCard();draft=null;
  if(!card){root.innerHTML='<p class="mt-3">Salva la scheda per aggiungere prototipi e proposte.</p>';return;}
  const current=active(card), disabled=card.is_archived?'disabled':'';
  root.innerHTML=`<h5>Prototipi, proposte e lavorazione</h5><p><strong>Preparate ${card.prepared_count} di ${card.quantity} · Consegnate ${card.delivered_count} di ${card.quantity}</strong>${card.budget!==null?`<br>Budget per confezione: ${esc(money(card.budget))}`:''}</p><div class="holiday-workflow-actions"><button type="button" class="btn btn-info" data-new-proposal ${disabled}>${current?'Nuova variazione':'Nuovo prototipo / proposta'}</button></div><div data-proposal-editor></div>
  ${current?`<h6 class="mt-3">Preparazione sulla proposta approvata</h6>${current.compositions.map(g=>{const done=current.prepared[g.key]||0,remaining=g.quantity-done;return `<div class="holiday-progress-row"><span>${esc(g.label)}: ${done} di ${g.quantity}</span><label class="visually-hidden" for="holidayPack${g.key}">Confezioni da aggiungere per ${esc(g.label)}</label><input id="holidayPack${g.key}" type="number" class="form-control" value="1" min="1" max="${remaining}" ${remaining&& !card.is_archived?'':'disabled'}><button type="button" class="btn btn-info" data-pack="${esc(g.key)}" ${remaining&&!card.is_archived?'':'disabled'}>Aggiungi preparate</button></div>`;}).join('')}${HolidayFulfillment.deliveryProgress(card)}`:'<p>La preparazione si abilita dopo la registrazione della proposta approvata dal cliente.</p>'}
  ${current?HolidayFulfillment.suppliesHtml(card):''}
  <h6 class="mt-3">Storico prototipi e proposte</h6>${[...(card.proposals||[])].reverse().map(p=>`<details class="holiday-proposal-history"><summary>${labels[p.kind]} #${p.id} · ${p.quantity} confezioni · ${esc(money(p.budget))} · ${labels[p.status]}</summary><p>${esc(p.note)}</p>${p.prepared_base?`<p>${p.prepared_base} confezioni erano già preparate; le composizioni riguardano le rimanenti ${p.quantity-p.prepared_base}.</p>`:''}${groupsTable(p.compositions)}<div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-copy-proposal="${p.id}" ${disabled}>Crea nuova versione da questa</button>${p.status==='draft'&&p.kind!=='prototype'?`<button type="button" class="btn btn-info" data-approve-proposal="${p.id}" ${disabled}>Registra approvazione cliente</button>`:''}</div></details>`).join('')||'<p>Nessun prototipo o proposta.</p>'}<div class="supplier-card-error" role="alert" data-workflow-error></div>`;
 }
 function notice(message,context={},failed=true){
  const row=context.productKey?root.querySelector(`[data-supply-row="${context.productKey}"]`):context.button?.closest('[data-supply-row]');
  const target=row?.querySelector('[data-supply-feedback]')||root.querySelector('[data-workflow-error]');
  if(row)row.open=true;
  if(target){target.textContent=message;target.setAttribute?.('role',failed?'alert':'status');target.classList?.toggle('supplier-card-error',failed);target.classList?.toggle('text-success',!failed);target.scrollIntoView?.({block:'nearest',behavior:'smooth'});}
 }
 function error(message,context){notice(message,context,true);}
 function start(source){
  if(isBusy())return;
  if(metadataDirty()){error('Salva prima le modifiche ai dati della scheda.');return;}
  const card=getCard(),current=active(card),base=card.prepared_count;
  const from=source||current||card.proposals?.at(-1);
  const quantity=Math.max(from?.quantity||1,base+1);
  const groups=from?from.compositions.map(g=>({...structuredClone(g),quantity:g.quantity-(from.prepared[g.key]||0)})).filter(g=>g.quantity>0):[{label:'Composizione principale',quantity:quantity-base,products:[]}];
  if(groups.reduce((sum,g)=>sum+g.quantity,0)!==quantity-base){groups.splice(0,groups.length,{label:'Composizione principale',quantity:quantity-base,products:structuredClone(from?.compositions[0]?.products||[])});}
  draft={kind:current?'variation':from?'proposal':'prototype',quantity,budget:from?.budget||'0.00',note:'',compositions:groups};renderEditor();
 }
 function readEditor(){
  if(!draft)return;
  const panel=root.querySelector('[data-proposal-editor]');
  draft.kind=panel.querySelector('[data-draft-kind]').value;draft.quantity=Number(panel.querySelector('[data-draft-quantity]').value);draft.budget=panel.querySelector('[data-draft-budget]').value;draft.note=panel.querySelector('[data-draft-note]').value;
  draft.compositions=[...panel.querySelectorAll('[data-group]')].map(group=>({label:group.querySelector('[data-group-label]').value,quantity:Number(group.querySelector('[data-group-quantity]').value),products:[...group.querySelectorAll('[data-product]')].map(row=>({code:row.querySelector('[data-code]').value,description:row.querySelector('[data-description]').value,units:row.querySelector('[data-units]').value}))}));
 }
 function renderEditor(){
  const base=getCard().prepared_count,current=active(getCard()),panel=root.querySelector('[data-proposal-editor]');
  panel.innerHTML=`<div class="holiday-proposal-editor"><h6>Nuova versione</h6><div class="supplier-card-fields"><div><label for="holidayDraftKind">Tipo</label><select id="holidayDraftKind" class="form-select" data-draft-kind>${(current?['variation']:['prototype','proposal']).map(k=>`<option value="${k}" ${draft.kind===k?'selected':''}>${labels[k]}</option>`).join('')}</select></div><div><label for="holidayDraftQuantity">Totale confezioni ordinate</label><input id="holidayDraftQuantity" type="number" class="form-control" data-draft-quantity value="${draft.quantity}" min="${Math.max(1,base)}" max="1000000"></div><div><label for="holidayDraftBudget">Budget per confezione (€)</label><input id="holidayDraftBudget" type="number" class="form-control" data-draft-budget value="${esc(draft.budget)}" min="0" step="0.01"></div></div><p class="mt-2">Già preparate: ${base}. Distribuisci le confezioni ancora da preparare tra le composizioni. Per una mancanza parziale, lascia una composizione originale e aggiungine una con il prodotto sostitutivo.</p>
  ${draft.compositions.map((g,i)=>`<div class="holiday-composition" data-group="${i}"><div class="supplier-card-fields"><div><label for="holidayGroupLabel${i}">Nome composizione</label><input id="holidayGroupLabel${i}" class="form-control" data-group-label value="${esc(g.label)}" maxlength="100"></div><div><label for="holidayGroupCount${i}">Confezioni con questa composizione</label><input id="holidayGroupCount${i}" class="form-control" type="number" data-group-quantity value="${g.quantity}" min="1"></div></div><div class="holiday-table-scroll"><table class="table"><thead><tr><th>Codice (facoltativo)</th><th>Prodotto</th><th>Quantità per confezione</th><th></th></tr></thead><tbody>${g.products.map((p,j)=>`<tr data-product><td><input class="form-control" data-code value="${esc(p.code)}" maxlength="80" aria-label="Codice prodotto"></td><td><input class="form-control" data-description value="${esc(p.description)}" maxlength="300" aria-label="Descrizione prodotto"></td><td><input class="form-control" type="number" data-units value="${esc(p.units)}" min="0.001" step="0.001" aria-label="Quantità per confezione"></td><td><button type="button" class="btn btn-outline-danger" data-remove-product="${i}:${j}" aria-label="Rimuovi prodotto">×</button></td></tr>`).join('')}</tbody></table></div><div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-add-product="${i}">Aggiungi prodotto</button><button type="button" class="btn btn-outline-danger" data-remove-group="${i}">Rimuovi composizione</button></div></div>`).join('')}
  <label for="holidayDraftNote" class="form-label">Note proposta / motivo della variazione</label><textarea id="holidayDraftNote" class="form-control" maxlength="5000" data-draft-note>${esc(draft.note)}</textarea><div class="holiday-workflow-actions mt-2"><button type="button" class="btn btn-outline-secondary" data-add-group>Aggiungi composizione alternativa</button><button type="button" class="btn btn-info" data-save-proposal>Salva nuova versione</button><button type="button" class="btn btn-outline-secondary" data-cancel-proposal>Annulla versione</button></div></div>`;
 }
 async function mutate(payload,context={}){
  if(isBusy())return;
  if(metadataDirty()){error('Salva prima le modifiche ai dati della scheda.',context);return;}
  const button=context.button,buttonText=button?.textContent;
  if(button)button.textContent='Registrazione…';
  if(context.productKey)notice('Registrazione in corso…',context,false);
  const card=getCard(),controls=[...root.querySelectorAll('button,input,select,textarea')].map(el=>[el,el.disabled]);setBusy(true);controls.forEach(([el])=>el.disabled=true);
  try{
   const result=await api(`/holiday-orders/api/board/cards/${card.id}/workflow`,{method:'POST',body:JSON.stringify({...payload,revision:card.revision})});
   setCard(result.card);render();
   if(context.productKey)notice('Passaggio registrato. Quantità e stato aggiornati.',context,false);
   else if(payload.action==='confirm_supplies')notice('Presenza dei prodotti confermata.',{},false);
  }catch(ex){error(ex.message,context);}
  finally{controls.forEach(([el,disabled])=>{if(el.isConnected)el.disabled=disabled;});if(button?.isConnected)button.textContent=buttonText;setBusy(false);}
 }
 function supplyAction(button){
  try{return HolidayFulfillment.supplyAction(button,payload=>mutate(payload,{button,productKey:button.dataset.moveSupply}));}
  catch(ex){error(ex.message,{button,productKey:button.dataset.moveSupply});return true;}
 }
 root.addEventListener('click',event=>{
  const button=event.target.closest('button');if(!button||isBusy())return;
  if(draft&&!button.closest('[data-proposal-editor]')){error('Salva o annulla prima la nuova versione in modifica.',{button,productKey:button.dataset.moveSupply});return;}
  if(button.hasAttribute('data-new-proposal'))start();
  else if(button.dataset.copyProposal)start(getCard().proposals.find(p=>p.id===Number(button.dataset.copyProposal)));
  else if(button.dataset.approveProposal){if(window.confirm('Registrare l’approvazione ricevuta dal cliente per questa proposta?'))mutate({action:'approve',proposal_id:Number(button.dataset.approveProposal)});}
  else if(button.dataset.pack)mutate({action:'progress',kind:'prepared',composition_key:button.dataset.pack,quantity:Number(document.getElementById('holidayPack'+button.dataset.pack).value)});
  else if(button.dataset.deliverPlan)mutate({action:'progress',kind:'delivered',delivery_id:Number(button.dataset.deliverPlan),quantity:Number(document.getElementById('holidayDeliver'+button.dataset.deliverPlan).value)});
  else if(supplyAction(button))return;
  else if(button.hasAttribute('data-cancel-proposal'))render();
  else if(button.hasAttribute('data-save-proposal')){readEditor();mutate({action:'proposal',...draft});}
  else if(draft){readEditor();if(button.hasAttribute('data-add-group'))draft.compositions.push({label:'Composizione alternativa',quantity:1,products:[]});else if(button.dataset.removeGroup!==undefined)draft.compositions.splice(Number(button.dataset.removeGroup),1);else if(button.dataset.addProduct!==undefined)draft.compositions[Number(button.dataset.addProduct)].products.push({code:'',description:'',units:'1'});else if(button.dataset.removeProduct){const [i,j]=button.dataset.removeProduct.split(':').map(Number);draft.compositions[i].products.splice(j,1);}else return;renderEditor();}
 });
 return {reset:render,isEditing:()=>Boolean(draft),clear(){draft=null;root.innerHTML='';}};
}};
