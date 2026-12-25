# Cloudflare Workers Static Assets canary

This proposal preserves the existing Merah hosting and deploy path. It does not change DNS, routes, or live deployment; only a deliberately selected manual workflow can publish the reserved separate `padic-logic-canary` Worker, and no custom domain is configured. Use an unused name: **check for a conflicting Worker first**. If the account's workers.dev domain is not already enabled, stop and review that setup separately. Canary assets are public when deployed (noindex is not access control).

## Validate without credentials

```sh
npm ci
npm test
npm run lint
npm run build
python3 scripts/cloudflare-canary.py
npx --yes wrangler@4.177.0 deploy --config wrangler.canary.json --dry-run
```

Only Vite's `dist/` index, favicon and generated JavaScript/CSS assets (including the browser search Web Worker) are accepted. The Sudoku anchor is URL-fragment routing; no general SPA fallback is needed. The optional language-model feature depends on browser capabilities but no Merah runtime.

The staging directory `tmp/cloudflare-canary/` is ignored by Git and must not exist at the start; remove only that generated directory before rerunning locally. All source assets are checked for symlinks, local HTML references and free-tier ceilings (20,000 files and 25 MiB per file). The added hidden-to-indexers response header is for the canary only. Cloudflare static requests and storage are currently free on normal static hosting; verify account quotas and applicable plans before publishing.

## Publish canary only after review

1. Review and merge the preparation branch normally: GitHub only dispatches a workflow defined on the default branch. A default false manual dispatch on `main` only runs offline validation/dry-run; it does not need credentials. Existing deployment workflows are unchanged.
2. Confirm the reserved Worker is yours or unallocated, your workers.dev subdomain is established, and account capacity/limits fit. Configure `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_WORKERS_SUBDOMAIN` as repository variables and a **restricted** `CLOUDFLARE_CANARY_API_TOKEN` as a GitHub Actions secret (account Workers Scripts Write and only any read permissions necessary, no DNS, Routes, admin or billing permissions). Never commit or print credentials. No new paid allocation is authorized by this workflow.
3. Dispatch `Cloudflare static canary (manual)` on `main` with `publish_canary=true`. The workflow targets only `https://padic-logic-canary.<account-subdomain>.workers.dev`; it compares every asset's bytes and MIME, verifies noindex and missing-asset 404. Review the actual Cloudflare deployment, do not report merely from dry-run.
4. Inspect the canary in a real browser. Exercise CSP and Sudoku (#sudoku), start search, confirm Web Worker and optional browser-only language features behave equivalently. Check exact production paths, root and /index.html handling, cache headers, large download support if needed; compare against the existing site after Merah connectivity returns. Capture revision and hashes. If output differs or public routes are incomplete, stop.

## Production cutover (not implemented by this preparation)

Before any separately authorized cutover, snapshot the existing `padic-logic.symmachus.org` proxied origin record(s), enabled routes, vhost/redirects, TTL and public headers; record rollback values privately. Build a production config with the reviewed output from the same tested revision, remove canary-only noindex, and use a separate Worker name and credential. Verify staging / acceptance and confirm no conflicting route. Establish the exact single custom-domain mapping only with approval and verification, then verify public TLS, same asset bytes and all user-facing routes. Replace the existing deployment target only after production is healthy, keep Merah rollback available until stability checked, and update project documentation. If checks fail, remove only the newly attached custom domain/route as applicable, restore the saved original DNS configuration and verify original site recovery. Never remove an unrelated record, alter another vhost, disable access controls, or upload private repository contents.

Reference: [Static Assets configuration](https://developers.cloudflare.com/workers/static-assets/) and [platform limits](https://developers.cloudflare.com/workers/platform/limits/).
