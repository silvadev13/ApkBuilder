// Run with: node --test tests/ton-payloads.test.js
// The expected BOCs were produced with tonsdk and their cell hashes confirmed with
// pytoniq-core, so they check the encoder against an independent TON library.
const test = require('node:test');
const assert = require('node:assert/strict');
const P = require('../BorderP45/public/ton-payloads.js');

const RAW = '0:551e43e1909bf18ead9b0ee9f7fa3bb471034ea47631564582c180320a5a210b';
const FRIENDLY_NON_BOUNCEABLE = 'UQBVHkPhkJvxjq2bDun3-ju0cQNOpHYxVkWCwYAyClohC9Bn';
const FRIENDLY_BOUNCEABLE = 'EQBVHkPhkJvxjq2bDun3-ju0cQNOpHYxVkWCwYAyClohC42i';
const OTHER = 'EQCD39VS5jcptHL8vMjEXrzGaRcCVYto7HUn4bpAOg8xqB2N';

test('raw and friendly forms of an address agree', () => {
  const raw = P.parseAddress(RAW);
  const friendly = P.parseAddress(FRIENDLY_NON_BOUNCEABLE);
  assert.deepEqual(Buffer.from(raw.hash), Buffer.from(friendly.hash));
  assert.equal(friendly.bounceable, false);
  assert.equal(P.parseAddress(FRIENDLY_BOUNCEABLE).bounceable, true);
  assert.equal(P.toFriendly(raw, { bounceable: false }), FRIENDLY_NON_BOUNCEABLE);
  assert.equal(P.toFriendly(raw, { bounceable: true }), FRIENDLY_BOUNCEABLE);
});

test('a mistyped address is rejected', () => {
  assert.throws(() => P.parseAddress(OTHER.slice(0, -1) + 'M'), /checksum/);
  assert.throws(() => P.parseAddress('not an address'), /Invalid TON address/);
  assert.throws(() => P.parseAddress('5:' + '0'.repeat(64)), /workchain/);
});

test('amounts convert without floating point error', () => {
  assert.equal(P.tonToNano('1.5'), 1500000000n);
  assert.equal(P.tonToNano('0.000000001'), 1n);
  assert.equal(P.decimalToUnits('0.1', 6), 100000n);
  assert.throws(() => P.tonToNano('0'), /greater than zero/);
  assert.throws(() => P.tonToNano('-1'), /plain decimal/);
  assert.throws(() => P.tonToNano('1e3'), /plain decimal/);
  assert.throws(() => P.tonToNano('1.0000000001'), /9 decimal/);
});

test('comment payload matches the reference encoding', () => {
  assert.equal(P.commentPayload('Hello, Tonkeeper! \u2713'), 'te6ccgEBAQEAGwAAMgAAAABIZWxsbywgVG9ua2VlcGVyISDinJM=');
  assert.doesNotThrow(() => P.commentPayload('a'.repeat(P.MAX_COMMENT_BYTES)));
  assert.throws(() => P.commentPayload('a'.repeat(P.MAX_COMMENT_BYTES + 1)), /too long/);
});

test('jetton transfer body matches the reference encoding', () => {
  const sender = P.parseAddress(RAW);
  const dest = P.parseAddress(OTHER);
  assert.equal(
    P.jettonTransferBody({ queryId: 1700000000123n, amount: 123456789012n, destination: dest, responseDestination: sender, forwardTon: 1n, comment: 'thanks' }),
    'te6ccgEBAgEAZQABrA+KfqUAAAGLz+Voe1HL6ZGhSAEHv6qlzG5TaOX5eZGIvXmM0i4EqxbR2OpPw3SAdB5jUQAVR5D4ZCb8Y6tmw7p9/o7tHEDTqR2MVZFgsGAMgpaIQsIDAQAUAAAAAHRoYW5rcw=='
  );
  assert.equal(
    P.jettonTransferBody({ queryId: 7n, amount: 5n, destination: dest, responseDestination: sender, forwardTon: 0n }),
    'te6ccgEBAQEAUwAAog+KfqUAAAAAAAAABxBYAQe/qqXMblNo5fl5kYi9eYzSLgSrFtHY6k/DdIB0HmNRABVHkPhkJvxjq2bDun3+ju0cQNOpHYxVkWCwYAyClohCwA=='
  );
});
