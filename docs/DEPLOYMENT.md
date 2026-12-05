# Deploying FamDrive to Render

Render service steps use the Render API; Firestore setup uses the Firebase
Console and Firebase CLI. The Render API key is read from `RENDER_API_KEY` in
your shell and is never stored in the repo.

## 1. Prerequisites

- A pushed Git repository: `https://github.com/munefambz/famdrive`
- `RENDER_API_KEY` exported in the shell
- A local JSON file (outside the repo) containing secret values for the service

Example of the local secret file shape (values omitted):

```json
{
  "FTP_HOST": "...",
  "FTP_PORT": "22",
  "FTP_USERNAME": "...",
  "FTP_PASSWORD": "...",
  "FTP_ROOT_DIRECTORY": "...",
  "SMTP_HOST": "...",
  "SMTP_PORT": "587",
  "SMTP_USERNAME": "...",
  "SMTP_PASSWORD": "...",
  "SMTP_FROM_EMAIL": "...",
  "FIREBASE_PROJECT_ID": "famdrive-2030",
  "FIREBASE_SERVICE_ACCOUNT_JSON": "<the complete service-account JSON encoded as a string>"
}
```

Render generates `JWT_SECRET` itself (`generateValue: true`), so it is never
printed or committed.
Alternatively, add the service-account JSON as a Render Secret File and set
`FIREBASE_SERVICE_ACCOUNT_FILE` to its mounted path.

## 2. Create the service

```bash
export RENDER_API_KEY=...
python3 scripts/render_deploy.py ensure-service
python3 scripts/render_deploy.py set-env --env-file /path/to/local-secrets.json
python3 scripts/render_deploy.py status
```

For an already-created service, `ensure-service` does not update environment
variables. Add `FIREBASE_PROJECT_ID=famdrive-2030` and the service-account
secret before deploying.
Also replace any existing Start Command that runs `alembic upgrade head` with
the Uvicorn command above, and remove the obsolete `DATABASE_URL` variable.

Service settings applied:

- Name: `famdrive-api`
- Runtime: Python 3.12.9
- Plan: Free
- Build: `pip install -r backend/requirements.txt`
- Start: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/health/live` (lightweight process liveness)
- Auto-deploy: on push to `main`
- Firebase ID tokens are verified against `FIREBASE_PROJECT_ID`; this is a
  project identifier, not a credential.

## 3. Firestore metadata

Create a **Cloud Firestore Standard** database in **`us-west1`** in the
`famdrive-2030` Firebase project. This is the selected permanent location.
Firestore collections/documents are created automatically when the backend
first writes data; there are no SQL migrations to run and the cPanel MySQL
database is no longer used.
File contents remain on the configured SFTP storage; Firestore stores app
metadata only.

The backend uses the Firebase Admin SDK. Create a dedicated service account
with the **Cloud Datastore User** role (`roles/datastore.user`), then add its
key to Render as a Secret File (`FIREBASE_SERVICE_ACCOUNT_FILE`) or a secret
environment variable (`FIREBASE_SERVICE_ACCOUNT_JSON`). Do not commit the key.
Keep the Firestore client rules in `firestore.rules` deny-all: Admin SDK calls
from the backend bypass these rules, while direct client access remains blocked.
Deploy the rules with `firebase deploy --only firestore:rules --project famdrive-2030`
after the Firestore database has been created.

To establish the initial family administrator:

1. Register and sign in once with the intended admin email.
2. From `backend/`, with the same Firestore service-account configuration
   available locally, run:

   ```bash
   python scripts/seed_admin.py --email admin@example.com
   ```

The script promotes only that existing account; it does not create credentials
or expose an unauthenticated admin endpoint.

## 4. Custom domain

```bash
python3 scripts/render_deploy.py add-domain
```

This prints the **exact** CNAME target Render requires. Add that single DNS record
through your DNS provider:

```
Type:  CNAME
Name:  api
Value: <the exact target printed by the command>
TTL:   Automatic (or 3600)
```

Do **not** change any existing root or `www` records. Do not guess the target.
After the record propagates:

```bash
python3 scripts/render_deploy.py verify-domain
curl -sS https://api.2030.co.zw/health
```

Only claim the domain is live after `dnsVerified` is true and
`curl -i https://api.2030.co.zw/health/live` returns `200`.

`GET /health/live` is deliberately dependency-free and is suitable for an
external uptime monitor. `GET /health` checks Firestore and storage too, so it
can be slow or return `503` when either dependency is unavailable.
For an existing Render service, update its health check path to `/health/live`
in the service settings; changing the Blueprint alone does not update a
service created outside that Blueprint.

Render Free web services sleep after 15 minutes without inbound traffic and
typically take about a minute to wake. To reduce cold starts, configure an
external uptime monitor to request
`https://api.2030.co.zw/health/live` about every 10 minutes. A ping generated
inside the Render service cannot wake an instance that is already asleep.
Frequent external pings keep the Free instance running and consume its monthly
instance-hour allowance; upgrading the web service to a paid instance is the
reliable option for production.

## 5. Post-deploy verification

- `GET /health` → 200
- `GET /docs` → Swagger UI
- Register → Login → `GET /api/auth/me`
- Upload → Download → Delete
- Private file denied to second user
- Pending account denied shared scope; approved member allowed
- `GET /api/storage/usage` reflects uploaded bytes
- Confirm files exist on the remote storage server

## 6. Secrets policy

- Never commit `.env`, tokens, passwords, or keys.
- `.env.example` files contain placeholders only.
- The Render API key, Firebase service-account key, and FTP/SMTP passwords live
  only in your shell/Render UI.
- If the API key is ever pasted into a shared chat, revoke and recreate it.
