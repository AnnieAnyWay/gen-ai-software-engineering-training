'use strict';

const http = require('node:http');
const { PRODUCTS, paginate } = require('./catalog');
const { calculateTotal } = require('./pricing');
const { isAdmin, filterOrders } = require('./orders');

function send(res, status, body) {
  res.writeHead(status, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(body));
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let data = '';
    req.on('data', (c) => { data += c; });
    req.on('end', () => {
      try { resolve(data ? JSON.parse(data) : {}); } catch (e) { reject(e); }
    });
  });
}

async function handler(req, res) {
  const url = new URL(req.url, 'http://localhost');
  try {
    if (req.method === 'GET' && url.pathname === '/health') {
      return send(res, 200, { status: 'ok' });
    }
    if (req.method === 'GET' && url.pathname === '/products') {
      return send(res, 200, paginate(PRODUCTS, url.searchParams.get('page'), url.searchParams.get('size')));
    }
    if (req.method === 'POST' && url.pathname === '/cart/total') {
      const body = await readJson(req);
      return send(res, 200, calculateTotal(body.items || [], body.coupon));
    }
    if (req.method === 'GET' && url.pathname === '/admin/orders') {
      if (!isAdmin(req.headers['x-admin-token'])) return send(res, 401, { error: 'unauthorized' });
      return send(res, 200, filterOrders(url.searchParams.get('filter')));
    }
    return send(res, 404, { error: 'not found' });
  } catch (err) {
    return send(res, 400, { error: err.message });
  }
}

function createServer() {
  return http.createServer(handler);
}

if (require.main === module) {
  const port = Number(process.env.PORT) || 3000;
  createServer().listen(port, () => console.log(`Order service on http://localhost:${port}`));
}

module.exports = { createServer, handler };
