"""Immutable artwork publication. A caller publishes the reference only on success."""
from pathlib import Path
import hashlib
import os
import uuid
import struct
import zlib

def verify_png(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 128*1024*1024:
        raise ValueError("Missing or oversized PNG")
    data = p.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Not a PNG")
    offset, header, ended = 8, False, False
    while offset+12 <= len(data):
        size = struct.unpack(">I", data[offset:offset+4])[0]
        kind = data[offset+4:offset+8]
        payload = data[offset+8:offset+8+size]
        if len(payload) != size or offset+size+12 > len(data):
            raise ValueError("Truncated PNG")
        crc = struct.unpack(">I", data[offset+8+size:offset+12+size])[0]
        if zlib.crc32(kind+payload)&0xffffffff != crc:
            raise ValueError("PNG checksum mismatch")
        if kind == b"IHDR":
            if size != 13:
                raise ValueError("Invalid PNG header")
            width,height = struct.unpack(">II", payload[:8])
            if not 0 < width <= 16384 or not 0 < height <= 16384:
                raise ValueError("Unsupported PNG dimensions")
            header = True
        if kind == b"IEND":
            ended = True
            break
        offset += size+12
    if not header or not ended:
        raise ValueError("Incomplete PNG")
    return hashlib.sha256(data).hexdigest()

def publish(source, directory, failpoint=None):
    digest = verify_png(source)
    folder = Path(directory); folder.mkdir(parents=True, exist_ok=True)
    target = folder / (uuid.uuid4().hex + ".png")
    pending = target.with_suffix(".pending")
    try:
        with pending.open("xb") as stream:
            stream.write(Path(source).read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
        if failpoint:
            failpoint("before_publish")
        if verify_png(pending) != digest:
            raise ValueError("Artwork changed during publication")
        os.replace(pending, target)
        return str(target), digest
    finally:
        if pending.exists():
            pending.unlink()

