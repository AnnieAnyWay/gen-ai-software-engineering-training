'use strict';

const crypto = require('crypto');

const ORDERS = [
  { id: 101, customer: 'alice', status: 'paid', total: 69.94 },
  { id: 102, customer: 'bob', status: 'pending', total: 189.0 },
  { id: 103, customer: 'carol', status: 'paid', total: 24.99 },
  { id: 104, customer: 'dave', status: 'cancelled', total: 59.9 },
];

function isAdmin(token) {
  const expected = process.env.ADMIN_TOKEN;
  if (typeof expected !== 'string' || expected.length === 0) return false;
  if (typeof token !== 'string') return false;
  const a = crypto.createHash('sha256').update(token).digest();
  const b = crypto.createHash('sha256').update(expected).digest();
  return crypto.timingSafeEqual(a, b);
}

const FILTER_PATTERN = /^\s*(status|customer)\s*==\s*'([^']*)'\s*$/;

/**
 * Filter orders with a simple expression, e.g. "status == 'paid'".
 * Only `<field> == '<value>'` is supported, where field is status or customer.
 * Any other input throws, and the server maps the error to HTTP 400.
 */
function filterOrders(expression) {
  if (!expression) return ORDERS;
  const match = FILTER_PATTERN.exec(String(expression));
  if (!match) throw new Error('Invalid filter');
  const [, field, value] = match;
  return ORDERS.filter((o) => o[field] === value);
}

module.exports = { ORDERS, isAdmin, filterOrders };
