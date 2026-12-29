"""Audio tests use memory buffers only. No real microphone or speakers."""

import tempfile
import unittest
import wave
from contextlib import nullcontext
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from pocket import audio
from sharp_link.transport import Cancelled


class PortablePCM(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.wav = Path(folder.name) / "audio.wav"
        self.stop = Event()
        self.log = Mock()
        self.sd = Mock()
        self.sd.PortAudioError = OSError
        self.sd.query_devices.return_value = {"default_samplerate": 48000}
        self.stream = Mock()
        self.sd.RawInputStream.return_value = nullcontext(self.stream)
        self.sd.RawOutputStream.return_value = nullcontext(self.stream)
        self.stream.write.return_value = False
        for p in (
            patch.object(audio, "_sounddevice", return_value=self.sd),
            patch.object(audio.sys, "platform", "linux"),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_record_and_play_back_same_samples(self):
        block = bytes(range(256)) * 16

        def read(n):
            self.assertEqual(n, 2048)
            self.stop.set()
            return memoryview(block), False

        self.stream.read.side_effect = read
        audio.record(self.wav, self.stop, self.log)
        with wave.open(str(self.wav)) as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 48000, 2048))
            self.assertEqual(wav.readframes(2048), block)
        audio.play(self.wav, Event(), self.log)
        self.sd.RawOutputStream.assert_called_once_with(samplerate=48000, channels=1, dtype="int16")
        self.stream.write.assert_called_once_with(block)

    def test_stereo_playback_and_cancel(self):
        with wave.open(str(self.wav), "wb") as w:
            w.setparams((2, 2, 48000, 0, "NONE", ""))
            w.writeframes(bytes(4 * 4800))

        def interrupt(data):
            self.stop.set()
            return False

        self.stream.write.side_effect = interrupt
        with self.assertRaises(Cancelled):
            audio.play(self.wav, self.stop, self.log)
        self.stream.write.assert_called_once_with(bytes(8192))

    def test_record_failure_preserves_previous_file(self):
        self.wav.write_bytes(b"keep")
        self.sd.check_input_settings.side_effect = [OSError(), None]
        self.stream.read.return_value = (bytes(4096), True)
        with self.assertRaises(audio.AudioError):
            audio.record(self.wav, self.stop, self.log)
        self.sd.RawInputStream.assert_called_once_with(samplerate=44100, channels=1, dtype="int16")
        self.assertEqual(self.wav.read_bytes(), b"keep")

    def test_no_device_access_after_cancel(self):
        self.stop.set()
        with self.assertRaises(Cancelled):
            audio.record(self.wav, self.stop, self.log)
        self.sd.query_devices.assert_not_called()
        self.assertFalse(self.wav.exists())
