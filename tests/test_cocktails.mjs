import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element {
  constructor(value='') { this.value=value;this.handlers={};this.hidden=true;this.disabled=false;this.dataset={}; }
  addEventListener(name,fn) { this.handlers[name]=fn; }
  querySelector(selector) { return selector==='[data-print]' ? printButton : submit; }
  replaceChildren() { this.innerHTML=''; }
  querySelectorAll() { return []; }
  removeAttribute(name) { delete this[name]; }
  scrollIntoView() { this.scrolled=true; }
}
const nodes=Object.fromEntries(['select','result','error','form','name','method','source','notes','ingredients','search','mode','count','count-label','online-button','online-results','online-status','photo','photo-figure','photo-status','save-recipe','delete-recipe','archive-state'].map(id=>[id,new Element()]));
nodes.select.value='negroni';nodes.mode.value='target';nodes.count.value='23';
const submit=new Element(),printButton=new Element(),pending=[],events={};let start,prints=0;
const recipes=JSON.parse(fs.readFileSync('config/cocktail_recipes.json','utf8'));
const page=new Element();page.dataset.calculateUrl='/developer/cocktails/calculate';page.querySelectorAll=()=>[];
const context={console,AbortController,URLSearchParams,setTimeout,clearTimeout,document:{
  addEventListener:(name,fn)=>{start=fn;},querySelector:s=>s==='.cocktail-page'?page:null,
  getElementById:id=>id==='cocktail-data'?{textContent:JSON.stringify(recipes)}:nodes[id.replace('cocktail-','')]},
  window:{addEventListener:(name,fn)=>events[name]=fn,print:()=>prints++,confirm:()=>true},
  fetch:(url,options)=>new Promise((resolve,reject)=>pending.push({url,options,resolve,reject}))};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/cocktails.js','utf8'),context);start();
