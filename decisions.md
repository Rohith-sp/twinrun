# Architectural decisions

## Controlled sample first

We start with a self-written batch sample rather than customer COBOL or CardDemo. It is safe to send to Gemini and provides known rounding and record-layout cases for repeatable tests. This is not representative of all COBOL. Expand to a public CardDemo module after the controlled pipeline works, retaining its provenance and documenting I/O simplifications.

## Fail closed on unsupported COBOL

Initial support is intentionally narrower than the full PRD. Unsupported constructs must be reported rather than silently treated as supported. Extend syntax only with tests and GnuCOBOL-backed examples.

The current paragraph inventory is an experiment, not that parser: it does not yet enforce this rule and must not gate translation or support parity claims.

## Execution boundary

Generated Python is untrusted. It must not be run directly on the host. A timeout alone is not a sandbox: the planned runner must use a restricted container without network access and with resource limits.

## Gemini transport

The initial client uses the standard-library HTTP stack and sends the key in a header rather than the URL. Its retry implementation is preliminary; replay, jitter, ledger integration and verification with a real API key remain pending.
