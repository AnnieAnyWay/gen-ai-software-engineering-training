'use strict';

/** In-memory product catalog. */
const PRODUCTS = [
  { id: 1, name: 'Keyboard', price: 49.99 },
  { id: 2, name: 'Mouse', price: 19.95 },
  { id: 3, name: 'Monitor', price: 189.0 },
  { id: 4, name: 'USB-C Hub', price: 34.5 },
  { id: 5, name: 'Webcam', price: 59.9 },
  { id: 6, name: 'Headset', price: 79.0 },
  { id: 7, name: 'Desk Lamp', price: 24.99 },
];

function findProduct(id) {
  return PRODUCTS.find((p) => p.id === Number(id)) || null;
}

/**
 * Returns one page of products. Pages are 1-based: page=1 is the first page.
 */
function paginate(list, page = 1, size = 3) {
  const p = Math.max(1, Math.floor(Number(page)) || 1);
  const s = Math.max(1, Math.floor(Number(size)) || 3);
  const start = (p - 1) * s;
  return {
    page: p,
    size: s,
    total: list.length,
    items: list.slice(start, start + s),
  };
}

module.exports = { PRODUCTS, findProduct, paginate };
