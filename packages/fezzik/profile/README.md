# fezzik.profile

What a browser, or another program made of web pages, remembers of its user: history, bookmarks, records of downloads, settings, permissions of sites and the open
pages. No global state, no clock and no host access: the caller gives a `StorageBackend` of `fezzik.storage` and the time, in milliseconds since 1970. It
knows neither the engine nor a window. Needs `fezzik.storage`, `fezzik.url`, `fezzik.encoding`, `fezzik.compress`, `fezzik.net`, `fezzik.tls` and `loup.html`.

`fezzik.profile.profile` — `Profile(backend, ProfileOptions {name, settings, settingsVersion, mostPages}, upgrade, isPrivate)` with the parts `history`, `bookmarks`,
`downloads`, `settings`, `permissions`, `open_`; `save()`, `suggest(typed, now, most)`, `clearTime(from, to)`, `clearSite(host)`, `problems()`; `privateOne()`: a profile
for private windows, in memory only, that begins with a copy of the bookmarks and settings.

- `history`: `visit(url, now, typed)`, `setTitle(url, title)`, `page(url)`, `suggest(typed, now, most): list[Suggestion]`, `visits(query, from, to, most)`,
  `remove(url)`, `clearTime`, `clearSite`, `clear()`. Names and passwords in addresses are not kept, nor `about:`, `data:`, `blob:` and `javascript:`.
- `bookmarks`: `addPage(folder, at, title, url, now): int?`, `addFolder`, `move(id, folder, at)`, `rename`, `setUrl`, `remove`, `get`, `children(folder)`, `find(url)`,
  `suggest`; `FOLDER_BAR` and `FOLDER_OTHER` are always there. `fezzik.profile.bookmarks_html`: `importBookmarks(marks, folder, text, now)`,
  `exportBookmarks(marks, barTitle)`.
- `downloads`: `freePath(folder, name, look): string?`, `start(url, page, path, mime, total, now): int`, `progress`, `pause`, `sawStart(id, head)`, `finish`, `fail`, `cancel`,
  `get`, `list_`, `open_()`, `remove`, `clearTime`, `clearSite`. `Download.runs`: opening it may run it. `fezzik.profile.filename`: `downloadName(disposition, url, mime)`,
  `safeFileName`, `canRun`, `beginsLikeProgram`.
- `settings`: `flag`, `number`, `text`, `texts`, `setFlag` …, `reset`, `takeChanges()`. The rules (`SettingRule`: name, default, bounds, choices) are the embedder's;
  `browserSettings()` of `fezzik.profile.defaults` has those of a browser. `SettingsUpgrade` changes what older rules wrote. Names without a rule are kept.
- `permissions`: `state(origin, name, now)` (`SITE_UNKNOWN`, `SITE_ASKED`, `SITE_ALLOWED`, `SITE_DENIED`), `answer(origin, name, state, now, until)`, `dismissed`, `list_`, `reset`,
  `clearSite`. `until`: a time, `FOR_EVER`, or `WHILE_OPEN`, which is not written.
- `open_`: `before`, `crashes`, `crashed()`, `begin()`, `update(windows)`, `steady()`, `close()`, `forgetBefore()`.

## Files

Each part stands in two places (`….a`, `….b`; the history in sixteen parts) under `u/<name>/`, written in turn, with a checksum (`fezzik.profile.kept`). A write that is cut off
leaves the state before it, even when the backend does not replace a file at once. What cannot be read starts empty and `problems()` tells of it. What a later
version wrote is not written over. What the user makes it forget goes from both places; that a disk or a journal may still hold it is beyond this package.

## How an application joins it

1. Give one `StorageBackend` on files (write to a new file, sync, rename) to `Profile` and to `Embedder.storage`; the keys do not meet. Only one process may use a profile:
   take a lock. Keep one `privateOne()` for all private windows, give their pages a `memory:` partition, and drop it with the last of them.
2. At the start: `Profile(...)`, show `problems()`; if `open_.crashed()`, or by `start.with`, open `open_.before` again (ask first when `crashes` is 2 or more); before that `open_.begin()`.
   After a minute `open_.steady()`.
3. `onUrl`: `history.visit`, but not for a reload, a step back or an error; `onTitle`: `history.setTitle`. While the user types: `suggest`.
4. `onPermission` must answer at once: allow only on `SITE_ALLOWED`. On `SITE_UNKNOWN` or `SITE_ASKED` refuse, ask the user, and keep `answer` or `dismissed` for the next time.
   Map the engine's `PERMISSION_*` numbers to names of your own and never change those.
5. `onDownload`: `freePath(folder, suggestedName, look)`, `start`, and give the path to the engine. `savePacked`: create the file so that it fails if there is one, then `sawStart`, `finish` or
   `fail`. Ask before opening one with `runs`. Mark the file as from the internet as the system wants it (`Zone.Identifier`, `com.apple.quarantine`).
6. Every few seconds: `open_.update(...)`, `save()`. At the end `open_.close()` and `save()`.
7. When the user clears data: `clearTime` or `clearSite` here, and the cookies, the cache and `StorageRoot.clearOrigin` there.

## Not yet

Resuming a download; a list of pages closed lately; what was typed into forms; icons of pages; tags and keywords of bookmarks; bookmark descriptions (`DD`) at import;
sync; encryption of the files. A history of 20000 pages takes some 60 ms for a suggestion (without link-time optimisation).

## Sources

Written from RFC 6266, RFC 8187 and what browsers do; nothing is ported.
