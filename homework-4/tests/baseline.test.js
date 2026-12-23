'use strict';
// Baseline tests shipped with the app (pre-pipeline). They intentionally do not
// cover the seeded defects described in context/bugs/001/bug-context.md.
const test = require('node:test');
const assert = require('node:assert/strict');
const { findProduct, PRODUCTS } = require('../src/catalog');
const { calculateTotal } = require('../src/pricing');
const { createServer } = require('../src/server');

test('findProduct returns product by id', () => {
  assert.equal(findProduct(2).name, 'Mouse');
  assert.equal(findProduct(999), null);
});

test('calculateTotal: unknown product throws', () => {
  assert.throws(() => calculateTotal([{ productId: 999, quantity: 1 }]), /Unknown product/);
});

test('calculateTotal: whole-number price without coupon', () => {
  const r = calculateTotal([{ productId: 3, quantity: 1 }]);
  assert.equal(r.total, 189);
  assert.equal(r.discount, 0);
});

test('catalog has products', () => {
  assert.ok(PRODUCTS.length > 0);
});

test('GET /health responds ok', async () => {
  const server = createServer().listen(0);
  try {
    const { port } = server.address();
    const res = await fetch(`http://127.0.0.1:${port}/health`);
    assert.equal(res.status, 200);
    assert.deepEqual(await res.json(), { status: 'ok' });
  } finally {
    server.close();
  }
});
