# fezzik.net

HTTP for the browser and for embedders. Everything works on bytes and plain data; only the modules named `host_*` touch the machine.
A load waits until its answer is there; the observer sees the progress and can cancel. Or it goes on step by step, any number of them side by side:
`begin` answers a job whose `step(false)` never waits.

## The loader: `fezzik.net.loader`

    interface SchemeHandler { func loadScheme(request: Request): Response; }
    class Loader(session: NetworkSession)
        registerScheme(scheme: string, handler: SchemeHandler)     such as "app"; also replaces a built-in one
        setInterceptor(interceptor: RequestInterceptor)
        load(request: Request): Response                           http, https, data, about, and what was registered
        loadWith(request: Request, observer: LoadObserver): Response
        begin(request: Request): LoadJob;  beginBy(request, observer, interceptor): LoadJob
    class LoadJob { step(mayWait: bool): bool;  over: bool;  eager(): bool;  answer(): Response;  live(): Option[LiveBody];  drop() }
                                                  `step` says whether it is over; `eager`: more is there already, step again soon

## Plain data: `fezzik.net.types`

    struct Header { name: string; value: string; }
    struct Request { method, url: string; headers: list[Header]; body: bytes; mode, credentials, cache, redirect, destination: string;
                     origin, topLevelUrl, topKey, referrer, referrerPolicy: string; topNavigation: bool }
    final class Response { status: int; statusText, url: string; headers: list[Header]; body: bytes; kind, error: string;
                      redirected, fromCache: bool; protocol: string;
                      copied(): Response }       an object: change a `copied` one when others may hold it
    getRequest(url: string): Request         a GET with the defaults
    makeResponse(status, contentType, body): Response       for scheme handlers and interceptors
    networkError(reason: string): Response   kind "error", status 0
    headerOf(headers, name): Option[string]  all values of the name, joined with ", "

    interface LoadObserver { func progress(received: int, total: int): bool; }        false cancels; total is -1 when unknown
    interface RequestInterceptor {
        func intercept(request: Request): InterceptAction;                   every request, and every hop of a redirect
        func received(request: Request, response: Response): Response;       the answer, before the caller sees it
        func changesAnswers(): bool { return false; }                        `received` is only asked when this says true
    }
    enum InterceptAction { Proceed, Change(request: Request), Answer(response: Response), Refuse(reason: string) }

## The session: `fezzik.net.fetch`

    class NetworkSession(connector: Connector, trust: TrustStore, clock: Clock, entropy: Entropy)
        fetch(request: Request, observer: LoadObserver): Response;  begin(request, observer, hooks): FetchJob
        rest(ms: int)                            waits until one of the open connections has something, at most so long
        pub let cookies: CookieJar; cache: HttpCache; hsts: HstsStore
        setProxy(ProxySettings); setUserAgent(string); setLanguages(string); closeIdle()
        setHosts(HostList)                       only these hosts from now on (`fezzik.net.hosts`); without it, all
                                                 A name that leads to this machine or its networks is refused unless the list has that address, or
                                                 `localhost` (`fezzik.net.near`)
        offersStreams(): bool                    whether the next two work on this system: Linux and macOS, native
        openSocket(request, protocols, key): Result[WebSocketLine, string]       `fezzik.net.socket`: send, close, poll (never waits), over
        beginSocket(request, protocols, key): SocketJob                          the same step by step
        takeLive(): Option[LiveBody]             after a request with `inParts` and `cache` "no-store": the rest of its body, by `take()`

    interface Connector { connect(host, port): Connection; canDial(): bool; dial(host, port, rule): Dialing }      `fezzik.net.connect`; IoError on failure
    interface Connection { receive(): Held; sendRaw(data: Held): void; close(): void; ready(): int; descriptor(): int; sendLater(data: Held): void; stillUnsent(ms: int): int }

`systemSession(): NetworkSession`, with the machine's sockets, clock, entropy, root certificates and proxy variables, comes from
`fezzik.net.host_session` for interpreted programs, `fezzik.net.host_posix` for native ones on Linux and macOS, and `fezzik.net.host_windows`
for native ones on Windows, which passes the type check but never ran. The native two also have `randomInts(n)`; only the source of the random numbers
differs, the rest is `fezzik.net.host_machine`.

