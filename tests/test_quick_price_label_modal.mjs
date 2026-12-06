import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

class Element {
  constructor() { this.handlers = {}; this.children = []; this.value = ''; this.textContent = ''; }
  addEventListener(name, handler) { this.handlers[name] = handler; }
  setAttribute(name, value) { this[name] = value; }
  replaceChildren(...children) { this.children = children; }
  append(...children) { this.children.push(...children); }
}
const nodes = Object.fromEntries(['results', 'status', 'prev', 'next', 'retry', 'page', 'label', 'form', 'clear'].map(key => [key, new Element()]));
const fields = Object.fromEntries(['riga_1', 'riga_2', 'riga_3', 'riga_4', 'prezzo', 'copies', 'layout'].map(key => [key, new Element()]));
const modalNodes = Object.fromEntries(['article', 'status', 'preview'].map(key => [key, new Element()]));
const form = new Element(), modal = new Element(), submit = new Element(), input = new Element();
form.elements = { namedItem: name => fields[name] };
form.reset = () => Object.values(fields).forEach(field => { field.value = ''; });
modal.querySelector = selector => modalNodes[selector.match(/data-quick-label-(\w+)/)[1]];
let visible = false;
modal.classList = { contains: name => name === 'show' && visible };
const instance = { show() { visible = true; modal.handlers['shown.bs.modal'](); } };
const root = { dataset: { url: '/search/prezzi-rapidi/dati', labelUrl: '/labels/__CODE__' }, querySelector: selector => nodes[selector.match(/data-price-(\w+)/)[1]] };
const pending = [];
const context = {
  URLSearchParams, AbortController, console, setTimeout, clearTimeout,
  window: { bootstrap: { Modal: { getOrCreateInstance: () => instance } }, addEventListener() {} },
  document: {
    body: new Element(),
    querySelector: selector => selector === '[data-quick-prices]' ? root : submit,
    getElementById: name => ({ 'quick-price-query': input, quickLabelModal: modal, 'quick-label-form': form })[name] || new Element(),
    createElement: () => new Element(), addEventListener() {},
  },
  fetch: (url, options) => new Promise(resolve => pending.push({ url, options, resolve })),
};
vm.runInNewContext(fs.readFileSync('static/js/quick_prices.js', 'utf8'), context);
const tick = () => new Promise(resolve => setImmediate(resolve));
input.value = 'Vino';
nodes.form.handlers.submit({ preventDefault() {} });
pending[0].resolve({ ok: true, json: async () => ({ products: [{ code: 'A/24', name: 'Vino', price: '12', vat_price: null }], price_label: 'Prezzo', has_more: false }) });
await tick();
const print = nodes.results.children[0].children[2].children[0];
// Invoke the actual result button: catches an inaccessible showLabel declaration.
const opening = print.handlers.click();
assert.equal(visible, true);
assert.equal(submit.disabled, true);
assert.equal(pending[1].url, '/labels/A%2F24');
pending[1].resolve({ ok: true, json: async () => ({ label: { riga_1: 'Vino rosso', prezzo: '12.00' }, revision: 3, layout: 'catalogo', has_saved_label: true }) });
await opening;
await tick();
assert.equal(fields.riga_1.value, 'Vino rosso');
assert.equal(fields.prezzo.value, '12.00');
assert.equal(fields.layout.value, 'catalogo');
assert.equal(submit.disabled, false);
assert.equal(typeof form.onsubmit, 'function');
assert.equal(modalNodes.preview.children.length, 1);
assert.equal(modalNodes.preview.children[0].children[4].textContent, '\u20ac 12,00');
fields.prezzo.value = '1234.5';
form.handlers.input();
assert.equal(modalNodes.preview.children[0].children[4].textContent, '\u20ac 1.234,50');
fields.prezzo.value = '1.234,56';
form.handlers.input();
assert.equal(modalNodes.preview.children[0].children[4].textContent, '\u20ac 1.234,56');
const printing = form.onsubmit({ preventDefault() {} });
assert.equal(JSON.parse(pending[2].options.body).prezzo, '1234.56');
pending[2].resolve({ ok: true, json: async () => ({ revision: 4, job: 'test-only' }) });
await printing;
visible = false;
modal.handlers['hidden.bs.modal']();
assert.equal(form.onsubmit, null);
assert.equal(submit.disabled, true);
print.handlers.click();
pending[3].resolve({ ok: false, json: async () => ({ error: 'Scheda non disponibile' }) });
await tick();
assert.equal(visible, true);
assert.equal(modalNodes.status.textContent, 'Scheda non disponibile');
assert.equal(submit.disabled, true);
console.log('PASS label modal: result click, opening, fields, preview, submit state, cleanup, reopening and API error');
