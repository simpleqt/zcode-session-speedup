// Synthetic views only. No installed application, credentials or live service.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
const timers = new Set();
let seen = false;
const ctx = vm.createContext({
  yc: topic => topic.split('/')[1],
  setTimeout(fn, ms) {
    assert.equal(ms, 600000);
    timers.add(fn);
    return fn;
  },
  clearTimeout: fn => timers.delete(fn),
  Q: {
    useState: () => [seen, value => { seen = value; }],
    useLayoutEffect: fn => fn(),
  },
});
vm.runInContext(source('cache.js') + '\n' + source('lazy.js'), ctx);
const layer = { remoteView: true };
function retain(id, overrides = {}, rows = 1) {
  const snapshot = { sessionId: id, logEpoch: 'a', seq: 10, rows: {window: {length: rows}} };
  ctx.retainZView(layer, 'c/' + id, {
    getState: () => ({ status: 'live', projectionReady: true, snapshot, ...overrides }),
    subscriptionHasAppliedBase: true,
  });
  return snapshot;
}
const take = id => ctx.clearZView(layer, 'c/' + id);
const base = retain('first');
assert.equal(ctx.clearZView({remoteView:true}, 'c/first'), undefined);
assert.equal(take('first'), base);
assert.equal(take('first'), undefined);
for (const invalid of [{status:'failed'}, {optimisticCommands:[1]}, {projectionReady:false}]) {
  retain('invalid', invalid);
  assert.equal(take('invalid'), undefined);
}
retain('large', {}, 18001);
assert.equal(take('large'), undefined);
for (let i=0; i<49; i++) retain(String(i));
assert.equal(timers.size, 48);
assert.equal(take('0'), undefined);
ctx.clearZView(layer);
assert.equal(timers.size, 0);
for (let i=0; i<3; i++) retain(String(i), {}, 15000);
assert.equal(timers.size, 2);
for (const fn of timers) fn();
assert.equal(take('1'), undefined);
assert.equal(take('2'), undefined);
for (let i=0; i<33; i++) {
  assert.equal(ctx.ZDeferredChildView({visible:false,children:'view'}),null);
}
assert.equal(ctx.ZDeferredChildView({visible:true,children:'view'}),'view');
assert.equal(ctx.ZDeferredChildView({visible:false,children:'view'}),'view');
console.log('PASS: cache bounds, scope, expiry, invalid state and lazy view');
