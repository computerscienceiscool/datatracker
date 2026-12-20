/* Exercise the actual timeline resize callback before and after initialization. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../ietf/static/js/document_timeline.js'), 'utf8');
function harness() {
    let resize, receive, updates = 0, chartExists = false;
    const window = {};
    const chart = { get length() { return chartExists ? 1 : 0; }, remove() { return this; } };
    const container = { width() { return 800; }, append() { return this; } };
    const context = {
        window,
        $: target => target === window ? { on: events => { resize = events.resize; } } : target === '#doc-timeline svg' ? chart : container,
        d3: { json: () => ({ then: callback => { receive = callback; } }) },
    };
    vm.createContext(context);
    vm.runInContext(source, context);
    context.update_timeline = () => { updates++; };
    return { resize: () => resize(), empty: () => receive({ rev_history: [] }),
        initialize: () => { context.data = [{ name: 'example', published: new Date() }]; chartExists = true; },
        updates: () => updates };
}
test('resize before revision data arrives does not update an uninitialized chart', () => {
    const h = harness(); h.resize(); assert.equal(h.updates(), 0);
});
test('resize with an empty revision history does not update a missing chart', () => {
    const h = harness(); h.empty(); h.resize(); assert.equal(h.updates(), 0);
});
test('resize still updates an initialized chart', () => {
    const h = harness(); h.initialize(); h.resize(); assert.equal(h.updates(), 1);
});
