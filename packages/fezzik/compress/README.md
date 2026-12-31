# fezzik.compress

Decompression and compression, from the published formats: DEFLATE, zlib and gzip (RFC 1951, 1950, 1952), Brotli (RFC 7932),
Zstandard (RFC 8878). Pure functions on `bytes`; no host access. `limit` is the most bytes that the output may have: more is an error, so a
small hostile input cannot fill the memory. Damaged input answers `Err` with a short text.

The decoders count their work. The tables of a code cost by the symbols that it uses, the format's own tables are made once for a stream, and a
Zstandard block makes at most 128 KB. Two sums over the whole input are bounded, far above what real data needs, and end it with an error: the
sizes of Zstandard's tables (262,144 entries and 8 for each byte) and how far Brotli's context maps move numbers (2 million places and 16 for
each byte).

| Module | Function | |
|---|---|---|
| `fezzik.compress.inflate` | `inflateRaw(data: bytes, limit: int): Result[bytes, string]` | raw DEFLATE |
| | `unzlib(data: bytes, limit: int): Result[bytes, string]` | zlib; checks Adler-32 |
| | `gunzip(data: bytes, limit: int): Result[bytes, string]` | gzip, several members; checks CRC-32 |
| | `inflateDetect(data: bytes, limit: int): Result[bytes, string]` | HTTP's `deflate`: zlib, or raw where servers get it wrong |
| | `class InflateStream(kind: int, limit: int)` | a stream: `feed(data): Result[Held, string]` answers what came out, `finished(): bool`; `kind` is `INFLATE_RAW`, `INFLATE_ZLIB` or `INFLATE_GZIP`. `modifier` methods: call them in `safe`. `compact(most)` drops output that was taken, from `most` bytes on |
| `fezzik.compress.brotli` | `unbrotli(data: bytes, limit: int): Result[bytes, string]` | Brotli |
| `fezzik.compress.zstd` | `unzstd(data: bytes, limit: int): Result[bytes, string]` | Zstandard, several frames; checks the size and the checksum that a frame states |
| `fezzik.compress.unpack` | `class BodyUnpacker(coding: string, data: Packed, limit: int)` | what `Content-Encoding` names (`gzip`, `deflate`, `br`, `zstd`), undone in steps: `step(): Result[bool, string]` makes about 64 KB and answers true at the end, then `made(): Packed` has it all. A `modifier` method |
| `fezzik.compress.packed` | `class Packed` | bytes that lie for a while: one byte of memory for each, where `bytes` take eight in a native build. `partOfPacked(p, from, count)`, `sliceOfPacked(p, from, count)`, `bytesOfPacked(p)`, `packed(data)`. Who is given one that others may hold only reads it |
| `fezzik.compress.deflate` | `deflateRaw(data: bytes): bytes`, `zlibCompress(data: bytes): bytes`, `gzip(data: bytes): bytes` | compression |
| `fezzik.compress.checksum` | `class Crc32` (`update`, `value`), `crc32(data: bytes): int`, `adler32(data: bytes): int` | |
| `fezzik.compress.huffman` | `class CodeLengths`, `class HuffmanTable` | canonical prefix codes read from the low bit: `add` the lengths, then `take` them; also for WebP |
| `fezzik.compress.held` | `class Held(data: bytes)` | bytes that are handed on without a copy; `inflateRawHeld`, `unzlibHeld`, `gunzipHeld`, `inflateDetectHeld`, `unbrotliHeld` and `unzstdHeld` answer `Result[Held, string]` |

**Not yet:** Zstandard dictionaries (a frame that needs one is an error), large-window Brotli,
Brotli and Zstandard compression, input in pieces for Brotli and Zstandard (`BodyUnpacker` wants it whole).

**Sources:** written from the RFCs. `brotli_data.lphc` (RFC 7932's dictionary and transforms) is made by `tooling/gen_brotli_data.py` from
google/brotli 1.2.1, Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors, MIT licence: `LICENSE-brotli.txt`.
