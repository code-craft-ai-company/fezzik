# fezzik.compress

Decompression and compression, from the published formats: DEFLATE, zlib and gzip (RFC 1951, 1950, 1952), Brotli (RFC 7932),
Zstandard (RFC 8878). Pure functions on `bytes`; no host access. `limit` is the most bytes that the output may have: more is an error, so a
small hostile input cannot fill the memory. Damaged input answers `Err` with a short text.

| Module | Function | |
|---|---|---|
| `fezzik.compress.inflate` | `inflateRaw(data: bytes, limit: int): Result[bytes, string]` | raw DEFLATE |
| | `unzlib(data: bytes, limit: int): Result[bytes, string]` | zlib; checks Adler-32 |
| | `gunzip(data: bytes, limit: int): Result[bytes, string]` | gzip, several members; checks CRC-32 |
| | `inflateDetect(data: bytes, limit: int): Result[bytes, string]` | HTTP's `deflate`: zlib, or raw where servers get it wrong |
| | `class Inflater(kind: int, limit: int)` | a stream: `feed(data): Result[Held, string]` answers what came out, `finished(): bool`; `kind` is `INFLATE_RAW`, `INFLATE_ZLIB` or `INFLATE_GZIP`. `modifier` methods: call them in `safe` |
| `fezzik.compress.brotli` | `unbrotli(data: bytes, limit: int): Result[bytes, string]` | Brotli |
| `fezzik.compress.zstd` | `unzstd(data: bytes, limit: int): Result[bytes, string]` | Zstandard, several frames |
| `fezzik.compress.deflate` | `deflateRaw(data: bytes): bytes`, `zlibCompress(data: bytes): bytes`, `gzip(data: bytes): bytes` | compression |
| `fezzik.compress.checksum` | `class Crc32` (`update`, `value`), `crc32(data: bytes): int`, `adler32(data: bytes): int` | |
| `fezzik.compress.huffman` | `class HuffmanTable` | canonical prefix codes read from the low bit; also for WebP |
| `fezzik.compress.held` | `class Held(data: bytes)` | bytes that are handed on without a copy; `inflateRawHeld`, `unzlibHeld`, `gunzipHeld`, `inflateDetectHeld`, `unbrotliHeld` and `unzstdHeld` answer `Result[Held, string]` |

**Not yet:** Zstandard dictionaries (a frame that needs one is an error), checking Zstandard's content checksum, large-window Brotli,
Brotli and Zstandard compression, streaming for Brotli and Zstandard.

**Sources:** written from the RFCs. `brotli_data.lphc` (RFC 7932's dictionary and transforms) is made by `tooling/gen_brotli_data.py` from
google/brotli 1.2.1, Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors, MIT licence: `LICENSE-brotli.txt`.
