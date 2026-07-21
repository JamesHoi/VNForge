'use strict';

function exportAddress(moduleName, name) {
  try {
    return Process.getModuleByName(moduleName).getExportByName(name);
  } catch (_) {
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
    for (let index = 0; index < byteCount; index++) bytes.push(value.add(index).readU8());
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
        this.id = args[1].toUInt32(); this.buffer = args[2]; this.maximum = args[3].toInt32(); this.returnAddressSaved = this.returnAddress;
      },
      onLeave(retval) {
        const count = retval.toInt32();
        let text = null;
        try {
          if (count > 0) text = wide ? this.buffer.readUtf16String(count) : this.buffer.readAnsiString(count);
        } catch (_) {}
        emit('LoadString' + suffix, {
          resource_id: this.id, count: count, maximum: this.maximum, text: text,
          text_raw_hex: rawBuffer(this.buffer, count * (wide ? 2 : 1))
        }, this.context, this.returnAddressSaved);
      }
    });
  }
});

send({ ready: true, pid: Process.id, hooks: 'Win32 UI' });
