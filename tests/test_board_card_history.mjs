import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,{innerHTML:'',hidden:false,disabled:false,textContent:'',insertAdjacentHTML(where,html){this.innerHTML+=html;}});return nodes.get(id);};
const pending=[];
const context={window:{},document:{getElementById:get},fetch:(url,options)=>{assert.equal(options.cache,'no-store');assert.equal(options.headers['Content-Type'],'application/json');return new Promise((resolve,reject)=>pending.push({url,resolve,reject}));}};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/board_card_history.js','utf8'),context);
const viewer=context.window.BoardCardHistory.create({prefix:'test',url:()=>'/history?ids=1,2'});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function reply(i,events,has_more=false){pending[i].resolve({ok:true,json:async()=>({ok:true,events,has_more})});}
const event={action:'Test <script>',actor:'Mario <img>',card_id:2,at:'2026-12-04T10:00:00+00:00',changes:{Note:{prima:'Vecchia',dopo:'Nuova <img>'}}};
viewer.shown();assert.match(pending[0].url,/ids=1,2&page=1/);reply(0,[event],true);await tick();
assert.match(get('testEvents').innerHTML,/&lt;script&gt;/);assert.ok(!get('testEvents').innerHTML.includes('<img>'));assert.equal(get('testMore').disabled,false);
get('testMore').onclick();assert.match(pending[1].url,/page=2/);reply(1,[event]);await tick();assert.equal(get('testMore').hidden,true);
viewer.hidden();assert.equal(get('testMore').onclick,null);
viewer.shown();pending[2].reject(Error('Rete'));await tick();assert.equal(get('testError').textContent,'Rete');assert.equal(get('testMore').textContent,'Riprova');
get('testMore').onclick();reply(3,[]);await tick();assert.match(get('testEvents').innerHTML,/Nessuna azione/);
viewer.hidden();viewer.shown();viewer.hidden();reply(4,[{...event,action:'OBSOLETO'}]);await tick();assert.ok(!get('testEvents').innerHTML.includes('OBSOLETO'));
console.log('PASS shared card history: grouped URL, pagination, escaping, empty state, retry, stale responses, lifecycle');
