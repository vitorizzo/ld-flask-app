window.BoardCardHistory={create({prefix,url}){
 const $=suffix=>document.getElementById(prefix+suffix),esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let generation=0,page=0,active=false;
 function value(v){if(v===null||v===undefined||v==='')return '—';if(typeof v==='boolean')return v?'Sì':'No';if(Array.isArray(v))return v.length?v.map(value).join('\n\n'):'—';if(typeof v==='object')return Object.entries(v).filter(([k])=>!['id','type_key','product_key','package_type_key','content_html'].includes(k)).map(([k,x])=>k.replaceAll('_',' ')+': '+value(x)).join('\n');return String(v);}
 async function load(){
  const token=++generation,next=page+1;$('More').disabled=true;$('Error').textContent='Caricamento…';
  try{
   const base=url(),response=await fetch(base+(base.includes('?')?'&':'?')+'page='+next,{credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'}});
   const data=await response.json().catch(()=>({}));if(!response.ok||data.ok===false)throw Error(data.error||`HTTP ${response.status}`);
   if(token!==generation||!active)return;
   const html=(data.events||[]).map(e=>`<article class="board-history-event"><strong>${esc(e.action)}</strong><div>${esc(e.actor)} · ${esc(new Date(e.at).toLocaleString('it-IT',{timeZone:'Europe/Rome'}))}${e.card_id?' · Scheda #'+esc(e.card_id):''}</div>${Object.keys(e.changes||{}).length?`<details><summary>Dettagli della modifica</summary>${Object.entries(e.changes).map(([field,c])=>`<div class="board-history-change"><strong>${esc(field)}</strong><div>Prima<pre>${esc(value(c.prima))}</pre></div><div>Dopo<pre>${esc(value(c.dopo))}</pre></div></div>`).join('')}</details>`:''}</article>`).join('');
   if(next===1)$('Events').innerHTML='';$('Events').insertAdjacentHTML('beforeend',html||(!page?'<p>Nessuna azione registrata dall’attivazione della cronologia.</p>':''));page=next;$('More').hidden=!data.has_more;$('More').textContent='Carica altre azioni';$('Error').textContent='';
  }catch(error){if(token===generation&&active){$('Error').textContent=error.message;$('More').hidden=false;$('More').textContent='Riprova';}}
  finally{if(token===generation)$('More').disabled=false;}
 }
 return {shown(){active=true;page=0;$('Events').innerHTML='';$('More').hidden=true;$('More').disabled=false;$('More').onclick=load;load();},hidden(){active=false;generation++;$('More').onclick=null;$('Error').textContent='';}};
}};
