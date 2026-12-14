import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element {
  constructor(){this.handlers={};this.children=[];this.value='';this.textContent='';this.disabled=false;this.hidden=true;this.dataset={};}
  addEventListener(name,fn){this.handlers[name]=fn;}
  replaceChildren(...children){this.children=children;this.textContent='';}
  append(...children){this.children.push(...children);}
  setAttribute(name,value){this[name]=value;}
  get childNodes(){return this.children;}
  focus(){this.focused=true;}
  reset(){}
}
const keys=['editor','fields','status','save','preview','classification','article','reuse','price-note','current-price','archive-results','results','classify','queue','count','refresh','clear','archive-clear','companies','keywords','company-form','keyword-form','company-save','company-cancel','keyword-save','keyword-cancel'];
const nodes=Object.fromEntries(keys.map(key=>[key,new Element()]));
const inputs=Object.fromEntries(['labelSearch','labelScan','labelArchiveScan','labelArchive','labelCompany','labelCompanyName','labelKeyword'].map(key=>[key,new Element()]));
const fields=Object.fromEntries(['riga_1','riga_2','riga_3','riga_4','prezzo','copies','layout'].map(key=>[key,new Element()]));
nodes.editor.elements={namedItem:key=>fields[key]};
for(const kind of ['company','keyword']){
 const input=inputs[kind==='company'?'labelCompanyName':'labelKeyword'];
 nodes[kind+'-form'].elements={namedItem:key=>key==='value'?input:inputs.labelCompany};
 nodes[kind+'-form'].reset=()=>{input.value='';if(kind==='keyword')inputs.labelCompany.value='';};
}
const catalog={companies:[{id:7,name:'Azienda',active:true}],keywords:[{id:9,keyword:'Marchio',company_id:7,active:true}]};
const catalogCalls=[];
const root={dataset:{url:'/developer/etichette',search:'/search/prezzi-rapidi/dati'},querySelector:selector=>nodes[selector.match(/data-label-([\w-]+)/)[1]]};
const lifecycle={};let confirmationMessage='';let scannerSetup=[],scannerStopped=false,printFailed=false,processFailed=false;
const timers=new Map(),pending=[],posted=[];let sequence=0,queue=[],allowDiscard=false,failSave=false;
const context={console,AbortController,document:{querySelector:()=>root,getElementById:id=>inputs[id],createElement:()=>new Element(),addEventListener(){}},
 window:{confirm:message=>{confirmationMessage=message;return allowDiscard;},addEventListener:(name,fn)=>lifecycle[name]=fn,ZXing:{},initScanner:(...args)=>scannerSetup.push(args),stopScanner:()=>scannerStopped=true},
 setTimeout:(fn,delay)=>{timers.set(++sequence,{fn,delay});return sequence;},clearTimeout:id=>timers.delete(id),
 fetch:async(url,options={})=>{
  if(url.includes('?q='))return new Promise(resolve=>pending.push({url,options,resolve}));
  let data={};
  if(url.endsWith('/api/queue/process')){
   if(queue.length && queue[0].status==='queued'){queue[0].status='printing';queue[0].job_id=42;queue[0].printer_state=5;data={completed:0};}
   else if(queue.length && processFailed){queue[0].status='error';queue[0].error='Stampante in errore';queue[0].printer_state=8;data={completed:0};}
   else if(queue.length){queue=[];data={completed:1};}
  }else if(/\/api\/catalog\/(company|keyword)\/\d+$/.test(url)){
   const [,kind,id]=url.match(/\/api\/catalog\/(company|keyword)\/(\d+)$/);
   const rows=kind==='company'?catalog.companies:catalog.keywords;
   const row=rows.find(value=>value.id===Number(id));
   const body=options.body?JSON.parse(options.body):{};
   catalogCalls.push({url,method:options.method,body});
   if(options.method==='DELETE'){rows.splice(rows.indexOf(row),1);if(kind==='company')catalog.keywords=catalog.keywords.filter(keyword=>keyword.company_id!==Number(id));}
   else {
    if('active'in body){row.active=body.active;if(kind==='company'&&!body.active)catalog.keywords.filter(keyword=>keyword.company_id===Number(id)).forEach(keyword=>keyword.active=false);}
    if('value'in body)row[kind==='company'?'name':'keyword']=body.value;
    if('company_id'in body)row.company_id=body.company_id;
   }
   data={ok:true};
  }else if(url.endsWith('/api/catalog'))data=JSON.parse(JSON.stringify(catalog));
  else if(url.includes('/api/article/'))data={article:{code:'WINE-24',name:'Vino di prova',detail:'75cl',base_code:'WINE',current_price:'10.00'},revision:0,label:null};
  else if(url.endsWith('/api/classify'))return new Promise(resolve=>pending.push({url,options,resolve}));
  else if(url.endsWith('/api/queue')&&options.method==='POST'){
   posted.push(JSON.parse(options.body));
   if(failSave)return {ok:false,status:409,json:async()=>({error:'Etichetta modificata da un altro operatore'})};
   queue=[{id:1,article_code:'WINE-24',layout:'normale',status:'queued',copies:3,revision:1,riga_1:'<img src=x>',riga_2:'',riga_3:'',riga_4:'75cl',prezzo:'12.90'}];data={revision:1,layout:'normale'};
  }else if(url.endsWith('/api/queue/1/print')){
   posted.push(JSON.parse(options.body));queue[0].revision++;queue[0].status='printing';
   if(printFailed){queue[0].status='error';queue[0].error='Esito non verificato';return {ok:false,status:502,json:async()=>({error:'Esito non verificato: controlla la stampante'})};}
   data={ok:true,job:'IPP job 42'};
  }else if(url.endsWith('/api/queue'))data={rows:queue};
  else if(url.endsWith('/api/queue/1')){posted.push(JSON.parse(options.body));queue=[];data={ok:true};}
  return {ok:true,status:200,json:async()=>data};
 }};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/product_labels.js','utf8'),context);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const flush=()=>{for(const [id,value] of [...timers])if(value.delay===220){timers.delete(id);value.fn();}};
