import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element {
  constructor(){this.handlers={};this.children=[];this.value='';this.textContent='';}
  addEventListener(n,f){this.handlers[n]=f;}
  setAttribute(n,v){this[n]=v;}
  replaceChildren(...v){this.children=v;}
  append(...v){this.children.push(...v);}
  focus(){this.focused=true;}
}
const nodes=Object.fromEntries(['results','status','prev','next','retry','page','label','form','clear'].map(n=>[n,new Element()]));
const input=new Element(),scan=new Element(),pending=[],timers=new Map(),events={};let id=0;
const root={dataset:{url:'/developer/prezzi-rapidi/dati'},querySelector:s=>nodes[s.match(/data-price-(\w+)/)[1]]};
const context={URLSearchParams,AbortController,console,
 window:{addEventListener:(n,f)=>events[n]=f},
 document:{querySelector:()=>root,createElement:()=>new Element(),getElementById:n=>n==='quick-price-query'?input:n==='quick-price-scan'?scan:null,addEventListener(){}},
 fetch:(url,options)=>new Promise((resolve,reject)=>pending.push({url,options,resolve,reject})),
 setTimeout(f){timers.set(++id,f);return id;},clearTimeout:id=>timers.delete(id)};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/quick_prices.js','utf8'),context);
const tick=()=>new Promise(r=>setImmediate(r));
const type=v=>{input.value=v;input.handlers.input();};
const flush=()=>{const all=[...timers.values()];timers.clear();all.forEach(f=>f());};
const product=(name,price='€. 12,000')=>({name,detail:'0,75 L',code:'A',price,vat_price:null});
const respond=(i,products,has_more=false)=>pending[i].resolve({ok:true,status:200,json:async()=>({products,has_more,price_label:'Prezzo 3 (IVA compresa)'})});
assert.equal(pending.length,0);assert.equal(scan.disabled,true);
type('Pr');type('Prosecco');flush();assert.equal(pending.length,1);
assert.equal(pending[0].options.cache,'no-store');
type('Chianti');assert.equal(pending[0].options.signal.aborted,true);flush();
respond(1,[product('<img src=x>')],true);await tick();respond(0,[product('Obsoleto')]);await tick();
assert.equal(nodes.results.children[0].children[0].children[0].textContent,'<img src=x>');
assert.equal(nodes.next.hidden,false);
nodes.next.handlers.click();assert.match(pending[2].url,/page=2/);respond(2,[product('Senza prezzo',null)]);await tick();
assert.equal(nodes.results.children[0].children[1].children[0].textContent,'Non disponibile');
assert.equal(nodes.prev.hidden,false);
type('Rete');flush();pending[3].reject(Error('Offline'));await tick();
assert.equal(nodes.results.children.length,0);assert.equal(nodes.retry.hidden,false);
nodes.retry.handlers.click();respond(4,[]);await tick();assert.match(nodes.status.textContent,/Nessun prodotto/);
type('Barcode');flush();nodes.form.handlers.submit({preventDefault(){}});
assert.equal(pending[5].options.signal.aborted,true);
nodes.clear.handlers.click();respond(6,[product('Dopo cancellazione')]);await tick();
assert.equal(nodes.results.children.length,0);assert.equal(input.focused,true);
type('Sessione');flush();pending[7].resolve({ok:false,status:403});await tick();
assert.match(nodes.status.textContent,/Sessione scaduta/);assert.equal(nodes.results['aria-busy'],'false');
events.pagehide();assert.equal(pending[7].options.signal.aborted,true);
type('800123');flush();
pending[8].resolve({ok:true,status:200,json:async()=>({products:[{...product('Vino 2021'),code:'WINE-21'},{...product('Vino 2024','€. 15,000'),code:'WINE-24'}],barcode_search:true,has_more:true,price_label:'Prezzo 3'})});await tick();
assert.match(nodes.status.textContent,/scegli l’annata/);assert.equal(nodes.results.children.length,2);
assert.equal(nodes.results.children[1].children[1].children[0].textContent,'€. 15,000');
nodes.next.handlers.click();assert.match(pending[9].url,/page=2/);
respond(9,[]);await tick();
console.log('PASS quick prices: debounce, stale responses, XSS, paging, missing price, failure/retry, clear, session, scanner fallback');
