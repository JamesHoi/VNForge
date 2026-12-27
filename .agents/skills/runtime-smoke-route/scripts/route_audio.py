"""Mute only single-process Core Audio sessions owned by this test launch.

No master volume, persistent game setting or attachment by executable name.
The CLI uses route_scope. Adapters can use Guard.launch/finish directly.
"""
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
import ctypes as c
import json
import subprocess
import sys
import threading
import time
import uuid
import comtypes as co
import pythoncom

P,I,U=c.c_void_p,c.c_int,c.c_ulong
_scope=ContextVar("route_audio_scope",default=None)
def guid(value):
    return (c.c_ubyte*16).from_buffer_copy(uuid.UUID(value).bytes_le)
def call(p,i,signature,*args):
    if not p or not p.value:raise ValueError("Missing COM interface")
    addr=c.cast(p,c.POINTER(c.POINTER(P)))[0][i]
    status=c.WINFUNCTYPE(c.c_long,P,*signature)(addr)(p,*args)
    if status<0:raise OSError(hex(status&0xffffffff))
    return status
def close(p):
    if p and p.value:
        c.WINFUNCTYPE(U,P)(c.cast(p,c.POINTER(c.POINTER(P)))[0][2])(p)
        p.value=None
def query(p,iid):
    out=P()
    call(p,0,(P,P),c.byref(guid(iid)),c.byref(out))
    return out

class SessionNotification(co.IUnknown):
    _iid_=co.GUID("{641DD20B-4D41-49CC-ABA3-174B9477BB08}")
    _methods_=[co.COMMETHOD([],c.c_long,"OnSessionCreated",(["in"],P,"NewSession"))]

class Listener(co.COMObject):
    _com_interfaces_=[SessionNotification]
    def OnSessionCreated(self,NewSession):
        try:self.guard.inspect(P(NewSession),"created")
        except Exception as exc:self.guard.error("OnSessionCreated",exc)
        return 0

