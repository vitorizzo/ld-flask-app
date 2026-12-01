import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const fields={
 '[data-package-label]':{value:''},'[data-package-quantity]':{value:'1'},
 '[data-package-budget]':{value:'70.00'},'[data-package-note]':{value:''},
 '[data-add-package-preview]':{textContent:''},'[data-workflow-error]':{textContent:'',scrollIntoView(){}},
 '[data-save-add-package]':{disabled:false,textContent:''}
};
const productFields={'[data-package-code]':{value:'TOR'},'[data-package-description]':{value:'Torrone'},'[data-package-units]':{value:'2'}};
const row={querySelector(selector){return productFields[selector];}};
const root={innerHTML:'',querySelector:selector=>fields[selector]||null,querySelectorAll:selector=>selector==='[data-package-product]'?(root.innerHTML.includes('data-package-product')?[row]:[]):selector==='[data-save-add-package]'?[fields[selector]]:[],onclick:null,oninput:null,onchange:null};
let payload=null,busy=false,closed=0;
const context={window:{confirm:()=>true},structuredClone,console,setTimeout,clearTimeout};vm.createContext(context);
vm.runInContext(fs.readFileSync('static/js/holiday_add_order.js','utf8'),context);
const ui=context.window.HolidayAddOrder.create({root,getCard:()=>({title:'Ordine aperto',quantity:10,budget:'70.00'}),api:async()=>{throw Error('unexpected API');},isBusy:()=>busy,onSave:value=>payload=value,onCancel:()=>closed++});
ui.reset();ui.shown();assert.match(root.innerHTML,/Ordine aperto/);assert.match(root.innerHTML,/pacchi .*ordinati restano invariati/);assert.equal(ui.dirty(),false);
fields['[data-package-label]'].value='Nuovo regalo';fields['[data-package-quantity]'].value='3';fields['[data-package-budget]'].value='55.00';fields['[data-package-note]'].value='Richiesta cliente';
root.oninput({target:{...fields['[data-package-quantity]'],matches:()=>false}});assert.match(fields['[data-add-package-preview]'].textContent,/Totale ordine: 13/);assert.equal(ui.dirty(),true);
const add={hasAttribute:name=>name==='data-add-package-product',closest:()=>root};root.onclick({target:{closest:()=>add}});
const save={hasAttribute:name=>name==='data-save-add-package',closest:()=>root};root.onclick({target:{closest:()=>save}});
assert.equal(payload.action,'add_package');assert.equal(payload.mode,'scratch');assert.deepEqual(JSON.parse(JSON.stringify(payload.package)),{label:'Nuovo regalo',quantity:3,budget:'55.00',products:[{code:'TOR',description:'Torrone',units:'2'}]});assert.equal(payload.note,'Richiesta cliente');
ui.clear();ui.shown();assert.equal(ui.dirty(),false);ui.hidden();assert.equal(root.onclick,null);

const workflow={window:{},document:{},console};vm.createContext(workflow);vm.runInContext(fs.readFileSync('static/js/holiday_workflow.js','utf8'),workflow);
const cardHtml=workflow.window.HolidayWorkflow.packageSummary({quantity:10,proposals:[]});
assert.match(cardHtml,/data-open-add-order/);assert.match(cardHtml,/Aggiungi ordine/);
console.log('PASS add-order helper: in-card entry, scratch package validation/payload, order total preview and cleanup');
