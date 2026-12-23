'use strict';

const { findProduct } = require('./catalog');

const BULK_THRESHOLD = 10; // 10 or more units of one product => bulk discount
const BULK_DISCOUNT_PERCENT = 5;
const COUPONS = { SAVE10: 10, WELCOME5: 5 };

/** Round a money amount to 2 decimal places (cents). */
function roundMoney(value) {
  return Math.round((value + Number.EPSILON) * 100) / 100;
}

function lineTotal(item) {
  const product = findProduct(item.productId);
  if (!product) throw new Error(`Unknown product: ${item.productId}`);
  const qty = Number(item.quantity);
  let total = product.price * qty;
  if (qty >= BULK_THRESHOLD) {
    total -= (total * BULK_DISCOUNT_PERCENT) / 100;
  }
  return total;
}

/**
 * Calculate cart totals.
 * @param {{productId:number, quantity:number}[]} items
 * @param {string} [coupon]
 */
function calculateTotal(items, coupon) {
  const subtotal = items.reduce((sum, item) => sum + lineTotal(item), 0);
  const percent = COUPONS[coupon] || 0;
  const discount = (subtotal * percent) / 100;
  return {
    subtotal: roundMoney(subtotal),
    discount: roundMoney(discount),
    total: roundMoney(subtotal - discount),
  };
}

module.exports = { calculateTotal, roundMoney, lineTotal, BULK_THRESHOLD };