def render_managers():
    """Open session managers for all active render devices present before launch."""
    en,devices=P(),P()
    result=[]
    try:
        status=c.windll.ole32.CoCreateInstance(c.byref(guid("BCDE0395-E52F-467C-8E3D-C4579291692E")),None,23,
            c.byref(guid("A95664D2-9614-4F35-A746-DE8DB63617E6")),c.byref(en))
        if status<0:raise OSError(hex(status&0xffffffff))
        call(en,3,(I,U,P),0,1,c.byref(devices)) # eRender, DEVICE_STATE_ACTIVE
        count=U()
        call(devices,3,(P,),c.byref(count))
        if not count.value:raise RuntimeError("Cannot arm mute without an active output device")
        for index in range(count.value):
            device,mgr=P(),P()
            try:
                call(devices,4,(U,P),index,c.byref(device))
                call(device,3,(P,U,P,P),c.byref(guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")),23,None,c.byref(mgr))
                result.append(mgr)
            finally:close(device)
        return result
    except BaseException:
        for m in result:close(m)
        raise
    finally:
        close(devices)
        close(en)

def muted(p):
    state=I()
    call(p,6,(P,),c.byref(state)) # ISimpleAudioVolume::GetMute
    return bool(state.value)
def mute(p,on):
    call(p,5,(I,P),int(on),None)
    if muted(p)!=on:raise RuntimeError("Application mute readback failed")

def owns_session(process,status,pid):
    if process is None or not pid or process.poll() is not None:return False
    if hasattr(type(process), "owns_pid"):
        if not process.owns_pid(pid):
            if pid in process.members():
                raise RuntimeError("Different executable attempted playback in the private test job")
            return False
    elif process.pid!=pid:return False
    if status!=0:raise RuntimeError("Refusing to mute a shared session")
    return True

class Guard:
    def __init__(self):
        self.stop=threading.Event()
        self.ready=threading.Event()
        self.owner=None
        self.channels={}
        self.lock=threading.RLock()
        self.record=dict(scope="single launched PID only",endpoint_volume_changed=False,registered=False,
                         sessions=[],errors=[],armed_before_launch=False,render_devices=0)
        self.worker=threading.Thread(target=self.watch,name="test-audio",daemon=True)
    def error(self,where,exc):
        self.record["errors"].append([where,repr(exc)])
        self.stop.set()
        if self.owner and self.owner.poll() is None:
            try:self.owner.kill()
            except OSError as failure:self.record["errors"].append(["stop owned process",repr(failure)])
    def inspect(self,ch,source):
        if self.stop.is_set():return
        with self.lock:
            if not self.owner or self.stop.is_set() or self.owner.poll() is not None:return
            info=query(ch,"BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
            try:
                pid=U()
                status=call(info,14,(P,),c.byref(pid)) # GetProcessId requires unambiguous S_OK
                if not owns_session(self.owner,status,pid.value):return
                s=P()
                call(info,13,(P,),c.byref(s)) # GetSessionInstanceIdentifier
                try:identity=c.wstring_at(s)
                finally:c.windll.ole32.CoTaskMemFree(s)
                if identity not in self.channels:
                    vol=query(info,"87CE5498-68D6-44E5-9215-6DA47EF883D8")
                    try:initial=muted(vol)
                    except BaseException:
                        close(vol)
                        raise
                    item=dict(pid=pid.value,source=source,initial=initial,muted=False,checks=0,
                              elapsed=round(time.perf_counter()-self.start,4))
                    self.channels[identity]=(vol,item)
                    self.record["sessions"].append(item)
                vol,item=self.channels[identity]
                if not muted(vol):mute(vol,True)
                item["muted"]=muted(vol)
                if not item["muted"]:raise RuntimeError("Per-session mute lost")
                item["checks"]+=1
            finally:close(info)
    def check(self):
        with self.lock:
            if self.record["errors"]:raise RuntimeError(str(self.record["errors"]))
            return bool(self.channels) and all(item["muted"] for vol,item in self.channels.values())
    def scan(self,mgr):
        collection=P()
        count=I()
        try:
            call(mgr,5,(P,),c.byref(collection))
            call(collection,3,(P,),c.byref(count)) # GetCount activates creation notifications
            for index in range(count.value):
                ch=P()
                try:
                    call(collection,4,(I,P),index,c.byref(ch))
                    self.inspect(ch,"enumerated")
                finally:close(ch)
        finally:close(collection)
    def restore(self):
        with self.lock:
            for vol,item in self.channels.values():
                try:
                    if self.owner.poll() is None:raise RuntimeError("Cannot restore while game is running")
                    if muted(vol)!=item["initial"]:mute(vol,item["initial"])
                    item["restored_after_process_exit"]=muted(vol)==item["initial"]
                    if not item["restored_after_process_exit"]:raise RuntimeError("Restore failed")
                except Exception as exc:
                    self.record["errors"].append(["restore",repr(exc)])
                finally:close(vol)
    def watch(self):
        managers=[]
        subscribed=[]
        initialized=False
        try:
            pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
            initialized=True
            managers=render_managers()
            self.record["render_devices"]=len(managers)
            listener=Listener()
            listener.guard=self
            cb=listener.QueryInterface(SessionNotification)
            for mgr in managers:
                call(mgr,6,(P,),c.cast(cb,P))
                subscribed.append(mgr)
                self.scan(mgr)
            self.record["registered"]=True
            self.ready.set()
            while not self.stop.wait(.10 if self.channels else .008):
                if self.owner:
                    if self.owner.poll() is not None:break
                    for mgr in managers:self.scan(mgr)
        except BaseException as exc:self.error("watch",exc)
        finally:
            self.stop.set()
            self.ready.set()
            for mgr in subscribed:
                try:call(mgr,7,(P,),c.cast(cb,P))
                except Exception as exc:self.record["errors"].append(["unsubscribe",repr(exc)])
            for mgr in managers:close(mgr)
            try:
                if self.owner and self.owner.poll() is None:self.owner.wait(timeout=5)
                self.restore()
            except Exception as exc:self.record["errors"].append(["cleanup",repr(exc)])
            if initialized:pythoncom.CoUninitialize()
    def arm(self):
        self.worker.start()
        if not self.ready.wait(5) or not self.record["registered"] or self.stop.is_set():
            self.stop.set()
            self.worker.join(6)
            raise RuntimeError("Test launch blocked. Cannot arm per-process mute "+repr(self.record))
    def launch(self,fn,*args,**kwargs):
        if self.owner is not None:raise RuntimeError("One process per guard")
        self.arm()
        try:
            with self.lock:
                if self.stop.is_set():raise RuntimeError("Audio guard stopped before launch")
                self.start=time.perf_counter()
                self.record["armed_before_launch"]=True
                self.owner=fn(*args,**kwargs)
                self.record["pid"]=self.owner.pid
                if hasattr(type(self.owner),"game_pids"):
                    self.record["scope"]="private test job, verified same-executable PIDs only"
                return self.owner
        except BaseException:
            self.finish()
            raise
    def finish(self):
        if self.owner is not None and self.owner.poll() is None:
            raise RuntimeError("Close only your test process and wait for it before releasing its mute")
        self.stop.set()
        if self.worker.ident is not None:self.worker.join(8)
        if self.worker.is_alive():raise RuntimeError("Audio monitor did not close")
        if self.record["errors"]:raise RuntimeError("Audio check failed "+repr(self.record))
        if self.owner is not None and hasattr(type(self.owner),"game_pids"):
            self.record["owned_pids"]=sorted(self.owner.seen)
            self.record["remaining_pids"]=list(self.owner.members())
            if self.record["remaining_pids"]:raise RuntimeError("Live process in game job")
        self.record["status"]="verified" if self.check() else "no_session_observed"
        return self.record

def launch_for_route(fn,*args,**kwargs):
    guard=_scope.get() or Guard()
    process=guard.launch(fn,*args,**kwargs)
    process._route_audio=guard
    return process

def stop_route_owner(pid):
    """Use the retained handle only. Never reopen a PID or close an attached window."""
    scope = _scope.get()
    process = scope.owner if scope is not None else None
    if process is None or pid <= 0:
        return False
    if pid != process.pid and not (hasattr(type(process),"owns_pid") and process.owns_pid(pid)):
        return False
    stop_owned(process)
    return True


def stop_owned(process):
    # Smoke and record may already have requested closure. A process handle
    # does not become signalled until outstanding I/O has finished.
    if process.poll() is not None:return
    try:
        process.wait(timeout=.9)
        return
    except subprocess.TimeoutExpired:
        pass
    try:process.terminate()
    except PermissionError:
        # Windows rejects a second termination while the first is pending.
        # Only a signalled process confirms this was the exit race.
        try:process.wait(timeout=6)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Cannot confirm termination of owned test process") from exc
    else:process.wait(timeout=6)

@contextmanager
def route_scope(exe,keep_open=False):
    """CLI lifetime. Attachment never changes the audio of an unowned process."""
    if exe is None:
        yield None
        return
    guard=Guard()
    token=_scope.set(guard)
    ok=False
    try:
        yield guard
        ok=True
    finally:
        _scope.reset(token)
        p=guard.owner
        if p is not None:
            try:
                if p.poll() is None:
                    if keep_open and ok:
                        print("Keeping mute active until the owned game exits.",flush=True)
                        try:p.wait()
                        except BaseException:
                            if p.poll() is None:p.kill()
                            p.wait(timeout=6)
                            raise
                    else:
                        stop_owned(p)
            finally:
                try:guard.finish()
                finally:
                    if hasattr(p,"close"):p.close()
                    print("test_audio "+json.dumps(guard.record,ensure_ascii=True),flush=True)
