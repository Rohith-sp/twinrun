# TwinRun web

Next.js UI for the real TwinRun analysis, execution, review, and evidence API.

```sh
npm ci
npm run dev
```

Start the backend on `127.0.0.1:8000` (see the repository README), then open
`http://localhost:3000/upload`. `/api/*` is proxied to the backend. To use another
backend, set `TWINRUN_API_URL` before starting or building Next.js:

```sh
TWINRUN_API_URL=http://127.0.0.1:9000 npm run dev
```

Upload public fixed-format COBOL, optional copybooks, and seed inputs, or fetch
the bundled public sample from the server. Source stays in session storage
between steps and is sent to the backend when analyzed or run. Live translation
may send source through the configured model gateway; never upload confidential
source or personal data.

Source and copybooks are text uploads and reject NUL bytes. Seed inputs are read
as raw bytes and mapped one-to-one to string ordinals 0–255 for the backend’s
Latin-1 JSON contract, preserving packed fields and fixed-sequential records.

The sample defaults to recorded translation replay. Uploaded programs default
to live mode. Replay still executes both runtimes; it is not the illustrative
landing-page walkthrough.

Run status is polled from the server. Review decisions are persisted by the API;
editing Python submits a selected function and waits for fresh server evidence.
Sensitive approvals require reviewer identity, a reason, and explicit signoff.
Evidence ZIPs are downloaded from the backend, not generated from browser mocks.

```sh
npm test
npx playwright install chromium
npm run test:e2e
npm run lint
npm run build
```

The Node test suite requires Node.js with TypeScript type stripping (Node 22.18+
or 24+). Tests cover payloads, file validation, failures, real-state polling,
decision validation, and persisted review state.

Browser tests use explicitly intercepted API fixtures to verify the real UI’s
upload, analysis, polling, review/signoff, edited-code reruns, downloads, failures,
and mobile layout. They do not replace end-to-end runtime verification against
the Python backend.

For a running backend, the opt-in smoke below uses the actual proxy, sample
files, manual uploads, and server analysis. It explicitly blocks run requests
and makes no model calls:

```sh
TWINRUN_API_URL=http://127.0.0.1:8001 TWINRUN_WEB_URL=http://127.0.0.1:3005 TWINRUN_REAL_BACKEND=1 npm run test:e2e -- e2e/real-backend.spec.ts
```