## The parts

- `http1`: `writeRequest`, class `Http1Parser`. `http2`: class `Http2Client`. `hpack`: `HpackEncoder`, `HpackDecoder`.
- `cookies`: class `CookieJar`: `store(setCookie, url, now, context)`, `cookieHeader(url, now, context)`, `scriptCookies(…)`,
  `setFromScript(text, …)`, `allowThirdParty(yes)`, `export()`, `restore(…)`, `clear(domain)`. `now` is in milliseconds since 1970.
- `cache`: interface `CacheStorage` (its `get` answers an Option; `place` makes the empty `CacheEntries` that the cache fills; `largest` says how large one may be, headers and addresses included), class `MemoryStorage(bytes)` (that much memory at most; bodies lie packed, a byte in a byte), class `HttpCache(storage)`. `hsts`: class `HstsStore`.
- `cors`: `corsCheck`, `needsPreflight`, `preflightRequest`, `preflightAllows`, `scriptView` (what a script may see of an answer).
- `csp`: `parseCsp`, `policiesOf(headers)`, class `CspPolicy`: `allowsUrl`, `allowsInline`, `allowsEval`. The session does not ask it: the engine
  has the policies, and an interceptor sees every hop.
- `policy`: referrers, blocked ports, mixed content, nosniff, Cross-Origin-Resource-Policy, `isForbiddenHeader` (for headers from scripts).
- `sockets_posix`: `PosixConnector`, TCP by the system's calls. `sha1`: for WebSockets only.
- `websocket`: `openingRequest`, `openingProblem` (its check), `writeFrame`, class `WebSocketParser`.
- `connect`: `ProxySettings`, class `Opening` (socket, CONNECT tunnel, TLS, step by step), `openChannel` (the same, waiting), class `Channel`.
- `exchange`: `Lines`, the open connections (six for each server, one with HTTP/2), and `Exchange`, one request on one of them.
- `names_linux`: `LinuxNames`, names looked up beside the program; given to `PosixConnector` it lets connections open without waiting.
- `host_sockets`: class `HostConnector`, for interpreted programs: it cannot see what a name leads to, and
  asks only names that are on the list of hosts themselves. `host_windows`:
  `WindowsConnector`, which checks both (UNVERIFIED). `host_trust`: `systemTrust(): Result[TrustStore, string]`.

An https page needs `SSL_CERT_FILE` or the bundle of a Linux system. A proxy with a certificate authority of its own works when that file holds
the authority. Certificates and host names are always checked.

## Not yet

- Jobs wait while a connection opens on macOS (names are looked up only in the way that waits) and for all of a load on Windows. WebSockets and bodies in parts need `sockets_posix` (Linux, macOS): the
  host's own sockets, which Windows and interpreted programs have, only wait. A body in parts goes over HTTP/1.1 and must not be compressed.
- The root certificates of macOS and Windows (they need FFI), https:// and SOCKS proxies, server sent pushes, HTTP/3, DNS of its own.
- Asking for a user name and password (401, 407): only those in the URL are sent. A public list of HSTS hosts.
- CSP reports, `sandbox`, integrity metadata, partial content in the cache, the cache on a disk (an embedder can bring a `CacheStorage`).
- A redirect from a registered scheme is not followed.
- Bodies that somebody holds have no common limit; 256 MB for all loads together counts only what is still being unpacked.
- A download is unpacked in memory like any other answer, up to 128 MB; later it should go to the file as it is unpacked, without that limit.

## Sources

RFC 9110, 9111, 9112, 9113, 7541, 6455, 6797, 6265bis; the Fetch, Referrer Policy and CSP standards. `cookies` and `csp` are ported in part from
Ladybird's LibHTTP and LibFetch (BSD-2-Clause). The lengths of the Huffman codes and the static table in `hpack` are RFC 7541's data, taken from
python-hyper/hpack (MIT, Copyright (c) 2014 Cory Benfield).
