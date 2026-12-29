"""Build a self-contained BASIC installer for a 32 KB PC-E500 or PC-E500S."""
from collections import Counter
import re

# XASM unpack.asm -TB, excluding the 6-byte object header. All immediates
# below are initially zero, including the 18 entries in COMMON_BYTES.
TEMPLATE = bytes.fromhex("""
b2 37 b3 37 b4 37 b5 37 30 80 fb b0 37 30 71 fb 7f 30 82 60 b2 37 30 82
62 b2 37 30 82 64 b2 37 30 82 66 b2 37 30 cd 60 00 00 30 cc 67 00 08 00
a8 ff fb 0b 0d 00 00 00 0b 00 00 0c 00 00 00 30 a4 62 30 80 63 60 81 16
be fb 90 34 60 23 1b 11 90 34 60 00 1b 17 90 34 60 00 1b 1d 90 34 60 23
1b 23 30 a4 62 30 80 63 60 00 17 be fb 90 24 60 40 1b 11 90 04 60 5a 1b
17 6c 04 90 24 60 00 1b 1f 90 24 60 00 1b 25 30 a4 62 30 80 63 60 00 17
be fb 90 24 60 21 18 93 60 2a 18 7b 60 51 18 51 60 52 18 53 60 30 16 be
fb 60 3a 1c 0d 60 53 1c 3a 60 5b 17 be fb 48 49 12 02 48 30 30 a4 62 30
a0 65 0a 00 00 30 80 65 0c d9 fa 0b 45 42 90 04 30 84 62 30 cc 66 01 12
24 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 30 cc 66 01 12
40 30 cc 66 04 12 04 30 cc 66 10 08 00 b0 25 30 42 60 30 a0 60 30 42 61
30 a0 61 7c 03 18 94 30 7d 66 1b 19 02 87 fa 90 24 48 41 60 10 1e 9f 40
04 30 a0 66 0a 00 00 90 24 12 06 30 cc 66 00 90 24 48 41 60 10 1e 87 46
00 46 00 46 00 46 00 30 a0 65 90 24 48 41 60 10 1e 74 30 7f 65 30 65 66
ff 18 45 30 65 66 fe 19 5c 60 00 18 61 ac fc fb 0b fd 45 4d 42 30 a4 62
30 80 63 60 00 1c 4f 1a 07 30 80 62 60 00 1c 46 90 24 b0 25 30 42 60 30
a0 60 30 42 61 30 a0 61 7c 03 18 17 30 7d 66 1b 19 8c fc fb 0b 02 87 fa
30 6f 61 1a 21 30 6d 67 02 62 fa 30 80 67 60 00 1a 14 30 80 60 60 00 1a
0d 30 80 61 60 00 1a 06 08 01 a8 ff fb 0b 92 27 30 a2 66 92 27 30 a2 64
92 27 30 a2 62 92 27 30 a2 60 90 27 30 a0 fb 95 27 94 27 93 27 92 27 9f
07
""")
ORIGIN = 0xbfa00
ALPHABET = "0123456789STUVWXYZ"
# At BD000h this allows a 17,200-byte ASCII listing before tokenization.
BASIC_HEADROOM = 3280


class ListingTooLarge(ValueError):
    """The encoded program will not fit below the reserved area."""


def pair(value):
    return chr(65 + (value >> 4)) + chr(65 + (value & 15))


def pack(body, tokens):
    """Choose whole codes so no BASIC line splits a byte or a back-reference."""
    cost = [0] * (len(body) + 1)
    steps = {}
    for i in reversed(range(len(body))):
        code = tokens.get(body[i], pair(body[i]))
        best = (len(code) + cost[i+1], 1, code)
        for n, letter in ((4, "Q"), (16, "R")):
            if body.startswith(bytes(n), i) and 1 + cost[i+n] <= best[0]:
                best = (1 + cost[i+n], n, letter)
        # One length digit, two distance digits. Overlap is intentional.
        for n in range(4, min(19, len(body)-i) + 1):
            prev = body.rfind(body[i:i+n], max(0, i-255), i+n-1)
            if prev < 0:
                break
            if 4 + cost[i+n] < best[0]:
                best = (4 + cost[i+n], n, "*" + chr(65+n-4) + pair(i-prev))
        cost[i], n, code = best
        steps[i] = n, code

    i = a = b = 0
    rows = []
    while i < len(body):
        block = ""
        while i < len(body) and len(block) < 62:
            n, code = steps[i]
            if len(block) + len(code) > 63:
                break
            block += code
            for value in body[i:i+n]:
                a = (a + value) & 255
                b = (b + a) & 255
            i += n
        rows.append(block + "!" + pair(b))
    return rows, a, b


def encode(body, lang, address):
    """Return a CRLF listing or raise ListingTooLarge if BASIC lacks RAM."""
    page = (address >> 8) & 255
    freq = Counter(re.sub(b"\0{4,}", b"", body))
    table = bytes(v for v, _ in freq.most_common(len(ALPHABET)))
    tokens = dict(zip(table, ALPHABET))
    rows, a, b = pack(body, tokens)
    tag = pair(((a & 15) << 4) | (b & 15))
    # Scan backwards from the highest possible marker, even if a partial
    # transfer remains below the BASIC program. Ignore the line headers
    # when computing this upper bound, since tokenization can change them.
    boundary = address & ~255
    limit = boundary - sum(4 + len(row) for row in rows)
    if len(rows) > 256 or limit < 0xb8100:
        raise ListingTooLarge

    core = bytearray(TEMPLATE)
    core[53:56] = address.to_bytes(3, "little")
    core[57:59] = len(body).to_bytes(2, "little")
    core[60:63] = limit.to_bytes(3, "little")
    core[105] = core[142] = core[364] = page
    core[373] = address & 255
    core[89] = core[126] = ord(tag[0])
    core[83] = core[132] = ord(tag[1])
    core[217:235] = table.ljust(18, b"\0")
    core[423], core[430], core[437] = len(rows)-1, a, b

    loading, error = (("CHARGEMENT", "ERREUR TRANSFERT") if lang == "FR" else
                      ("LOADING", "TRANSFER ERROR"))
    lines = [f"10 IF PEEK (&BFD1B)<>{page} THEN 900", "20 IF PEEK (&BFD1A)<>0 THEN 900",
             f'30 PRINT "PC-E500 / {loading}"']
    for j in range(0, len(core), 15):
        values = ",".join(f"&{c:02X}" for c in core[j:j+15])
        lines.append(f"{40+j//15*5} POKE &{ORIGIN+j:X},{values}")
    lines += [f"300 S=0:FOR I=0 TO {len(core)-1}",
              "310 S=S+PEEK (&BFA00+I):NEXT I",
              f"320 IF S<>{sum(core)} THEN 910",
              "330 CALL &BFA00", "340 IF PEEK (&BFBFF)<>1 THEN 910",
              '350 PRINT "OK":END', '900 PRINT "RAM ?":END',
              f'910 PRINT "{error}":END', f"999 REM #{tag}#"]
    lines += [f"{1000+i} REM @Z{tag}{row}" for i, row in enumerate(rows)]
    listing = ("\r\n".join(lines) + "\r\n").encode("ascii")
    if len(listing) + BASIC_HEADROOM > boundary - 0xb8000:
        raise ListingTooLarge
    return listing
