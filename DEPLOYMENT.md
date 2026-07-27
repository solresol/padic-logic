# Deployment

This app is a static Vite build hosted on `merah`.

## Current status

- DNS for `padic-logic.symmachus.org` resolves through Cloudflare.
- The static vhost directory has been provisioned on `merah`.
- The current production build has been synced to `htdocs`.
- GitHub Actions deploys the static build to `htdocs` on pushes to `main`.
- The proposed `httpd.conf` server block validates with `httpd -n`.
- The public vhost is active.

## Automated Deploy

The workflow in `.github/workflows/deploy.yml` runs on pull requests and pushes.
Pull requests run tests and a production build. Pushes to `main` also deploy
`dist/` to:

```text
padiclogic@merah.cassia.ifost.org.au:/var/www/vhosts/padic-logic.symmachus.org/htdocs/
```

Required GitHub repository secrets:

- `MERAH_DEPLOY_KEY`: private half of the dedicated deploy key installed for the `padiclogic` user on `merah`.
- `MERAH_KNOWN_HOSTS`: the SSH host key line for `merah.cassia.ifost.org.au`.

## Manual Deploy

```bash
npm run deploy:merah
```

The script runs the production build and syncs `dist/` to:

```text
padiclogic@merah:/var/www/vhosts/padic-logic.symmachus.org/htdocs/
```

## Vhost reference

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
