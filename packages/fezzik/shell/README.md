# fezzik.shell

Windows that show pages: a program gives views, the shell gives them pixels to paint, input and the desktop. It knows nothing of the
browser; the platform for desktop applications will stand on it too.

- `view`: `interface PageView`: what a window shows: `resize`, `paint(target, work)` (which takes what changed), `mouse`, `wheel`, `key` (true:
  used up), `text`, `preedit`, `focus`, `tick(now)` (ms; answers when it wants to be called next, -1 never), `cursor` (a CSS keyword), `title`,
  `caret`. Its types: `PxRect`, `MouseInput`, `WheelInput`, `KeyInput`. All positions are device px of the view; a scale counts 64 to 1.
- `window`: `Shell.openWindow(title, width, height)`: a `ShellWindow` or None where the platform has no more. A window shows panes,
  each a `PageView` in a rectangle with a surface of its own: `addPane(view, rect)`, `placePane`, `showPane`, `removePane`, `focusPane`,
  `redraw`. `setOwner(WindowOwner)`: `resized`, `closing`, `accelerator` (keys before the view has them). `setTitle`, `setState`, `requestSize`,
  `close`. `copyText`, `pasteText(done)`. `alert`, `confirm`, `prompt`, `openFile`, `openFiles`, `saveFile`, `openFolder`, `showMenu`: each
  returns at once and calls `done` later.
- `Shell.watch(descriptor, ready)`, `unwatch`: wakes the loop when a descriptor has something to read. Linux only; elsewhere an error.
- `linux`, `macos`, `windows`: `openShell(appId): Result[Shell, string]`, then `runShell(shell): Result[void, string]` until the last window closes.
- `headless`: `openShell(appId)`, `HeadlessShell(shell)`: the same without a screen: `run(ms)` moves the clock; `move`, `press`, `release`, `click`,
  `wheel`, `key(edits: w, key, mods)`, `text`, `resize`, `picture(edits: w)`. `picture.pngOf(bitmap)`.
- `edit`: `LineEdit`, an edited line. `draw`: `TextPainter`, labels in one face. `dialogs`: the alerts, prompts and menus as views. `driver`: between
  the shell and `loup.ui`'s backend contract.

## Why the backends' lower level, and not an element of `loup.ui`

`loup.ui` keeps every store in a fixed budget and paints images from there: a window's worth of pixels fits none of them, and would be
rasterised again tile by tile. Its loops have a door for programs that paint a whole window themselves, made for games: a *frame client*
gets the frame's raw input and stores rows of pixels straight into the window's memory. So a pane's pixels are copied twice, and only
what `paint` said had changed. The price: `loup.ui`'s controls cannot be used, so toolbars and dialogs are views too.

## Platforms

| | Linux (Wayland) | macOS | Windows |
|---|---|---|---|
| Windows | 16 | 1 | 1 |
| File dialogs | the desktop portal's | typed path | typed path |
| Input methods | yes | no | no |
| Idle | waits for the next event or wish | 60 empty frames a second | 60 empty frames a second |

Tried: Linux only, under a headless Sway: windows, keys, mouse, menus, dialogs, a new size and scale, closing; a window of 1280 x 800 that
changes whole costs about 7 ms of processor time a frame. **macOS and Windows have only been type-checked, never run.** On Linux the portal's file
dialogs, the clipboard and input methods have not been tried against a real desktop.

Alerts, confirmations, prompts and menus are drawn in the window everywhere. The limits of macOS and Windows are those of their `loup.ui` backends.

## Not yet

Nested menus; menu bars; drag and drop; popups that reach outside the window; notifications; the screen reader's view of a page; on macOS and Windows
`Shell.waitFor` (confirm and prompt count as declined there); labels outside Latin, Greek and Cyrillic; X11.

## Sources

Our own. Labels use the DejaVu Sans subset that `loup.ui` carries (its `text/LICENSE-DejaVu.txt`).
