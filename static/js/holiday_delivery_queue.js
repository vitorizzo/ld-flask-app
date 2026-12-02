/* Compact right-hand delivery schedule for the holiday board. */
window.HolidayDeliveryQueue={
 nextDelivery(card){return (card.deliveries||[]).filter(row=>Number(row.delivered_count)<Number(row.quantity)).sort((a,b)=>(a.requested_date||'9999-12-31').localeCompare(b.requested_date||'9999-12-31'))[0]||null;},
 dueDate(card){const next=this.nextDelivery(card);if(next?.requested_date)return next.requested_date;if(Number(card.unassigned_count)>0)return '';return card.expected_date||'';},
 status(card){
  const quantity=Number(card.quantity)||0,prepared=Number(card.prepared_count)||0,delivered=Number(card.delivered_count)||0;
  if(quantity>0&&delivered>=quantity)return {key:'complete',label:'Completato',icon:'✓'};
  if(quantity>0&&prepared>=quantity)return {key:'ready',label:'Pronto alla consegna',icon:'✓'};
  if(prepared>0)return {key:'processing',label:'In lavorazione',icon:'◐'};
  return {key:'prepare',label:'Da preparare',icon:'○'};
 },
 sort(cards){return [...cards].sort((a,b)=>{const aDone=this.status(a).key==='complete',bDone=this.status(b).key==='complete';return Number(aDone)-Number(bDone)||(this.dueDate(a)||'9999-12-31').localeCompare(this.dueDate(b)||'9999-12-31')||String(a.title||'').localeCompare(String(b.title||''),'it')||a.id-b.id;});},
 render(cards){
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const date=value=>{if(!value)return 'Data da definire';const [year,month,day]=value.slice(0,10).split('-');return `${day}/${month}/${year}`;};
  const ordered=this.sort(cards);
  if(!ordered.length)return '<p class="holiday-queue-empty">Nessun ordine acquisito.</p>';
  return `<ol class="holiday-queue-list">${ordered.map(card=>{const state=this.status(card),complete=state.key==='complete',next=this.nextDelivery(card),day=complete?(card.completed_on||''):this.dueDate(card),dateText=complete?(day?'Completato il '+date(day):'Completato (data non registrata)'):date(day);return `<li><button type="button" class="holiday-queue-item holiday-queue-item--${state.key}" data-queue-card="${Number(card.id)}" aria-label="${esc(card.title)}: ${state.label}"><span class="holiday-queue-icon" aria-hidden="true">${state.icon}</span><span class="holiday-queue-copy"><span class="holiday-queue-item-caption"><strong>${esc(card.title)}</strong>${card.customer?`<span>${esc(card.customer)}</span>`:''}</span><span class="holiday-queue-state">${state.label} · ${Number(card.delivered_count)||0}/${Number(card.quantity)||0} consegnati</span>${!complete?`<span>${next?`${esc(next.method==='pickup'?'Ritiro':'Consegna')} · ${esc(next.place)}`:'Destinazione da definire'}</span>`:''}<span class="holiday-queue-date ${complete?'holiday-queue-date--complete':''}">${dateText}</span></span></button></li>`;}).join('')}</ol>`;
 }
};
