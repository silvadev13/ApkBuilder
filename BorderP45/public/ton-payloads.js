/*
 * Helpers that build the messages BorderP45 asks a TON Connect wallet
 * (Tonkeeper and others) to sign: address parsing, amount conversion, a text
 * comment payload and a TEP-74 jetton transfer body. No dependencies; it runs
 * in the browser (window.TonPayloads) and in Node (module.exports).
 */
(function (root) {
  'use strict';

  const MAX_CELL_BITS = 1023;
  // 1023 bits minus the 32-bit comment opcode, in whole bytes.
  const MAX_COMMENT_BYTES = 123;

  function crc16(bytes) {
    let crc = 0;
    for (const b of bytes) {
      crc ^= b << 8;
      for (let i = 0; i < 8; i++) {
        crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
      }
    }
    return crc;
  }

  function hexToBytes(hex) {
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
    return out;
  }

  function bytesToBase64(bytes) {
    let s = '';
    for (const b of bytes) s += String.fromCharCode(b);
    return btoa(s);
  }

  function utf8(text) {
    return new TextEncoder().encode(text);
  }

  /** Parse a raw ("0:abc…") or user-friendly (base64 / base64url) address. */
  function parseAddress(input) {
    const s = String(input || '').trim();
    const raw = /^(-?\d+):([0-9a-fA-F]{64})$/.exec(s);
    if (raw) {
      const wc = parseInt(raw[1], 10);
      if (wc !== 0 && wc !== -1) throw new Error('Unsupported workchain in address');
      return { workchain: wc, hash: hexToBytes(raw[2]) };
    }
    if (!/^[A-Za-z0-9_\-+/]{48}$/.test(s)) throw new Error('Invalid TON address');
    const bin = atob(s.replace(/-/g, '+').replace(/_/g, '/'));
    const bytes = new Uint8Array(36);
    for (let i = 0; i < 36; i++) bytes[i] = bin.charCodeAt(i);
    const checksum = (bytes[34] << 8) | bytes[35];
    if (crc16(bytes.subarray(0, 34)) !== checksum) throw new Error('Invalid TON address checksum');
    const tag = bytes[0] & 0x7f;
    if (tag !== 0x11 && tag !== 0x51) throw new Error('Invalid TON address flags');
    const wc = bytes[1] > 127 ? bytes[1] - 256 : bytes[1];
    if (wc !== 0 && wc !== -1) throw new Error('Unsupported workchain in address');
    return {
      workchain: wc,
      hash: bytes.slice(2, 34),
      bounceable: tag === 0x11,
      testOnly: (bytes[0] & 0x80) !== 0
    };
  }

  /** User-friendly base64url form of a parsed address. */
  function toFriendly(addr, opts) {
    const o = opts || {};
    const bytes = new Uint8Array(36);
    bytes[0] = (o.bounceable === false ? 0x51 : 0x11) | (o.testOnly ? 0x80 : 0);
    bytes[1] = addr.workchain & 0xff;
    bytes.set(addr.hash, 2);
    const crc = crc16(bytes.subarray(0, 34));
    bytes[34] = crc >> 8;
    bytes[35] = crc & 0xff;
    return bytesToBase64(bytes).replace(/\+/g, '-').replace(/\//g, '_');
  }

  /** "1.25" with 9 decimals -> 1250000000n. Rejects zero, signs, exponents. */
  function decimalToUnits(value, decimals) {
    const s = String(value).trim();
    const m = /^(\d+)(?:\.(\d+))?$/.exec(s);
    if (!m) throw new Error('Enter a plain decimal amount, for example 1.5');
    const frac = m[2] || '';
    if (frac.length > decimals) throw new Error('At most ' + decimals + ' decimal places are allowed');
    const units = BigInt(m[1] + frac.padEnd(decimals, '0'));
    if (units <= 0n) throw new Error('Amount must be greater than zero');
    return units;
  }

  function tonToNano(value) {
    return decimalToUnits(value, 9);
  }

  class Cell {
    constructor() {
      this.bits = [];
      this.refs = [];
    }
    uint(value, width) {
      const v = BigInt(value);
      if (v < 0n || v >= 1n << BigInt(width)) throw new Error('Value does not fit in ' + width + ' bits');
      for (let i = width - 1; i >= 0; i--) this.bits.push(Number((v >> BigInt(i)) & 1n));
      return this.check();
    }
    coins(value) {
      const v = BigInt(value);
      if (v === 0n) return this.uint(0, 4);
      let len = 0;
      while (v >> BigInt(len * 8) > 0n) len++;
      if (len > 15) throw new Error('Amount is too large');
      return this.uint(len, 4).uint(v, len * 8);
    }
    bytes(bytes) {
      for (const b of bytes) this.uint(b, 8);
      return this;
    }
    address(addr) {
      return this.uint(2, 2).uint(0, 1).uint(addr.workchain & 0xff, 8).bytes(addr.hash);
    }
    ref(cell) {
      if (this.refs.length >= 4) throw new Error('Too many cell references');
      this.refs.push(cell);
      return this;
    }
    check() {
      if (this.bits.length > MAX_CELL_BITS) throw new Error('Cell is too large');
      return this;
    }
  }

  /** Serialize a cell tree to a BOC (no index, no CRC). Parents come before children. */
  function toBoc(rootCell) {
    const cells = [];
    (function walk(c) {
      c.index = cells.length;
      cells.push(c);
      c.refs.forEach(walk);
    })(rootCell);
    if (cells.length > 255) throw new Error('Too many cells');

    const body = [];
    for (const c of cells) {
      const len = c.bits.length;
      body.push(c.refs.length, Math.ceil(len / 8) + Math.floor(len / 8));
      const bits = c.bits.slice();
      if (len % 8 !== 0) {
        bits.push(1);
        while (bits.length % 8 !== 0) bits.push(0);
      }
      for (let i = 0; i < bits.length; i += 8) {
        let byte = 0;
        for (let j = 0; j < 8; j++) byte = (byte << 1) | bits[i + j];
        body.push(byte);
      }
      for (const r of c.refs) body.push(r.index);
    }
    const offBytes = body.length > 255 ? 2 : 1;
    const size = offBytes === 1 ? [body.length] : [body.length >> 8, body.length & 0xff];
    const out = [0xb5, 0xee, 0x9c, 0x72, 0x01, offBytes, cells.length, 1, 0, ...size, 0, ...body];
    return bytesToBase64(Uint8Array.from(out));
  }

  function commentCell(text) {
    const data = utf8(text);
    if (data.length > MAX_COMMENT_BYTES) {
      throw new Error('Comment is too long (max ' + MAX_COMMENT_BYTES + ' bytes)');
    }
    return new Cell().uint(0, 32).bytes(data);
  }

  /** Base64 BOC of a plain text comment, for a TON Connect message payload. */
  function commentPayload(text) {
    return toBoc(commentCell(text));
  }

  /**
   * Base64 BOC of a TEP-74 jetton `transfer` body.
   * amount and forwardTon are bigint; destination / responseDestination are parsed addresses.
   */
  function jettonTransferBody(p) {
    const c = new Cell()
      .uint(0x0f8a7ea5, 32)
      .uint(p.queryId === undefined ? 0 : p.queryId, 64)
      .coins(p.amount)
      .address(p.destination)
      .address(p.responseDestination)
      .uint(0, 1)
      .coins(p.forwardTon || 0n);
    if (p.comment) c.uint(1, 1).ref(commentCell(p.comment));
    else c.uint(0, 1);
    return toBoc(c);
  }

  const api = {
    parseAddress,
    toFriendly,
    decimalToUnits,
    tonToNano,
    commentPayload,
    jettonTransferBody,
    MAX_COMMENT_BYTES
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TonPayloads = api;
})(typeof window !== 'undefined' ? window : globalThis);
