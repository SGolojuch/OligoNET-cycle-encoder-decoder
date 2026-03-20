#!/usr/bin/env python3
"""
OligoNET cycle decode/encode

# Decode ABIF → CSV
python cycle.py decode "<input_abif_without_extension>" "<output.csv>"

# Encode CSV → ABIF
python cycle.py encode "<input.csv>" "<output>"
"""

from __future__ import annotations
import struct, csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple, Iterable, Optional

# -------------------------
# mappings
# -------------------------

NUM_TO_NAME: Dict[int, str] = {
    # CONTROL
    103: "Wait",
    104: "Interrupt",
    105: "Start Detrityl",
    106: "Begin",
    107: "End",
    108: "Block to Col",
    109: "Waste - Port",
    110: "Waste - Bottle",
    112: "Trityl Advance",
    113: "End Advance",
    120: "Advance FC",
    121: "Relay 1 On",
    122: "Relay 1 Off",
    123: "Relay 1 Pulse",
    124: "Relay 2 On",
    125: "Relay 2 Off",
    126: "Relay 2 Pulse",
    127: "Relay 3 On",
    128: "Relay 3 Off",
    129: "Relay 3 Pulse",
    130: "Relay 4 On",
    131: "Relay 4 Off",
    132: "Relay 4 Pulse",
    133: "Relay 5 On",
    134: "Relay 5 Off",
    135: "Monitor Trityls",
    136: "Monitor noise",
    137: "Stop monitor",
    167: "If Monitoring",
    168: "If not Monitoring",
    169: "End Monitoring",

    # BOTTLE CONTROL
    150: "Bottle01 On",
    151: "Bottle01 Off",
    152: "Bottle02 On",
    153: "Bottle02 Off",
    154: "Bottle03 On",
    155: "Bottle03 Off",
    156: "Bottle04 On",
    157: "Bottle04 Off",
    158: "Bottle05 On",
    159: "Bottle05 Off",
    160: "Bottle06 On",
    161: "Bottle06 Off",
    162: "Bottle07 On",
    163: "Bottle07 Off",
    164: "Bottle08 On",
    165: "Bottle08 Off",

    # PRIME DELIVERY LINES
    50: "A to Waste",
    51: "G to Waste",
    52: "C to Waste",
    53: "T to Waste",
    54: "5 to Waste",
    55: "6 to Waste",
    56: "7 to Waste",
    57: "8 to Waste",
    58: "Tet to Waste",
    59: "10 to Waste",
    60: "11 to Waste",
    61: "12 to Waste",
    62: "14 to Waste",
    63: "15 to Waste",
    64: "18 to Waste",
    65: "19 to Waste",
    101: "Phos Prep",
    102: "Cap Prep",
    115: "Prep 10",
    116: "Prep 14",
    117: "Prep 15",
    118: "Prep 18",
    119: "Prep 18 + 19",

    # ARGON FLUSHES
    1: "Block flush",
    2: "Reverse flush",
    3: "Trityl Flush",
    4: "Flush to Waste",
    5: "Flush to Collect",
    6: "Flush to A",
    7: "Flush to G",
    8: "Flush to C",
    9: "Flush to T",
    10: "Flush to 5",
    11: "Flush to 6",
    12: "Flush to 7",
    13: "Flush to 8",
    14: "Flush to Bases",
    15: "Flush to Tet",
    16: "Flush to 10",
    17: "Flush to 11+12",
    18: "Flush to 14+15",
    19: "Flush to 18",
    20: "Flush to 11",
    21: "Flush to 12",
    22: "Flush to 14",
    23: "Flush to 15",
    24: "Flush to 19",

    # REAGENTS TO RESERVOIRS
    70: "18 to A",
    71: "18 to G",
    72: "18 to C",
    73: "18 to T",
    74: "18 to 5",
    75: "18 to 6",
    76: "18 to 7",
    77: "18 to 8",
    78: "18 to Tet",
    79: "18 to 10",
    80: "18 to 11",
    81: "18 to 12",
    82: "18 to 11+12",
    83: "18 to 14",
    84: "18 to 15",
    85: "18 to 14+15",
    86: "18 to Bases",
    90: "15 to A",
    91: "15 to G",
    92: "15 to C",
    93: "15 to T",
    94: "15 to bases",

    # REAGENTS TO COLUMN
    25: "A to Column",
    26: "G to Column",
    27: "C to Column",
    28: "T to Column",
    29: "5 to Column",
    30: "6 to Column",
    31: "7 to Column",
    32: "8 to Column",
    33: "B+Tet to Column",
    34: "Tet to Column",
    35: "5+Tet to Column",
    36: "10 to Collect",
    37: "11 to Column",
    38: "12 to Column",
    39: "Cap to Column",
    40: "14 to Column",
    41: "15 to Column",
    42: "18 to Column",
    43: "Push to Column",
    44: "19 to Column",

    # VENTING
    100: "10 Vent",
    111: "Block Vent",
    114: "Vent Bases",

    # COLUMN CONTROL
    140: "Column 1 On",
    141: "Column 1 Off",
    142: "Column 2 On",
    143: "Column 2 Off",
    144: "Column 3 On",
    145: "Column 3 Off",
    146: "Column 4 On",
    147: "Column 4 Off",

    # AUTODILUTE
    170: "Dilute 'A'",
    171: "Dilute 'G'",
    172: "Dilute 'C'",
    173: "Dilute 'T'",
    174: "Dilute '5'",
    175: "Dilute '6'",
    176: "Dilute '7'",
    177: "Dilute '8'",
}

