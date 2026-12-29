# fezzik.storage

Where a page's data lives. No host access: the embedder gives a `StorageBackend`. Needs `fezzik.net` and `fezzik.url` (cookies), `fezzik.tls` and `loup.crypto`
(hashes).

`fezzik.storage.backend`

- `interface StorageBackend`: `loadValue(key): Held?`, `keepValue(key, value: Held): bool`, `dropValue(key)`, `valueKeys(prefix): list[string]`, `valueLength(key): int`. A key is a relative
  path of safe characters; `keepValue` must replace a value at once. Where processes share a
  place, `claimPlace(prefix): bool` and `releasePlace(prefix)` let one at a time change what is under a prefix (by default: always). `MemoryBackend(most)` keeps all in memory, half a gigabyte unless told otherwise, for private windows and tests: when it is full, no site can store more. `mostOfOrigin()` tells what one origin may have in a place, 64 MB in memory; by default the place sets no limit.
- `StorageKey {origin, topSite, partition}`: who data belongs to. An Electron-like shell gives every session or guest view its own `partition`.
- `keyPart(text)`, `partitionPrefix(partition)`, `originPrefix(key)`.

`fezzik.storage.storage`

- `StorageRoot(backend, StorageLimits {origin, web}, shared: SharedUsage? = None)`: `shelf(key): Shelf?` (None for an opaque origin), `session(page, key): WebStorageArea?`,
  `copySession(from, to)`, `forgetPage(page)`, `save()` (writes changed localStorage: call it after a turn of the event loop), `keys(partition)`,
  `clearOrigin(partition, origin)`, `clearPartition(partition)`.
- `Shelf`: `local()`, `setLocal(name, value)`, `databases(): IndexedDb`, `caches(): CacheStore`, `used()`, `usage.quota`, `save()`, `clear()`.

`fezzik.storage.web` — `WebStorageArea`: `count()`, `nameAt(i)`, `names()`, `get`, `setItem(name, value, room)`, `removeItem`, `clear`. A change answers
`StorageOutcome.Changed(change)`, with what the `storage` event of the other documents needs; `Same`; or `Full`.

`fezzik.storage.indexed` — `IndexedDb(backend, prefix, usage)`, the databases of an origin

- Who uses it joins: `join(listener): int`, `leave(client)`. An `IdbListener` hears an `IdbEvent` for all that takes time (`IDB_OPENED`,
  `IDB_UPGRADE_NEEDED`, `IDB_VERSION_CHANGE`, `IDB_BLOCKED`, `IDB_STARTED`, `IDB_COMPLETED`, `IDB_ABORTED`, …). It may only take note of it: a call back
  into the databases from there is not allowed. After it has told of a version change it calls `delivered(request, connection)`.
- `askList(client)` (`IDB_LISTED`), then `databaseList(edits out)`; `open(client, name, version)` (0: any version), `deleteDatabase(client, name)`, `database(connection): IdbDatabase?`, `close`.
- Where processes share a place (`claimPlace`), one at a time has the databases of an origin: from its first request until nothing is open any more.
  Requests of another one wait (`isWaitingFor(request)`), until `freedPlace()` says that they may go on or the caller ends it with `stopWaiting(request)`:
  then they fail with UnknownError. In pages that is after 3 s. So two pages of one origin in two processes cannot use a database at the same time;
  `fezzik.process` lets them share a process where it can.
- `transaction(connection, stores, mode): Result[int, IdbError]`; `isActive`: false until those before it are done (`IDB_STARTED`); `commit`, `abort`.
- In an upgrade: `createStore`, `deleteStore`, `renameStore`, `createIndex`, `deleteIndex`, `renameIndex`, `addIndexKeys`. Stores and indexes are named by
  their `id`; index 0 means the store itself.
- `put` (with the keys for the indexes: the caller follows the key paths), `delete`, `clear`, `count`, `getAll`, `generateKey`, `raiseGenerator`,
  and `IdbCursor(store, index, range, direction, keysOnly)` with `advanceCursor` and `continueCursor`. Values are bytes that are not looked into.

`fezzik.storage.indexed_store` — `IdbDatabase`, `IdbStore`, `IdbIndex`, `KeyPath`, `IdbError`

`fezzik.storage.keys` — a key is a packed text, and `<` is the order of the standard: `KeyWriter`, `KeyReader`, `numberKey`, `textKey`, `compareKeys`
(`indexedDB.cmp`), `KeyRange`, `allKeys()`, `onlyKey(k)`.

`fezzik.storage.cookies` — `saveCookies(jar, backend, partition)`, `loadCookies(edits: jar, backend, partition, now)`: those that outlive the session.

A transaction of IndexedDB is written with changed pages under new names and then one list of pages, so a crash leaves the state before or after it. Pages are read
when needed, and let go again above 16 MB. What cannot be read is an UnknownError and is never written over.

Limits: 5 MiB for localStorage, and 1 GiB for an origin with its databases and caches (`StorageLimits`); more is a QuotaExceededError.

## Not yet

Lone surrogates in localStorage; removal of the origins used least when the disk is full, and `persist()`; localStorage is written as a whole.

## Sources

The Storage, IndexedDB 3.0 and Service Workers standards; in part ported from Ladybird (BSD-2-Clause).
