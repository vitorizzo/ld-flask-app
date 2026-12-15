import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element {
  constructor(){this.handlers={};this.value='';this.checked=false;this.disabled=false;this.children=[];this.dataset={};this.textContent='';}
  addEventListener(name,fn){this.handlers[name]=fn;}
  setAttribute(name,value){this[name]=value;}
  append(...items){this.children.push(...items);}
  replaceChildren(){this.children=[];}
  querySelectorAll(){return this.rows||[];}
  insertAdjacentHTML(_,html){this.html=html;}
}
const settings={revision:0,add_ice:true,rules:[{names:'ghiaccio, ice',amount:'120',unit:'g'}]};
const ids=['planning-data','plan-status','ingredients','save-plan','settings-modal','settings-form','settings-save','settings','settings-status','rules','add-ice','add-rule'];
const nodes=Object.fromEntries(ids.map(id=>[id,new Element()]));
nodes['planning-data'].textContent=JSON.stringify({defaults:settings,plans:{},sources:{costo:'Costo ERP',prezzo3:'Prezzo 3'}});
const pending=[],timers=new Map();let sequence=0,invalidated=0,rendered=0;
let recipe={id:'spritz',name:'Spritz',ingredients:[{id:'soda',name:'Soda',amount:null,unit:'ml'}]};
let ingredients={soda:{dose:'30',dose_unit:'ml',products:[]}};
const page={dataset:{baseUrl:'/developer/cocktails'},querySelectorAll:()=>[{}]};
const instance={show:()=>nodes['settings-modal'].handlers['shown.bs.modal'](),hide:()=>nodes['settings-modal'].handlers['hidden.bs.modal']()};
const context={console,AbortController,URLSearchParams,document:{getElementById:id=>nodes[id.replace('cocktail-','')],body:{append(){}},createElement:()=>new Element()},
  window:{addEventListener(){},bootstrap:{Modal:{getOrCreateInstance:()=>instance}}},
  setTimeout:fn=>{timers.set(++sequence,fn);return sequence;},clearTimeout:id=>timers.delete(id),
  fetch:(url,options={})=>new Promise((resolve,reject)=>pending.push({url,options,resolve,reject}))};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/cocktail_planner.js','utf8'),context);
const planner=context.window.CocktailPlanner({page,current:()=>recipe,invalidate:()=>invalidated++,rerender:()=>rendered++,ingredients:()=>ingredients});
const prepared=planner.prepare(recipe);assert.equal(prepared.ingredients.at(-1).amount,'120');assert.equal(recipe.ingredients.length,1);
assert.match(planner.markup(prepared.ingredients[0]),/Abbina prodotto/);
planner.capture();assert.equal(planner.entry('soda').dose,'30');
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const respond=(i,data,ok=true)=>pending[i].resolve({ok,status:ok?200:409,json:async()=>data});
nodes.settings.handlers.click();assert.equal(nodes['settings-save'].disabled,false);
assert.match(nodes.rules.innerHTML,/ghiaccio/);
const ruleFields={'[data-rule-names]':{value:'ghiaccio, ice'},'[data-rule-amount]':{value:'150'},'[data-rule-unit]':{value:'g'}};
nodes.rules.rows=[{querySelector:key=>ruleFields[key]}];nodes['add-ice'].checked=true;
let promise=nodes['settings-form'].onsubmit({preventDefault(){}});
assert.equal(nodes['settings-save'].disabled,true);
let prevented=false;nodes['settings-modal'].handlers['hide.bs.modal']({preventDefault(){prevented=true;}});assert.equal(prevented,true);
respond(0,{...settings,revision:1,rules:[{names:'ghiaccio, ice',amount:'150',unit:'g'}]});await promise;
assert.equal(rendered,1);assert.equal(nodes['settings-form'].onsubmit,null);assert.equal(nodes['settings-save'].disabled,false);
assert.equal(planner.prepare(recipe).ingredients.at(-1).amount,'150');
nodes['save-plan'].handlers.click();assert.equal(nodes['save-plan'].disabled,true);
assert.equal(JSON.parse(pending[1].options.body).recipe_id,'spritz');
respond(1,{revision:1,ingredients});await tick();assert.equal(nodes['save-plan'].disabled,false);assert.match(nodes['plan-status'].textContent,/salvati/);
recipe={...recipe,preview_token:'preview'};const before=pending.length;nodes['save-plan'].handlers.click();assert.equal(pending.length,before);assert.match(nodes['plan-status'].textContent,/Salva prima/);
const product=new Element(),query=new Element(),results=new Element();query.value='Aperol';
product.querySelector=selector=>selector==='[data-product-results]'?results:selector==='[data-price-source]'?{value:'costo'}:query;
query.closest=()=>product;query.matches=selector=>selector==='[data-product-query]';
nodes.ingredients.handlers.input({target:query});for(const fn of timers.values())fn();timers.clear();
assert.equal(product.dataset.code,'');assert.match(pending.at(-1).url,/q=Aperol/);
respond(2,{products:[{code:'AP-24',name:'Aperol',detail:'70cl',price:'12.50'}],has_more:false});await tick();
assert.match(results.children[0].textContent,/AP-24/);results.children[0].handlers.click();assert.equal(product.dataset.code,'AP-24');assert.equal(query.value,'AP-24 · Aperol');
query.value='P31';nodes.ingredients.handlers.input({target:query});assert.equal(product.dataset.code,'','Editing a selected product clears its binding');
planner.cancelSearch();assert.ok(invalidated>0);
console.log('PASS cocktail planner: defaults/ice, drafts, modal lifecycle/busy/reset, settings/plan save, preview guard, explicit product choice and invalidation');
