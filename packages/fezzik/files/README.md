# fezzik.files

Real files for the browser and for other programs built on the engine, on Linux, macOS and Windows: the store of a profile, its lock, downloads, and where all that
belongs. Loup source only, over the systems' own calls (`extern native`): it runs in native builds, not on the interpreter. Needs `fezzik.storage` and
`fezzik.profile` (their interfaces) and `fezzik.sandbox.memory`.

`fezzik.files.linux`, `.macos`, `.windows` — `linuxFiles()`, `macFiles()`, `windowsFiles()`: the `Files` of the system. Only the program's `main_<system>` imports one.

`fezzik.files.files`

- `Files`: `places(name): Result[Places, FileFault]`, `openFolder(path)`, `exists(path)`, `startDownload(path): Result[PartFile, FileFault]`.
- `openStore(files, path): Result[FileStore, FileFault]`: makes the folder when needed and locks it. `e.kind == FAULT_IN_USE`: another process has it. The lock goes with
  the process, however that ends.
- `FileStore`, a `StorageBackend`: `loadValue`, `keepValue`, `dropValue`, `valueKeys`; `takeFaults()` tells what went wrong since the last call; `close()`.
- `PartFile`: `path()`, `append(data)`, `finish(name)`, `cancel()`. The file is `NAME.part` until `finish`; "" stands for the name it was begun with. Neither step
  ever writes over a file: `FAULT_EXISTS` then, and `finish` can be called again with another name.
- `saveDownload(files, path, data)`: all of that at once, a megabyte at a time, for `Embedder.savePacked`. `DiskLook(files)`: the `FileLook` for `Downloads.freePath`.

`fezzik.files.places` — `Places {data, cache, downloads}`, and the rules of each system as pure functions.
`fezzik.files.fault` — `FileFault {kind, code, doing}`, `text()`, `FAULT_*`.

| | data | cache | downloads |
|---|---|---|---|
| Linux | `$XDG_DATA_HOME` or `~/.local/share`, `/fezzik` | `$XDG_CACHE_HOME` or `~/.cache`, `/fezzik` | `XDG_DOWNLOAD_DIR` of `user-dirs.dirs`, else `~/Downloads` |
| macOS | `~/Library/Application Support/Fezzik` | `~/Library/Caches/Fezzik` | `~/Downloads` |
| Windows | `AppData\Local\Fezzik\Data` | `AppData\Local\Fezzik\Cache` | the known folder |

## How it keeps its promises

- **Names.** Only a-z, 0-9 and `-_.%=`, with a mark in front (`names.lphc`). So no key leaves the folder, meets another key on a disk that takes "A" for "a", or is a device
  of Windows. What is not named so is not listed.
- **Whole writes.** A new file, sync (`F_FULLFSYNC` on macOS), rename, sync of the folder. A write that answers true is on the disk; one that is cut off leaves the older
  value. `dropValue` is not synced: after a power cut a deleted value may be back.
- **Unread is not missing.** A key whose file is there and cannot be read answers None, and `write` refuses it until it was read or deleted.
- **Links.** Below the store's folder none is followed. The folder itself, and the one for downloads, may be reached by one: users move them. On Windows the folders are
  checked before each use, not held open.
- **Rights.** 0700 and 0600 in the store. Downloads get the usual rights by the umask, never the right to run. On Windows the rights are those of AppData\Local.
- **From the internet.** Downloads get `com.apple.quarantine` or `Zone.Identifier`.

Give each program one `openStore` for the profile and another for the cache; give `Profile` and `Embedder.storage` the same store. Record `PartFile.path()` with the
download, to remove what a crash leaves there.

## Checked

On Linux x86-64, native with both compilers and clean of invalid reads and writes under valgrind: `tests/`, among them a process killed in the middle of writes, and
two processes and one lock. By hand: a full disk. On the interpreter `disk_test` is skipped. A killed process does not show what a power cut does.
**macOS and Windows have never run**: they type-check. Linux on arm64 has not run either.

## Not yet

- Resuming a download; a warning before the disk is full; values above 512 MB.
- Home from the user database when `HOME` is not set; Flatpak's and the App Sandbox's own folders.
- Telling the process that has the profile to open a window.
- Each value read costs memory that is not freed, some 20 bytes for each byte of it: native builds lose what a `Some` or an `Ok` holds.

## Sources

Our own; the XDG Base Directory specification and the systems' manuals.
