# fezzik.media

Audio and video: containers, decoders, and the player behind `HTMLMediaElement`. Open formats only (no H.264, HEVC, AAC). No host
access: the data, the clock and the sound device come from the caller through interfaces. Times are whole microseconds, except in
`Player`, which speaks HTML's seconds.

| Module | Public | |
|---|---|---|
| `fezzik.media.demux` | `openMedia(source: MediaSource): Result[MediaFile, string]` | WebM/Matroska, Ogg, WAV, FLAC, MP3, MP4, chosen by content; `Err(NOT_YET)`: call again when more is loaded |
| | `interface MediaSource { read(at, count): Option[Held]; size(): int; loaded(): list[int] }` | `None`: not yet; fewer bytes than asked: the end; `size` −1 while unknown; `loaded`: start, end, start, end … |
| | `BytesSource(data)`, `GrowingSource(size)` with `put(at, data)`, `finish()` | the data at once; the data as it arrives |
| | `MediaFile`: `container`, `tracks: list[MediaTrack]`, `duration` (µs, −1 unknown), `read(track): Result[Option[MediaPacket], string]`, `seek(track, us): Result[int, string]`, `loadedTimes(): list[int]` | each track has its own place; `Ok(None)` is the end; `seek` goes to the last key packet at or before the time and answers its time |
| | `MediaTrack`: `kind` (`"audio"`, `"video"`), `codec`, `name`, `language`, `enabled`, `rate`, `channels`, `width`, `height`, `setup`, … ; `MediaPacket`: `track`, `time`, `duration`, `key`, `data` | |
| `fezzik.media.audio` | `audioDecoder(track: MediaTrack): Result[AudioDecoder, string]` | `decode(packet): Result[SoundBlock, string]`, `reset()` after a seek |
| | `SoundBlock`: `time`, `rate`, `channels`, `samples: list[float]` (interleaved, −1 … 1), `frames()`, `toInt16()` | |
| | `Resampler(from, to, channels)`, `Mixer(rate, channels)` | windowed sinc; voices with gain and playback rate |
| `fezzik.media.video` | `videoDecoder(track: MediaTrack): Result[VideoDecoder, string]` | `decode(packet): Result[Option[VideoFrame], string]` (`None`: a frame that is not shown), `reset()` |
| | `VideoFrame`: `time`, `width`, `height`, `planes: list[VideoPlane]`, `toBitmap(): Bitmap` | |
| `fezzik.media.player` | `Player(source, clock: MediaClock, sink: Option[AudioSink])` | call `tick()` regularly; `takeEvents(): list[string]` gives the events to fire, `currentFrame(): Option[Bitmap]` the picture |
| | `play()`, `pause()`, `seek(s)`, `setRate(r)`, `setVolume(v)`, `setMuted(b)`, `setLoop(b)`; `readyState`, `networkState`, `paused`, `ended`, `seeking`, `error`, `currentTime()`, `duration()`, `buffered()`, `videoWidth`, `videoHeight` | |
| | `interface MediaClock { now(): int }`, `interface AudioSink { rate(); channels(); room(); playSamples(samples); waiting(); flush(); setPaused(on) }` | sound is the master clock |
| `fezzik.media.canplay` | `canPlayType(kind: string): string` | `""`, `"maybe"` or `"probably"` |

A `MediaSource.read` that answers `None` is a request: the source may start a range request there. Decoders keep state: one for each
track, fed in order. `MediaFile.refresh()` looks for a duration that was not known at first. SoundBlocks keep the file's rate and
channels; `Mixer` voices convert both.

Codecs: PCM (8 to 32 bits, float, A-law, µ-law), FLAC, Vorbis, Opus, MP3; VP8, VP9 profile 0 with scaled references.

**Not yet:** AV1; VP9 profiles 1 to 3 (4:2:2, 4:4:4, more than 8 bits); Opus packet-loss concealment; negative playback rate; pitch
kept at other rates (`preservesPitch`); subtitle tracks; Media Source Extensions; alpha planes; colour matrices other than those of
`VideoFrame.toBitmap`; threads for large pictures.

**Sources.** Written from RFC 6716 (Opus), RFC 9639 (FLAC), RFC 6386 (VP8), RFC 9559 (Matroska), RFC 3533 (Ogg) and the Vorbis I
specification. Ported or tables taken from: libopus (BSD 3-clause, `LICENSE-opus.txt`), libvpx (BSD 3-clause, `LICENSE-libvpx.txt`),
minimp3 (CC0). Nothing comes from FFmpeg. `tooling/gen_tables.py` makes the `*_tables.lphc` files from those sources. VP8's tables are
those of `fezzik.codec`. loup.game's Vorbis decoder is not used: it wants whole files and at most two channels.

`tools/t media` runs the tests; their files, in `tests/samples.lphc`, were made with ffmpeg.
