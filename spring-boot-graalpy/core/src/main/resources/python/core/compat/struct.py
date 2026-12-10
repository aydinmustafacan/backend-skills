"""A pure-Python `struct` for GraalPy 23.1 (the Java 17 build), whose `struct` is a C module that needs GraalVM's
LLVM runtime. bootstrap.py puts it in sys.modules["struct"] only when `import struct` fails, so base64, secrets
and application code import `struct` as usual.

Supports byte order/size prefixes (@ = < > !), repeat counts, and the integer, bool, bytes and padding codes:
x c b B ? h H i I l L q Q n N s p. Float codes (e f d) raise struct.error: use the Java 21/25 build for them.
"""
import re

__all__ = ["calcsize", "pack", "pack_into", "unpack", "unpack_from", "iter_unpack", "Struct", "error"]


class error(Exception):
    pass


_SIZES = {"x": 1, "c": 1, "b": 1, "B": 1, "?": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 4, "L": 4,
          "q": 8, "Q": 8, "n": 8, "N": 8, "s": 1, "p": 1}
_NATIVE_SIZES = {**_SIZES, "l": 8, "L": 8}  # 64-bit Linux/macOS
_SIGNED = set("bhilqn")
_TOKEN = re.compile(r"\s*(\d*)([xcbB?hHiIlLqQnNspefd])")


def _parse(fmt):
    if isinstance(fmt, bytes):
        fmt = fmt.decode("ascii")
    order, native = "big", False
    if fmt[:1] in "@=<>!":
        prefix, fmt = fmt[0], fmt[1:]
        order = "little" if prefix in "<=@" else "big"
        native = prefix == "@"
    else:
        order, native = "little", True  # no prefix means native (@): little-endian on supported platforms
    sizes = _NATIVE_SIZES if native else _SIZES
    items, offset, pos = [], 0, 0
    while pos < len(fmt.rstrip()):
        match = _TOKEN.match(fmt, pos)
        if not match:
            raise error(f"bad char in struct format: {fmt[pos:].strip()[:1]!r}")
        count, code = int(match.group(1)) if match.group(1) else 1, match.group(2)
        pos = match.end()
        if code in "efd":
            raise error(f"format {code!r} is not supported by the Java 17 build's struct stand-in")
        size = sizes[code]
        if native and code not in "xcbB?sp":
            offset += -offset % size  # native alignment
        if code in "sp":
            items.append((code, count, offset))
            offset += count
        else:
            for _ in range(count):
                items.append((code, size, offset))
                offset += size
    return order, items, offset


def calcsize(fmt):
    return _parse(fmt)[2]


def _pack_items(order, items, size, values):
    out = bytearray(size)
    fields = [i for i in items if i[0] != "x"]
    if len(values) != len(fields):
        raise error(f"pack expected {len(fields)} items for packing (got {len(values)})")
    for (code, width, offset), value in zip(fields, values):
        if code in "sp":
            data = bytes(value)
            if code == "p":
                data = bytes([min(len(data), width - 1, 255)]) + data[:width - 1]
            out[offset:offset + width] = data[:width].ljust(width, b"\0")
        elif code == "c":
            if not isinstance(value, (bytes, bytearray)) or len(value) != 1:
                raise error("char format requires a bytes object of length 1")
            out[offset] = value[0]
        elif code == "?":
            out[offset] = 1 if value else 0
        else:
            if not isinstance(value, int):
                raise error("required argument is not an integer")
            try:
                out[offset:offset + width] = value.to_bytes(width, order, signed=code in _SIGNED)
            except OverflowError:
                raise error(f"'{code}' format requires a value that fits in {width} byte(s)") from None
    return bytes(out)


def _unpack_items(order, items, buffer):
    values = []
    for code, width, offset in items:
        chunk = bytes(buffer[offset:offset + width])
        if code == "x":
            continue
        if code == "s":
            values.append(chunk)
        elif code == "p":
            values.append(chunk[1:1 + min(chunk[0], width - 1)] if chunk else b"")
        elif code == "c":
            values.append(chunk)
        elif code == "?":
            values.append(chunk != b"\0")
        else:
            values.append(int.from_bytes(chunk, order, signed=code in _SIGNED))
    return tuple(values)


class Struct:
    def __init__(self, format):
        self.format = format
        self._order, self._items, self.size = _parse(format)

    def pack(self, *values):
        return _pack_items(self._order, self._items, self.size, values)

    def pack_into(self, buffer, offset, *values):
        buffer[offset:offset + self.size] = self.pack(*values)

    def unpack(self, buffer):
        if len(buffer) != self.size:
            raise error(f"unpack requires a buffer of {self.size} bytes")
        return _unpack_items(self._order, self._items, buffer)

    def unpack_from(self, buffer, offset=0):
        if len(buffer) - offset < self.size:
            raise error(f"unpack_from requires a buffer of at least {self.size + offset} bytes")
        return _unpack_items(self._order, self._items, memoryview(buffer)[offset:offset + self.size])

    def iter_unpack(self, buffer):
        if self.size == 0 or len(buffer) % self.size:
            raise error(f"iterative unpacking requires a buffer of a multiple of {self.size} bytes")
        return (self.unpack(buffer[i:i + self.size]) for i in range(0, len(buffer), self.size))


def pack(fmt, *values):
    return Struct(fmt).pack(*values)


def pack_into(fmt, buffer, offset, *values):
    Struct(fmt).pack_into(buffer, offset, *values)


def unpack(fmt, buffer):
    return Struct(fmt).unpack(buffer)


def unpack_from(fmt, buffer, offset=0):
    return Struct(fmt).unpack_from(buffer, offset)


def iter_unpack(fmt, buffer):
    return Struct(fmt).iter_unpack(buffer)
