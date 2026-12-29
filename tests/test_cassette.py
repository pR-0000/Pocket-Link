"""Pocket Link cassette and Casio profiles. No serial or audio devices needed."""

import tempfile
import threading
import time
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch

from pocket import cassette as tape
from pocket import core


class Models(unittest.TestCase):
    def test_casio_connectors(self):
        for key, count in (("J5", 15), ("J6", 7)):
            models = core.ROUTES[key].models
            self.assertEqual(len(set(models) - {"ASCII 8E1"}), count)
            for model in models:
                d = core.defaults(key, model)
                self.assertEqual(core.serial_settings(key, "COM3", **d).baud, 2400)
                self.assertEqual(core.basic(model, "10 END").wire, b"10 END\r\n\x1a")
        with self.assertRaises(ValueError):
            core.serial_settings("J6", "COM1", **core.defaults("J5", "FX-850P"))
        with self.assertRaises(ValueError):
            core.serial_settings("J5", "COM1", "VX-4", 9600, "8E1", 0, 0)
        self.assertIn(9600, core.rates("Z-1GR"))
        for speed, code in [(1200, 4), (2400, 5), (4800, 6)]:
            self.assertEqual(
                core.casio_action("FX-850P", speed, True), f'SAVE "COM0:{code},E,8,1,N,N,N,B,N"'
            )
            self.assertIn("LOAD", core.casio_action("VX-2", str(speed)))
        self.assertIn("F.COM", core.casio_action("VX-4", 2400))

    def test_zip_authentication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tape, "TOOLS", Path(tmp) / "tools"):
            archive = Path(tmp) / "archive.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("POCKTOOL/bas2img.exe", b"bad")
            with self.assertRaises(tape.TapeError):
                tape.install(archive)
            self.assertFalse(tape.TOOLS.exists())

    def test_ihx_and_ram(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "abc.ihx"
            r = core.g.intel_record
            for addr in [0x102, 0x106]:
                f.write_text("\n".join([r(0x100, b"AB"), r(addr, b"CD"), ":00000001FF"]))
                if addr == 0x102:
                    p = tape.load_program(f, model="PC-G805")
                    self.assertEqual(p.data, b"ABCD")
                    self.assertEqual(p.address, 0x100)
                    f.write_bytes(p.ihex())
                    self.assertEqual(tape.load_program(f, model="PC-G805"), p)
                else:
                    with self.assertRaises(tape.TapeError):
                        tape.load_program(f, model="PC-G805")
            b = f.with_suffix(".bin")
            b.write_bytes(b"XX")
            with self.assertRaises(tape.TapeError):
                tape.load_program(b, "BFBFF")
            with self.assertRaises(core.g.FormatError):
                tape.load_program(b, "1800", "PC-G801")

    def test_no_silence_or_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "silence.wav"
            with wave.open(str(f), "wb") as w:
                w.setparams((1, 2, 44100, 0, "NONE", ""))
                w.writeframes(bytes(2048))
            with self.assertRaises(tape.TapeError):
                tape.decode(f)
            f.write_bytes(f.read_bytes()[:-100])
            with self.assertRaises(tape.TapeError):
                tape.decode(f)


@unittest.skipUnless(tape.NATIVE or tape.installed(), "Pocket Tools required")
class Native(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.wav = self.root / "essai.wav"

    def test_roundtrip(self):
        for model in ("PC-E500", "PC-G850V"):
            with self.subTest(model=model):
                f = self.root / "démo.bas"
                f.write_text('10 PRINT "HELLO"\n20 GOTO 10\n')
                tape.encode(f, self.wav, model=model)
                p = tape.decode(self.wav, model=model)
                self.assertTrue(p.basic)
                self.assertEqual(p.data.split(), f.read_bytes().split())

    def test_img(self):
        f = self.root / "DEMO.img"
        p = tape.Tape("DEMO", bytes(range(256)), 0xB9300, 0xB9301)
        f.write_bytes(p.image())
        self.assertEqual(tape.encode(f, self.wav), p)
        self.assertEqual(tape.decode(self.wav), p)
        self.wav.write_bytes(self.wav.read_bytes()[:500000])
        with self.assertRaises(tape.TapeError):
            tape.decode(self.wav)

    def test_recording_44100(self):
        import struct
        from array import array

        f = self.root / "SAMPLE.bin"
        f.write_bytes(bytes(range(256)))
        p = tape.encode(f, self.wav, "BD000")
        with wave.open(str(self.wav)) as w:
            self.assertEqual(w.getparams()[:3], (2, 2, 48000))
            raw = array("h", w.readframes(w.getnframes()))[::2]
        # Simulate a low-amplitude mono CTIA recording on a 44.1 kHz PC microphone.
        buf = bytearray(44100)
        for i in range(len(raw) * 147 // 160):
            buf.extend(struct.pack("<h", raw[i * 160 // 147] // 28))
        with wave.open(str(self.wav), "wb") as w:
            w.setparams((1, 2, 44100, 0, "NONE", ""))
            w.writeframes(buf)
        self.assertEqual(tape.decode(self.wav), p)

    def test_cancel(self):
        f = self.root / "sample.bin"
        f.write_bytes(b"\x01")
        self.wav.write_bytes(b"keep")
        stop = threading.Event()
        stop.set()
        with self.assertRaises(core.gt.Cancelled):
            tape.encode(f, self.wav, "B9300", stop)
        self.assertEqual(self.wav.read_bytes(), b"keep")

    def test_gui_workflow(self):
        from pocket.gui import App

        src = self.root / "sample.bas"
        src.write_text("10 END\n")
        out = self.root / "extracted.bas"
        with (
            patch("pocket.gui.list_ports.comports", return_value=[]),
            patch("pocket.gui.fd.askopenfilename", side_effect=[str(src), str(self.wav)]),
            patch("pocket.gui.fd.asksaveasfilename", side_effect=[str(self.wav), str(out)]),
            patch("pocket.gui.mb.showerror", side_effect=AssertionError),
            patch("pocket.gui.mb.showwarning", side_effect=AssertionError),
        ):
            app = App(self.root / "settings.ini")
            app.withdraw()
            errors = []
            app.report_callback_exception = lambda t, v, tb: errors.append(str(v))

            def wait():
                limit = time.monotonic() + 35
                while app.busy and time.monotonic() < limit:
                    app.update()
                    time.sleep(0.01)
                self.assertFalse(app.busy)
                self.assertFalse(errors, errors)

            try:
                for m in core.ROUTES["J5"].models:
                    app.choose(key="J5", model=m)
                    app.choose(tab="receive")
                app.choose(key="J4", lang="en")
                app.encode_tape()
                wait()
                self.assertEqual(app.wav, self.wav)
                app.open_file()
                wait()
                app.extract_tape()
                self.assertEqual(out.read_bytes().split(), [b"10", b"END"])
                # Simulate the microphone with a deliberately quiet take, including the stop/save stage.
                from array import array

                with wave.open(str(self.wav)) as inp:
                    weak = array(
                        "h", (i // 30 for i in array("h", inp.readframes(inp.getnframes()))[::2])
                    )
                raw = self.root / "capture.wav"

                def capture(target, stop, notify):
                    with wave.open(str(target), "wb") as w:
                        w.setparams((1, 2, 48000, 0, "NONE", ""))
                        w.writeframes(weak.tobytes())

                with (
                    patch("pocket.gui.fd.asksaveasfilename", return_value=str(raw)),
                    patch("pocket.gui.audio.record", side_effect=capture),
                ):
                    app.record()
                    wait()
                self.assertEqual(app.wav, self.root / "capture-boost.wav")
                self.assertEqual(app.tape.data.split(), [b"10", b"END"])
                self.assertIn("dB", app.gain_note)
                with wave.open(str(raw)) as w:
                    self.assertEqual(w.readframes(w.getnframes()), weak.tobytes())
                with wave.open(str(app.wav)) as w:
                    self.assertEqual(max(map(abs, array("h", w.readframes(w.getnframes())))), 32767)
            finally:
                app.destroy()
