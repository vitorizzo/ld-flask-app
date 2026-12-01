import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const context={window:{},console};vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_delivery_queue.js','utf8'),context);
const queue=context.window.HolidayDeliveryQueue;
const cards=[
 {id:1,title:'Pronto',expected_date:'2026-12-20',quantity:5,prepared_count:5,delivered_count:1},
 {id:2,title:'Tardi <script>',expected_date:'',quantity:5,prepared_count:0,delivered_count:0},
 {id:3,title:'Da fare',expected_date:'2026-12-18',quantity:5,prepared_count:0,delivered_count:0,deliveries:[{quantity:5,delivered_count:0,requested_date:'2026-12-18',place:'Magazzino',method:'pickup'}]},
 {id:4,title:'Completo',customer:'Cliente',expected_date:'2026-12-17',completed_on:'2026-12-01',quantity:5,prepared_count:5,delivered_count:5},
 {id:5,title:'In corso',expected_date:'2026-12-19',quantity:5,prepared_count:2,delivered_count:0}
];
assert.deepEqual(JSON.parse(JSON.stringify(queue.sort(cards).map(card=>card.id))),[3,5,1,2,4]);
for(const [card,key] of [[cards[2],'prepare'],[cards[4],'processing'],[cards[0],'ready'],[cards[3],'complete']])assert.equal(queue.status(card).key,key);
const html=queue.render(cards);assert.match(html,/data-queue-card="4"/);assert.match(html,/Completato il 01\/12\/2026/);assert.match(html,/holiday-queue-date--complete/);assert.match(html,/Da preparare/);assert.match(html,/Pronto alla consegna/);assert.match(html,/In lavorazione/);assert.match(html,/Ritiro · Magazzino/);assert.match(html,/Tardi &lt;script&gt;/);
const split={id:6,title:'Destinazioni multiple',expected_date:'2026-12-01',unassigned_count:0,quantity:8,prepared_count:8,delivered_count:4,deliveries:[{quantity:4,delivered_count:4,requested_date:'2026-12-01',place:'Magazzino',method:'pickup'},{quantity:4,delivered_count:0,requested_date:'2026-12-22',place:'Filiale',method:'delivery'}]};
assert.equal(queue.dueDate(split),'2026-12-22');
console.log('PASS delivery queue: chronological order, all four states, completed date and escaped card text');
