"""Serial profiles, validation and transfer. No port opens on selection."""

import re
import time
from dataclasses import dataclass, replace

import serial

from sharp_e_link import protocol as e
from sharp_e_link import transport as et
from sharp_link import protocol as g
from sharp_link import transport as gt


@dataclass(frozen=True)
class Route:
    switch: int
    title: str
    models: tuple
    color: str
    baud: int
    frame: str
    gap: int
    char: int = 0


# F.COM models offer both serial connectors. COM0 models use the FA-6 style port.
FCOM = ("VX-4", "FX-870P", "VX-3", "FX-890P", "Z-1", "Z-1GR", "Z-1GRA")
COM0 = ("FX-840P", "FX-841P", "FX-850P", "FX-860P", "FX-860Pvc", "FX-880P", "VX-1", "VX-2")
ROUTES = {
    "J3": Route(
        1,
        "SHARP 11",
        tuple(m for m in g.MODELS if m != "PC-E200") + e.Z80,
        "#559AFF",
        4800,
        "8N1",
        50,
    ),
    "J2": Route(2, "SHARP 15", e.SC, "#F286DC", 9600, "8N1", 35),
    "J5": Route(3, "CASIO 30", FCOM + COM0 + ("ASCII 8E1",), "#42DBEB", 2400, "8E1", 180, 6),
    "J6": Route(3, "CASIO 2.5", FCOM + ("ASCII 8E1",), "#42DBEB", 2400, "8E1", 180, 6),
    "J4": Route(4, "TAPE", ("Sharp 11 + CTIA",), "#FFFFFF", 0, "", 0),
}
CASIO = ("J5", "J6")
RATES = (300, 600, 1200, 2400, 4800, 9600)
FRAMES = tuple(f"{b}{p}{s}" for b in "87" for p in "NEO" for s in "12")


def rates(model):
    if model in COM0 or model in FCOM[:3]:
        return (1200, 2400, 4800)
    if model in FCOM:
        return (1200, 2400, 4800, 9600)
    return RATES


def casio_action(model, baud, save=False):
    if model in COM0:
        speed = {1200: 4, 2400: 5, 4800: 6}[int(baud)]
        command = "SAVE" if save else "LOAD"
        return f'{command} "COM0:{speed},E,8,1,N,N,N,B,N"'
    if model in FCOM:
        return "F.COM → " + ("S (Save)" if save else "L (Load)")
    return "ASCII 8E1"


def defaults(key, model):
    r = ROUTES[key]
    return dict(
        model=model,
        baud=str(9600 if model.startswith("PC-G850") else r.baud),
        frame=r.frame,
        gap=str(100 if model in e.Z80 else r.gap),
        char=str(r.char),
    )


def adapter(model):
    return et if model in e.MODELS else gt


@dataclass(frozen=True)
class CasioSettings:
    port: str
    baud: int
    line_delay: float
    char_delay: float
    stall_timeout: float = 4
    receive_timeout: float = 90
    idle_timeout: float = 10
    character_bits: int = 11
    frame: str = "8E1"


def serial_settings(key, port, model, baud, frame, gap, char):
    if model not in ROUTES[key].models or not port or key == "J4":
        raise ValueError("Port / modèle")
    baud = int(baud)
    line_delay, char_delay = float(gap) / 1000, float(char) / 1000
    if frame not in FRAMES or not (0 <= line_delay <= 2 and 0 <= char_delay <= 0.1):
        raise ValueError("0–2000 ms / 0–100 ms")
    if key in CASIO:
        if frame != "8E1" or baud not in rates(model):
            raise ValueError(f"{model} • {rates(model)} • 8E1")
        return CasioSettings(port, baud, line_delay, char_delay)
    return adapter(model).Settings(
        port,
        baud,
        line_delay=line_delay,
        char_delay=char_delay,
        data_bits=int(frame[0]),
        parity=frame[1],
        stop_bits=int(frame[2]),
    )


