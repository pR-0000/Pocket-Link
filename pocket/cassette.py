"""Sharp cassette conversion for Pocket Link Rev. B.

Pocket Tools 2.09 c2d by Pocket (Jean-François Laroche), Joachim Bohs,
Norbert Roll, Marcus von Cube, Manfred Nosswitz, Olivier De Smet and
Torsten Mücker. Original executables or native builds of the original C files, see NOTICE.md.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
import zipfile
from array import array
from dataclasses import dataclass
from pathlib import Path

from sharp_e_link import protocol as e
from sharp_link import protocol as g
from sharp_link.transport import check_cancel

from .core import ROUTES

MODELS = e.SC + ROUTES["J3"].models


def pc(model):
    if model not in MODELS:
        raise ValueError(model)
    return "--pc=" + model[3:]


TOOLS = Path(__file__).resolve().parents[1] / "tools" / "PocketTools"
NATIVE = sys.platform != "win32"
SOURCES = {
    "bas2img": (
        "bas2img_609c2d.c",
        "dd513ca5d115f35f69d04afc094538b2465fd91dfe4b8c7a954232fc2f376e8e",
    ),
    "bin2wav": (
        "bin2wav_209c2d.c",
        "9618dc5cc166aa19bdd98f79cf1d15d90ef8ee98600bff96f5ead9aa75994a0a",
    ),
    "wav2bin": (
        "wav2bin_209c2d.c",
        "82006ad018461435724cec464cdd50241718b1034a6c2926fe8d97a2b0f782cf",
    ),
}
HASH = {
    "bas2img": "7c931a231c3f721ea8e7b8a4aa17836f7d5c097e176528eac3c959aa025162d8",
    "bin2wav": "c0832d76dd468c028a4b3b2484c708327258aedc9afd5cb67bcaa954469fe2df",
    "wav2bin": "d67b75c5230b020fe7c72338037c90282a31f6bf6e99bbb0d2d3a9d00c2daff3",
}
PCM = [struct.pack("<hh", x * 220, x * 220) for x in range(-128, 128)]


class TapeError(ValueError):
    def __init__(self, fr, en, detail=""):
        self.fr, self.en, self.detail = fr, en, detail
        super().__init__(self.render())

    def render(self, language="fr"):
        return ((self.en if language == "en" else self.fr) + "\n" + self.detail).strip()


@dataclass(frozen=True)
class Tape:
    name: str
    data: bytes
    address: int | None = None
    entry: int | None = None

    @property
    def basic(self):
        return self.address is None

    @property
    def suffix(self):
        return ".bas" if self.basic else ".bin"

    def ihex(self):
        if self.basic or not 0x100 <= self.address <= self.address + len(self.data) - 1 < 0x8000:
            raise g.FormatError("binary_range")
        lines = [
            g.intel_record(self.address + i, self.data[i : i + 16])
            for i in range(0, len(self.data), 16)
        ]
        return ("\r\n".join(lines + [":00000001FF"]) + "\r\n").encode("ascii")

    def image(self):
        if self.basic or len(self.data) > 65535:
            raise ValueError("IMG • BIN")
        entry = self.entry if self.entry is not None else 0xFFFFFF
        return (
            bytes.fromhex("ff00060110")
            + len(self.data).to_bytes(3, "little")
            + self.address.to_bytes(3, "little")
            + entry.to_bytes(3, "little")
            + b"\0\x0f"
            + self.data
        )


def native_dir():
    return TOOLS / f"native-209c2d-{sys.platform}-{platform.machine()}"


def executable(tool):
    return native_dir() / tool if NATIVE else TOOLS / (tool + ".exe")


def installed():
    return all(executable(key).is_file() for key in HASH)


def valid_tools():
    try:
        expected = HASH
        if NATIVE:
            expected = json.loads((native_dir() / "build.json").read_text(encoding="utf-8"))
            if not isinstance(expected, dict):
                return False
        return all(
            (not NATIVE or os.access(executable(key), os.X_OK))
            and hashlib.sha256(executable(key).read_bytes()).hexdigest() == expected.get(key)
            for key in HASH
        )
    except (OSError, ValueError):
        return False


def build_native(stop):
    """Build only the three pinned sources, off the UI thread, on first conversion."""
    compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        raise TapeError(
            "Compilateur C absent. Installer les outils Xcode ou GCC (voir README).",
            "No C compiler. Install Xcode Command Line Tools or GCC (see README).",
        )
    dest = native_dir()
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        folder = Path(temp)
        hashes = {}
        for key, (filename, digest) in SOURCES.items():
            check_cancel(stop)
            data = (TOOLS / "Sources" / filename).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise TapeError(
                    "Source Pocket Tools modifiée.", "Modified Pocket Tools source.", filename
                )
            (folder / filename).write_bytes(data)
            result = subprocess.run(
                [compiler, "-std=gnu11", "-fsigned-char", filename, "-o", key, "-lm"],
                cwd=folder,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
            )
            if result.returncode:
                raise TapeError(
                    "Échec de compilation de Pocket Tools.",
                    "Pocket Tools build failed.",
                    result.stderr.decode("utf-8", "replace")[-500:],
                )
            hashes[key] = hashlib.sha256((folder / key).read_bytes()).hexdigest()
        check_cancel(stop)
        (folder / "build.json").write_text(json.dumps(hashes), encoding="utf-8")
        for name in (*SOURCES, "build.json"):
            (folder / name).replace(dest / name)


def install(archive):
    """Only import the three pinned utilities, never extract arbitrary paths."""
    files = {}
    try:
        with zipfile.ZipFile(archive) as z:
            for key, expected in HASH.items():
                member = z.getinfo("POCKTOOL/" + key + ".exe")
                if member.file_size > 2000000:
                    raise ValueError()
                data = z.read(member)
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError()
                files[key] = data
    except (KeyError, ValueError, RuntimeError, zipfile.BadZipFile) as ex:
        raise TapeError(
            "Archive incorrecte. Choisir le ZIP Pocket Tools 2.09 c2d.",
            "Unexpected archive. Select the Pocket Tools 2.09 c2d ZIP.",
        ) from ex
    TOOLS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
        for key, data in files.items():
            f = Path(temp) / (key + ".exe")
            f.write_bytes(data)
            f.replace(TOOLS / f.name)


def invoke(tool, folder, stop, *args, model="PC-E500"):
    check_cancel(stop)
    exe = executable(tool)
    if NATIVE and not valid_tools():
        build_native(stop)
    if not valid_tools():
        raise TapeError(
            "Outil absent ou modifié. Réinstaller Pocket Tools 2.09 c2d.",
            "Missing or modified tool. Reinstall Pocket Tools 2.09 c2d.",
            exe.name,
        )
    with subprocess.Popen(
        [str(exe), pc(model), *args],
        cwd=folder,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as p:
        deadline = time.monotonic() + 240
        try:
            while True:
                check_cancel(stop)
                if time.monotonic() > deadline:
                    raise TimeoutError(tool)
                try:
                    log = p.communicate(timeout=0.12)[0].decode("utf-8", "replace")
                    break
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate()
    if p.returncode or re.search(r"\b[1-9]\d* transmission error|checksum error", log, re.I):
        raise TapeError(
            "Conversion interrompue. Vérifier le format et le signal.",
            "Conversion stopped. Check the format and signal.",
            log.strip()[-450:],
        )
    return log


def load_program(path, address="", model="PC-E500", expanded=False):
    pc(model)
    path = Path(path)
    name = re.sub("[^A-Z0-9]", "", path.stem.upper())[:8] or "PROGRAM"
    if path.stat().st_size > e.MAX_FILE_BYTES:
        raise e.FormatError("file_large")
    suffix = path.suffix.lower()
    if suffix in (".bas", ".txt", ".asc"):
        p = (
            e.prepare(e.read_source(path), path.name, model=model)
            if model in e.MODELS
            else g.prepare(e.read_source(path), path.name, "basic", model)
        )
        return Tape(name, b"".join(p.lines))
    data = path.read_bytes()
    entry = None
    if model not in e.SC:
        if suffix in (".hex", ".ihx"):
            prog = g.prepare(
                data.decode("utf-8-sig"), path.name, "hex", model, expanded_ram=expanded
            )
            # Never silently fill gaps in the destination memory.
            payload = bytearray()
            for line in prog.lines:
                record = bytes.fromhex(line.decode().strip()[1:])
                if record[3] == 1:
                    continue
                if record[3] != 0 or int.from_bytes(record[1:3], "big") != prog.start + len(
                    payload
                ):
                    raise TapeError(
                        "Le fichier HEX doit être contigu et ordonné.",
                        "HEX data must be contiguous and in order.",
                    )
                payload.extend(record[4:-1])
            data = bytes(payload)
            start = prog.start
        elif suffix == ".bin":
            start = g.parse_address(address)
        else:
            raise TapeError(
                "Choisir un fichier BAS, BIN, IHX ou HEX.", "Choose a BAS, BIN, IHX or HEX file."
            )
        g.prepare_binary(data, start, path.name, model, expanded_ram=expanded)
        return Tape(name, data, start)
    if suffix == ".img":
        start, _, payload = e.image_info(data)
        raw = int.from_bytes(data[11:14], "little")
        if raw not in (0xFFFFFF, 0xFFFFF, 0):
            entry = raw
        data = payload
    elif suffix == ".bin":
        start = e.parse_address(address)
    else:
        raise TapeError(
            "Choisir un fichier BAS, BIN ou IMG IOCS.", "Choose a BAS, BIN or IOCS IMG file."
        )
    # Standard internal PC-E500 RAM. No access to system work area.
    if not data or not (0xB8000 <= start <= start + len(data) - 1 < 0xBFC00):
        raise TapeError(
            "Plage hors RAM utilisateur interne (B8000–BFBFF).",
            "Outside internal user RAM (B8000–BFBFF).",
        )
    if entry is not None and not start <= entry < start + len(data):
        raise TapeError("Entrée IMG hors programme.", "IMG entry outside program.")
    return Tape(name, data, start, entry)


def encode(src, target, address="", stop=None, model="PC-E500", expanded=False):
    """Emit the same 48 kHz, stereo A waveform used by Sharp PC-E Games."""
    stop = stop or threading.Event()
    p = load_program(src, address, model, expanded)
    target = Path(target)
    if Path(src).resolve() == target.resolve() or target.suffix.lower() != ".wav":
        raise ValueError("WAV")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp)
        if p.basic:
            (folder / "input.bas").write_bytes(p.data)
            invoke("bas2img", folder, stop, "input.bas", "data.img", model=model)
            if not 0 < (folder / "data.img").stat().st_size <= 32768:
                raise e.FormatError("file_large")
            args = ["--type=img", "data.img"]
        else:
            (folder / "data.bin").write_bytes(p.data)
            args = ["--type=bin", f"--addr={p.address:#x}"]
            if p.entry is not None:
                args.append(f"--addr={p.entry:#x}")
            args.append("data.bin")
        invoke(
            "bin2wav",
            folder,
            stop,
            "--sync=4",
            "--level=2",
            "--name=" + p.name,
            *args,
            "mono.wav",
            model=model,
        )
        result = folder / "cassette.wav"
        with wave.open(str(folder / "mono.wav")) as inp, wave.open(str(result), "wb") as out:
            if inp.getparams()[:3] != (1, 1, 48000) or inp.getnframes() == 0:
                raise ValueError("PCM 48000")
            out.setparams((2, 2, 48000, inp.getnframes(), "NONE", ""))
            while raw := inp.readframes(32768):
                check_cancel(stop)
                out.writeframesraw(b"".join(map(PCM.__getitem__, raw)))
            if inp.getnframes() != out.getnframes():
                raise EOFError("WAV")
        check_cancel(stop)
        result.replace(target)
    return p


def mono(src, dest, stop):
    # Pick the stronger of the two channels. Averaging reversed channels would cancel them.
    with wave.open(str(src), "rb") as f:
        ch, width, rate, n = f.getparams()[:4]
        if (
            ch not in (1, 2)
            or width not in (1, 2)
            or not 12000 <= rate <= 48000
            or not 0 < n <= rate * 3600
        ):
            raise TapeError(
                "WAV PCM 8/16 bits, mono ou stéréo, 12 à 48 kHz, 1 h maximum.",
                "Use mono/stereo PCM WAV, 8/16 bit, 12–48 kHz, 1 hour maximum.",
            )
        peaks = [0] * ch

        def blocks():
            total = 0
            while buf := f.readframes(65536):
                check_cancel(stop)
                values = (
                    array("h", buf) if width == 2 else array("h", ((x - 128) << 8 for x in buf))
                )
                if len(values) % ch:
                    raise EOFError("WAV")
                total += len(values) // ch
                yield values
            if total != n:
                raise TapeError("WAV tronqué.", "Truncated WAV.")

        for values in blocks():
            for i in range(ch):
                v = values[i::ch]
                peaks[i] = max(peaks[i], max(v), -min(v))
        peak = max(peaks)
        if peak < 8:
            raise TapeError("Aucun signal détecté.", "No signal detected.")
        pick = peaks.index(peak)
        f.rewind()
        with wave.open(str(dest), "wb") as out:
            out.setparams((1, 2, rate, n, "NONE", ""))
            gain = 28000 / peak
            for values in blocks():
                v = values[pick::ch]
                if peak < 16000:
                    v = array("h", (round(x * gain) for x in v))
                out.writeframesraw(v.tobytes())


def decode(src, stop=None, model="PC-E500"):
    """Read one tape, returning bytes only after Pocket Tools checks the blocks."""
    stop = stop or threading.Event()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        mono(src, folder / "input.wav", stop)
        log = invoke("wav2bin", folder, stop, "--type=img", "input.wav", "data.img", model=model)
        check_cancel(stop)
        fmt = re.search(r"Pocket Computer format\s*:\s*0x([0-9A-Fa-f]+)", log)
        name = re.search(r"Save name\s*:[ \t]*([^\r\n]+)", log)
        title = re.sub(r"[^A-Za-z0-9_-]", "", name[1])[:8] if name else ""
        title = title or "SHARP"
        data = (folder / "data.img").read_bytes()
        kind = int(fmt[1], 16) if fmt else None
        if kind == 1:
            address = re.search(r"Image start address\s*:\s*0x([0-9a-f]+)", log, re.I)
            length = re.search(r"Image size(?: \([^)\r\n]*\))?\s*:\s*(\d+) bytes", log)
            entry = re.search(r"Entry address\s*:\s*0x([0-9a-f]+)", log, re.I)
            if not data or not length or len(data) != int(length[1]) or not address:
                raise TapeError(
                    "Bloc incomplet ou adresse absente.", "Incomplete block or missing address."
                )
            start = int(address[1], 16)
            if (start > 0xFFFF) != (model in e.SC):
                raise TapeError(
                    "Adresse incompatible avec ce modèle. Vérifier le modèle sélectionné.",
                    "Address does not match the selected model. Check the model.",
                )
            return Tape(title, data, start, int(entry[1], 16) if entry else None)
        if kind == 2:
            invoke(
                "wav2bin",
                folder,
                stop,
                "--img",
                "--type=bas",
                "--utf8=2asc",
                "--width=2",
                "data.img",
                "output.bas",
                model=model,
            )
            data = (folder / "output.bas").read_bytes()
        elif kind != 4:
            raise TapeError("Format cassette Sharp non reconnu.", "Unrecognized Sharp tape format.")
        text = data.decode("ascii").rstrip("\x1a\x00\r\n")
        p = (
            e.prepare(text, model=model)
            if model in e.MODELS
            else g.prepare(text, mode="basic", model=model)
        )
        return Tape(title, b"".join(p.lines))
