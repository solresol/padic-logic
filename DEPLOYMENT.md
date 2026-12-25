# Deployment

This is a static Vite application deployed to Cloudflare Workers Static Assets. See [CLOUDFLARE-CANARY.md](CLOUDFLARE-CANARY.md) for live deploy, stage verification, and rollback. GitHub-hosted CI runs tests and builds; production deployment is enabled by the repository's Cloudflare production activity gate.

The original Merah directory `padiclogic@merah:/var/www/vhosts/padic-logic.symmachus.org/htdocs/` remains a rollback origin; `npm run deploy:merah` is manual only. No Merah SSH is needed for Cloudflare. Do not remove its origin record or directory as part of routine Cloudflare deployment.

## Vhost reference (historical rollback)

The static vhost directory has been provisioned on `merah`:

```text
/var/www/vhosts/padic-logic.symmachus.org/htdocs
```

The `htdocs` directory is owned by `padiclogic:padiclogic`.

The active OpenBSD `httpd` configuration follows this shape:

```conf
server "padic-logic.symmachus.org" {
	log style combined
	directory { auto index }
	listen on $listen_addr port 80
	root "/vhosts/padic-logic.symmachus.org/htdocs"
}
```

If the host configuration is changed separately, validate it with:

```bash
doas httpd -n -f /etc/httpd.conf
doas rcctl reload httpd
```
