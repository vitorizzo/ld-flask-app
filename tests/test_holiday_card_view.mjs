import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const context={window:{},document:{},console};vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_workflow.js','utf8'),context);
const summary=context.window.HolidayWorkflow.packageSummary;
let card={active_proposal_id:2,proposals:[
 {id:1,kind:'proposal',budget:'70.00',prepared:{'1':30},compositions:[{key:'1',label:'Pacchi originali',quantity:50,products:[]}]},
 {id:2,kind:'variation',budget:'75.00',prepared:{'1':2},compositions:[{key:'1',label:'Pacchi <b>residui</b>',quantity:20,products:[]}]}]};
let html=summary(card);assert.match(html,/30 × Pacchi originali/);assert.match(html,/20 × Pacchi &lt;b&gt;residui&lt;\/b&gt;/);assert.match(html,/Preparate 2 di 20/);assert.match(html,/versione precedente/);assert.ok(!html.includes('<b>residui</b>'));
html=summary({proposals:[{id:1,kind:'prototype',budget:'70.00',prepared:{},compositions:[{key:'1',label:'Dipendenti',quantity:50}]}]});assert.match(html,/50 × Dipendenti/);assert.match(html,/ancora da approvare/);
assert.match(summary({proposals:[]}),/Nessun pacco definito/);
const same={active_proposal_id:2,proposals:[{id:1,budget:'70.00',prepared:{'1':20},compositions:[{key:'1',label:'Dipendenti',type_key:'same',quantity:50}]},{id:2,budget:'70.00',prepared:{},compositions:[{key:'1',label:'Dipendenti',type_key:'same',quantity:35}]}]};
const rows=context.window.HolidayWorkflow.packageRows(same);assert.equal(rows.length,1);assert.equal(rows[0].quantity,55);assert.equal(rows[0].done,20);assert.equal(rows[0].proposalId,2);
assert.match(summary(same),/55 × Dipendenti/);assert.match(summary(same),/data-change-quantity="0"/);assert.match(summary({...same,is_archived:true}),/data-change-quantity="0" disabled/);
console.log('PASS package summary: ordered quantities, historical packed versions, proposal preview and escaping');
