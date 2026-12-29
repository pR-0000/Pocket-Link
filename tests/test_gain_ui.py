import struct
import tempfile
import time
import unittest
import wave
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pocket import audio
from pocket.core import gt
from pocket.gui import App


def save(path, data, ch=1, width=2):
    with wave.open(str(path), "wb") as f:
        f.setparams((ch, width, 44100, len(data) // ch, "NONE", ""))
        f.writeframes(struct.pack("<" + ("h" if width == 2 else "B") * len(data), *data))


class Gain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.wav = Path(tmp.name) / "test.wav"
        self.stop = Event()

    def apply(self):
        return audio.amplify(self.wav, self.stop, lambda *_: None)

    def test_equal_stereo_gain(self):
        save(self.wav, [1000, -2000, 0, 500], 2)
        raw = self.wav.read_bytes()
        dest, db = self.apply()
        self.assertAlmostEqual(db, 24.288, places=2)
        self.assertEqual(self.wav.read_bytes(), raw)
        with wave.open(str(dest), "rb") as f:
            self.assertEqual(f.getparams()[:4], (2, 2, 44100, 2))
            self.assertEqual(struct.unpack("<4h", f.readframes(2)), (16384, -32767, 0, 8192))
        self.assertNotEqual(dest, self.apply()[0])
        self.assertEqual(audio.amplify(dest, self.stop, lambda *_: None), (dest, 0))

    def test_unsigned(self):
        save(self.wav, [128, 130, 126], width=1)
        with wave.open(str(self.apply()[0]), "rb") as f:
            self.assertEqual(f.readframes(3), bytes([128, 255, 1]))

    def test_limits(self):
        for data in ([0, 0], [-32768, 100], [32767, -100]):
            save(self.wav, data)
            self.assertEqual(self.apply(), (self.wav, 0))
        save(self.wav, [1, 20])
        with self.assertRaises(gt.Cancelled):
            audio.amplify(
                self.wav, self.stop, lambda k, v: self.stop.set() if v[0] == v[1] else None
            )
        self.assertEqual(list(self.wav.parent.glob("*.wav")), [self.wav])

    def test_ui(self):
        with (
            patch(
                "pocket.gui.list_ports.comports",
                return_value=[SimpleNamespace(device="COM3", vid=1027, description="FTDI")],
            ) as scan,
            patch("pocket.gui.mb.showerror", side_effect=AssertionError),
            patch("pocket.core.driver", return_value=lambda s: MagicMock()),
        ):
            a = App(self.wav.with_suffix(".ini"))
            a.withdraw()
            errors = []
            a.report_callback_exception = lambda t, v, tb: errors.append(str(v))

            def wait():
                limit = time.monotonic() + 8
                while a.busy and time.monotonic() < limit:
                    a.update()
                    time.sleep(0.01)
                self.assertFalse(a.busy)
                self.assertFalse(errors)

            try:
                editor = a.editor
                a.open_file(True)
                a.choose(tab=a.tab)
                a.choose(key=a.key)
                a.choose(lang=a.lang)
                a.connect()
                a.connect()
                self.assertIs(editor, a.editor)
                a.editor.insert("end", "\n30 END")
                hdr = a.com
                shell = a.body
                a.choose(tab="receive")
                a.choose(tab="basic")
                self.assertIn("30 END", a.editor.get("1.0", "end"))
                self.assertIs(hdr, a.com)
                a.choose(key="J2")
                a.choose(key="J4")
                self.assertIs(shell, a.body)
                self.assertEqual(scan.call_count, 1)
                a.auto_decode.set(False)
                self.assertTrue(a.auto_gain.get())
                tape = a.editor
                with (
                    patch("pocket.gui.fd.asksaveasfilename", return_value=str(self.wav)),
                    patch(
                        "pocket.gui.audio.record", side_effect=lambda p, *_: save(p, [1000, -1000])
                    ),
                ):
                    a.record()
                    wait()
                    self.assertEqual(a.wav.name, "test-boost.wav")
                    self.assertIn("dB", a.gain_note)
                    self.assertIs(a.editor, tape)
                    a.auto_gain.set(False)
                    a.record()
                    wait()
                    self.assertEqual(a.wav, self.wav)
                    a.boost()
                    wait()
                    self.assertEqual(a.wav.name, "test-boost-2.wav")
                    a.choose(key="J2", tab="sound")
                    a.ko_gain.set(True)
                    a.record()
                    wait()
                    self.assertTrue(self.wav.with_name("test-boost-3.wav").exists())
                a.choose(key="J3", lang="en")
                self.assertEqual(scan.call_count, 1)
                a.refresh()
                self.assertEqual(scan.call_count, 2)
            finally:
                a.destroy()
