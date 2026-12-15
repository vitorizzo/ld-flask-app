import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const handlers={},counts={cache:0,fetch:0};
const quickPricePaths=['/settings/import_conflicts','/settings/next_conflict','/settings/resolve_conflict','/settings/deduplicate_conflicts','/developer/cocktails','/developer/cocktails/online?q=mojito','/developer/cocktails/download','/developer/cocktails/calculate','/developer/etichette','/developer/etichette/api/queue','/developer/etichette/export/catalogo.xls','/developer/prezzi-rapidi','/developer/prezzi-rapidi/dati?q=prosecco','/search/prezzi-rapidi','/search/prezzi-rapidi/dati?q=prosecco','/search/prezzi-rapidi/collegamento.url'];
const context={URL,Response,Request,console,Promise,
 self:{location:{origin:'https://example.invalid'},addEventListener:(name,callback)=>handlers[name]=callback},
 caches:{match:async()=>{counts.cache++;return new Response('private stale data')},open:async()=>({put(){counts.cache++}})},
 fetch:async(request,options)=>{counts.fetch++;assert.equal(options.cache,'no-store');return new Response('current authorized data')},
};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/service-worker.js','utf8'),context);
for(const path of ['/kiosk/api/order-history?ids=1,2','/holiday-orders/api/board/cards/7/history?page=2','/activities','/activities?activity=1','/activities/api/summary','/activities/api/photos/1','/supplier-orders','/supplier-orders/board','/supplier-orders/api/board','/supplier-orders/api/board/cards/7/attachments/11','/supplier-orders/api/board/cards/7/order-pdf']){
 let result;handlers.fetch({request:new Request('https://example.invalid'+path),respondWith:value=>result=value});
 assert.equal(await (await result).text(),'current authorized data');
}
assert.equal(counts.cache,0,'Sensitive pages, JSON and photos must not enter Cache Storage');
for(const path of quickPricePaths){
 let result;handlers.fetch({request:new Request('https://example.invalid'+path),respondWith:value=>result=value});
 assert.equal(await (await result).text(),'current authorized data');
}
context.fetch=async()=>{throw Error('offline')};
for(const path of ['/kiosk/api/order-history?ids=1','/holiday-orders/api/board/cards/7/history','/activities','/activities/api/photos/1','/supplier-orders/api/board/cards/7/attachments/11','/supplier-orders/board']){
 let result;handlers.fetch({request:new Request('https://example.invalid'+path),respondWith:value=>result=value});
 const response=await result;assert.equal(response.status,503);assert.match(response.headers.get('Cache-Control'),/no-store/);
 assert.doesNotMatch(await response.text(),/stale/);
}
assert.equal(counts.cache,0,'Offline requests must never return a cached previous user response');
for(const path of quickPricePaths){
 let result;handlers.fetch({request:new Request('https://example.invalid'+path),respondWith:value=>result=value});
 assert.equal((await result).status,503);
}
assert.equal(counts.cache,0,'Prices must never fall back to another user or stale offline prices');
console.log('PASS: activities and supplier pages, JSON, PDFs and attachments bypass PWA caches online and offline');
