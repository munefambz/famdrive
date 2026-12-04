# FamDrive storage configuration

FamDrive never exposes storage credentials or raw directory paths to the Flutter app.
The backend performs every transfer and resolves ownership/permissions before read,
preview, write or delete.

## Backend selection

Set `STORAGE_BACKEND` in the backend environment:

| Value | Implementation | Security |
|---|---|---|
| `local` | Local filesystem under `LOCAL_STORAGE_PATH` | Dev/tests only. Render's filesystem is ephemeral — **never** use in production. |
| `sftp` | SSH File Transfer via Paramiko | **Recommended.** Encrypted in transit. |
| `ftps` | FTP over explicit TLS (`FTP_TLS`) | Encrypted in transit. Use if SFTP is unavailable. |
| `ftp` | Plain FTP | **Insecure.** Requires `ALLOW_UNENCRYPTED_FTP=true` explicitly. Credentials and family files travel in clear text. Do not use for real family data. |

The backend logs a loud warning when plain FTP is selected. It refuses to start with
`STORAGE_BACKEND=ftp` unless the explicit override is set.

## Required environment variables

```
STORAGE_BACKEND=sftp            # local|sftp|ftps|ftp
FTP_HOST=<host>
FTP_PORT=22                     # 22 SFTP, 990 FTPS implicit, 21 FTP/FTPS explicit
FTP_USERNAME=<username>
FTP_PASSWORD=<password>
FTP_ROOT_DIRECTORY=/home/<user>/famdrive
FTP_PROTOCOL=sftp               # informational; STORAGE_BACKEND is authoritative
```

Where the host supports it, prefer key-based SSH authentication. If only a password
is available, keep it in Render's secret environment settings, never in Git.

## Directory layout (server-side only)

```
famdrive/
  users/{USER_ID}/
    Photos/
    Videos/
    Documents/
    Other/
    {Custom_Folder}/
  shared/
    family_photos/
    family_documents/
    family_memories/
```

- Storage filenames are generated UUIDs with a safe extension.
- Original filenames are stored only in the database and returned to clients as
  `original_filename`.
- A strict key validator rejects `..`, absolute paths, encoded separators and any
  path outside the two approved prefixes.
- Each user's directory is isolated; shared files live under a separate prefix.
- Uploads stream in chunks; no whole-file buffering in memory.
- Interrupted uploads are represented by `upload_sessions` rows for retry tracking.

## Verification checklist (run after credentials are supplied)

1. Backend health reports `storage: ok`.
2. Upload a small test file; confirm it physically exists at the expected remote path.
3. Download it and compare checksum/size.
4. Confirm another authenticated user receives 403 for the private file.
5. Confirm a pending (unapproved) account cannot read `shared` scope.
6. Attempt a traversal path (`../`) and confirm rejection.
7. Test a large file (e.g. 100 MB) to confirm streaming and timeout behaviour.
