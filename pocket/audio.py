"""Explicit WAV playback and capture via WinMM or PortAudio."""

import ctypes
import math
import sys
import tempfile
import time
import uuid
import wave
from array import array
from pathlib import Path

from sharp_link.transport import check_cancel


def duration(path):
    with wave.open(str(path), "rb") as f:
        if f.getcomptype() != "NONE" or f.getnchannels() not in (1, 2) or not f.getnframes():
            raise ValueError("WAV PCM • mono / stereo")
        return f.getnframes() / f.getframerate()


def command(text):
    if sys.platform != "win32":
        raise RuntimeError("Audio • Windows")
    api = ctypes.windll.winmm
    buf = ctypes.create_unicode_buffer(512)
    error = api.mciSendStringW(text, buf, len(buf), None)
    if error:
        api.mciGetErrorStringW(error, buf, len(buf))
        raise RuntimeError(buf.value or f"Audio {error}")
    return buf.value.strip()


class AudioError(RuntimeError):
    def render(self, language):
        return (
            (
                "Vérifiez sounddevice, PortAudio et le périphérique audio par défaut. "
                "Vous pouvez aussi utiliser Audacity."
                if language == "fr"
                else "Check sounddevice, PortAudio and your default sound device. "
                "You can also use Audacity."
            )
            + "\n"
            + str(self)
        )


def _sounddevice():
    # Keep serial transfers and offline conversions usable without PortAudio.
    try:
        import sounddevice
    except Exception as exc:
        # PortAudioError can be raised during import, before its class is available.
        raise AudioError(str(exc)) from exc
    return sounddevice


