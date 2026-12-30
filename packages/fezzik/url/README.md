# fezzik.url

URLs and what belongs to them. Needs `fezzik.encoding`.

`fezzik.url.url` — the URL standard

- `class Url`: `scheme`, `username`, `password`, `host: string?`, `port` (-1 none), `path`, `opaque`, `query: string?`, `fragment: string?`;
  `href()`, `withoutFragment()`, `origin()` ("null" if opaque), `tupleOrigin()` (for an embedder's own schemes), `sameOrigin(other)`,
  `isSpecial()`, `effectivePort()`, `segments()`, `copy()`; `protocol()`, `hostAndPort()`, `search()`, `hash()` as scripts see them.
- `parseUrl(text, base: Url?): Url?`; `parseUrlIn(text, base, encoding): Url?` for a page in another encoding.
- `hostOf(u): string`, `isSpecialScheme(scheme)`, `defaultPort(scheme)` (-1 none).

`fezzik.url.setters` — `setHref` (a bool), `setProtocol`, `setUsername`, `setPassword`, `setHost`, `setHostname`, `setPort`,
`setPathname`, `setSearch`, `setHash`: `safe func set…(edits u: Url, text: string)`.

`fezzik.url.form` — `parseForm(text): list[(string, string)]`, `serializeForm(entries): string`, `serializeFormIn(entries, encoding)`.

`fezzik.url.data` — `parseDataUrl(u: Url): DataUrl?` (`mime: string`, `body: bytes`).

`fezzik.url.mime` — `struct MimeType` (`main`, `sub`, `parameters`; `essence()`, `parameterNamed(name)`, `asText()`, `isHtmlType()`, `isXml()`,
`isJson()`, `isScript()`, `isImageType()`, `isFont()`), `parseMimeType(text)`, `extractMimeType(headers)`,
`sniffMimeType(data, contentType: string?, noSniff): MimeType`, `sniffImage(data)`, `sniffAudioOrVideo(data)`, `sniffFont(data)`,
`sniffTextOrBinary(data)`.

`fezzik.url.suffix` — `registrableDomain(host): string?`, `publicSuffix(host): string?`, `sameSiteHosts(a, b): bool`.

`fezzik.url.host`: `parseHost`, `isIpHost`. `fezzik.url.idna`: `domainToAscii`, `domainToUnicode` (for showing; it does not look for
letters that imitate others), `punycodeEncode`, `punycodeDecode`. `fezzik.url.percent`: `percentEncode(text, SET_…)`, `percentDecode`.
`fezzik.url.base64`: `decodeBase64Held(data): Held?` (forgiving), `decodeBase64(data): bytes?` (the same; natively its answer is never freed), `encodeBase64(data): string`.

A host with other letters than ASCII and more than 4096 characters is refused; the standard has no limit.

## Not yet

URLPattern; blob URL entries; MP3 without an ID3 tag in `sniffAudioOrVideo`.

## Sources

`tooling/gen_url.py` writes the `*_data.lphc` modules: `suffix_data` from the Public Suffix List (Mozilla Public License 2.0; the module stays
under it), `idna_data` and `unicode_data` from Unicode 18 (the Unicode licence). The parser follows Ladybird (BSD-2-Clause,
`LICENSES/ladybird.txt`); the rest is written from the WHATWG standards, UTS 46, RFC 3492, RFC 5892 and RFC 5893.
