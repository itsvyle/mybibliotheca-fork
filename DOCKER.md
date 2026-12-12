# Docker Compose installation

MyBibliotheca 3.0.4 uses PostgreSQL as its primary database. The supplied Compose stack starts the app, PostgreSQL, and Redis. New installations initialize PostgreSQL automatically; existing Kuzu installations must complete the in-app migration wizard.

## Install

```bash
git clone https://github.com/pickles4evaaaa/mybibliotheca.git
cd mybibliotheca
python3 scripts/setup_docker.py
```

The setup command creates a private `.env` file beside `docker-compose.yml`. A `.env` file is a plain text settings file that Docker Compose reads when it starts; the command fills in the secure values the app needs. You do not need to edit it for a basic installation. Keep it in this folder and do not share or commit it.

Start MyBibliotheca:

```bash
docker compose up -d
docker compose ps
docker compose logs -f bibliotheca
```

Open `http://localhost:5054` and create the administrator account. The app files are stored under `./data`; PostgreSQL data uses the `postgres_data` named volume. Back up both.

If Compose reports that `POSTGRES_PASSWORD`, `SECRET_KEY`, or `SECURITY_PASSWORD_SALT` is missing, run `python3 scripts/setup_docker.py` from this folder, then start Compose again. Existing non-empty values are preserved.

If you already have a PostgreSQL data volume, restore the original `POSTGRES_PASSWORD` instead of generating a new one; changing the `.env` value does not change the password stored in that database.

## Run as a non-root user

Compose starts the container directly as the configured `PUID:PGID`; set these
in `.env` to the numeric user and group IDs that should run the app, for example:
```dotenv
PUID=1000
PGID=1000
```

These are runtime settings; they do not need to be known when building the
image. With nonzero IDs, no process in the container starts as root. The
container cannot change ownership in this mode, so make sure the host's `data/`
directory is writable by the selected IDs before starting it. For example, on
Linux, run `sudo chown -R 1000:1000 data` if the IDs are `1000:1000`. With the
default `PUID=0` and `PGID=0`, the app continues to run as root.

## Upgrade a Kuzu installation

An application upgrade alone does not move the database. Keep the existing `data/kuzu` directory in place, back up both the complete `data/` directory and PostgreSQL storage, then update the Compose file to the desired release tag and start the stack. Sign in as an administrator, open **Admin → Database Migration**, and complete the backup, PostgreSQL check, migration, and verification steps in order. Keep the Kuzu database and backups until you confirm the migrated library. Read [docs/MIGRATION.md](docs/MIGRATION.md) first.

## Configuration

The `.env.example` file documents the supported settings. Compose defaults connect the application to the bundled PostgreSQL service and Redis. The production Compose file uses `pickles4evaaaa/mybibliotheca:latest`, which always points at the newest stable release, so `docker compose pull` upgrades the app. To stay on a specific version, change the tag to a release such as `3.0.4`. For a memory-constrained host, lower `WORKERS`; PostgreSQL defaults to six workers. The app automatically uses one worker while Kuzu remains active during migration.

### Cloudflare Access proxy authentication

Set `PROXY_AUTH_ENABLED=true` in `.env`, then recreate the app with
`docker compose up -d`. `PROXY_AUTH_HEADER` selects the HTTP header containing
the authenticated email; it defaults to
`Cf-Access-Authenticated-User-Email`.

On each request, the app checks that header. If its email matches the current
Flask-Login session, that session is reused. Otherwise, the app looks up an
existing account by email and signs in an active match; it never creates an
account. An unknown email remains unauthenticated and normal login-required
behavior applies. The resulting Flask session is used on subsequent requests.

Logging out only clears the app session; because Cloudflare will still send the
identity header, the next request would sign the user back in. To log out of
both layers, set `PROXY_AUTH_LOGOUT_URL` to your Cloudflare Access logout URL.
The app's logout route then clears its session and redirects there to end the
Access session. If the setting is empty, logout is app-local and the next
request can sign in again.

This mode trusts the configured header and does not validate Cloudflare's JWT.
Only enable it when direct access to the app port is blocked and requests can
reach the app only through a Cloudflare Access-protected route.

### Update notice

Administrators see a dismissible "New update available" banner when a newer stable release appears on [GitHub releases](https://github.com/pickles4evaaaa/mybibliotheca/releases). The check runs in the background at most every ~6 hours, uses ETag caching to stay within GitHub's unauthenticated limits, fails silently when offline, and sends only a `MyBibliotheca/<version>` User-Agent. Pre-releases are ignored unless the installed version is a pre-release. Set `UPDATE_CHECK_ENABLED=false` to disable it entirely. The app never updates itself.

For production, use HTTPS through a reverse proxy and protect `.env` and backups. See the [deployment guide](docs/DEPLOYMENT.md) and [backup guide](docs/BACKUP_RESTORE.md).
