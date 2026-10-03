'use strict';

const resolvedExports = [];
const missingExports = [];

function exportAddress(moduleName, name) {
  try {
    const address = Process.getModuleByName(moduleName).getExportByName(name);
    resolvedExports.push(moduleName + '!' + name);
    return address;
  } catch (_) {
    missingExports.push(moduleName + '!' + name);
    return null;
  }
}

function pointerText(value, wide) {
  if (value.isNull()) return null;
  try {
    if (value.compare(ptr('0x10000')) < 0) return '#ATOM:' + value.toUInt32();
    return wide ? value.readUtf16String() : value.readAnsiString();
  } catch (error) {
    return '<unreadable:' + error + '>';
  }
}

function rawCString(value, wide) {
  if (value.isNull() || value.compare(ptr('0x10000')) < 0) return null;
  const bytes = [];
  try {
    for (let index = 0; index < 1024; index += wide ? 2 : 1) {
      const first = value.add(index).readU8();
      const second = wide ? value.add(index + 1).readU8() : 0;
      if (first === 0 && second === 0) break;
      bytes.push(first);
      if (wide) bytes.push(second);
    }
  } catch (_) {}
  return bytes.map(function (item) { return ('0' + item.toString(16)).slice(-2); }).join('');
}

function rawBuffer(value, byteCount) {
  if (value.isNull() || byteCount <= 0) return null;
  const bytes = [];
  try {
    for (let index = 0; index < Math.min(byteCount, 4096); index++) bytes.push(value.add(index).readU8());
  } catch (_) {}
  return bytes.map(function (item) { return ('0' + item.toString(16)).slice(-2); }).join('');
}

function callerInfo(context, returnAddress) {
  const module = Process.findModuleByAddress(returnAddress);
  let backtrace = [];
  try {
    backtrace = Thread.backtrace(context, Backtracer.ACCURATE).slice(0, 8).map(function (address) {
      return DebugSymbol.fromAddress(address).toString();
    });
  } catch (_) {}
  return {
    caller: returnAddress.toString(),
    caller_module: module ? module.name : null,
    caller_rva: module ? returnAddress.sub(module.base).toString() : null,
    backtrace: backtrace
  };
}

function emit(api, fields, context, returnAddress) {
  send(Object.assign({ api: api, pid: Process.id, tid: Process.getCurrentThreadId() }, fields, callerInfo(context, returnAddress)));
}

function hookSimple(moduleName, name, onEnter) {
  const address = exportAddress(moduleName, name);
  if (!address) return;
  Interceptor.attach(address, {
    onEnter(args) {
      try { onEnter.call(this, args); } catch (error) { send({ api: name, error: String(error) }); }
    }
  });
}

