# fezzik.storage

Where a page's data lives. No host access: the embedder gives a `StorageBackend`. Needs `fezzik.net` and `fezzik.url` (cookies), `fezzik.tls` and `loup.crypto`
(hashes).

`fezzik.storage.backend`

- `interface StorageBackend`: `read(key): bytes?`, `write(key, data): bool`, `delete(key)`, `list_(prefix): list[string]`. A key is a relative path of safe
  characters; `write` must replace a value at once. `MemoryBackend()` keeps all in memory: for private windows and tests.
- `StorageKey {origin, topSite, partition}`: who data belongs to. An Electron-like shell gives every session or guest view its own `partition`.
- `keyPart(text)`, `partitionPrefix(partition)`, `originPrefix(key)`.

`fezzik.storage.storage`

- `StorageRoot(backend, StorageLimits {origin, web})`: `shelf(key): Shelf?` (None for an opaque origin), `session(page, key): WebStorageArea?`,
  `copySession(from, to)`, `forgetPage(page)`, `save()` (writes changed localStorage: call it after a turn of the event loop), `keys(partition)`,
  `clearOrigin(partition, origin)`, `clearPartition(partition)`.
- `Shelf`: `local()`, `setLocal(name, value)`, `databases(): IndexedDb`, `caches(): CacheStore`, `used()`, `usage.quota`, `save()`, `clear()`.

`fezzik.storage.web` — `WebStorageArea`: `count()`, `nameAt(i)`, `names()`, `get`, `setItem(name, value, room)`, `removeItem`, `clear`. A change answers
`StorageOutcome.Changed(change)`, with what the `storage` event of the other documents needs; `Same`; or `Full`.

`fezzik.storage.indexed` — `IndexedDb(backend, prefix, usage)`, the databases of an origin

- Requests: `open(name, version)`, `deleteDatabase(name)` give a number; `takeEvents(): list[IdbEvent]` tells what came of it (`UpgradeNeeded`, `Opened`,
  `VersionChange`, `Blocked`, `Failed`, `Started`, `Completed`, `Aborted`, `Lost`, …). After `VersionChange` events were given to the pages: `delivered(request)`.
- `transaction(connection, stores, mode)`: use it after `Started`; `commit`, `abort(transaction, error)`, `isActive`. The caller commits when a transaction has no
  requests left.
- In an upgrade: `createStore`, `deleteStore`, `renameStore`, `createIndex` (then `addIndexKeys` for each record), `deleteIndex`, `renameIndex`.
- `put(transaction, store, key?, value, indexKeys, add)`, `generateKey`, `get`, `getAll`, `count`, `delete`, `clear`. Values are bytes; the caller evaluates key
  paths and gives the keys for the indexes. `index` "" means the store itself.
- `IdbCursor(store, index, range, direction, keysOnly)` with `advanceCursor` and `continueCursor`.
- `list_()`, `version(connection)`, `stores(connection)`, `close(connection)`, `drop(connection)`, `clearAll()`.

`fezzik.storage.keys` — `IdbKey` (`Number`, `Date`, `Text` in UTF-16 units, `Binary`, `Array`), `textKey(s)`, `compareKeys(a, b)` (`indexedDB.cmp`), `KeyRange`,
`onlyKey(k)`, `keyInRange(range, k)`, `packKey(k)` (None: no valid key), `unpackKey`.

`fezzik.storage.caches` — `CacheStore`: `open`, `has`, `drop`, `names`, `put(cache, request, response)`, `find(cache, request?, query, most)`,
`requests(cache, request?, query)`, `remove(cache, request, query)`; cache "" in `find` looks into all.

`fezzik.storage.cookies` — `saveCookies(jar, backend, partition)`, `loadCookies(edits: jar, backend, partition, now)`: those that outlive the session.

A transaction of IndexedDB is written with changed pages under new names and then one list of pages, so a crash leaves the state before or after it. Pages are read
when needed.

## Not yet

Lone surrogates in localStorage; the bindings to scripts; removal of the origins used least when the disk is full, and `persist()`; letting go of pages that were
read; localStorage is written as a whole.

## Sources

The Storage, IndexedDB 3.0 and Service Workers standards; in part ported from Ladybird (BSD-2-Clause).