def basic(model, text, name="program.bas", language="fr", plain=False, expanded=False):
    if model in e.MODELS:
        return e.prepare(text, name, "basic", model, language)
    if "CALL &BFA00" in text.upper() and "REM @Z" in text.upper():
        raise e.FormatError("wrong_loader")
    if model in ROUTES["J5"].models:
        # Printable ASCII only. Do not silently discard or recode non-ASCII bytes.
        if len(text) > g.MAX_FILE_BYTES:
            raise g.FormatError("file_large")
        lines = [s for s in g.clean_lines(text) if s.strip()]
        prev = 0
        for n, line in enumerate(lines, 1):
            m = re.fullmatch(r"\s*(\d{1,5})(?!\d)\s*(\S.*)", line)
            if not m or not prev < int(m[1]) <= 65535:
                raise g.FormatError("bad_basic_line", line=n)
            if len(line) > 255:
                raise g.FormatError("long_line")
            prev = int(m[1])
        return g.PreparedFile(
            name, "basic", tuple((s + "\r\n").encode("ascii") for s in lines), "\n".join(lines)
        )
    if model not in g.MODELS:
        raise ValueError(model)
    return g.prepare(text, name, "text" if plain else "basic", model, language, expanded)


def machine(model, path, data, load, entry, expanded=False, language="fr"):
    suffix = path.suffix.lower()
    if model in e.MODELS:
        a = e.parse_address(load) if suffix == ".bin" else 0
        b = e.parse_address(entry) if entry.strip() else (a if suffix == ".bin" else None)
        program = e.machine_file(path, data, model, a, b, language)
        return program, program.note
    if model not in g.MODELS:
        raise ValueError(model)
    if suffix == ".bin":
        program = g.prepare_binary(
            data, g.parse_address(load), path.name, model, language, expanded
        )
    elif suffix in (".hex", ".ihx"):
        program = g.prepare(data.decode("utf-8-sig"), path.name, "hex", model, language, expanded)
    else:
        raise ValueError("BIN / IHX / HEX")
    b = g.parse_address(entry) if entry.strip() else program.start
    if not program.start <= b <= program.end:
        raise g.FormatError("binary_range")
    if suffix != ".bin":
        records = [bytes.fromhex(line.decode().strip()[1:]) for line in program.lines]
        if not any(r[3] == 0 and 0 <= b - int.from_bytes(r[1:3], "big") < r[0] for r in records):
            raise g.FormatError("binary_range")
    mon = "CALL #5,&HC000" if model == "PC-G820" else "MON"
    return program, f"{mon}  →  USER{program.reserve_end:04X}  →  R   •   " + (
        "After transfer" if language == "en" else "Après réception"
    ) + f"   G{b:04X}"


def casio_port(s):
    return serial.Serial(
        s.port,
        s.baud,
        bytesize=8,
        parity="E",
        stopbits=1,
        rtscts=False,
        dsrdtr=False,
        xonxoff=True,
        timeout=0.1,
        write_timeout=3,
    )


def casio_send(program, settings, cancel, notify, factory=casio_port):
    gt.check_cancel(cancel)
    sent = 0
    last = 0
    with factory(settings) as port:
        try:
            port.reset_input_buffer()
            for line in (*program.lines, g.EOF):
                for byte in line:
                    gt.check_cancel(cancel)
                    if port.write(bytes([byte])) != 1:
                        raise gt.TransferError("short_write")
                    sent += 1
                    now = time.monotonic()
                    if now - last >= 0.05 or sent == program.size:
                        notify("progress", (sent, program.size))
                        last = now
                    gt.pause(cancel, settings.char_delay)
                if line != g.EOF:
                    gt.pause(cancel, settings.line_delay)
            gt.drain(port, settings, cancel)
            gt.pause(cancel, 0.1)
        except BaseException:
            try:
                port.reset_output_buffer()
            except OSError:
                pass
            raise
    return sent


def driver(s):
    if isinstance(s, CasioSettings):
        return casio_port
    return (et if isinstance(s, et.Settings) else gt).open_port


def send(program, s, cancel, notify, factory=None):
    factory = factory or driver(s)
    if isinstance(s, CasioSettings):
        return casio_send(program, s, cancel, notify, factory)
    if isinstance(s, et.Settings) and program.kind == "Intel HEX" and s.line_delay < 0.1:
        s = replace(s, line_delay=0.1)
    return (et if isinstance(s, et.Settings) else gt).send(program, s, cancel, notify, factory)


def receive(s, cancel, notify, factory=None):
    factory = factory or driver(s)
    return (et if isinstance(s, et.Settings) else gt).receive(s, cancel, notify, factory)