ACTIVE_BIT_LABELS: List[Tuple[int, str]] = [
    (1, "A"),
    (2, "G"),
    (4, "C"),
    (8, "T"),
    (16, "5"),
    (32, "6"),
    (64, "7"),
    (128, "8"),
]

SAFE_TO_TEXT: Dict[int, str] = {0: "No", 1: "Yes"}
TEXT_TO_SAFE: Dict[str, int] = {"no": 0, "yes": 1, "0": 0, "1": 1}

# -------------------------
# ABIF structs
# -------------------------
DIR_STRUCT = ">4sIHHIIII"  # name(4), number, etype, esize, numelem, datasize, dataoffset, handle
DIR_SIZE = struct.calcsize(DIR_STRUCT)

@dataclass
class AbifDir:
    tag: str
    number: int
    etype: int
    elem_size: int
    num_elem: int
    data_size: int
    data_offset: int
    handle: int

    @classmethod
    def from_bytes(cls, b: bytes) -> "AbifDir":
        name, num, et, es, ne, ds, do, dh = struct.unpack(DIR_STRUCT, b)
        return cls(name.decode('ascii', 'replace'), num, et, es, ne, ds, do, dh)

    def to_bytes(self) -> bytes:
        return struct.pack(DIR_STRUCT,
                           self.tag.encode('ascii'), self.number, self.etype,
                           self.elem_size, self.num_elem, self.data_size,
                           self.data_offset, self.handle)

@dataclass
class AbifFile:
    version: int
    root_dir: AbifDir
    dirs: List[AbifDir]
    blob: bytearray

    @classmethod
    def load(cls, path: Path) -> "AbifFile":
        data = bytearray(path.read_bytes())
        if data[:4] != b"ABIF":
            raise ValueError("Not an ABIF file")
        version = struct.unpack(">H", data[4:6])[0]
        root = AbifDir.from_bytes(data[6:6+DIR_SIZE])
        # directory table
        count = root.data_size // root.elem_size
        dirs = []
        for i in range(count):
            off = root.data_offset + i*root.elem_size
            entry = AbifDir.from_bytes(data[off:off+DIR_SIZE])
            dirs.append(entry)
        return cls(version, root, dirs, data)

    def find(self, tag: str, number: int = 1) -> Optional[AbifDir]:
        for d in self.dirs:
            if d.tag == tag and d.number == number:
                return d
        return None

    def read_block(self, d: AbifDir) -> bytes:
        return bytes(self.blob[d.data_offset : d.data_offset + d.data_size])

# -------------------------
# CycS helpers
# -------------------------

def active_bits_to_text(v: int) -> str:
    if v == 0:
        return ""
    out = []
    for bit, label in ACTIVE_BIT_LABELS:
        if v & bit:
            out.append(label)
    return "".join(out)

def active_text_to_bits(text: str) -> int:
    """Parse ACTIVE from CSV.
    - If the string is made ONLY of label chars (AGCT5678), treat it as a label mask.
      This makes '5' -> bit 16, '6' -> 32, etc.
    - Else, if it's purely digits (e.g., '255', '0', '16'), treat as numeric bitmask.
    - Else, accumulate any recognized label characters present.
    """
    if text is None:
        return 0
    t = str(text).strip()
    if t == "" or t in ("-", "None", "none"):
        return 0

    labels = [label for _, label in ACTIVE_BIT_LABELS]
    label_set = set(x.upper() for x in labels)
    char_to_bit = {label: bit for bit, label in ACTIVE_BIT_LABELS}

    if all(ch.upper() in label_set for ch in t):
        v = 0
        for ch in t.upper():
            v |= char_to_bit[ch]
        return v

    if t.isdigit():
        return int(t)

    v = 0
    for ch in t.upper():
        if ch in char_to_bit:
            v |= char_to_bit[ch]
    return v

def safe_to_text(v: int) -> str:
    return SAFE_TO_TEXT.get(int(v), str(v))

def text_to_safe(text: str) -> int:
    if text is None:
        return 0
    t = str(text).strip().lower()
    return TEXT_TO_SAFE.get(t, 1 if t in ("y","true","t") else 0)

def num_to_name(num: int) -> str:
    return NUM_TO_NAME.get(int(num), f"UNKNOWN {num}")

