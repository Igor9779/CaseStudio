"""Cross-runtime identity for the JSON value model, independent of JSON formatting."""

import hashlib
import json
import math
import struct


def canonical_bytes(value):
    chunks = []

    def string(value):
        if not value.isascii():
            value = value.encode("utf-16-be", "surrogatepass").decode("utf-16-be", "surrogatepass")
        return json.dumps(value, ensure_ascii=False).encode("utf-8", "backslashreplace")

    def write(item):
        if item is None:
            chunks.append(b"null")
        elif type(item) is bool:
            chunks.append(b"true" if item else b"false")
        elif type(item) in (int, float):
            if abs(item) > 2**53 - 1 or not math.isfinite(item):
                raise ValueError("Number is outside the canonical binary64 range.")
            chunks.extend((b"n", struct.pack(">d", float(item or 0)).hex().encode("ascii")))
        elif isinstance(item, str):
            chunks.append(string(item))
        elif isinstance(item, list):
            chunks.append(b"[")
            for index, child in enumerate(item):
                if index:
                    chunks.append(b",")
                write(child)
            chunks.append(b"]")
        elif isinstance(item, dict):
            chunks.append(b"{")
            for index, key in enumerate(sorted(item, key=lambda key: key.encode("utf-16-be", "surrogatepass"))):
                if index:
                    chunks.append(b",")
                chunks.extend((string(key), b":"))
                write(item[key])
            chunks.append(b"}")
        else:
            raise ValueError("Expected JSON values.")

    write(value)
    return b"".join(chunks)


def digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()
