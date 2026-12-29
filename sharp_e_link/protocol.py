"""Prepare documented TEXT/SIO and monitor Intel HEX streams, without hardware I/O."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from .i18n import LocalizedError, tr

SC = ("PC-E500", "PC-E500S", "PC-E550", "PC-E650")
Z80 = ("PC-E200", "PC-E220")
MODELS = SC + Z80
MAX_FILE_BYTES = 256 * 1024
EOF = b"\x1a"


class FormatError(LocalizedError, ValueError):
    """An input cannot safely be sent in the selected format."""


@dataclass(frozen=True)
class PreparedFile:
    name: str
    kind: str
    lines: tuple[bytes, ...]
    preview: str
    note: str = ""
    start: int | None = None
    end: int | None = None
    data_bytes: int = 0
    reserve_limit: int = 0x77E0

    @property
    def wire(self) -> bytes:
        return b"".join(self.lines) + EOF

    @property
    def size(self) -> int:
        return sum(map(len, self.lines)) + 1

    @property
    def reserve_end(self) -> int:
        assert self.end is not None
        return min(self.end | 0xFF, self.reserve_limit)


def read_source(path: Path) -> str:
    if path.stat().st_size > MAX_FILE_BYTES:
        raise FormatError("file_large")
    raw = path.read_bytes()
    try:
        # A UTF-8 BOM is a file encoding marker, never part of the Sharp stream.
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FormatError("not_text") from None


def clean_lines(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Some Sharp exports contain the DOS/SIO terminator. Accept only at EOF.
    text = text.rstrip("\n")
    if text.endswith("\x1a"):
        text = text[:-1].rstrip("\n")
    if "\x1a" in text:
        raise FormatError("embedded_eof")
    if not text.strip():
        raise FormatError("file_empty")
    for line_no, line in enumerate(text.split("\n"), 1):
        for char in line:
            if not (32 <= ord(char) <= 126):
                raise FormatError("non_ascii", line=line_no, char=char)
    return text.split("\n")


def intel_record(address: int, data: bytes, record_type: int = 0) -> str:
    body = bytes((len(data), address >> 8, address & 255, record_type)) + data
    return ":" + (body + bytes((-sum(body) & 255,))).hex().upper()


def parse_hex(lines: list[str]) -> tuple[list[str], int, int, int]:
    normalized: list[str] = []
    memory: dict[int, int] = {}
    eof_seen = False
    for line_no, original in enumerate(lines, 1):
        line = original.strip()
        if not line:
            continue
        if eof_seen:
            raise FormatError("hex_after_eof", line=line_no)
        if not re.fullmatch(r":[0-9a-fA-F]+", line) or len(line) % 2 != 1:
            raise FormatError("hex_invalid", line=line_no)
        record = bytes.fromhex(line[1:])
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) & 255:
            raise FormatError("hex_checksum", line=line_no)
        count, hi, lo, kind = record[:4]
        address = hi * 256 + lo
        if kind == 1:
            if count or address:
                raise FormatError("hex_bad_eof")
            eof_seen = True
        elif kind == 0:
            if not count:
                raise FormatError("hex_empty_record")
            if address < 0x0100 or address + count > 0x77E1:
                raise FormatError("hex_range")
            for offset, value in enumerate(record[4:-1]):
                location = address + offset
                if location in memory:
                    raise FormatError("hex_overlap", address=location)
                memory[location] = value
        else:
            raise FormatError("hex_type", kind=kind)
        normalized.append(line.upper())
    if not eof_seen or not memory:
        raise FormatError("hex_missing_eof")
    return normalized, min(memory), max(memory), len(memory)


def prepare(text, name="program.bas", mode="basic", model="PC-E500", language="fr"):
    if len(text)>MAX_FILE_BYTES:
        raise FormatError("file_large")
    lines=[line for line in clean_lines(text) if line.strip()]
    if mode!="basic" or model not in MODELS:
        raise FormatError("unsupported")
    previous=-1
    for i,line in enumerate(lines,1):
        m=re.fullmatch(r"\s*(\d{1,5})(?!\d)\s*(\S.*)",line)
        if not m or not previous<int(m[1])<=65279:
            raise FormatError("bad_basic_line",line=i)
        previous=int(m[1])
        if len(line)>255:
            raise FormatError("long_line")
    if model not in ("PC-E500","PC-E500S") and "CALL &BFA00" in text.upper() and "REM @Z" in text.upper():
        raise FormatError("wrong_loader")
    return PreparedFile(name,'basic',tuple((s+'\r\n').encode('ascii') for s in lines),'\n'.join(lines))


def parse_address(value):
    field=re.sub(r'^(?:0x|&h?|\$)','',value.strip(),flags=re.I)
    if not re.fullmatch('[a-fA-F0-9]{1,5}',field):
        raise FormatError('bad_address',value=value)
    return int(field,16)


def image_info(data):
    if len(data)<=16 or data[:5]!=bytes.fromhex('FF 00 06 01 10') or int.from_bytes(data[5:8],'little')!=len(data)-16:
        raise FormatError("bad_img")
    address=int.from_bytes(data[8:11],'little')
    entry=int.from_bytes(data[11:14],'little')
    return address,(address if entry in (0xffffff,0xfffff,0) else entry),data[16:]


def machine_file(path,data,model,address,entry,language='fr'):
    from .loader import ListingTooLarge, encode
    suffix=path.suffix.lower()
    if not data or len(data)>MAX_FILE_BYTES:
        raise FormatError("file_empty" if not data else "file_large")
    if model in Z80:
        if suffix in ('.hex','.ihx'):
            try:
                lines,address,end,size=parse_hex(clean_lines(data.decode('utf-8-sig')))
            except UnicodeDecodeError:
                raise FormatError("not_text") from None
            if entry is None:
                entry=address
            memory={}
            for rec in lines[:-1]:
                r=bytes.fromhex(rec[1:])
                memory.update((int.from_bytes(r[1:3],'big')+i,v) for i,v in enumerate(r[4:-1]))
            if entry not in memory:
                raise FormatError("binary_range")
            lines=[intel_record(int(rec[3:7],16)+i,bytes.fromhex(rec[9:-2])[i:i+16])
                   for rec in lines[:-1] for i in range(0,int(rec[1:3],16),16)]+[":00000001FF"]
        elif suffix=='.bin':
            size=len(data)
            end=address+size-1
            if not 0x100<=address<=entry<=end<=0x77e0:
                raise FormatError("binary_range")
            lines=[intel_record(address+i,data[i:i+16]) for i in range(0,size,16)]+[":00000001FF"]
        else:
            raise FormatError("binary_suffix")
        if end>0x77e0:
            raise FormatError("binary_range")
        hint=tr(language,'z_load',reserve=min(end|255,0x77e0),entry=entry)
        return PreparedFile(path.name,'Intel HEX',tuple((l+'\r\n').encode() for l in lines),
                            '\n'.join(lines),hint,address,end,size)
    if model not in ("PC-E500","PC-E500S"):
        raise FormatError('only_basic')
    if suffix=='.img':
        address,default,data=image_info(data)
        if entry is None:entry=default
    elif suffix!='.bin':
        raise FormatError('binary_suffix')
    end=address+len(data)-1
    if not 0xb8000<=address<=entry<=end<0xbfa00:
        raise FormatError('binary_range')
    page=(address>>8)&255
    try:
        listing=encode(data,language.upper(),address)
    except ListingTooLarge as exc:
        raise FormatError("listing_size") from exc
    reserve=f'POKE &BFE03,&1A,&FD,&0B,0,&{0xfc-page:02X},0:CALL &FFFD8'
    hint=tr(language,"sc_load",reserve=reserve,page=page,entry=entry)
    dump='\n'.join(f'{address+i:05X}   '+data[i:i+16].hex(' ').upper() for i in range(0,len(data),16))
    return PreparedFile(path.name,suffix[1:].upper()+' → BASIC',tuple(listing.splitlines(True)),
                        dump+'\n\n'+listing.decode('ascii'),hint,address,end,len(data))
