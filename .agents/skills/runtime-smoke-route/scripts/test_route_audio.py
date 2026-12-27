"""Check ownership, failure paths and optional Core Audio with a stream of PCM zeroes."""
from __future__ import annotations
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest import mock
import wave
import route_audio as a

def silent_child():
    import winsound
    stream=io.BytesIO()
    with wave.open(stream,"wb") as out:
        out.setparams((1,2,22050,0,"NONE","not compressed"))
        out.writeframes(bytes(2*22050*2))
    time.sleep(.16)
    winsound.PlaySound(stream.getvalue(),winsound.SND_MEMORY|winsound.SND_NODEFAULT)

def live_check():
    cmd=[sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--child"]
    with a.route_scope(Path(sys.executable)) as guard:
        child=a.launch_for_route(subprocess.Popen,cmd,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        out,err=child.communicate(timeout=10)
        print(json.dumps(dict(argv=cmd,exit_code=child.returncode,stdout=out.decode(),stderr=err.decode())))
        assert child.returncode==0 and child._route_audio is guard
    ev=guard.record
    assert ev["armed_before_launch"] and ev["registered"] and ev["render_devices"]>=1
    assert ev["pid"]==child.pid and ev["status"]=="verified" and not ev["errors"]
    assert not ev["endpoint_volume_changed"] and ev["sessions"]
    assert all(t["pid"]==child.pid and t["muted"] and t["checks"]>=2
               and t["restored_after_process_exit"] for t in ev["sessions"])

class TestAudio(unittest.TestCase):
    def test_already_closing(self):
        p=mock.Mock()
        p.poll.return_value=None
        p.wait.return_value=0
        a.stop_owned(p)
        p.terminate.assert_not_called()
    def test_verify_concurrent_exit(self):
        p=mock.Mock()
        p.poll.return_value=None
        p.wait.side_effect=[subprocess.TimeoutExpired("fixture",.9),0]
        p.terminate.side_effect=PermissionError("closing")
        a.stop_owned(p)
        self.assertEqual(p.wait.call_count,2)
    def test_failed_termination_stays_failure(self):
        p=mock.Mock()
        p.poll.return_value=None
        p.wait.side_effect=subprocess.TimeoutExpired("fixture",6)
        p.terminate.side_effect=PermissionError("denied")
        with self.assertRaises(RuntimeError):a.stop_owned(p)
    def test_identity(self):
        p=mock.Mock(pid=153);p.poll.return_value=None
        self.assertTrue(a.owns_session(p,0,153))
        self.assertFalse(a.owns_session(p,0,152))
        self.assertFalse(a.owns_session(p,0,0))
        self.assertFalse(a.owns_session(None,0,153))
        self.assertFalse(a.owns_session(p,13,152))
        with self.assertRaises(RuntimeError):a.owns_session(p,13,153)
        p.poll.return_value=0
        self.assertFalse(a.owns_session(p,0,153))
    def test_unarmed_launch_refused(self):
        starter=mock.Mock()
        with mock.patch.object(a,"render_managers",side_effect=RuntimeError("disabled test device")):
            with self.assertRaises(RuntimeError):a.Guard().launch(starter)
        starter.assert_not_called()
    def test_stop_route_uses_only_the_registered_handle(self):
        guard = mock.Mock()
        guard.owner.pid = 321
        self.assertFalse(a.stop_route_owner(321))
        with mock.patch.object(a, "stop_owned") as stop:
            token = a._scope.set(guard)
            try:
                self.assertFalse(a.stop_route_owner(322))
                stop.assert_not_called()
                self.assertTrue(a.stop_route_owner(321))
                stop.assert_called_once_with(guard.owner)
            finally:
                a._scope.reset(token)

    def test_unowned_attach(self):
        with mock.patch.object(a,"render_managers") as mgr:
            with a.route_scope(None) as g:self.assertIsNone(g)
            mgr.assert_not_called()
    def test_no_session_is_not_a_pass(self):
        self.assertEqual(a.Guard().finish()["status"],"no_session_observed")
    def test_preserve_pre_muted_and_unmuted(self):
        for initial in [True,False]:
            g=a.Guard();g.owner=mock.Mock(pid=18);g.owner.poll.return_value=0
            item=dict(initial=initial,muted=True)
            g.channels["fixture"]=(1,item)
            with mock.patch.object(a,"close"),mock.patch.object(a,"muted",side_effect=[True,initial]),mock.patch.object(a,"mute") as setter:
                g.restore()
                if initial:setter.assert_not_called()
                else:setter.assert_called_once_with(1,False)
                self.assertTrue(item["restored_after_process_exit"])
    def test_no_release_while_live(self):
        g=a.Guard();g.owner=mock.Mock();g.owner.poll.return_value=None
        with self.assertRaises(RuntimeError):g.finish()
        self.assertFalse(g.stop.is_set())
    def test_block_false_pass_on_restore_failure(self):
        g=a.Guard();g.owner=mock.Mock();g.owner.poll.return_value=0
        g.channels["s"]=(1,dict(initial=False,muted=True))
        with mock.patch.object(a,"close"),mock.patch.object(a,"muted",return_value=True),mock.patch.object(a,"mute",side_effect=RuntimeError("failed")):
            g.restore()
        with self.assertRaises(RuntimeError):g.finish()
    def test_in_session_error_stops_only_owner(self):
        g=a.Guard();g.owner=mock.Mock();g.owner.poll.return_value=None
        g.error("mock",RuntimeError("failure"))
        g.owner.kill.assert_called_once_with()
        with self.assertRaises(RuntimeError):g.check()

if __name__=="__main__":
    if sys.argv[1:]==["--child"]:silent_child()
    elif sys.argv[1:]==["--silent-check"]:live_check()
    else:unittest.main()
