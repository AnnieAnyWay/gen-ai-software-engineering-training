#!/usr/bin/env node
'use strict';
// Usage: node src/cli.js <productId>:<qty> [...] [--coupon CODE]
const { calculateTotal } = require('./pricing');

const args = process.argv.slice(2);
const ci = args.indexOf('--coupon');
const coupon = ci >= 0 ? args[ci + 1] : undefined;
const items = args
  .filter((a, i) => a.includes(":") && (ci < 0 || i !== ci + 1))
  .map((a) => { const [productId, quantity] = a.split(':'); return { productId: Number(productId), quantity: Number(quantity) }; });
console.log(JSON.stringify(calculateTotal(items, coupon), null, 2));
