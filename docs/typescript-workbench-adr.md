# ADR: isolate a TypeScript document-search path in the rehearsal repo

**Status:** experimental draft; no merge or deployment. Based on rehearsal
`b34fbd44`, not the original document-query-demo PR. The established FastAPI
entry and existing routes are unchanged. `/typed-workbench` only becomes
usable after a local/CI build; without that asset it explicitly returns 503.

## Decision

Keep Python for parsing, storage, and BM25. Build a small vanilla TypeScript
front end without a framework. Use existing same-origin `POST /knowledge/files`
with the existing session cookie and request guard, and a small typed JSON read
adapter calling exactly the legacy BM25 implementation. A citation carries the
actual file, optional page, line span, and original excerpt. TypeScript checks
our code at build time; runtime schema validation rejects malformed results
before any citation appears, and browser DOM writes treat excerpts as text.
Fresh search clears previous results before loading or showing an error. While a search is in flight the query is locked; editing the query afterward clears prior citations immediately. Chromium also verifies rendered Traditional Chinese glyphs.


Alternatives: a React/Vite rewrite could simplify a larger interactive app but
would expand dependencies and scope for a single flow. Rewriting FastAPI would
change extraction/retrieval and remove a stable comparison. Adding TypeScript
only to an independent mock would not prove real upload/search behavior.

## Try locally

With Node 22+, from repo root, run `npm ci --prefix typed-workbench` then
`npm run build --prefix typed-workbench`. Start the repo's ordinary FastAPI
entry in an isolated environment or use Playwright, which starts its own on
18777. Visit `/typed-workbench` on that server. Production ports/settings and
the default landing page are unchanged. Tool versions are pinned in the lock:
[Microsoft TypeScript](https://github.com/microsoft/TypeScript) and
[Microsoft Playwright](https://github.com/microsoft/playwright).

## Comparison and boundaries

Same browser session and same uploaded synthetic PDF: both legacy and typed
find PDF-200.pdf page 2 and report zero citations for the unknown query.
New Playwright tests cover blank/unsupported inputs, blocked network and
malformed successful responses removing stale citations, retry, extracted text,
and real browser 320/390/430px layout checks. Existing GitHub Actions remains
independent and unchanged. This demonstrates a typed UI for one path, not better
ranking/latency or a complete migration. It was not added to Docker or Vercel
packaging; no real files, model API, OCR flow, bundled candidate, or physical
phones tested. Other legacy pages and modes are outside this experiment.
