"""Check the generated PC-E500 installer without a serial port."""
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from sharp_e_link import loader
from sharp_e_link.protocol import machine_file


class Installer(unittest.TestCase):
    def inspect_listing(self, data, address, language):
        raw = machine_file(Path("test.bin"), data, "PC-E500", address, address, language)
        header = (bytes.fromhex("FF 00 06 01 10") + len(data).to_bytes(3, "little")
                  + address.to_bytes(3, "little") * 2 + bytes(2))
        image = machine_file(Path("test.img"), header + data, "PC-E500S", 0, None, language)
        self.assertEqual(raw.wire, image.wire)
        lines = raw.wire[:-1].decode("ascii").splitlines()
        self.assertLessEqual(max(map(len, lines)), 80)
        self.assertEqual([line for line in lines if "CALL " in line], ["330 CALL &BFA00"])
        code = bytearray()
        for line in lines:
            if " POKE " in line:
                addr, *values = [int(x, 16) for x in re.findall(r"&([0-9A-F]+)", line)]
                self.assertEqual(addr, loader.ORIGIN + len(code))
                code.extend(values)
        self.assertLessEqual(len(code), 0xbfbfc - loader.ORIGIN)
        self.assertIn(f"320 IF S<>{sum(code)} THEN 910", lines)
        marker, *rows = [line.split(" REM ")[1] for line in lines if " REM " in line]
        self.assertRegex(marker, r"^#[A-P]{2}#$")
        tag = marker[1:3]
        self.assertTrue(all(r.startswith("@Z"+tag) and r[-3] == "!" for r in rows))
        limit = (address & ~255) - sum(map(len, rows))
        self.assertEqual(int.from_bytes(code[60:63], "little"), limit)
        self.assertEqual(int.from_bytes(code[53:56], "little"), address)
        self.assertEqual(int.from_bytes(code[57:59], "little"), len(data))
        return code, tag, rows, limit

    def test_short_records_and_boundaries(self):
        for addr, data in [(0xbf9ff, b"\x07"), (0xbd000, bytes(4096)),
                           (0xbc137, b"ABCDEF"*1500), (0xbe1fc, bytes(range(256))*6)]:
            with self.subTest(address=hex(addr)):
                self.inspect_listing(data, addr, "fr")

    @unittest.skipUnless(os.environ.get("XASM"), "Set XASM to verify against unpack.asm")
    def test_assembled_decoder(self):
        data = bytes(range(255))*6 + b"abcd"*490 + bytes(21)
        addr = 0xbc137
        code, tag, rows, limit = self.inspect_listing(data, addr, "en")
        freq = Counter(re.sub(b"\0{4,}", b"", data))
        table = bytes(v for v, _ in freq.most_common(18))
        a = b = 0
        for v in data:
            a = (a+v) & 255
            b = (b+a) & 255
        values = dict(DEST_ADDRESS=addr, DEST_LOW=addr & 255, PAGE_HIGH=(addr >> 8) & 255,
                      SEARCH_LIMIT=limit, OUTPUT_BYTES=len(data), TAG_ONE=ord(tag[0]),
                      TAG_TWO=ord(tag[1]), SUM_A=a, SUM_B=b, LAST_LINE=len(rows)-1,
                      COMMON_BYTES=",".join(map(str, table)))
        src = Path(loader.__file__).with_name("unpack.asm").read_text("ascii")
        for key, value in values.items():
            src = src.replace(key, str(value))
        with tempfile.TemporaryDirectory() as d:
            Path(d, "loader.asm").write_text(src, encoding="ascii")
            subprocess.run([os.environ["XASM"], "loader.asm", "-Oloader.obj", "-TB"],
                           cwd=d, capture_output=True, check=True)
            self.assertEqual(Path(d, "loader.obj").read_bytes()[6:], code)