def _play_pcm(path, cancel, notify):
    sd = _sounddevice()
    with wave.open(str(path), "rb") as wav:
        channels, width, rate, count = wav.getparams()[:4]
        if width not in (1, 2):
            raise ValueError("PCM WAV • 8/16 bits")
        try:
            with sd.RawOutputStream(
                samplerate=rate, channels=channels, dtype="int16" if width == 2 else "uint8"
            ) as stream:
                while buf := wav.readframes(2048):
                    check_cancel(cancel)
                    if stream.write(buf):
                        raise AudioError("PortAudio • output underflow")
                    notify("progress", (wav.tell() * 1000 // rate, count * 1000 // rate))
                if wav.tell() != count:
                    raise EOFError("WAV")
        except sd.PortAudioError as exc:
            raise AudioError(str(exc)) from exc


def _record_pcm(path, stop, notify):
    check_cancel(stop)
    sd = _sounddevice()
    try:
        # Prefer the device's native rate if supported by the tape decoder.
        native = int(sd.query_devices(kind="input")["default_samplerate"])
        for rate in dict.fromkeys((native, 48000, 44100)):
            if rate not in (44100, 48000):
                continue
            try:
                sd.check_input_settings(channels=1, dtype="int16", samplerate=rate)
                break
            except sd.PortAudioError:
                continue
        else:
            raise AudioError("PCM mono • 44.1/48 kHz")
        with wave.open(str(path), "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", ""))
            with sd.RawInputStream(samplerate=rate, channels=1, dtype="int16") as stream:
                frames = 0
                while not stop.is_set() and frames < rate * 3600:
                    n = min(2048, rate * 3600 - frames)
                    buf, overflow = stream.read(n)
                    if overflow or len(buf) != 2 * n:
                        raise AudioError("PortAudio • input overflow / incomplete block")
                    wav.writeframesraw(buf)
                    frames += n
                    notify("clock", frames // rate)
    except sd.PortAudioError as exc:
        raise AudioError(str(exc)) from exc


def play(path, cancel, notify, call=None):
    length = duration(path)
    name = "pl" + uuid.uuid4().hex[:8]
    check_cancel(cancel)
    if call is None and sys.platform != "win32":
        return _play_pcm(path, cancel, notify)
    call = call or command
    call(f'open "{path.resolve()}" type waveaudio alias {name}')
    try:
        call(f"set {name} time format milliseconds")
        call(f"play {name}")
        start = time.monotonic()
        while True:
            check_cancel(cancel)
            pos = int(call(f"status {name} position"))
            notify("progress", (pos, round(length * 1000)))
            if call(f"status {name} mode").lower() == "stopped":
                if pos + 150 < length * 1000:
                    raise RuntimeError("WAV • STOP")
                return
            if time.monotonic() - start > length + 10:
                raise TimeoutError("WAV")
            cancel.wait(0.12)
    finally:
        call(f"close {name}")


def record(target, stop, notify, call=None):
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / "input.wav"
        if call is None and sys.platform != "win32":
            _record_pcm(path, stop, notify)
        else:
            _record_windows(path, stop, notify, call or command)
        duration(path)
        path.replace(target)


def _record_windows(path, stop, notify, call):
    name = "pl" + uuid.uuid4().hex[:8]
    call(f"open new type waveaudio alias {name}")
    try:
        call(f"set {name} time format milliseconds")
        call(
            f"set {name} channels 1 samplespersec 44100 bitspersample 16 alignment 2 bytespersec 88200"
        )
        call(f"record {name}")
        start = time.monotonic()
        while not stop.wait(0.2):
            elapsed = int(time.monotonic() - start)
            notify("clock", elapsed)
            if elapsed >= 3600:
                break
        call(f"stop {name}")
        call(f'save {name} "{path}"')
    finally:
        call(f"close {name}")


def amplify(source, cancel, notify):
    """Make a peak-normalized copy. One gain for all channels, no device changes."""
    source = Path(source)
    check_cancel(cancel)
    with wave.open(str(source), "rb") as wav:
        channels, width, rate, count = wav.getparams()[:4]
        if channels not in (1, 2) or width not in (1, 2) or not 0 < count <= rate * 3600:
            raise ValueError("PCM WAV • 8/16 bits • mono / stereo • max 1 h")
        limit = (1 << (width * 8 - 1)) - 1

        def chunks(part):
            frames = 0
            while buf := wav.readframes(65536):
                check_cancel(cancel)
                if len(buf) % (channels * width):
                    raise EOFError("WAV")
                frames += len(buf) // (channels * width)
                if width == 2:
                    buf = array("h", buf)
                    if sys.byteorder == "big":
                        buf.byteswap()
                notify("progress", (part * count + frames, count * 2))
                yield buf
            if frames != count:
                raise EOFError("WAV")

        offset = 128 if width == 1 else 0
        low = high = 0
        for buf in chunks(0):
            low = min(low, min(buf) - offset)
            high = max(high, max(buf) - offset)
        peak = max(-low, high)
        if not peak or peak >= limit:
            return source, 0.0
        gain = limit / peak
        wav.rewind()
        if width == 1:
            table = bytes(128 + round(max(-peak, min(peak, i - 128)) * gain) for i in range(256))
        else:
            table = array(
                "h", (round(max(-peak, min(peak, i)) * gain) for i in range(-32768, 32768))
            )
        # Save next to the original, using exclusive creation even for repeated takes.
        for n in range(1, 10000):
            suffix = "" if n == 1 else f"-{n}"
            target = source.with_name(f"{source.stem}-boost{suffix}.wav")
            try:
                stream = target.open("xb")
                break
            except FileExistsError:
                continue
        else:
            raise FileExistsError(target)
        try:
            with stream, wave.open(stream, "wb") as dest:
                dest.setparams(wav.getparams())
                for buf in chunks(1):
                    if width == 1:
                        data = buf.translate(table)
                    else:
                        data = array("h", (table[v + 32768] for v in buf))
                        if sys.byteorder == "big":
                            data.byteswap()
                    dest.writeframesraw(data)
                check_cancel(cancel)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return target, 20 * math.log10(gain)
