// Runs input-bar.html's script against a tiny fake DOM and prints what each key sends.
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8').split('<script>')[1].split('</script>')[0];
const els = {}; const sent = [];
function el(tag) {
  return { tag, children: [], listeners: {}, classList: { s: new Set(),
      add(c) { this.s.add(c); }, remove(c) { this.s.delete(c); },
      contains(c) { return this.s.has(c); }, toggle(c, on) { on ? this.s.add(c) : this.s.delete(c); } },
    appendChild(c) { this.children.push(c); }, addEventListener(t, f) { this.listeners[t] = f; },
    focus() {}, set innerHTML(h) { for (const m of h.matchAll(/id="([^"]+)"/g)) els[m[1]] = el('x'); } };
}
const appCursor = process.argv[3] === 'app';
global.window = { term: { input: (d) => sent.push(d), modes: { applicationCursorKeysMode: appCursor }, focus() {} },
  addEventListener: (t, f) => f() };
global.document = { createElement: el, body: el('body'), getElementById: (id) => els[id] };
global.localStorage = { getItem() { return null; }, setItem() {} };
global.setTimeout = (f) => f();
new Function(src)();
const out = {};
for (const b of els['hag-keys'].children) { sent.length = 0; b.listeners.pointerdown({ preventDefault() {} }); out[b.textContent] = sent[0]; }
console.log(JSON.stringify(out));