assert.equal(nodes.name.textContent,'Negroni');assert.match(nodes.ingredients.innerHTML,/data-dose/);
const send=()=>nodes.form.handlers.submit({preventDefault(){}});
const data={name:'<img src=x>',count:23,mode:'stock',complete_dosed:0,unquantified:['Ghiaccio'],limiting:['Gin'],rows:[{name:'Gin',unit:'ml',needed:'690',available:'700',missing:'0',remaining:'10'}]};
const respond=(i,payload=data,ok=true)=>pending[i].resolve({ok,headers:{get:()=> 'application/json'},json:async()=>payload});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
send();assert.equal(submit.disabled,true);
assert.equal(JSON.parse(pending[0].options.body).count,'23');
nodes.form.handlers.input({target:{matches:()=>false}});
assert.equal(pending[0].options.signal.aborted,true);
send();respond(1);await tick();respond(0,{...data,name:'Obsoleto'});await tick();
assert.equal(nodes.result.hidden,false);assert.match(nodes.result.innerHTML,/&lt;img src=x&gt;/);assert.doesNotMatch(nodes.result.innerHTML,/Obsoleto/);
printButton.handlers.click();assert.equal(prints,1);
nodes.mode.value='stock';nodes.mode.handlers.change();assert.equal(nodes['count-label'].hidden,true);assert.equal(nodes.result.hidden,true);
send();respond(2,{error:'Inserisci disponibilità'},false);await tick();assert.equal(nodes.error.hidden,false);assert.equal(submit.disabled,false);
send();pending[3].reject(Error('Rete non disponibile'));await tick();assert.match(nodes.error.textContent,/Rete/);
send();pending[4].resolve({ok:false,headers:{get:()=> 'text/html'}});await tick();assert.match(nodes.error.textContent,/Sessione/);
events.pagehide();assert.equal(pending[4].options.signal.aborted,true);
nodes.select.value='';send();assert.match(nodes.error.textContent,/Seleziona/);
page.dataset.onlineUrl='/developer/cocktails/online';page.dataset.downloadUrl='/developer/cocktails/download';
nodes.search.value='mojito';
let index=pending.length;nodes['online-button'].handlers.click();
assert.match(pending[index].url,/q=mojito/);
respond(index,{results:[{provider_id:'11000',name:'Test <cocktail>'}]});await tick();
assert.match(nodes['online-results'].innerHTML,/Test &lt;cocktail&gt;/);
const before=pending.length;await nodes['online-button'].handlers.click();assert.equal(pending.length,before,'Repeated searches use page cache');
const downloadEvent={target:{closest:()=>({dataset:{download:'11000'}})}};
index=pending.length;nodes['online-results'].handlers.click(downloadEvent);
assert.equal(nodes.search.disabled,true);assert.match(pending[index].url,/preview\?provider_id=11000/);
const imported={id:'tcdb-11000',provider_id:'11000',name:'Test drink',method:'Agita',source:'https://www.thecocktaildb.com/drink/11000',source_label:'TheCocktailDB',notes:'Dosi da controllare',ingredients:[{id:'i1',name:'Rum',amount:'30',unit:'ml',source_measure:'1 <oz>'}]};
respond(index,{recipe:imported,preview_token:'signed-test'});await tick();
assert.equal(nodes.select.value,'__preview__');assert.equal(nodes.search.disabled,false);
assert.equal(nodes['save-recipe'].hidden,false);assert.equal(nodes['delete-recipe'].disabled,true);
assert.equal(nodes.source.textContent,'Fonte della ricetta: TheCocktailDB');assert.match(nodes.ingredients.innerHTML,/1 &lt;oz&gt;/);
index=pending.length;nodes['save-recipe'].handlers.click();
assert.equal(JSON.parse(pending[index].options.body).preview_token,'signed-test');
respond(index,{recipe:imported});await tick();assert.equal(nodes.select.value,'tcdb-11000');assert.equal(nodes['save-recipe'].hidden,true);
index=pending.length;nodes['online-results'].handlers.click(downloadEvent);respond(index,{error:'Archivio non disponibile'},false);await tick();
assert.equal(nodes.select.disabled,false);assert.match(nodes['online-status'].textContent,/Archivio/);
nodes.search.value='unknown';index=pending.length;nodes['online-button'].handlers.click();
nodes.search.value='other';nodes.search.handlers.input();
assert.equal(pending[index].options.signal.aborted,true);
respond(index,{results:[{provider_id:'12',name:'Obsoleto'}]});await tick();
assert.doesNotMatch(nodes['online-results'].innerHTML,/Obsoleto/);
index=pending.length;nodes['online-button'].handlers.click();respond(index,{results:[]});await tick();
assert.match(nodes['online-status'].textContent,/Nessun cocktail/);
nodes.search.value='failure';index=pending.length;nodes['online-button'].handlers.click();pending[index].reject(Error('Servizio offline'));await tick();
assert.match(nodes['online-status'].textContent,/offline/);
events.pagehide();
page.dataset.photoUrl='/developer/cocktails/photo';
nodes.select.value='negroni';index=pending.length;nodes.select.handlers.change();
assert.match(pending[index].url,/recipe_id=negroni/);
nodes.select.value='margarita';const nextPhoto=pending.length;nodes.select.handlers.change();
assert.equal(pending[index].options.signal.aborted,true);
const photo='https://www.thecocktaildb.com/images/media/drink/test123.jpg';
respond(nextPhoto,{image_url:photo});await tick();
respond(index,{image_url:'https://www.thecocktaildb.com/images/media/drink/obsolete.jpg'});await tick();
assert.equal(nodes.photo.src,photo);assert.match(nodes.photo.alt,/Margarita/);
nodes.photo.onload();assert.equal(nodes['photo-figure'].hidden,false);
nodes.photo.onerror();assert.equal(nodes['photo-figure'].hidden,true);assert.match(nodes['photo-status'].textContent,/non disponibile/);
const photoRequests=pending.length;nodes.select.handlers.change();assert.equal(pending.length,photoRequests,'Photo metadata reused within the page');
nodes.select.value='americano';index=pending.length;nodes.select.handlers.change();pending[index].reject(Error('Offline'));await tick();
assert.match(nodes['photo-status'].textContent,/calcoli restano utilizzabili/);
events.pagehide();assert.equal(nodes.photo.src,undefined);
page.dataset.photoUrl='';nodes.select.value='tcdb-11000';nodes.select.handlers.change();
index=pending.length;nodes['delete-recipe'].handlers.click();assert.equal(pending[index].options.method,'DELETE');
respond(index,{recipes});await tick();assert.equal(nodes.select.value,'negroni');assert.match(nodes['online-status'].textContent,/eliminata/);
index=pending.length;send();respond(index,{...data,shopping:[{code:'A',name:'Gin',unit:'ml',needed:'690',missing:'0',package_amount:'700',packages:0,package_price:'10',price_source:'costo',purchase_cost:'0'}],cost_complete:false,cost_issues:['Ghiaccio: dose mancante'],cocktail_cost:null,consumption_cost:null,purchase_cost:null,known_consumption_cost:'9',known_purchase_cost:'0'});await tick();
assert.match(nodes.result.innerHTML,/Stima incompleta/);assert.match(nodes.result.innerHTML,/Confezioni da comprare/);
console.log('PASS cocktail client: recipe, payload, stale response, abort, escaped output, print, modes, validation, network/session error and retry');
console.log('PASS online recipes: search/cache, escaping, selection/download, archive failure/retry, source, stale search, empty/error states');
console.log('PASS cocktail photos: source/alt, load/error fallback, metadata cache, aborted/stale replies and cleanup');
