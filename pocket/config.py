"""Portable preferences stored next to the launcher. No serial dependency at setup."""

import configparser
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

PORTS = ("J3", "J2", "J5", "J6", "J4")
SERIAL_FIELDS = ("model", "baud", "frame", "gap", "char")
AUDIO_DEFAULTS = {"decode": True, "gain": True, "ko": False}


def config_path():
    root = (
        Path(sys.executable).parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[1]
    )
    return root / "pocket-link.ini"


def _read(path):
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        # Version 0.3.0 used JSON. Only import it when no INI exists.
        old = json.loads(path.with_suffix(".json").read_text(encoding="utf-8-sig"))
        if not isinstance(old, dict):
            return {}, {}
        return old, old.get("profiles", {})
    sections = {name: dict(parser[name]) for name in parser.sections()}
    return sections.pop("general", {}), sections


def load_settings(path):
    try:
        general, profiles = _read(path)
    except (OSError, ValueError, configparser.Error):
        general, profiles = {}, {}
    settings = {"language": "fr", "mode": "J3", "port": "", "profiles": {}}
    if general.get("language") in ("fr", "en"):
        settings["language"] = general["language"]
    if general.get("mode") in PORTS:
        settings["mode"] = general["mode"]
    if isinstance(general.get("port"), str):
        settings["port"] = general["port"]

    if not isinstance(profiles, dict):
        profiles = {}
    for key in PORTS:
        section = profiles.get(key)
        if not isinstance(section, dict):
            continue
        fields = ("tape",) if key == "J4" else SERIAL_FIELDS
        settings["profiles"][key] = {
            k: section[k] for k in fields if isinstance(section.get(k), str)
        }
    audio = AUDIO_DEFAULTS.copy()
    if isinstance(profiles.get("audio"), dict):
        for key in audio:
            value = str(profiles["audio"].get(key)).lower()
            if value in configparser.ConfigParser.BOOLEAN_STATES:
                audio[key] = configparser.ConfigParser.BOOLEAN_STATES[value]
    settings["profiles"]["audio"] = audio
    return settings


def save_settings(path, settings):
    parser = configparser.ConfigParser(interpolation=None)
    parser["general"] = {k: settings[k] for k in ("language", "mode", "port") if k in settings}
    for key, profile in settings.get("profiles", {}).items():
        parser[key] = profile
    # Close before replace on Windows. A failed write leaves the previous INI intact.
    with TemporaryDirectory(dir=path.parent, prefix=path.name + ".") as folder:
        tmp = Path(folder) / path.name
        with tmp.open("w", encoding="utf-8") as stream:
            parser.write(stream)
        tmp.replace(path)
