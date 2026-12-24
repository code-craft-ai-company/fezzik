# fezzik.net

HTTP for the browser and for embedders. Everything works on bytes and plain data; only the modules named `host_*` touch the machine.
A load waits until its answer is there; the observer sees the progress and can cancel.

## The loader: `fezzik.net.loader`

    interface SchemeHandler { func load(request: Request): Response; }
    class Loader(session: NetworkSession)
        registerScheme(scheme: string, handler: SchemeHandler)     such as "app"; also replaces a built-in one
        setInterceptor(interceptor: RequestInterceptor)
        load(request: Request): Response                           http, https, data, about, and what was registered
        loadWith(request: Request, observer: LoadObserver): Response

## Plain data: `fezzik.net.types`

    struct Header { name: string; value: string; }
    struct Request { method, url: string; headers: list[Header]; body: bytes; mode, credentials, cache, redirect, destination: string;
                     origin, topLevelUrl, referrer, referrerPolicy: string; topNavigation: bool }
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
        fetch(request: Request, observer: LoadObserver): Response
        pub let cookies: CookieJar; cache: HttpCache; hsts: HstsStore
        setProxy(ProxySettings); setUserAgent(string); setLanguages(string); closeIdle()

    interface Connector { func connect(host: string, port: int): Connection; }       `fezzik.net.connect`; IoError on failure
    interface Connection { receive(): Held; send(data: bytes): void; close(): void }

`systemSession(): NetworkSession`, with the machine's sockets, clock, entropy, root certificates and proxy variables, comes from
`fezzik.net.host_session` for interpreted programs, `fezzik.net.host_posix` for native ones on Linux and macOS, and `fezzik.net.host_windows`
for native ones on Windows, which passes the type check but never ran. The native two also have `randomInts(n)`; only the source of the random numbers
differs, the rest is `fezzik.net.host_machine`.

## The parts

- `http1`: `writeRequest`, class `Http1Parser`. `http2`: class `Http2Client`. `hpack`: `HpackEncoder`, `HpackDecoder`.
- `cookies`: class `CookieJar`: `store(setCookie, url, now, context)`, `cookieHeader(url, now, context)`, `scriptCookies(…)`,
  `setFromScript(text, …)`, `allowThirdParty(yes)`, `export()`, `restore(…)`, `clear(domain)`. `now` is in milliseconds since 1970.
- `cache`: interface `CacheStorage` (its `get` answers an Option), class `MemoryStorage(bytes)`, class `HttpCache(storage)`. `hsts`: class `HstsStore`.
- `cors`: `corsCheck`, `needsPreflight`, `preflightRequest`, `preflightAllows`, `scriptView` (what a script may see of an answer).
- `csp`: `parseCsp`, `policiesOf(headers)`, class `CspPolicy`: `allowsUrl`, `allowsInline`, `allowsEval`. The session does not ask it: the engine
  has the policies, and an interceptor sees every hop.
- `policy`: referrers, blocked ports, mixed content, nosniff, Cross-Origin-Resource-Policy, `isForbiddenHeader` (for headers from scripts).
- `websocket`: `openingRequest`, `openingProblem` (its check), `writeFrame`, class `WebSocketParser`.
- `connect`: `ProxySettings`, `openChannel` (socket, CONNECT tunnel, TLS), class `Channel`.
- `host_sockets`: class `HostConnector`. `host_trust`: `systemTrust(): Result[TrustStore, string]`.

An https page needs `SSL_CERT_FILE` or the bundle of a Linux system. A proxy with a certificate authority of its own works when that file holds
the authority. Certificates and host names are always checked.

## Not yet

- WebSocket connections: SHA-1, which `Sec-WebSocket-Accept` needs, is not in `loup.crypto`, so `openingProblem` takes it from its caller and the
  session opens none.
- Several loads at once, bodies as streams, timeouts, cancelling before the first byte (the host's sockets only wait).
- The root certificates of macOS and Windows (they need FFI), https:// and SOCKS proxies, server sent pushes, HTTP/3, DNS of its own.
- Asking for a user name and password (401, 407): only those in the URL are sent. A public list of HSTS hosts.
- CSP reports, `sandbox`, integrity metadata, partial content in the cache, the cache on a disk (an embedder can bring a `CacheStorage`).
- A redirect from a registered scheme is not followed.

## Sources

RFC 9110, 9111, 9112, 9113, 7541, 6455, 6797, 6265bis; the Fetch, Referrer Policy and CSP standards. `cookies` and `csp` are ported in part from
Ladybird's LibHTTP and LibFetch (BSD-2-Clause). The lengths of the Huffman codes and the static table in `hpack` are RFC 7541's data, taken from
python-hyper/hpack (MIT, Copyright (c) 2014 Cory Benfield).
