'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { PRODUCTS, paginate } = require('../src/catalog');

const names = (r) => r.items.map((p) => p.name);

test('BUG-1: paginate page 1 returns the first items', () => {
  const r = paginate(PRODUCTS, 1, 3);
  assert.deepEqual(names(r), ['Keyboard', 'Mouse', 'Monitor']);
  assert.equal(r.page, 1);
  assert.equal(r.size, 3);
  assert.equal(r.total, 7);
});

test('BUG-1: paginate page 2 returns the next slice', () => {
  assert.deepEqual(names(paginate(PRODUCTS, 2, 3)), ['USB-C Hub', 'Webcam', 'Headset']);
});

test('BUG-1: paginate last partial page returns remaining item', () => {
  assert.deepEqual(names(paginate(PRODUCTS, 3, 3)), ['Desk Lamp']);
});

test('BUG-1: paginate page beyond the end is empty', () => {
  assert.deepEqual(paginate(PRODUCTS, 4, 3).items, []);
});

test('BUG-1: paginate defaults to page 1 size 3', () => {
  const r = paginate(PRODUCTS);
  assert.deepEqual(names(r), ['Keyboard', 'Mouse', 'Monitor']);
  assert.equal(r.page, 1);
});

test('BUG-1: paginate clamps page 0 and negative page to 1', () => {
  assert.equal(paginate(PRODUCTS, 0, 3).page, 1);
  assert.deepEqual(names(paginate(PRODUCTS, -5, 3)), ['Keyboard', 'Mouse', 'Monitor']);
});

test('BUG-1: paginate treats non-numeric page/size as defaults', () => {
  const r = paginate(PRODUCTS, 'abc', 'xyz');
  assert.equal(r.page, 1);
  assert.equal(r.size, 3);
  assert.equal(r.items.length, 3);
});

test('BUG-1: paginate floors fractional values and clamps size to >= 1', () => {
  const r = paginate(PRODUCTS, '2.9', '2.5');
  assert.equal(r.page, 2);
  assert.equal(r.size, 2);
  assert.deepEqual(names(r), ['Monitor', 'USB-C Hub']);
  assert.equal(paginate(PRODUCTS, 1, -4).size, 1);
});

test('BUG-1: paginate accepts numeric strings (query params)', () => {
  assert.deepEqual(names(paginate(PRODUCTS, '3', '3')), ['Desk Lamp']);
});
