'use strict';

// Self-authored memory fixtures; no native processes, modules, or Frida session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, 'windows_ui_trace.js'), 'utf8');

for (const pointerSize of [4, 8]) {
  const bytes = Buffer.alloc(4096);
  const base = 0x10000;
  const hooks = new Map();
  const messages = [];
  class Pointer {
    constructor(value) { this.value = Number(value); }
    isNull() { return this.value === 0; }
    compare(other) { return Math.sign(this.value - other.value); }
    toUInt32() { return this.value >>> 0; }
    toInt32() { return this.value | 0; }
    toString() { return '0x' + this.value.toString(16); }
    add(offset) { return new Pointer(this.value + offset); }
    sub(other) { return new Pointer(this.value - other.value); }
    readU8() { return bytes.readUInt8(this.value - base); }
    readU32() { return bytes.readUInt32LE(this.value - base); }
    readPointer() {
      return new Pointer(pointerSize === 8 ? bytes.readBigUInt64LE(this.value - base) : this.readU32());
    }
    readUtf16String(count) {
      const start = this.value - base;
      if (count === undefined) {
        count = 0;
        while (bytes.readUInt16LE(start + count * 2)) count++;
      }
      return bytes.subarray(start, start + count * 2).toString('utf16le');
    }
    readAnsiString(count) {
      const start = this.value - base;
      const end = count === undefined ? bytes.indexOf(0, start) : start + count;
      return bytes.subarray(start, end).toString('latin1');
    }
  }
  const ptr = value => new Pointer(value);
  const writePointer = (offset, value) => pointerSize === 8
    ? bytes.writeBigUInt64LE(BigInt(value), offset) : bytes.writeUInt32LE(value, offset);
  const context = {
    ptr, send: value => messages.push(value),
    Process: {
      pointerSize, id: 7, getCurrentThreadId: () => 8,
      getModuleByName: () => ({ getExportByName: name => name }),
      findModuleByAddress: () => ({ name: 'fixture.exe', base: ptr(base) })
    },
    Interceptor: { attach: (name, callback) => hooks.set(name, callback) },
    Thread: { backtrace: () => [] }, Backtracer: { ACCURATE: 1 }, DebugSymbol: {}
  };
  vm.runInNewContext(source, context, { filename: 'windows_ui_trace.js' });
  assert.equal(messages[0].ready, true);
  function enter(name, args) {
    const state = { context: {}, returnAddress: ptr(base + 12) };
    hooks.get(name).onEnter.call(state, args.map(ptr));
    return state;
  }

  const textOffset = pointerSize === 8 ? 56 : 36;
  bytes.writeUInt32LE(pointerSize === 8 ? 80 : 48, 0);
  bytes.writeUInt32LE(0x43, 4); // MIIM_STRING | MIIM_STATE | MIIM_ID
  bytes.writeUInt32LE(0x800, 8); // Ignored: no MIIM_TYPE or MIIM_FTYPE.
  bytes.writeUInt32LE(8, 12);
  bytes.writeUInt32LE(0x10001, 16);
  writePointer(textOffset, base + 128);
  Buffer.from('開\tCtrl+O\0', 'utf16le').copy(bytes, 128);
  for (const api of ['InsertMenuItemW', 'SetMenuItemInfoW']) {
    enter(api, [50, 2, 1, base]);
    const record = messages.at(-1);
    assert.equal(record.text, '開\tCtrl+O');
    assert.equal(record.command_id, 0x10001);
    assert.equal(record.state, 8);
    assert.equal(record.item_type, null);
    assert.equal(record.by_position, true);
    assert.equal(record.caller_rva, '0xc');
  }
  bytes.writeUInt32LE(0x13, 4); // MIIM_TYPE with owner-drawn item data.
  bytes.writeUInt32LE(0x100, 8);
  writePointer(textOffset, 0xDEAD0000); // Must never dereference as a caption.
  enter('InsertMenuItemW', [50, 2, 0, base]);
  assert.equal(messages.at(-1).text, null);
  assert.equal(messages.at(-1).text_raw_hex, null);
  bytes.writeUInt32LE(20, 0); // Short structure must not read dwTypeData.
  bytes.writeUInt32LE(0x40, 4);
  enter('SetMenuItemInfoW', [50, 2, 0, base]);
  assert.equal(messages.at(-1).text, null);

  const counted = Buffer.from('A中B', 'utf16le');
  counted.copy(bytes, 512);
  bytes.writeUInt16LE(0xFFFF, 518); // Deliberately not NUL-terminated.
  writePointer(256, base + 512);
  const state = enter('LoadStringW', [1, 123, base + 256, 0]);
  hooks.get('LoadStringW').onLeave.call(state, ptr(3));
  assert.equal(messages.at(-1).text, 'A中B');
  assert.equal(messages.at(-1).text_raw_hex, counted.toString('hex'));
  assert.equal(messages.at(-1).resource_id, 123);
  const failed = enter('LoadStringW', [1, 123, 0xDEAD0000, 0]);
  hooks.get('LoadStringW').onLeave.call(failed, ptr(0));
  assert.equal(messages.at(-1).text, null);
  assert.equal(messages.at(-1).text_raw_hex, null);

  enter('AppendMenuW', [50, 0x10, 88, base + 128]);
  assert.equal(messages.at(-1).text, '開\tCtrl+O');
  assert.equal(messages.at(-1).command_or_submenu, '0x58');
  for (const flag of [0x4, 0x100, 0x800]) {
    enter('ModifyMenuW', [50, 2, flag, 88, 0xDEAD0000]);
    assert.equal(messages.at(-1).text, null);
  }
  assert.equal(messages.some(message => message.error), false);
  console.log(`UI trace ${pointerSize * 8}-bit fixtures passed`);
}
