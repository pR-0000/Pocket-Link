"""Offline round trips for third-party listings, IOCS images and Z80 HEX."""
import tempfile
import unittest
from pathlib import Path
from pocket.config import load_settings, save_settings
from sharp_e_link.protocol import (FormatError, MODELS, clean_lines, intel_record,
    machine_file, parse_address, parse_hex, prepare, read_source)


class ProgramFormats(unittest.TestCase):
    def test_listing(self):
        for model in MODELS:
            file = prepare('\n10PRINT "HELLO"\r20 END\n\x1a\n',model=model)
            self.assertEqual(file.wire,b'10PRINT "HELLO"\r\n20 END\r\n\x1a')
            self.assertEqual(file.size,len(file.wire))

    def test_invalid_listing(self):
        for s in ('', 'PRINT', '10 A\n10 B', '22 END\n10 A', '10 ', '100000 END',
                  '10 \x1aHELLO','20 REM É','10 '+('A'*253)):
            with self.assertRaises(FormatError): prepare(s)

    def test_addresses(self):
        for s in ('0xbd123','BD123','&hBD123','&BD123','$BD123'):
            self.assertEqual(parse_address(s),0xbd123)
        for s in ('-1','&100000','empty','0x'):
            with self.assertRaises(FormatError): parse_address(s)

    def test_sc(self):
        body=bytes(range(256))
        for model in ('PC-E500','PC-E500S'):
            out=machine_file(Path('demo.bin'),body,model,0xbd011,0xbd012)
            self.assertIn(b'350 PRINT "OK":END',out.wire)
            self.assertIn(b'CHARGEMENT',out.wire)
            self.assertNotIn(b'CALL &BD012',out.wire)
            self.assertIn('&2C,0:CALL',out.note)
            self.assertIn('CALL &BD012',out.note)
            self.assertEqual(out.wire,prepare(out.wire.decode()).wire)
        for model in ('PC-E550','PC-E650','PC-E200','PC-E220'):
            with self.assertRaises(FormatError): prepare(out.wire.decode(),model=model)

    def test_compact_sc(self):
        body=b'ABCD'*2222
        out=machine_file(Path('demo.bin'),body,'PC-E500',0xbc137,0xbc137)
        self.assertIn(b'350 PRINT "OK":END',out.wire)
        self.assertLessEqual(len(out.wire)-1+2048,0x4100)
        self.assertEqual(out.wire,prepare(out.wire.decode()).wire)
        with self.assertRaises(FormatError):
            machine_file(Path('large.bin'),bytes(range(256))*40,'PC-E500',0xbd000,0xbd000)

    def test_img(self):
        body=b'\x00'*32+b'\x07'
        header=bytes.fromhex('ff 00 06 01 10 21 00 00 00 d0 0b 01 d0 0b 00 00')
        for bad in (header,bytes(50),header+body[:-1],header+body+b'!'):
            with self.assertRaises(FormatError): machine_file(Path('a.img'),bad,'PC-E500',0,None)
        img=machine_file(Path('a.img'),header+body,'PC-E500',0,None,'en')
        self.assertIn('CALL &BD001',img.note)
        self.assertEqual(img.wire,machine_file(Path('a.bin'),body,'PC-E500',0xbd000,0xbd001,'en').wire)

    def test_memory_boundaries(self):
        for model,start,entry in (('PC-E500',0xbf9ff,0xbf9ff),('PC-E550',0xbd000,0xbd000),
                                  ('PC-E500',0xb8000,0xb8000),('PC-E500',0xbd000,0xbd100),
                                  ('PC-E200',0x77e0,0x77e0),('PC-E220',0x100,0x40)):
            with self.assertRaises(FormatError):
                machine_file(Path('a.bin'),b'\0'*42,model,start,entry)

    def test_hex(self):
        text=intel_record(0x110,bytes(range(42)))+'\n:00000001FF\n'
        for model in ('PC-E200','PC-E220'):
            hx=machine_file(Path('a.ihx'),text.encode(),model,0,None)
            binfile=machine_file(Path('a.bin'),bytes(range(42)),model,0x110,0x110)
            self.assertEqual(hx.wire,binfile.wire)
            self.assertEqual(parse_hex(clean_lines(hx.wire.decode()))[1:],(0x110,0x139,42))
            self.assertIn('USER01FF',hx.note)
            for s in (text[:-8], text.replace('000102','010102'),text[:text.index('\n')+1]+text):
                with self.assertRaises(FormatError): machine_file(Path('a.ihx'),s.encode(),model,0,None)

    def test_preferences_and_bom(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'app.ini'
            save_settings(src,dict(language='en',model='PC-E220',port='COM4'))
            self.assertEqual(load_settings(src)['port'],'COM4')
            src.write_bytes(b'\xef\xbb\xbf10 END')
            self.assertEqual(read_source(src),'10 END')