def read_cycs(dir_bytes: bytes) -> List[Tuple[int,int,int,int]]:
    out = []
    for i in range(0, len(dir_bytes), 8):
        if i + 8 > len(dir_bytes):
            break
        num, timex10, active, safe = struct.unpack(">4H", dir_bytes[i:i+8])
        out.append((num, timex10, active, safe))
    return out

def write_cycs(rows: Iterable[Tuple[int,int,int,int]]) -> bytes:
    buf = bytearray()
    for num, timex10, active, safe in rows:
        buf.extend(struct.pack(">4H", int(num), int(timex10), int(active), int(safe)))
    return bytes(buf)

# -------------------------
# Public API
# -------------------------

def decode_to_csv(abif_path: Path, csv_path: Path) -> None:
    abif = AbifFile.load(abif_path)
    cyc = abif.find("CycS", 1)
    if not cyc:
        raise RuntimeError("CycS:1 not found")
    data = abif.read_block(cyc)
    rows = read_cycs(data)

    out_rows: List[Dict[str, str]] = []
    for num, timex10, active, safe in rows:
        out_rows.append({
            "FUNCTION NAME": num_to_name(num),
            "NUM": str(num),
            "TIME": f"{timex10/10:.1f}",
            "ACTIVE": active_bits_to_text(active),
            "SAFE": safe_to_text(safe),
        })

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["FUNCTION NAME","NUM","TIME","ACTIVE","SAFE"])
        w.writeheader()
        w.writerows(out_rows)  # preserves file order

def _csv_to_rows(csv_path: Path) -> List[Tuple[int,int,int,int]]:
    rows_csv = []
    with csv_path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for i, row in enumerate(r, start=1):
            num_s = (row.get("NUM") or "").strip()
            if not num_s:
                fname = (row.get("FUNCTION NAME") or "").strip()
                inv = {v: k for k, v in NUM_TO_NAME.items()}
                if fname in inv:
                    num = inv[fname]
                else:
                    raise ValueError(f"Row {i}: NUM missing and FUNCTION NAME not recognized: {fname!r}")
            else:
                num = int(float(num_s))
            timex10 = int(round(float((row.get("TIME") or "0").strip()) * 10.0))
            active = active_text_to_bits(row.get("ACTIVE") or "")
            safe = text_to_safe(row.get("SAFE") or "No")
            rows_csv.append((num, timex10, active, safe))
    return rows_csv  # preserve CSV order

def encode(csv_path: Path, out_path: Path) -> None:
    """Build a minimal ABIF containing only tdir + CycS.
    Layout:
      - Bytes 0..3: 'ABIF'
      - 4..5: version (101)
      - 6..33: root tdir (tdir:1) pointing to directory table at 128
      - 128..: directory table (32 entries, 28 bytes each)
      - 1024..: CycS data payload (8 bytes * row_count), written EXACTLY in CSV order
    """
    rows = _csv_to_rows(csv_path)
    payload = write_cycs(rows)

    version = 101
    DIR_COUNT = 32
    DIR_OFFSET = 128
    DATA_OFFSET = 1024

    blob = bytearray()
    blob.extend(b"ABIF")
    blob.extend(struct.pack(">H", version))

    root = AbifDir("tdir", 1, 1023, 28, 1, DIR_COUNT*DIR_SIZE, DIR_OFFSET, 0)
    blob.extend(root.to_bytes())

    if len(blob) < DIR_OFFSET:
        blob.extend(b"\x00" * (DIR_OFFSET - len(blob)))

    dir_table = bytearray(DIR_COUNT * DIR_SIZE)
    cyc = AbifDir("CycS", 1, 1024, 8, len(payload)//8, len(payload), DATA_OFFSET, 0)
    dir_table[0:DIR_SIZE] = cyc.to_bytes()
    blob.extend(dir_table)

    if len(blob) < DATA_OFFSET:
        blob.extend(b"\x00" * (DATA_OFFSET - len(blob)))

    blob.extend(payload)
    out_path.write_bytes(blob)

# -------------------------
# CLI
# -------------------------

def _main(argv: List[str]) -> int:
    import sys
    if len(argv) < 2 or argv[1] not in ("decode","encode"):
        print("Usage:\n  decode <input_abif> <output.csv>\n  encode <input.csv> <output_abif>")
        return 2
    cmd = argv[1]
    if cmd == "decode":
        if len(argv) != 4:
            print("Usage: decode <input_abif> <output.csv>")
            return 2
        decode_to_csv(Path(argv[2]), Path(argv[3]))
        print(f"Wrote CSV to {argv[3]}")
        return 0
    if cmd == "encode":
        if len(argv) != 4:
            print("Usage: encode <input.csv> <output_abif>")
            return 2
        encode(Path(argv[2]), Path(argv[3]))
        print(f"Wrote ABIF to {argv[3]}")
        return 0
    return 0

if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv))
