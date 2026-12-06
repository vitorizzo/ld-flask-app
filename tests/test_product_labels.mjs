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
const keys=['editor','fields','status','save','preview','classification','article','reuse','price-note','current-price','archive-results','results','classify','queue','count','refresh','clear','companies','keywords','company-form','keyword-form'];
const nodes=Object.fromEntries(keys.map(key=>[key,new Element()]));
const inputs=Object.fromEntries(['labelSearch','labelScan','labelArchive','labelCompany','labelKeyword'].map(key=>[key,new Element()]));
const fields=Object.fromEntries(['riga_1','riga_2','riga_3','riga_4','prezzo','copies','layout'].map(key=>[key,new Element()]));
nodes.editor.elements={namedItem:key=>fields[key]};
const root={dataset:{url:'/developer/etichette',search:'/developer/prezzi-rapidi/dati'},querySelector:selector=>nodes[selector.match(/data-label-([\w-]+)/)[1]]};
const lifecycle={};let scannerSetup,scannerStopped=false,printFailed=false;
const timers=new Map(),pending=[],posted=[];let sequence=0,queue=[],allowDiscard=false,failSave=false;
const context={console,AbortController,document:{querySelector:()=>root,getElementById:id=>inputs[id],createElement:()=>new Element(),addEventListener(){}},
 window:{confirm:()=>allowDiscard,addEventListener:(name,fn)=>lifecycle[name]=fn,ZXing:{},initScanner:(...args)=>scannerSetup=args,stopScanner:()=>scannerStopped=true},
 setTimeout:fn=>{timers.set(++sequence,fn);return sequence;},clearTimeout:id=>timers.delete(id),
 fetch:async(url,options={})=>{
  if(url.includes('?q='))return new Promise(resolve=>pending.push({url,options,resolve}));
  let data={};
  if(url.endsWith('/api/catalog'))data={companies:[],keywords:[]};
  else if(url.includes('/api/article/'))data={article:{code:'WINE-24',name:'Vino di prova',detail:'75cl',base_code:'WINE',current_price:''},revision:0,label:null};
  else if(url.endsWith('/api/classify'))return new Promise(resolve=>pending.push({url,options,resolve}));
  else if(url.endsWith('/api/queue')&&options.method==='POST'){
   posted.push(JSON.parse(options.body));
   if(failSave)return {ok:false,status:409,json:async()=>({error:'Etichetta modificata da un altro operatore'})};
   queue=[{id:1,article_code:'WINE-24',layout:'normale',copies:3,revision:1,riga_1:'<img src=x>',riga_2:'',riga_3:'',riga_4:'75cl',prezzo:'12.90'}];data={revision:1,layout:'normale'};
  }else if(url.endsWith('/api/queue/1/print')){
   posted.push(JSON.parse(options.body));queue[0].revision++;
   if(printFailed)return {ok:false,status:502,json:async()=>({error:'Esito non verificato: controlla la stampante'})};
   data={ok:true,job:'IPP job 42'};
  }else if(url.endsWith('/api/queue'))data={rows:queue};
  else if(url.endsWith('/api/queue/1')){posted.push(JSON.parse(options.body));queue=[];data={ok:true};}
  return {ok:true,status:200,json:async()=>data};
 }};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/product_labels.js','utf8'),context);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const flush=()=>{const all=[...timers.values()];timers.clear();all.forEach(fn=>fn());};
const resolve=(index,data)=>pending[index].resolve({ok:true,status:200,json:async()=>data});
await tick();assert.match(nodes.count.textContent,/0 voci/);assert.deepEqual(scannerSetup,['labelScan','labelSearch']);
inputs.labelSearch.value='Vi';inputs.labelSearch.handlers.input();flush();
inputs.labelSearch.value='Vino';inputs.labelSearch.handlers.input();flush();
resolve(1,{products:[{code:'WINE-24',name:'Vino di prova',detail:'75cl'}]});await tick();
resolve(0,{products:[{code:'OBSOLETO',name:'Vecchio'}]});await tick();
assert.equal(nodes.results.children.length,1);
assert.match(nodes.results.children[0].children[0].textContent,/WINE-24/);
const chooseResult=nodes.results.children[0].children[0].handlers.click;
await chooseResult();await tick();
assert.equal(nodes.results.hidden,true);assert.equal(nodes.results.children.length,0);
assert.equal(nodes.editor.hidden,false);assert.equal(fields.prezzo.value,'');assert.equal(nodes['current-price'].disabled,true);
fields.prezzo.value='12,90';fields.copies.value='3';fields.riga_1.value='<img src=x>';fields.layout.value='auto';nodes.editor.handlers.input();
assert.equal(nodes.preview.children[0].children[0].textContent,'<img src=x>','Label text stays literal');
assert.equal(nodes.preview.children[0].children[4].textContent,'\u20ac 12,90');
await chooseResult();assert.equal(fields.prezzo.value,'12,90','Dirty editor is preserved when switch cancelled');
nodes.editor.handlers.submit({preventDefault(){}});await tick();
assert.equal(posted[0].copies,'3');assert.equal(posted[0].revision,0);assert.equal(posted[0].article_code,'WINE-24');
assert.match(nodes.count.textContent,/3 copie/);assert.equal(nodes.save.disabled,false);
nodes.classify.handlers.click();resolve(2,{layout:'catalogo',matches:['Lampato']});await tick();assert.match(nodes.classification.textContent,/Catalogo LD/);
nodes.classify.handlers.click();nodes.editor.handlers.input();resolve(3,{layout:'normale',matches:[]});await tick();assert.match(nodes.classification.textContent,/Testi modificati/);
failSave=true;nodes.editor.handlers.submit({preventDefault(){}});await tick();assert.match(nodes.status.textContent,/altro operatore/);assert.equal(fields.prezzo.value,'12,90');assert.equal(nodes.save.disabled,false);
const controls=nodes.queue.children[0].children[2];
controls.children[3].handlers.click();await tick();assert.match(nodes.status.textContent,/IPP job 42/);assert.equal(queue.length,1);
printFailed=true;nodes.queue.children[0].children[2].children[3].handlers.click();await tick();
assert.match(nodes.status.textContent,/Esito non verificato/);assert.equal(nodes.status['data-state'],'error');assert.equal(queue.length,1);
nodes.queue.children[0].children[2].children[2].handlers.click();await tick();assert.equal(queue.length,0);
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
lifecycle.pagehide();assert.equal(scannerStopped,true);
console.log('PASS native labels: live search, hiding/cancelling results, scanner setup/cleanup, clear, dirty guard, preview, queue printing/recovery and layout races');
