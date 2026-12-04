import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const root={html:'',rows:[],handlers:{},summary:{textContent:'',replaceChildren(value){this.textContent=value;}},
 set innerHTML(value){this.html=value;this.rows=[...value.matchAll(/data-delivery-row="(\d+)">([\s\S]*?)(?=<div class="holiday-delivery-row"|<button type="button" class="btn btn-outline-secondary" data-add-delivery)/g)].map(([,index,body])=>{
  const field=name=>({value:body.match(new RegExp('data-delivery-'+name+' value="([^"]*)"'))?.[1]||''});
  const fields={'[data-delivery-quantity]':field('quantity'),'[data-delivery-date]':field('date'),'[data-delivery-place]':field('place'),'[data-delivery-method]':{value:body.includes('value="pickup" selected')?'pickup':'delivery'}};
  return {querySelector:s=>fields[s]};
 });},get innerHTML(){return this.html;},addEventListener(type,fn){this.handlers[type]=fn;},
 querySelectorAll(){return this.rows;},querySelector(){return this.summary;}};
const context={window:{confirm:()=>true},document:{getElementById:()=>root},structuredClone,console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_fulfillment.js','utf8'),context);
const fulfillment=context.window.HolidayFulfillment;
let card={quantity:60,expected_date:'2026-12-20',deliveries:[],unassigned_count:60};
const editor=fulfillment.deliveriesEditor({getCard:()=>card});editor.reset(card);
assert.equal(editor.dirty(),false);assert.match(root.innerHTML,/Data richiesta precedente/);
root.handlers.click({target:{closest:()=>({hasAttribute:name=>name==='data-add-delivery',dataset:{}})}});
let payload=editor.payload();assert.equal(payload[0].quantity,60);assert.equal(payload[0].requested_date,'2026-12-20');assert.equal(editor.dirty(),true);
root.rows[0].querySelector('[data-delivery-quantity]').value='20';root.rows[0].querySelector('[data-delivery-place]').value='Magazzino';root.rows[0].querySelector('[data-delivery-method]').value='pickup';
payload=editor.payload();assert.equal(payload[0].quantity,20);assert.equal(payload[0].place,'Magazzino');assert.equal(payload[0].method,'pickup');
card={...card,deliveries:[{id:1,quantity:20,requested_date:'2026-12-20',place:'Magazzino',method:'pickup',delivered_count:10}],unassigned_count:40};editor.reset(card);assert.equal(editor.dirty(),false);
assert.match(root.innerHTML,/data-remove-delivery="0" disabled/);assert.match(fulfillment.deliverySummary(card),/20 × Pacchi · Ritiro/);assert.match(fulfillment.deliverySummary(card),/Da destinare: 40/);
assert.match(fulfillment.deliveryProgress({...card,prepared_count:30,delivered_count:10}),/data-deliver-plan="1"/);

const product={key:'key',description:'Torrone <img src=x>',code:'G',total:'30',packed:'0',remaining:'30',unverified:'0',missing:'5',ready:'25',buckets:[{key:'available',status:'available',quantity:'5'},{key:'to_replace',status:'to_replace',quantity:'5'},{key:'coffee',status:'replaced',code:'C',description:'Torrone al caffè',quantity:'10'}]};
const markup=fulfillment.suppliesHtml({supplies:[product],waiting_products:true,supply_history:[]});
assert.ok(!markup.includes('<img src=x>'));assert.match(markup,/Mancanti \/ da verificare: 5/);assert.match(markup,/Torrone al caffè/);assert.match(markup,/data-confirm-supplies/);
assert.match(markup,/data-supply-feedback/);
for(const [status,next] of [['to_order','incoming'],['incoming','arrived'],['to_replace','replaced']]){
 const nextMarkup=fulfillment.suppliesHtml({supplies:[{...product,buckets:[{key:status,status,quantity:'5'}]}],waiting_products:true,supply_history:[]});
 assert.match(nextMarkup,new RegExp('value="'+next+'" selected'));
}
const calls=[];fulfillment.supplyAction({hasAttribute:name=>name==='data-confirm-supplies',dataset:{}},payload=>calls.push(payload));assert.equal(calls[0].action,'confirm_supplies');
const values={'[data-supply-from]':'incoming','[data-supply-to]':'replaced','[data-supply-quantity]':'10','[data-replacement-code]':'C','[data-replacement-description]':'Torrone al caffè'};
fulfillment.supplyAction({hasAttribute:()=>false,dataset:{moveSupply:'key'},closest:()=>({querySelector:s=>({value:values[s]})})},payload=>calls.push(payload));
assert.equal(calls[1].product_key,'key');assert.equal(calls[1].from,'incoming');assert.equal(calls[1].to,'replaced');assert.equal(calls[1].quantity,'10');assert.equal(calls[1].replacement_description,'Torrone al caffè');
console.log('PASS holiday fulfillment: destination quantities/dates/pickup, dirty state, delivered protection, supply rendering/escaping and substitution payloads');
