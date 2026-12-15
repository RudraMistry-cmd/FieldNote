# FieldNote client handover

## Release decision

The application is available for supervised local evaluation. **Client production handover is blocked** until live research and hosted acceptance pass. This record describes the current checkout and the isolated checks on 15 December 2026.

| Check | Result |
| --- | --- |
| Backend automated suite | 509 passed after the handover corrections |
| Frontend production build | Passed |
| Technical browser run | Failed, no sources or citations, job `f253942e-1345-44f1-95aa-1bb0dd0cee48` |
| Comparison browser run | Failed, no sources or citations, job `624c7af1-f2ef-4a8a-b346-cecc56500c50` |
| Direct PDF browser run | Partial, one source and one citation, requested facet unanswered, job `fdd39abd-f142-4f99-a5f9-595f1138cd50` |
| Browser console | No errors in the inspected session |
| Hosted HTTPS, capacity, two-seat isolation and client UAT | Unverified |

The configured Tavily endpoint returned HTTP 432 in a direct search check. The keyless DuckDuckGo check returned zero results. No provider keys or saved preferences were changed. Search availability must be restored and the live scenarios repeated before release. A successful health check alone does not establish research quality.

## What is delivered

FieldNote provides research conversations and standalone investigations, project workspaces and scoped memory, evidence and provenance inspection, reproducible analysis, specialized research workflows, opt-in monitoring, and cited research reports. The backend uses FastAPI and SQLite. The React/Vite frontend calls the same research engine. Research can return partial results when evidence or providers are unavailable.

## Local setup

Install Python 3.11 or newer and Node.js 20.19+ or 22.12+. From the repository root on Windows use the following commands in separate terminals after creating and installing the backend environment.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open the Vite URL printed in the terminal. Configure a supported model and search provider in local Settings. Keep credentials out of screenshots, logs, source control and client messages. Local saved settings can contain plaintext secrets, so restrict the project directory and its backups. See [security and privacy](SECURITY_AND_PRIVACY.md).

Run backend tests from `backend` with `.\.venv\Scripts\python.exe -m pytest -q` and build the frontend from `frontend` with `npm.cmd run build`.

## Hosted private deployment

Follow the [Vercel and Oracle operator guide](../DEPLOYMENT_VERCEL_ORACLE.md). Provision a private service account, workspace directory and unique access key per seat. Keep the API and any local model bound to loopback behind HTTPS. Configure the frontend API origin at build time. Use a functioning approved search provider and model, with credentials stored only on the server. Budget for VM capacity, external provider quotas and costs. DuckDuckGo alone has limited keyword discovery coverage.

Before inviting the client, verify HTTPS and CORS from the actual frontend, unauthenticated rejection, cross-seat ID isolation, restart recovery, rate limits and provider outage handling. Check the deployed machine under expected concurrency. This repository contains deployment preparation; no hosted deployment was performed in this check.

## Backup and recovery

Use `python -m app.workspace_admin export` and `restore` as described in the operator guide. Keep the SQLite snapshot and checksum manifest together in encrypted, access-controlled storage. Restore into a fresh directory and verify records and citations before switching a stopped service to it. Keep an explicitly controlled rollback copy.

Deletion can leave independent research runs and prior exports containing the original material. Document these boundaries to the client. The operator must expire backups and retired-seat exports according to the agreed retention policy. Automatic expiry and complete active-record erasure remain unverified release requirements. Do not promise that deleting a conversation purges all related data.

## Acceptance and escalation

Use the [manual acceptance guide](MANUAL_UAT_GUIDE.md) and [bug register](BUG_REGISTER.md). Repeat the technical, comparison and PDF scenarios from the deployed frontend. Verify the actual passages answer each requested part, citations open the retained sources, and partial results identify gaps. Test a follow-up with a named subject, project isolation, workflow execution, monitoring opt-in, archive/delete and backup recovery. Record build, job IDs, timings, provider, outcomes and limitations without secrets.

If search fails, check the provider account and quota privately, then retry a fresh job. If the model fails, inspect the sanitized diagnostics and retained evidence. If a seat may be compromised, stop its service, revoke its key, preserve safe incident metadata and rotate credentials before restoring access.

Client sign-off requires the deployed acceptance checks, an agreed retention policy and an identified operator. Keep this release in supervised evaluation until those gates pass.
