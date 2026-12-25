# Cloudflare static delivery

Worker: `padic-logic-canary` (same Worker name for canary and production). Production host: `padic-logic.symmachus.org`.
Only reviewed public assets are staged; the private repo itself is never uploaded. Existing Merah origin and its proxied DNS record remain as rollback. Dashboard exact route `padic-logic.symmachus.org/*` is managed separately, never by Wrangler. Workers.dev canary is public but noindex; production disables workers.dev and preview URLs, and removes noindex.

GitHub-hosted runner: dispatch `Cloudflare static deployment` in dry-run mode first, then canary mode from main with `CLOUDFLARE_PRODUCTION_ACTIVE` unset/false. Only the scoped Worker Editor token is needed, stored in `CLOUDFLARE_CANARY_API_TOKEN`, alongside account ID/subdomain repository vars. No DNS permissions required, no secret in Git. After exact canary verification (bytes, MIME, headers, 404), ensure the proxied origin record and route snapshot are preserved and create only the approved dashboard route. Set repository variable `CLOUDFLARE_PRODUCTION_ACTIVE=true` then dispatch production. Verify served bytes/MIME/indexing and 404; normal main pushes then deploy production. Invalid output or manifest changes fail closed.

Rollback: first set production activity false, then remove only the exact dashboard route if a production rollback is necessary. Existing Merah origin record and directory have not been changed by the Cloudflare deployment and become reachable when Merah is online. Do not remove unrelated route or DNS entries. Original Merah deploy can still be performed explicitly if needed: npm run deploy:merah.

Reference: [Static Assets configuration](https://developers.cloudflare.com/workers/static-assets/) and [platform limits](https://developers.cloudflare.com/workers/platform/limits/).
