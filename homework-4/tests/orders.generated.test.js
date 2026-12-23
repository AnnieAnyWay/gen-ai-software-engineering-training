'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { ORDERS, isAdmin, filterOrders } = require('../src/orders');

function withToken(value, fn) {
  const prev = process.env.ADMIN_TOKEN;
  if (value === undefined) delete process.env.ADMIN_TOKEN;
  else process.env.ADMIN_TOKEN = value;
  try {
    return fn();
  } finally {
    if (prev === undefined) delete process.env.ADMIN_TOKEN;
    else process.env.ADMIN_TOKEN = prev;
  }
}

test('SEC-2: isAdmin accepts the token configured in env', () => {
  withToken('unit-test-token', () => {
    assert.equal(isAdmin('unit-test-token'), true);
  });
});

test('SEC-2: isAdmin rejects a wrong token', () => {
  withToken('unit-test-token', () => {
    assert.equal(isAdmin('unit-test-tokeN'), false);
    assert.equal(isAdmin('unit-test-token '), false);
    assert.equal(isAdmin(''), false);
  });
});

test('SEC-2: isAdmin rejects the old hardcoded token', () => {
  withToken('unit-test-token', () => {
    assert.equal(isAdmin('sup3r-s3cret-admin-token'), false);
  });
});

test('SEC-2: isAdmin rejects the old hardcoded token when env is unset', () => {
  withToken(undefined, () => {
    assert.equal(isAdmin('sup3r-s3cret-admin-token'), false);
  });
});

test('SEC-2: isAdmin denies everything when ADMIN_TOKEN is unset', () => {
  withToken(undefined, () => {
    assert.equal(isAdmin('anything'), false);
    assert.equal(isAdmin(undefined), false);
  });
});

test('SEC-2: isAdmin denies empty token when ADMIN_TOKEN is empty', () => {
  withToken('', () => {
    assert.equal(isAdmin(''), false);
  });
});

test('SEC-2: isAdmin rejects non-string tokens (loose-equality bypass)', () => {
  withToken('123', () => {
    assert.equal(isAdmin(123), false);
    assert.equal(isAdmin(undefined), false);
    assert.equal(isAdmin(null), false);
    assert.equal(isAdmin(['123']), false);
    assert.equal(isAdmin({}), false);
  });
});

test('SEC-1: filterOrders without expression returns all orders', () => {
  assert.equal(filterOrders(undefined), ORDERS);
  assert.equal(filterOrders(''), ORDERS);
});

test('SEC-1: filterOrders by status', () => {
  assert.deepEqual(filterOrders("status == 'paid'").map((o) => o.id), [101, 103]);
});

test('SEC-1: filterOrders by customer, tolerating whitespace', () => {
  assert.deepEqual(filterOrders("  customer=='bob'  ").map((o) => o.id), [102]);
});

test('SEC-1: filterOrders with no match returns empty list', () => {
  assert.deepEqual(filterOrders("status == 'nonexistent'"), []);
});

test('SEC-1: filterOrders rejects code-execution payloads', () => {
  const payloads = [
    'process.version',
    "process.exit(1)",
    "status == 'paid' || process.version",
    "constructor.constructor('return process')()",
    "status == 'paid'; process.exit(1)",
    "(() => 1)()",
  ];
  for (const p of payloads) {
    assert.throws(() => filterOrders(p), /Invalid filter/, p);
  }
});

test('SEC-1: filterOrders rejects unsupported fields and operators', () => {
  assert.throws(() => filterOrders("total == '69.94'"), /Invalid filter/);
  assert.throws(() => filterOrders("status != 'paid'"), /Invalid filter/);
  assert.throws(() => filterOrders('status == paid'), /Invalid filter/);
  assert.throws(() => filterOrders("status == 'paid' && customer == 'alice'"), /Invalid filter/);
});

test('SEC-1: filterOrders rejects quote-breakout injection in value', () => {
  assert.throws(() => filterOrders("status == 'x' || true || 'y'"), /Invalid filter/);
});

test('SEC-1: filterOrders coerces non-string input and rejects it', () => {
  assert.throws(() => filterOrders({ toString: () => 'process.version' }), /Invalid filter/);
  assert.throws(() => filterOrders(['a', 'b']), /Invalid filter/);
});