['A', 'W'].forEach(function (suffix) {
  const wide = suffix === 'W';
  hookSimple('user32.dll', 'SetDlgItemText' + suffix, function (args) {
    emit('SetDlgItemText' + suffix, {
      dialog: args[0].toString(), control_id: args[1].toInt32(),
      text: pointerText(args[2], wide), text_raw_hex: rawCString(args[2], wide)
    }, this.context, this.returnAddress);
  });

  ['AppendMenu', 'InsertMenu', 'ModifyMenu'].forEach(function (base) {
    hookSimple('user32.dll', base + suffix, function (args) {
      const flagIndex = base === 'AppendMenu' ? 1 : 2;
      const flags = args[flagIndex].toUInt32();
      // MF_BITMAP, MF_OWNERDRAW and MF_SEPARATOR do not carry caption strings.
      const hasText = (flags & (0x4 | 0x100 | 0x800)) === 0;
      emit(base + suffix, {
        menu: args[0].toString(), item: base === 'AppendMenu' ? null : args[1].toUInt32(),
        flags: flags, by_position: Boolean(flags & 0x400),
        command_or_submenu: args[flagIndex + 1].toString(),
        text: hasText ? pointerText(args[flagIndex + 2], wide) : null,
        text_raw_hex: hasText ? rawCString(args[flagIndex + 2], wide) : null
      }, this.context, this.returnAddress);
    });
  });

  ['InsertMenuItem', 'SetMenuItemInfo'].forEach(function (base) {
    hookSimple('user32.dll', base + suffix, function (args) {
      const info = args[3];
      if (info.isNull()) return;
      const size = info.readU32();
      if (size < 20) return;
      const mask = info.add(4).readU32();
      const type = (mask & (0x10 | 0x100)) ? info.add(8).readU32() : null;
      const textOffset = Process.pointerSize === 8 ? 56 : 36;
      const hasText = size >= textOffset + Process.pointerSize &&
        Boolean(mask & (0x10 | 0x40)) && !(type !== null && (type & (0x4 | 0x100 | 0x800)));
      const textPointer = hasText ? info.add(textOffset).readPointer() : ptr(0);
      emit(base + suffix, {
        menu: args[0].toString(), item: args[1].toUInt32(), by_position: !args[2].isNull(),
        mask: mask, item_type: type, state: (mask & 1) ? info.add(12).readU32() : null,
        command_id: (mask & 2) ? info.add(16).readU32() : null,
        text: hasText ? pointerText(textPointer, wide) : null,
        text_raw_hex: hasText ? rawCString(textPointer, wide) : null
      }, this.context, this.returnAddress);
    });
  });

  const menuAddress = exportAddress('user32.dll', 'LoadMenu' + suffix);
  if (menuAddress) {
    Interceptor.attach(menuAddress, {
      onEnter(args) {
        this.menuSource = { instance: args[0].toString(), resource: pointerText(args[1], wide) };
        this.menuCaller = this.returnAddress;
      },
      onLeave(retval) {
        emit('LoadMenu' + suffix, Object.assign({ menu: retval.toString() }, this.menuSource),
          this.context, this.menuCaller);
      }
    });
  }

  hookSimple('user32.dll', 'SetWindowText' + suffix, function (args) {
    emit('SetWindowText' + suffix, {
      hwnd: args[0].toString(), text: pointerText(args[1], wide), text_raw_hex: rawCString(args[1], wide)
    }, this.context, this.returnAddress);
  });
  hookSimple('user32.dll', 'MessageBox' + suffix, function (args) {
    emit('MessageBox' + suffix, {
      hwnd: args[0].toString(), text: pointerText(args[1], wide), text_raw_hex: rawCString(args[1], wide),
      caption: pointerText(args[2], wide), caption_raw_hex: rawCString(args[2], wide), flags: args[3].toUInt32()
    }, this.context, this.returnAddress);
  });

  const createAddress = exportAddress('user32.dll', 'CreateWindowEx' + suffix);
  if (createAddress) {
    Interceptor.attach(createAddress, {
      onEnter(args) {
        this.record = {
          ex_style: args[0].toUInt32(), class_name: pointerText(args[1], wide),
          class_name_raw_hex: rawCString(args[1], wide), window_name: pointerText(args[2], wide),
          window_name_raw_hex: rawCString(args[2], wide), style: args[3].toUInt32(),
          parent: args[8].toString(), menu_or_control: args[9].toString(), instance: args[10].toString()
        };
        this.returnAddressSaved = this.returnAddress;
        this.contextSaved = Object.assign({}, this.context);
      },
      onLeave(retval) {
        emit('CreateWindowEx' + suffix, Object.assign({ hwnd: retval.toString() }, this.record), this.context, this.returnAddressSaved);
      }
    });
  }

  const loadAddress = exportAddress('user32.dll', 'LoadString' + suffix);
  if (loadAddress) {
    Interceptor.attach(loadAddress, {
      onEnter(args) {
        this.instance = args[0]; this.id = args[1].toUInt32(); this.buffer = args[2]; this.maximum = args[3].toInt32(); this.returnAddressSaved = this.returnAddress;
      },
      onLeave(retval) {
        const count = retval.toInt32();
        let text = null;
        let buffer = this.buffer;
        let raw = null;
        try {
          // LoadStringW(cchBufferMax=0) returns a pointer through lpBuffer.
          if (wide && this.maximum === 0 && count > 0) buffer = buffer.readPointer();
          if (count > 0) text = wide ? buffer.readUtf16String(count) : buffer.readAnsiString(count);
          raw = rawBuffer(buffer, count * (wide ? 2 : 1));
        } catch (_) {}
        emit('LoadString' + suffix, {
          instance: this.instance.toString(), resource_id: this.id, count: count, maximum: this.maximum, text: text,
          text_raw_hex: raw
        }, this.context, this.returnAddressSaved);
      }
    });
  }
});

send({ ready: true, pid: Process.id, hooks: 'Win32 UI', resolved_exports: resolvedExports, missing_exports: missingExports });
