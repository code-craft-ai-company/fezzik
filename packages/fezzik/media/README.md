# fezzik.media

Audio and video: containers, decoders, and the player behind `HTMLMediaElement`. Open formats only (no H.264, HEVC, AAC). No host
access: the data, the clock and the sound device come from the caller through interfaces. Times are whole microseconds, except in
`Player`, which speaks HTML's seconds.

| Module | Public | |
|---|---|---|
| `fezzik.media.demux` | `openMedia(source: MediaSource): Result[MediaFile, string]` | WebM/Matroska, Ogg, WAV, FLAC, MP3, MP4, chosen by content; `Err(NOT_YET)`: call again when more is loaded |
| | `interface MediaSource { read(at, count): Option[bytes]; size(): int; loaded(): list[int] }` | `None`: not yet; fewer bytes than asked: the end; `size` −1 while unknown; `loaded`: start, end, start, end … |
| | `BytesSource(data)`, `GrowingSource(size)` with `put(at, data)`, `finish()` | the data at once; the data as it arrives |
| | `MediaFile`: `container`, `tracks: list[Track]`, `duration` (µs, −1 unknown), `read(track): Result[Option[Packet], string]`, `seek(track, us): Result[int, string]`, `loadedTimes(): list[int]` | each track has its own place; `Ok(None)` is the end; `seek` goes to the last key packet at or before the time and answers its time |
| | `Track`: `kind` (`"audio"`, `"video"`), `codec`, `name`, `language`, `enabled`, `rate`, `channels`, `width`, `height`, `setup`, … ; `Packet`: `track`, `time`, `duration`, `key`, `data` | |
| `fezzik.media.audio` | `audioDecoder(track: Track): Result[AudioDecoder, string]` | `decode(packet): Result[AudioBlock, string]`, `reset()` after a seek |
| | `AudioBlock`: `time`, `rate`, `channels`, `samples: list[float]` (interleaved, −1 … 1), `frames()`, `toInt16()` | |
| | `Resampler(from, to, channels)`, `Mixer(rate, channels)` | windowed sinc; voices with gain and playback rate |
| `fezzik.media.video` | `videoDecoder(track: Track): Result[VideoDecoder, string]` | `decode(packet): Result[Option[VideoFrame], string]` (`None`: a frame that is not shown), `reset()` |
| | `VideoFrame`: `time`, `width`, `height`, `planes: list[Plane]`, `toBitmap(): Bitmap` | |
| `fezzik.media.player` | `Player(source, clock: MediaClock, sink: Option[AudioSink])` | call `tick()` regularly; `takeEvents(): list[string]` gives the events to fire, `currentFrame(): Option[Bitmap]` the picture |
| | `play()`, `pause()`, `seek(s)`, `setRate(r)`, `setVolume(v)`, `setMuted(b)`, `setLoop(b)`; `readyState`, `networkState`, `paused`, `ended`, `seeking`, `error`, `currentTime()`, `duration()`, `buffered()`, `videoWidth`, `videoHeight` | |
| | `interface MediaClock { now(): int }`, `interface AudioSink { rate(); channels(); room(); write(samples); waiting(); flush(); setPaused(on) }` | sound is the master clock |
| `fezzik.media.canplay` | `canPlayType(kind: string): string` | `""`, `"maybe"` or `"probably"` |
