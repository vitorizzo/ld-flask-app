import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
class Element {
 constructor(){this.handlers={};this.children=[];this.dataset={};this.style={};this.value='';this.hidden=false;this.disabled=false;this.textContent='';this.classList={add(){},remove(){}};}
 addEventListener(name,fn){this.handlers[name]=fn;}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(){this.children=[];}
 querySelectorAll(){return this.children.flatMap(n=>[...(n.dataset.conflictField?[n]:[]),...n.querySelectorAll()]);}
}
const nodes={},pending=[];let start,confirm=true;
const document={getElementById:id=>nodes[id]||(nodes[id]=new Element()),createElement:()=>new Element(),addEventListener:(name,fn)=>{start=fn;}};
const context={document,URL,window:{location:{href:'https://example.test/settings/import_conflicts'},confirm:()=>confirm},fetch:(url,options)=>new Promise(resolve=>pending.push({url,options,resolve}))};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/import_conflicts.js','utf8'),context);
const tick=()=>new Promise(r=>setImmediate(r));
const respond=(i,data)=>pending[i].resolve({headers:{get:()=> 'application/json'},json:async()=>data});
const descriptive={id:1,revision:'view-1',type:'CODICE_RIASSEGNATO_O_DESC_DISCORDANTE',payload:{cod_art:'A',csv:{descrizione:'Import <test>',descrizione_aggiuntiva:'Marca'},db:{descrizione:'DB',descrizione_aggiuntiva:'Storico'}}};
start();respond(0,{ok:true,pending_count:165,unique_count:1,current_position:1,duplicate_count:165,conflict:descriptive});await tick();
assert.equal(nodes['conflict-total'].textContent,1);assert.match(nodes['csv-fields'].innerHTML,/&lt;test&gt;/);
nodes['btn-fields'].handlers.click();assert.equal(pending.length,1);assert.match(nodes['status-line'].textContent,/tutti i campi/);
nodes['conflict-instructions'].querySelectorAll().forEach((el,i)=>el.value=i?'KEEP_CSV':'KEEP_DB');nodes['field-mode'].value='ALWAYS';
nodes['btn-fields'].handlers.click();assert.equal(nodes['btn-fields'].disabled,true);
const body=JSON.parse(pending[1].options.body);assert.equal(body.revision,'view-1');assert.equal(body.action,'FIELDS');assert.equal(body.mode,'ALWAYS');
assert.deepEqual(body.fields,{descrizione:'KEEP_DB',descrizione_aggiuntiva:'KEEP_CSV'});
nodes['btn-fields'].handlers.click();assert.equal(pending.length,2,'Busy prevents a second submission');
respond(1,{ok:true,duplicates_resolved:165});await tick();respond(2,{ok:true,pending_count:0,unique_count:0,conflict:null});await tick();
assert.match(nodes['status-line'].textContent,/Nessun conflitto/);assert.equal(nodes['btn-fields'].disabled,false);
nodes['btn-refresh-conflicts'].handlers.click();respond(3,{ok:true,pending_count:2,unique_count:1,conflict:{...descriptive,id:2,revision:'view-2',type:'DESCRIZIONE_DIVERGENTE',payload:{old_code:'OLD',cod_art:'NEW',csv:{descrizione:'Same'},db:{descrizione:'Same'}},current_article:{cod_art:'NEW',descrizione:'Current'},old_article:{cod_art:'OLD',descrizione:'Current'}}});await tick();
assert.equal(nodes['btn-keep-csv'].hidden,true);assert.equal(nodes['btn-separate'].hidden,false);
nodes['btn-separate'].handlers.click();assert.equal(JSON.parse(pending[4].options.body).action,'KEEP_SEPARATE');respond(4,{ok:false,error:'Dati cambiati'});await tick();
assert.equal(nodes['status-line'].textContent,'Dati cambiati');assert.equal(nodes['btn-separate'].disabled,false);
confirm=false;nodes['btn-dedup-conflicts'].handlers.click();assert.equal(pending.length,5);
confirm=true;nodes['btn-dedup-conflicts'].handlers.click();respond(5,{ok:true,removed:1,remaining:1});await tick();respond(6,{ok:true,pending_count:1,unique_count:1,conflict:descriptive});await tick();
assert.match(nodes['status-line'].textContent,/Copie eliminate: 1/);
assert.equal(pending[0].options.cache,'no-store');
console.log('PASS conflicts UI: unique counts, escaping, per-field rules, revision, busy/retry, separate/merge choices, explicit cleanup and network-only fetch');
