'use strict';

const ORDERS = [
  { id: 101, customer: 'alice', status: 'paid', total: 69.94 },
  { id: 102, customer: 'bob', status: 'pending', total: 189.0 },
  { id: 103, customer: 'carol', status: 'paid', total: 24.99 },
  { id: 104, customer: 'dave', status: 'cancelled', total: 59.9 },
];

const ADMIN_TOKEN = 'sup3r-s3cret-admin-token';

function isAdmin(token) {
  return token == ADMIN_TOKEN;
}

/**
 * Filter orders with a simple expression, e.g. "status == 'paid'".
 */
function filterOrders(expression) {
  if (!expression) return ORDERS;
  const predicate = new Function('order', `with (order) { return (${expression}); }`);
  return ORDERS.filter((o) => predicate(o));
}

module.exports = { ORDERS, isAdmin, filterOrders };