const flushClassification=()=>{for(const [id,value] of [...timers])if(value.delay===200){timers.delete(id);value.fn();}};
const resolve=(index,data)=>pending[index].resolve({ok:true,status:200,json:async()=>data});
await tick();assert.match(nodes.count.textContent,/0 voci/);assert.deepEqual(scannerSetup,[['labelScan','labelSearch'],['labelArchiveScan','labelArchive']]);
inputs.labelSearch.value='Vi';inputs.labelSearch.handlers.input();flush();
inputs.labelSearch.value='Vino';inputs.labelSearch.handlers.input();flush();
resolve(1,{products:[{code:'WINE-24',name:'Vino di prova',detail:'75cl'}]});await tick();
resolve(0,{products:[{code:'OBSOLETO',name:'Vecchio'}]});await tick();
assert.equal(nodes.results.children.length,1);
assert.match(nodes.results.children[0].children[0].textContent,/WINE-24/);
const chooseResult=nodes.results.children[0].children[0].handlers.click;
await chooseResult();await tick();
assert.equal(nodes.results.hidden,true);assert.equal(nodes.results.children.length,0);
assert.equal(nodes.editor.hidden,false);assert.equal(fields.prezzo.value,'10.00');assert.equal(nodes['current-price'].disabled,false);
// Filling an article classifies automatically, without clicking Verifica layout.
flushClassification();const automatic=pending.length-1;
resolve(automatic,{layout:'catalogo',matches:['Azienda']});await tick();
assert.match(nodes.preview.className,/--catalogo/);
fields.prezzo.value='11.00';fields.copies.value='2';nodes.editor.handlers.input();
assert.match(nodes.preview.className,/--catalogo/,'Price/copies changes must retain the classification');
assert.equal([...timers.values()].some(value=>value.delay===200),false);
fields.layout.value='normale';fields.layout.handlers.change();
assert.match(nodes.preview.className,/--normale/,'Explicit Standard overrides catalog matches');
fields.layout.value='auto';fields.layout.handlers.change();
assert.match(nodes.preview.className,/--catalogo/,'Automatic restores the classified layout');
fields.prezzo.value='12,90';fields.copies.value='3';fields.riga_1.value='<img src=x>';fields.layout.value='auto';nodes.editor.handlers.input();
assert.equal(nodes.preview.children[0].children[0].textContent,'<img src=x>','Label text stays literal');
assert.equal(nodes.preview.children[0].children[4].textContent,'\u20ac 12,90');
await chooseResult();assert.equal(fields.prezzo.value,'12,90','Dirty editor is preserved when switch cancelled');
nodes.editor.handlers.submit({preventDefault(){}});await tick();
assert.equal(posted[0].copies,'3');assert.equal(posted[0].revision,0);assert.equal(posted[0].article_code,'WINE-24');
assert.match(nodes.count.textContent,/3 copie/);assert.equal(nodes.save.disabled,false);
const firstClassify=pending.length;nodes.classify.handlers.click();resolve(firstClassify,{layout:'catalogo',matches:['Lampato']});await tick();assert.match(nodes.classification.textContent,/Catalogo LD/);
const staleClassify=pending.length;nodes.classify.handlers.click();fields.riga_3.value='Testo cambiato';nodes.editor.handlers.input();resolve(staleClassify,{layout:'normale',matches:[]});await tick();assert.match(nodes.classification.textContent,/Testi modificati/);
failSave=true;nodes.editor.handlers.submit({preventDefault(){}});await tick();assert.match(nodes.status.textContent,/altro operatore/);assert.equal(fields.prezzo.value,'12,90');assert.equal(nodes.save.disabled,false);
// A queued row is shown, accepted jobs remain, completed jobs disappear.
assert.equal(nodes.queue.children[0].children[2].children[1].textContent,'In coda');
nodes.refresh.handlers.click();await tick();await tick();
assert.equal(nodes.queue.children[0].children[2].children[1].textContent,'In stampa');
assert.equal(queue.length,1);
nodes.refresh.handlers.click();await tick();await tick();assert.equal(queue.length,0);
failSave=false;nodes.editor.handlers.submit({preventDefault(){}});await tick();
nodes.refresh.handlers.click();await tick();await tick();processFailed=true;
nodes.refresh.handlers.click();await tick();await tick();
assert.equal(queue.length,1);
assert.equal(nodes.queue.children[0].children[2].children[1].textContent,'Errore');
assert.match(nodes.queue.children[0].children[2].children[2].textContent,/Stampante in errore/);
const recoveryControls=nodes.queue.children[0].children[2];
recoveryControls.children.find(child=>child.textContent==='Riprova').handlers.click();await tick();
assert.equal(queue[0].status,'error','A declined retry must not print');
recoveryControls.children.find(child=>child.textContent==='Rimuovi').handlers.click();await tick();
assert.equal(queue.length,0);
// Archive selection copies text, preserves the selected article's price 3,
// hides results and prevents late responses from reopening them.
inputs.labelArchive.value='Archivio';inputs.labelArchive.handlers.input();flush();
const archiveQuery=pending.length-1;
resolve(archiveQuery,{rows:[{id:7,riga_1:'Etichetta scelta',riga_2:'Riserva',riga_3:'Cantina',riga_4:'75cl',prezzo:'999.00'}]});await tick();
const chooseArchive=nodes['archive-results'].children[0].children[0].handlers.click;
inputs.labelArchive.value='Altra';inputs.labelArchive.handlers.input();flush();
const lateArchive=pending.length-1;
chooseArchive();
assert.equal(fields.prezzo.value,'10.00');assert.equal(fields.riga_2.value,'Riserva');
assert.equal(nodes['archive-results'].hidden,true);assert.equal(nodes['archive-results'].children.length,0);
resolve(lateArchive,{rows:[{riga_1:'Obsoleto'}]});await tick();assert.equal(nodes['archive-results'].children.length,0);
nodes['archive-clear'].handlers.click();assert.equal(inputs.labelArchive.value,'');assert.equal(inputs.labelArchive.focused,true);
inputs.labelSearch.value='Altro';inputs.labelSearch.handlers.input();flush();
const beforeSelection=pending.length-1;allowDiscard=true;
await chooseResult();
assert.equal(pending[beforeSelection].options.signal.aborted,true);
resolve(beforeSelection,{products:[{code:'LATE',name:'Obsoleto'}]});await tick();
assert.equal(nodes.results.hidden,true);assert.equal(nodes.results.children.length,0);
inputs.labelSearch.value='Nuova';inputs.labelSearch.handlers.input();flush();
const late=pending.length-1;
nodes.clear.handlers.click();assert.equal(inputs.labelSearch.value,'');assert.equal(nodes.results.hidden,true);assert.equal(inputs.labelSearch.focused,true);
resolve(late,{products:[{code:'LATE',name:'Obsoleto'}]});await tick();assert.equal(nodes.results.children.length,0);
fields.layout.value='auto';fields.riga_3.value='Prima azienda';nodes.editor.handlers.input();flushClassification();
const obsoleteClassification=pending.length-1;
fields.riga_3.value='Nuova azienda';nodes.editor.handlers.input();flushClassification();
const latestClassification=pending.length-1;
assert.equal(pending[obsoleteClassification].options.signal.aborted,true);
resolve(latestClassification,{layout:'catalogo',matches:['Nuova azienda']});await tick();
resolve(obsoleteClassification,{layout:'normale',matches:[]});await tick();
assert.match(nodes.preview.className,/--catalogo/,'An obsolete classification must not reset the preview');
fields.riga_3.value='Nessuna corrispondenza';nodes.editor.handlers.input();flushClassification();
resolve(pending.length-1,{layout:'normale',matches:[]});await tick();
assert.match(nodes.preview.className,/--normale/,'Removing the match restores Standard automatically');
fields.riga_3.value='Azienda';nodes.editor.handlers.input();flushClassification();
fields.layout.value='normale';fields.layout.handlers.change();
resolve(pending.length-1,{layout:'catalogo',matches:['Azienda']});await tick();
assert.match(nodes.preview.className,/--normale/,'A classification response must preserve explicit Standard');
// Both catalog types expose three icon-only, accessible actions and edit by ID.
for(const kind of ['company','keyword']){
 const row=nodes[kind==='company'?'companies':'keywords'].children[0];
 const actions=row.children[1];assert.equal(actions.children.length,3);
 assert.match(actions.children[0]['aria-label'],/^Modifica /);
 assert.equal(actions.children[0].textContent,'');assert.equal(actions.children[0].children.length,1);
 actions.children[0].handlers.click();
 const input=inputs[kind==='company'?'labelCompanyName':'labelKeyword'];
 input.value=kind==='company'?'Azienda rinominata':'Marchio rinominato';
 nodes[kind+'-form'].handlers.submit({preventDefault(){},target:nodes[kind+'-form']});await tick();
 const call=catalogCalls.at(-1);assert.equal(call.method,'PATCH');
 assert.match(call.url,new RegExp('/'+kind+'/'+(kind==='company'?7:9)+'$'));
 assert.equal(nodes[kind+'-cancel'].hidden,true);
}
nodes.companies.children[0].children[1].children[1].handlers.click();await tick();
assert.equal(catalog.companies[0].active,false);assert.equal(catalog.keywords[0].active,false);
assert.match(nodes.companies.children[0].children[1].children[1]['aria-label'],/^Riattiva /);
allowDiscard=false;
const beforeDelete=catalogCalls.length;
nodes.keywords.children[0].children[1].children[2].handlers.click();await tick();
assert.equal(catalogCalls.length,beforeDelete,'Declining deletion must not call DELETE');
allowDiscard=true;
nodes.keywords.children[0].children[1].children[2].handlers.click();await tick();
assert.equal(catalogCalls.at(-1).method,'DELETE');assert.equal(nodes.keywords.children.length,0);
catalog.keywords.push({id:10,keyword:'Associata',company_id:7,active:true});
await nodes.refresh.handlers.click();await tick();
// Refresh catalog after recreating a linked keyword via an existing toggle.
nodes.companies.children[0].children[1].children[1].handlers.click();await tick();
nodes.keywords.children[0].children[1].children[0].handlers.click();
nodes.companies.children[0].children[1].children[2].handlers.click();await tick();
assert.match(confirmationMessage,/1 parole chiave associate/);
assert.equal(catalog.keywords.length,0);assert.equal(nodes['keyword-cancel'].hidden,true);
assert.equal(catalogCalls.at(-1).method,'DELETE');assert.equal(nodes.companies.children.length,0);
inputs.labelSearch.value='800123';inputs.labelSearch.handlers.input();flush();
resolve(pending.length-1,{barcode_search:true,has_more:true,products:[{code:'WINE-19',name:'Vino 2019'},{code:'WINE-24',name:'Vino 2024'}]});await tick();
assert.match(nodes.results.children[0].textContent,/scegli l’annata/);
assert.match(nodes.results.children[2].children[0].textContent,/WINE-24/);
nodes.results.children[3].handlers.click();
assert.match(pending[pending.length-1].url,/page=2/);
resolve(pending.length-1,{barcode_search:true,has_more:false,products:[{code:'WINE-25',name:'Vino 2025'}]});await tick();
assert.match(nodes.results.children[1].children[0].textContent,/WINE-25/);
assert.equal(nodes.results.children[2].textContent,'Risultati precedenti');
lifecycle.pagehide();assert.equal(scannerStopped,true);
console.log('PASS native labels: live search, hiding/cancelling results, scanner setup/cleanup, clear, dirty guard, preview, queue printing/recovery and layout races');
