# The browser

`fezzik.engine` in a window of `fezzik.shell`: tabs, buttons, an address field, the user's profile, downloads.

    fezzik [HOSTS] [URL]...
    fezzik [HOSTS] --picture FILE URL [--wait MS] [--scale PERCENT]    # the window as a PNG, without a screen
    fezzik --self-test                                        # the window alone, over an engine that only shows the address

**It loads only local files and the hosts that you list** (`specs/browser` Requirement 6.5). The list
is empty at first and `*` is refused. HOSTS is any of `--allow HOST` (this run), `--always-allow HOST` (kept in the profile) and `--forget-host HOST`.

`--console` prints what pages write to their console, their errors and refused loads.
On Linux each tab's site runs in a process of its own, without access to files or the network (`fezzik.process`). Frames have none: a frame of another site
runs in the process of the page around it. Where the system cannot shut such a process in, pages show an error that says so.
`--one-process` runs all pages in the window's process, for one run; the setting `page.processes` = `off` does it for good. On Linux that process
then lets its stack grow to 8 MB, whatever `ulimit -s` says. Each page's process gets as much. Where the hard limit is lower, Fezzik says so and ends.
On macOS and Windows all pages run in the window's process, and `--processes` is refused (`PROCESSES_ON_…` in `hosts`).

`example.com` covers the names below it, `example.com:8080` one port. A page from another host shows why it is not loaded.

Ctrl (⌘ on macOS) with T, N, O, R, W, Q, L: a new tab, a new window, open a file, reload, close the tab, quit, the address. Ctrl+Tab changes the
tab, Alt+Left and Alt+Right go through its history, F5 reloads, F6 is the address.

- `main_linux`, `main_macos`, `main_windows`: what differs between the systems: random numbers, fonts, time zone, sockets, files, screen readers.
- `start`: the command line. `browser`: the window, over any engine and any shell. `engine_port`: `BrowserEngine`, all that the window needs of an
  engine, and `PlainEngine` for tests. `fezzik_engine`: `BrowserEngine` over `fezzik.engine`, with the profile. `access`: the window for screen readers. `hosts`: the list of hosts.

## Building

In this directory, with the bootstrap compiler (`main_macos` and `main_windows` need their name as `entry` in `fezzik.lppkg`):

    LOUP_NATIVE_LTO=off LOUP_NATIVE_CODEGEN_UNITS=2 LOUP_BUILD_ENTRY_ONLY=1 ../tools/big_build loup-bootstrap build --target native --backend llvm --separate -o fezzik

Loup's own compiler works too (`../tools/big_build --alone loup build . -o fezzik`), in 20 to 30 minutes and with up to 9 GB of memory. `tests` run on the interpreter.

## Not yet

- macOS and Windows have only been type-checked, never run. Windows has no time limits for connections and no web sockets.
- Sound: films play, but silently. Restoring the last session, private windows, bookmarks and settings in the window: `fezzik.profile` has them.
- Processes for sites on macOS and Windows. What they do not have yet: `packages/fezzik/process/README.md`.
