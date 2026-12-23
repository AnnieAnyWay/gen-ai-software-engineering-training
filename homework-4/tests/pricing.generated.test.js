'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { calculateTotal, roundMoney, lineTotal, BULK_THRESHOLD } = require('../src/pricing');

test('BUG-2: roundMoney rounds half-cent values up to cents', () => {
  assert.equal(roundMoney(1.005), 1.01);
  assert.equal(roundMoney(2.675), 2.68);
});

test('BUG-2: roundMoney keeps fractional cents instead of rounding to integer', () => {
  assert.equal(roundMoney(19.95), 19.95);
  assert.equal(roundMoney(49.99), 49.99);
  assert.equal(roundMoney(10.126), 10.13);
});

test('BUG-2: roundMoney handles whole numbers and zero', () => {
  assert.equal(roundMoney(189), 189);
  assert.equal(roundMoney(0), 0);
});

test('BUG-2: calculateTotal keeps cents for a single non-integer price', () => {
  const r = calculateTotal([{ productId: 1, quantity: 1 }]);
  assert.deepEqual(r, { subtotal: 49.99, discount: 0, total: 49.99 });
});

test('BUG-2: calculateTotal applies coupon with cent precision', () => {
  const r = calculateTotal([{ productId: 1, quantity: 1 }], 'SAVE10');
  assert.deepEqual(r, { subtotal: 49.99, discount: 5, total: 44.99 });
});

test('BUG-3: BULK_THRESHOLD is 10', () => {
  assert.equal(BULK_THRESHOLD, 10);
});

test('BUG-3: lineTotal quantity 9 has no bulk discount', () => {
  assert.equal(lineTotal({ productId: 3, quantity: 9 }), 189 * 9);
});

test('BUG-3: lineTotal quantity 10 (boundary) gets 5% bulk discount', () => {
  assert.equal(lineTotal({ productId: 3, quantity: 10 }), 189 * 10 * 0.95);
});

test('BUG-3: lineTotal quantity 11 gets 5% bulk discount', () => {
  assert.equal(lineTotal({ productId: 3, quantity: 11 }), 189 * 11 * 0.95);
});

test('BUG-3: calculateTotal quantity 10 applies discount end-to-end', () => {
  const r = calculateTotal([{ productId: 3, quantity: 10 }]);
  assert.deepEqual(r, { subtotal: 1795.5, discount: 0, total: 1795.5 });
});

test('BUG-3: lineTotal unknown product throws', () => {
  assert.throws(() => lineTotal({ productId: 999, quantity: 10 }), /Unknown product/);
});
