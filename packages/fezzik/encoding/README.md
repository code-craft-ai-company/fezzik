# fezzik.encoding

The Encoding standard (https://encoding.spec.whatwg.org/): labels, decoders and encoders of all its encodings, and HTML's way to find
the encoding of a page. Names of encodings are the standard's in lower case (`utf-8`, `windows-1252`, `shift_jis`).

`fezzik.encoding.decode`

- `encodingFromLabel(label: string): string?` — the encoding that a label names.
- `sniffEncoding(data: bytes, transportLabel: string?): string` — byte order mark, transport, `<meta>` or `<?xml`, else `windows-1252`.
- `encodingFromBom(data): string` ("" for none), `prescanEncoding(data): string?`, `encodingFromMetaContent(content): string?` — its steps.
- `decodeText(data: bytes, encoding: string): string` — U+FFFD for bad input; a byte order mark goes, and wins over `encoding`.
- `decodeWithoutBom(data, encoding): string` — in just this encoding; the mark stays.
- `decodeStrict(data, encoding): string?` — None for bad input (`fatal`). Like the last, it keeps a mark.
- `isUtf8(data): bool`; `outputEncoding(encoding): string` — the one that forms and URLs of a page are written in.

`fezzik.encoding.encode`

- `encodeText(text: string, encoding: string): list[int]` — bytes; a character without a place is there as its number, negated.

`fezzik.encoding.pack`: numbers in the text of data modules, `pushUtf8`, `scalarsOf`, `textOfScalars`.

## Not yet

- Decoding piece by piece (a stream): the caller collects the bytes.
- Guessing the encoding of a page that tells none, as Ladybird does with chardetng.

## Sources

The `*_data.lphc` modules are written by `tooling/gen_encoding.py` from the standard's `indexes.json` and `encodings.json`
(WHATWG, CC BY 4.0; in source code BSD-3-Clause). The prescan follows Ladybird (BSD-2-Clause, `LICENSES/ladybird.txt`).
