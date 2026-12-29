import tempfile
import time
import wave
from pathlib import Path
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from pocket import audio
from pocket import core as c


class Loop:
    def __init__(self):
        self.cts = True
        self.out_waiting = 0
        self.data = bytearray()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self.closed = True

    @property
    def in_waiting(self):
        return len(self.data)

    def write(self, chunk):
        self.data.extend(chunk)
        return len(chunk)

    def read(self, n):
        data = self.data[:n]
        del self.data[:n]
        return bytes(data)

    def reset_output_buffer(self):
        self.data.clear()

    def reset_input_buffer(self):
        self.data.clear()


class Protocols(TestCase):
    def test_roundtrip(self):
        for key in ["J3", "J2", "J5", "J6"]:
            model = c.ROUTES[key].models[0]
            args = c.defaults(key, model)
            s = c.serial_settings(key, "COM3", **args)
            p = c.basic(model, '10 PRINT "OK"\n20 END')
            device = Loop()
            notice = lambda *a: None
            with patch.object(c, "driver", return_value=lambda _, dev=device: dev):
                self.assertEqual(c.send(p, s, Event(), notice), p.size)
                self.assertEqual(device.data, b'10 PRINT "OK"\r\n20 END\r\n\x1a')
                self.assertEqual(c.receive(s, Event(), notice), p.wire[:-1])

    def test_profile(self):
        for key in c.CASIO:
            s = c.serial_settings(key, "COM3", **c.defaults(key, "VX-4"))
            with patch("serial.Serial") as port:
                c.casio_port(s)
                port.assert_called_once_with(
                    "COM3",
                    2400,
                    bytesize=8,
                    parity="E",
                    stopbits=1,
                    rtscts=False,
                    dsrdtr=False,
                    xonxoff=True,
                    timeout=0.1,
                    write_timeout=3,
                )
            self.assertEqual((s.char_delay, s.line_delay), (0.006, 0.18))
            with self.assertRaises(ValueError):
                c.serial_settings(key, "COM3", "VX-4", "9600", "8N1", 0, 0)

    def test_casio_eof(self):
        s = c.CasioSettings("COM3", 2400, 0, 0, idle_timeout=0.01)
        port = Loop()
        port.data.extend(b"1" * 5000)
        received = []
        with self.assertRaises(c.gt.TransferError):
            c.receive(s, Event(), lambda k, v: received.append(v), lambda s: port)
        self.assertEqual(received[-1], b"1" * 5000)
        with self.assertRaises(c.gt.Cancelled):
            event = Event()
            event.set()
            c.casio_send(c.basic("VX-4", "10 END"), s, event, lambda *a: None, lambda s: port)
        for text in ["10 END\n5 END", "abc", "10 TEST\x1aEND", '10 PRINT "été"']:
            with self.assertRaises(ValueError):
                c.basic("VX-4", text)

    def test_memory(self):
        p, hint = c.machine("PC-G850", Path("x.bin"), b"\xc9", "0100", "")
        self.assertIn("G0100", hint)
        self.assertIn("USER01FF", hint)
        with self.assertRaises(ValueError):
            c.machine("PC-G801", Path("x.bin"), b"x", "1900", "")
        c.machine("PC-G801", Path("x.bin"), b"x", "1900", "", True)
        with self.assertRaises(ValueError):
            c.machine("PC-E650", Path("x.bin"), b"x", "BD000", "")
        with self.assertRaises(ValueError):
            c.machine("VX-4", Path("x.bin"), b"x", "0100", "")
        for model in ["PC-E200", "PC-E220", "PC-G850"]:
            q, _ = c.machine(model, Path("x.ihx"), p.wire, "", "")
            self.assertEqual(q.wire, p.wire)
        p, _ = c.machine("PC-E500", Path("x.bin"), bytes(range(60)), "BD000", "")
        self.assertIn(b"CALL &BFA00", p.wire)
        self.assertTrue(p.wire.endswith(b"\r\n\x1a"))

    def test_audio_mock(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "out.wav"
            cmd = []

            def call(line):
                cmd.append(line)
                if line.startswith("save "):
                    with wave.open(line.split('"')[1], "wb") as w:
                        w.setparams((1, 2, 44100, 0, "NONE", ""))
                        w.writeframes(bytes(88200))
                if line.endswith(" position"):
                    return "1000"
                if line.endswith(" mode"):
                    return "stopped"

            e = Event()
            e.set()
            audio.record(target, e, lambda *_: None, call)
            self.assertEqual(audio.duration(target), 1)
            audio.play(target, Event(), lambda *_: None, call)
            self.assertTrue(cmd[-1].startswith("close "))


class UI(TestCase):
    def test_change_targets(self):
        from types import SimpleNamespace

        from pocket.gui import App

        usb = SimpleNamespace(device="COM3", vid=1027, description="FTDI")
        port = Loop()
        with (
            tempfile.TemporaryDirectory() as d,
            patch("pocket.gui.list_ports.comports", return_value=[usb]),
            patch("pocket.gui.mb.showerror", side_effect=AssertionError),
            patch("pocket.core.driver", return_value=lambda s: port),
        ):
            app = App(Path(d) / "settings.ini")
            app.withdraw()
            failures = []
            app.report_callback_exception = lambda t, v, tb: failures.append(v)

            def wait():
                limit = time.monotonic() + 4
                while app.busy and time.monotonic() < limit:
                    app.update()
                    time.sleep(0.01)
                self.assertFalse(app.busy)

            try:
                for key in ("J3", "J2", "J5", "J6"):
                    app.choose(key=key)
                    app.open_file(True)
                    expect = app.prepared().wire
                    app.connect()
                    self.assertIsNotNone(app.handle)
                    app.transmit()
                    wait()
                    self.assertEqual(port.data, expect)
                    app.choose(tab="receive", lang="en")
                    app.listen()
                    wait()
                    self.assertEqual(app.rx, expect[:-1])
                    self.assertTrue(app.rx_complete)
                    app.rx_pending = False
                    app.connect()
                    self.assertIsNone(app.handle)
                    app.choose(tab="journal")
                    app.choose(lang="fr")
                app.choose(key="J2", tab="sound")
                app.choose(key="J3", model="PC-G805", tab="rom")
                app.choose(key="J4")
                app.choose(key="J2", tab="machine")
                app.choose(model="PC-E650")
                app.update()
                self.assertFalse(failures, failures)
            finally:
                app.destroy()
