# FieldNote on Vercel and Oracle

The Vercel build serves a static frontend. Caddy provides HTTPS on the Oracle VM and routes requests by the workspace name. Each workspace has one FastAPI process, one SQLite database, one OS user, and one access key. Caddy routes the label and the backend checks both the label and key. A Vercel build can serve several private workspaces through the same HTTPS API origin.

## Local setup

Follow the repository README. From `backend`, run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`. Vite defaults to the local proxy. Local mode supports model settings and needs no shared-workspace access key.

## Prepare the Oracle service

Install backend dependencies into `/opt/fieldnote/backend/.venv` using `python -m pip install .` from the backend directory. Use a Linux service account for each invited workspace, such as `fieldnote-alice`; make its data directory private and owned by that account. Initialize it as that account.

```sh
cd /opt/fieldnote/backend
.venv/bin/python -m app.workspace_admin init alice /var/lib/fieldnote/alice
```

Create `/etc/fieldnote/alice.env` with root-only permissions. Generate a distinct access key offline with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and deliver it through a trusted private channel. The key grants access to all records within the seat. Rotate it by replacing the environment value and restarting that service.

```dotenv
WRA_ENVIRONMENT=production
WRA_SHARED_WORKSPACE=alice
WRA_SHARED_DATA_DIR=/var/lib/fieldnote/alice
WRA_SHARED_TOKEN=<generate-a-unique-access-key>
WRA_PORT=8101
WRA_CORS_ORIGINS=https://your-project.vercel.app
WRA_MODEL_PROVIDER=ollama
WRA_MODEL_NAME=llama3.2:3b
WRA_LOCAL_MODEL_ENDPOINT=http://127.0.0.1:11434/v1
WRA_SEARCH_PROVIDER=duckduckgo
```

Keep Ollama listening on loopback. Provider and search credentials belong in the Oracle service environment. If using a cloud model or Tavily, set the model adapter and server-side credentials explicitly. Recurring topic checks require Ollama and the keyless search adapter. No production process reads local saved model preferences or migrates the development database automatically.

Install the [systemd unit](../deploy/fieldnote@.service), then start `fieldnote@alice`. Repeat with a different port, OS account, key, and directory for each seat. Run one worker process per database. Verify `curl http://127.0.0.1:8101/health` on the VM. Configure [Caddy](../deploy/Caddyfile.example) with the actual API hostname, seat names, and loopback ports, validate it with `caddy validate --config /etc/caddy/Caddyfile`, and reload. Keep only proxy ports 80 and 443 and restricted SSH open to the Internet. Avoid logging request headers, bodies, or query strings.

## Build and verify the frontend

Set `VITE_RESEARCH_API_URL=https://api.your-domain.example` in Vercel and use `frontend` as the project root. Use the HTTPS origin without `/api` or a path. Run `npm ci` and `npm run build`. A changed origin requires a fresh build. The origin is public configuration. Access keys are entered by invited users and kept in the current tab's memory.

Verify `/health` and an HTTPS CORS preflight including `Authorization` and `X-Fieldnote-Workspace`. Unauthenticated calls to the data API should return 401. Sign in with two different test seats. Confirm each sees its own empty or seeded workspace and that a direct ID from the other seat returns 404. Test signing out, provider outage, and recovery after restarting a service. Shared model settings are operator-managed.

## Limits and operations

Each seat admits one research worker, six active or queued jobs, and up to twelve simultaneous API requests. The service limits body size and request rates. Research timeout and search/retrieval limits are capped in shared mode. Use a small invite list and measure concurrency on the actual VM. Health indicates API process availability. A successful health response does not establish model or search availability.

Export a verified SQLite snapshot and its checksum manifest, and store both in private encrypted backup storage.

```sh
.venv/bin/python -m app.workspace_admin export /var/lib/fieldnote/alice /private-backups/alice-2026-11-30.sqlite3
.venv/bin/python -m app.workspace_admin init alice /var/lib/fieldnote/alice-restore
.venv/bin/python -m app.workspace_admin restore /private-backups/alice-2026-11-30.sqlite3 /var/lib/fieldnote/alice-restore
```

Test the restored copy with the service stopped or a dedicated loopback instance. Check counts, saved questions, retained excerpts, and citation URLs. Promotion requires stopping the original process and switching its private data directory. Keep the old directory as an explicitly controlled rollback copy. For a local-to-shared migration, review the full local export for private data and obtain the owner's authorization. Use `restore --import-local` into a fresh dedicated directory. It copies the entire database and deliberately bypasses the same-seat manifest rule. Local data remains untouched.

A private-demo operator should keep seven daily encrypted backups and delete older copies, including copies from retired seats. In-app deletion removes the supported record and its documented associations. Independent research runs can remain in history, and deleted material may remain in earlier backups until expiry. Workspace retirement requires stopping the service, revoking the key, and removing or expiring the primary directory, exports, and backups as agreed with the owner. Automatic backup rotation, self-serve account management, recovery-key delivery, and a deployed Oracle/Vercel test are release follow-ups.
