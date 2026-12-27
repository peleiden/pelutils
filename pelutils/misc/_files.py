"""File and file system related functionality."""

import codecs
import os
import sys
from collections.abc import Generator
from io import DEFAULT_BUFFER_SIZE
from typing import IO, AnyStr, TextIO

# Encodings whose byte order, or for UTF-8 only the presence of a byte order mark, is given by a byte order mark
_BOM_CODECS = {
    "utf-8-sig": ((codecs.BOM_UTF8, "utf-8"),),
    "utf-16": ((codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")),
    "utf-32": ((codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be")),
}


def _encoding_layout(file: TextIO, linesep: str) -> tuple[bytes, int, int, str]:
    """Return the encoded separator, the position at which text starts, the size of a code unit, and the codec of the text."""
    codec = codecs.lookup(file.encoding).name
    start = 0
    if codec in _BOM_CODECS:
        file.buffer.seek(0)
        head = file.buffer.read(4)
        # Without a byte order mark, Python decodes UTF-16 and UTF-32 in native byte order
        bom_codec = "utf-8" if codec == "utf-8-sig" else f"{codec}-{'le' if sys.byteorder == 'little' else 'be'}"
        for bom, codec_with_bom in _BOM_CODECS[codec]:
            if head.startswith(bom):
                start, bom_codec = len(bom), codec_with_bom
                break
        codec = bom_codec
    return linesep.encode(codec), start, len("a".encode(codec)), codec


def _reverse_lines(stream: IO[AnyStr], sep: AnyStr, start: int, unit: int, chunksize: int) -> Generator[tuple[int, AnyStr], None, None]:
    """Yield the position and content of each line in a stream in reverse order.

    The text starts at position `start`. Separators only count at positions a multiple of `unit` after `start`,
    as a separator of several bytes may otherwise be found across the code units of other characters.
    """
    buf_start = stream.seek(0, os.SEEK_END)
    # Only buf[:end] has not been yielded yet. It ends with the separator of the current line, if it has one.
    buf = sep[:0]
    end = 0
    # Parts of the current line after buf[:end], last part first. Kept apart to not copy long lines for each chunk.
    rest: list[AnyStr] = list()
    while True:
        # The separator at the end of the current line does not separate it from the previous line
        i = buf.rfind(sep, 0, end if rest else max(end - 1, 0))  # ty: ignore[invalid-argument-type]
        while i != -1 and (buf_start + i - start) % unit:
            i = buf.rfind(sep, 0, i + len(sep) - 1)  # ty: ignore[invalid-argument-type]
        if i != -1:
            i += len(sep)
            yield buf_start + i, buf[i:end] + sep[:0].join(reversed(rest))  # ty: ignore[unsupported-operator, no-matching-overload, invalid-argument-type]
            end, rest = i, list()
        elif buf_start > start:
            # The first bytes may begin a separator that ends in the next part, so they stay with the next chunk
            keep = len(sep) - 1
            if end > keep:
                rest.append(buf[keep:end])
                end = keep
            read_start = max(buf_start - chunksize, start)
            _ = stream.seek(read_start)
            buf = stream.read(buf_start - read_start) + buf[:end]
            end = len(buf)
            buf_start = read_start
        else:
            line = buf[:end] + sep[:0].join(reversed(rest))  # ty: ignore[unsupported-operator, no-matching-overload, invalid-argument-type]
            if line:
                yield 0, line
            return


def reverse_line_iterator(file: TextIO, chunksize: int = DEFAULT_BUFFER_SIZE, linesep: str = "\n") -> Generator[str, None, None]:
    r"""Lazily yield the lines of a text file in reverse order, like ``reversed(file.readlines())`` with ``newline="\n"``.

    Lines are found in the raw bytes of the file and decoded with its encoding and error handler, so they keep their
    line endings as in the file, e.g. ``"\r\n"``. Any encoding in which the separator cannot occur inside another
    character is supported. This includes newlines in all common encodings, such as UTF-8, UTF-16, UTF-32, Latin-1,
    and Shift JIS. Byte order marks are handled as when reading the file.

    The file position is moved to the start of each line when it is yielded, so the file can be truncated there,
    and it is 0 when done. Memory use is bounded by the size of the longest line plus `chunksize`, which is in bytes.
    """
    if len(linesep) != 1:
        raise ValueError("reverse_line_iterator only supports line separators of length 1")
    if chunksize < 1:
        raise ValueError(f"chunksize must be positive, not {chunksize}")

    # Also writes pending changes, so that they are read
    _ = file.seek(0, os.SEEK_END)
    if hasattr(file, "buffer"):
        sep, start, unit, codec = _encoding_layout(file, linesep)
        for position, line in _reverse_lines(file.buffer, sep, start, unit, chunksize):
            _ = file.seek(position)
            yield line.decode(codec, file.errors or "strict")
    else:
        # Text streams without a binary buffer, such as StringIO, have positions in characters
        for position, line in _reverse_lines(file, linesep, 0, 1, chunksize):
            _ = file.seek(position)
            yield line
    _ = file.seek(0)
