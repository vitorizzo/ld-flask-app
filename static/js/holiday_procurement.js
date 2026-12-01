/* Aggregate purchase needs across active holiday orders. */
window.HolidayProcurement={
 aggregate(cards){
  const rows=new Map();
  for(const card of cards||[]){if(card.is_archived)continue;
   for(const product of card.supplies||[]){
    const buckets=product.buckets||[],toOrder=buckets.filter(b=>b.status==='to_order').reduce((n,b)=>n+Number(b.quantity||0),0),incoming=buckets.filter(b=>b.status==='incoming').reduce((n,b)=>n+Number(b.quantity||0),0);
    if(!toOrder&&!incoming)continue;
    const code=String(product.code||'').trim(),description=String(product.description||'').trim(),fold=value=>value.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').trim().toLocaleLowerCase('it-IT'),key=code?'code:'+fold(code):'description:'+fold(description);
    let row=rows.get(key);if(!row){row={code,description,to_order:0,incoming:0,orders:new Map()};rows.set(key,row);}
    row.to_order+=toOrder;row.incoming+=incoming;
    const order=row.orders.get(card.id)||{id:card.id,title:card.title,customer:card.customer,to_order:0,incoming:0};order.to_order+=toOrder;order.incoming+=incoming;row.orders.set(card.id,order);
   }
  }
  return [...rows.values()].map(row=>({...row,orders:[...row.orders.values()]})).sort((a,b)=>a.description.localeCompare(b.description,'it')||a.code.localeCompare(b.code,'it'));
 },
 render(cards){
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const qty=value=>Number(value||0).toLocaleString('it-IT',{maximumFractionDigits:3});
  const rows=this.aggregate(cards);if(!rows.length)return '<p class="holiday-procurement-empty">Nessun articolo da ordinare o in arrivo per gli ordini attivi.</p>';
  return `<div class="holiday-procurement-scroll"><table class="table table-sm"><thead><tr><th>Articolo</th><th>Da ordinare</th><th>In arrivo</th></tr></thead><tbody>${rows.map(row=>`<tr><th scope="row">${row.code?`<span class="holiday-procurement-code">${esc(row.code)}</span>`:''}<span>${esc(row.description)}</span><details><summary>${row.orders.length} ordini</summary><ul>${row.orders.map(order=>`<li>${esc(order.title)}${order.customer?' · '+esc(order.customer):''}: ${qty(order.to_order)} da ordinare, ${qty(order.incoming)} in arrivo</li>`).join('')}</ul></details></th><td>${qty(row.to_order)}</td><td>${qty(row.incoming)}</td></tr>`).join('')}</tbody></table></div>`;
 }
};
