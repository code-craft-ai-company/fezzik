# fezzik.tls

A TLS 1.3 client (RFC 8446) that does no I/O: the caller moves the bytes. Cryptography is `loup.crypto`'s; this package adds
the protocol and the rules for certificates. There is no switch that turns certificate or host name checks off.

## `fezzik.tls.client`

    class TlsClient(serverName: string, alpn: list[string], trust: TrustStore, clock: Clock, entropy: Entropy)
        takeOutput(): bytes            what to send to the server now; the first call makes the ClientHello
        feed(data: bytes): void        bytes from the server, cut anywhere
        endOfStream(): void            the transport ended; without close_notify that is a failure
        write(data: bytes): bool       application data; false before the handshake ends and after `close`
        read(): bytes                  the application data that came since the last call
        close(): void                  sends close_notify
        state(): int                   TLS_START, TLS_HANDSHAKE, TLS_OPEN, TLS_CLOSED, TLS_FAILED
        failure(): string              why it failed, in words for a user
        failureKind(): int             FAIL_NONE, FAIL_CERTIFICATE, FAIL_PROTOCOL, FAIL_ALERT, FAIL_ENDED
        alpnProtocol(): string         what the server chose, or ""
        suiteName(): string
        peerChain(): list[Certificate]
        resume(session: TlsSession): bool   before the first takeOutput: offers a ticket of an earlier connection
        resumed(): bool
        takeSessions(): list[TlsSession]   the tickets that came since the last call
        updateKeys(): void             a KeyUpdate that asks the server for one too

## `fezzik.tls.certs`

    class TrustStore()                 trust anchors, and revocation lists that the caller has
        addPem(text: string): int      every CERTIFICATE of a PEM text; how many
        addDer(der: list[int]): bool
        addCrl(der: list[int]): void
        holds(certificate): bool
    parseCertificate(der): Result[Certificate, string]
    verifyChain(chain, serverName, trust, unixSeconds, ocsp): string     "" or the reason, in words
    hostMatches(certificate, name): bool

## `fezzik.tls.host`

    interface Clock { func unixMillis(): int; }
    interface Entropy { func randomBytes(n: int): list[int]; }

## What it does

Suites ChaCha20-Poly1305, AES-128-GCM and AES-256-GCM; groups X25519 and P-256, with HelloRetryRequest; server signatures ECDSA (P-256, P-384,
P-521), RSA-PSS and Ed25519; ALPN; tickets with (EC)DHE; KeyUpdate; stapled OCSP. Certificates: path building through the server's
intermediates, validity, basicConstraints, path length, key usage, extended key usage, DNS and IP name constraints, unknown critical
extensions, host names and IP addresses from subjectAltName only, revocation by stapled OCSP and by the caller's CRLs.

Records go through this package's own ciphers (`ciphers`), some hundred times as fast as `loup.crypto`'s. ChaCha20-Poly1305 is offered first: it is the
faster one here, and its time does not depend on the data.

## Not yet

TLS 1.2. Client certificates (a request for one is answered with none). 0-RTT. Post-quantum key shares. Certificate Transparency. Fetching CRLs, OCSP
answers or missing intermediates. RSA-PSS signatures on certificates.
`loup.crypto` says that its curves are not constant-time yet, and AES here goes by tables.

## Sources

RFC 8446, 5280, 6125, 6960; `loup/specs/loup-crypto-packages-v0_1.md` §16 for the shape. Ladybird has no TLS of its own.
