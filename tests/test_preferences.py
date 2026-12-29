import configparser
import json
import tempfile
import unittest
import wave
from pathlib import Path
from tkinter import ttk
from types import SimpleNamespace
from unittest.mock import patch

from pocket.config import config_path, load_settings, save_settings
from pocket.gui import App


class Preferences(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "pocket-link.ini"
        scan = patch("pocket.gui.list_ports.comports", return_value=[])
        self.scan = scan.start()
        self.addCleanup(scan.stop)
        self.app = None

    def tearDown(self):
        if self.app:
            self.app.update_idletasks()
            self.app.destroy()

    def launch(self):
        self.app = App(self.path)
        self.app.withdraw()
        self.app.update_idletasks()
        return self.app

    def test_reselect_focused_model(self):
        app = self.launch()
        style = ttk.Style(app)
        for key in ("J3", "J2", "J5", "J6", "J4"):
            with self.subTest(key=key):
                app.choose(key=key)
                combo = next(w for w, _ in app.controls if isinstance(w, ttk.Combobox))
                model = app.tape_model if key == "J4" else app.model
                editor = app.editor
                combo.state(["focus"])
                combo.current(combo.current())
                combo.selection_range(0, "end")
                combo.event_generate("<<ComboboxSelected>>")
                # event_generate runs the selection binding synchronously. Flush only
                # redraws, as Cocoa may retain events from previously destroyed roots.
                app.update_idletasks()
                self.assertEqual(combo.get(), model)
                self.assertIs(app.editor, editor)
                self.assertFalse(combo.selection_present())
                for foreground, background in [
                    ("foreground", "fieldbackground"),
                    ("selectforeground", "selectbackground"),
                ]:
                    fg = style.lookup("TCombobox", foreground, ("readonly", "focus"))
                    bg = style.lookup("TCombobox", background, ("readonly", "focus"))
                    self.assertNotEqual(app.winfo_rgb(fg), app.winfo_rgb(bg))

    def test_restart_and_missing_device(self):
        device = SimpleNamespace(vid=0x0403, device="/dev/cu.usbserial-A", description="FTDI")
        self.scan.return_value = [device]
        app = self.launch()
        self.assertEqual(config_path().name, self.path.name)
        self.assertTrue(self.path.is_file())
        app.choose(lang="en", model="PC-G850V")
        app.params["gap"] = "75"
        app.save_conf()
        app.choose(key="J2", model="PC-E650")
        app.choose(key="J5", model="FX-850P")
        app.choose(key="J6", model="Z-1")
        app.choose(key="J4")
        app.select_tape_model("PC-G805")
        app.auto_decode.set(False)
        app.auto_gain.set(False)
        app.ko_gain.set(True)
        app.close()
        self.app = None
        ini = configparser.ConfigParser()
        ini.read(self.path, encoding="utf-8")
        self.assertEqual(ini["general"]["language"], "en")
        self.assertEqual(ini["J3"]["gap"], "75")
        self.scan.return_value = []
        app = self.launch()
        self.assertEqual((app.key, app.lang, app.tape_model), ("J4", "en", "PC-G805"))
        self.assertFalse(app.auto_decode.get())
        self.assertFalse(app.auto_gain.get())
        self.assertTrue(app.ko_gain.get())
        for key, model in [("J2", "PC-E650"), ("J5", "FX-850P"), ("J6", "Z-1"), ("J3", "PC-G850V")]:
            app.choose(key=key)
            self.assertEqual(app.model, model)
        self.assertEqual(app.params["gap"], "75")
        self.assertEqual(app.device, "")
        self.assertEqual(load_settings(self.path)["port"], device.device)
        self.scan.return_value = [device]
        app.refresh()
        self.assertEqual(app.device, device.device)
        self.assertIsNone(app.handle)

    def test_migrate_once(self):
        legacy = self.path.with_suffix(".json")
        old = json.dumps(
            {
                "language": "en",
                "mode": "J5",
                "port": "/dev/ttyUSB0",
                "profiles": {"J5": {"model": "FX-850P"}, "audio": {"gain": False}},
            }
        )
        legacy.write_text(old, encoding="utf-8")
        app = self.launch()
        self.assertEqual((app.lang, app.key, app.model), ("en", "J5", "FX-850P"))
        self.assertFalse(app.auto_gain.get())
        self.assertTrue(self.path.exists())
        app.choose(lang="fr")
        self.assertEqual(legacy.read_text(encoding="utf-8"), old)
        self.assertEqual(load_settings(self.path)["language"], "fr")

    def test_invalid_settings_and_failed_write(self):
        self.path.write_text("invalid", encoding="utf-8")
        self.assertEqual(load_settings(self.path)["language"], "fr")
        text = (
            "[general]\nlanguage=en\nmode=J9\n[J3]\nmodel=PC-G850V\nbaud=oops\n[audio]\ngain=bad\n"
        )
        self.path.write_text(text, encoding="utf-8-sig")
        app = self.launch()
        self.assertEqual((app.lang, app.key, app.params["baud"]), ("en", "J3", "9600"))
        self.assertTrue(app.auto_gain.get())
        with (
            patch.object(Path, "replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            save_settings(self.path, app.conf)
        self.assertEqual(self.path.read_text(encoding="utf-8-sig"), text)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    @patch("pocket.cassette.NATIVE", True)
    def test_portable_audio_view(self):
        app = self.launch()
        app.choose(key="J2", model="PC-E500", tab="sound")
        self.assertNotIn("Windows", app.editor.get("1.0", "end"))
        app.choose(key="J4", lang="en")
        wav = self.path.with_suffix(".wav")
        with wave.open(str(wav), "wb") as w:
            w.setparams((1, 2, 44100, 0, "NONE", ""))
            w.writeframes(bytes(100))
        self.assertTrue(app.need_tools())
        app.auto_decode.set(False)
        with patch.object(app, "decode_tape") as decode:
            app.set_audio(wav)
            app.select_tape_model("PC-G805")
            decode.assert_not_called()
        self.assertEqual(str(app.gain_btn.cget("state")), "normal")
        self.assertNotIn("Windows", app.setup_hint())
        app.auto_decode.set(True)
        with patch.object(app, "decode_tape") as decode:
            app.set_audio(wav)
            decode.assert_called_once()
