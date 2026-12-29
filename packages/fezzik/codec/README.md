# fezzik.codec

Image decoders and a PNG encoder. Pure functions on `bytes`; no host access.

| Module | Function | |
|---|---|---|
| `fezzik.codec.image` | `decodeImage(data: bytes, maxPixels: int): Result[DecodedImage, string]` | any format, found by its signature; frames are not premultiplied and all of the canvas' size |
| | `ImageDecoder(file: Packed, maxPixels: int)` | the same in steps: `step(): bool` until it is true, then `result` or `failure`; `width` and `height` are there early. Some tenths of a millisecond each; BMP and ICO take one step |
| | `imageSize(data: bytes): (int, int)?` | width and height as shown, without decoding |
| | `imageType(data: bytes): string` | the MIME type by signature, or `""` |
| `fezzik.codec.png_write` | `encodePng(b: Bitmap): bytes` | 8-bit RGB or RGBA, for screenshots |

`maxPixels` bounds width × height, and also the sum over all frames of an animation (frames past it are left out).
Of GIF and WebP the images count too, also those that are larger than the canvas. The scans of a JPEG are read up to 1024 coefficients for each
block together, about 14 times all of them, and never more than 1,000,000,000; later ones are left out. The prefix codes of a lossless
WebP may take 128 MB; with more it is refused.

Formats, a module each: `png` (all colour types and depths, interlaced, `tRNS`, APNG), `jpeg` (baseline and progressive, all samplings,
restarts, EXIF orientation, CMYK and YCCK), `gif` and `webp` (`vp8`, `vp8l`, alpha; both animated), `bmp`, `ico` (also cursors; the
largest image). `common` has the canvas on which animations are composed.

**Not yet:** colour management (ICC, `gAMA`, `cHRM` are ignored); EXIF orientation outside JPEG; arithmetic-coded, 12-bit and lossless JPEG;
decoding as the data arrives; AVIF, JPEG XL, TIFF.

**Sources:** the PNG and APNG specifications, ITU-T T.81, GIF89a, RFC 6386 and RFC 9649. `bmp` and `ico` are ported from Ladybird
(BSD-2-Clause). `webp_tables.lphc` is made by `tooling/gen_webp_tables.py` from the tables in the crate image-webp 0.2.4 (MIT or Apache-2.0;
`LICENSE-image-webp.txt`).
