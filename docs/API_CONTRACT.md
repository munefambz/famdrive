# FamDrive API Contract (v1)

This document is the single source of truth shared by the FastAPI backend and the Flutter client.
Both projects must match it exactly.

Base URL:
- Production: `https://api.2030.co.zw`
- Development: configurable (default `http://10.0.2.2:8000` on Android emulator, `http://localhost:8000` on iOS simulator/desktop)

All application endpoints are prefixed with `/api`. Health is `/health` (unauthenticated).

## Conventions

- Auth: `Authorization: Bearer <access_token>` for all endpoints except auth public routes.
- Access token lifetime: 30 minutes. Refresh token lifetime: 30 days.
- Error responses: always `{"detail": "<human readable string>"}` with a non-2xx status.
  Validation errors must be flattened to a single string by a custom exception handler.
- Dates: ISO 8601 UTC strings.
- IDs: UUID strings.
- List responses: `{"items": [...], "total": int, "page": int, "page_size": int, "has_more": bool}`.
- `scope` is either `private` (owner only) or `shared` (active family members).
- Pending accounts can authenticate but may not access `shared` scope until approved/invited.
- Never expose storage keys, FTP paths, database details, or other users' email addresses where not allowed.

## Auth endpoints

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/auth/register` | `{full_name, email, password, confirm_password, invitation_code?}` | `201 {user, access_token, refresh_token, token_type}` |
| POST | `/api/auth/login` | `{email, password}` | `200 {user, access_token, refresh_token, token_type}` |
| POST | `/api/auth/firebase-session` | `{id_token, full_name?, invitation_code?}` | `200 {user, access_token, refresh_token, token_type}` |
| POST | `/api/auth/refresh` | `{refresh_token}` | `200 {access_token, refresh_token, token_type}` |
| POST | `/api/auth/logout` | `{refresh_token}` | `204` |
| POST | `/api/auth/forgot-password` | `{email}` | `202 {message}` (always same message) |
| POST | `/api/auth/reset-password` | `{token, password, confirm_password}` | `200 {message}` |
| GET | `/api/auth/me` | — | `200 User` |

The mobile app signs in with Firebase Email/Password, then exchanges its Firebase
ID token at `/api/auth/firebase-session`. The backend verifies the token against
`FIREBASE_PROJECT_ID`, resolves the FamDrive account, and issues its normal API
access and refresh tokens. Passwords are sent only to Firebase; the backend
receives the ID token and does not store Firebase passwords.

`User`:
```json
{
  "id": "uuid",
  "full_name": "string",
  "email": "string",
  "role": "admin" | "member",
  "status": "pending" | "active" | "suspended",
  "avatar_url": null,
  "created_at": "iso",
  "storage_used_bytes": 0,
  "storage_limit_bytes": 5368709120
}
```

## File endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/api/files` | Query: `scope=private\|shared` (default private), `folder_id` (uuid or empty = root), `page`, `page_size`, `sort=name\|created_at\|size\|mime_type`, `order=asc\|desc`, `search`, `kind=image\|video\|document\|archive\|other`. Returns paged `File`. |
| POST | `/api/files/upload` | `multipart/form-data`: `files` (repeatable, required), `scope`, `folder_id` optional. Streams to storage. Returns `201 {"files": [File], "failed": [{"filename": "...", "error": "..."}]}`. |
| GET | `/api/files/{file_id}` | `200 File`. Must resolve ownership/permission. |
| GET | `/api/files/{file_id}/download` | `200` streaming bytes, `Content-Disposition: attachment; filename="<original>"`. |
| GET | `/api/files/{file_id}/preview` | `200` streaming bytes, `Content-Disposition: inline`. |
| PATCH | `/api/files/{file_id}` | `{original_filename?: string, folder_id?: uuid|null}`. Returns `File`. |
| POST | `/api/files/{file_id}/move` | `{folder_id: uuid|null}`. Returns `File`. |
| DELETE | `/api/files/{file_id}` | `204`. Deletes storage object + row. |

`File`:
```json
{
  "id": "uuid",
  "original_filename": "holiday.jpg",
  "mime_type": "image/jpeg",
  "size_bytes": 12345,
  "folder_id": null,
  "owner_id": "uuid",
  "scope": "private",
  "created_at": "iso",
  "updated_at": "iso",
  "kind": "image"
}
```
(`kind` is derived from MIME type: `image`, `video`, `document`, `archive`, `other`.)

## Folder endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/api/folders` | Query `scope`, `folder_id` (parent, empty = root). Returns `{"items": [Folder], ...}` paged. |
| GET | `/api/folders/{folder_id}` | `200 Folder` including `breadcrumbs`. |
| POST | `/api/folders` | `{name, parent_id?: uuid|null, scope?: "private"\|"shared"}` → `201 Folder`. |
| PATCH | `/api/folders/{folder_id}` | `{name?: string, parent_id?: uuid|null}` → `Folder`. Must reject moving a folder into its own descendant. |
| DELETE | `/api/folders/{folder_id}` | `204`. Recursively deletes descendant folders and their files. |

`Folder`:
```json
{
  "id": "uuid",
  "name": "Photos",
  "parent_id": null,
  "owner_id": "uuid",
  "scope": "private",
  "created_at": "iso",
  "updated_at": "iso",
  "breadcrumbs": [{"id": "uuid", "name": "Photos"}]
}
```

## Family endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/api/family` | `200 {members: [User], invitations: [Invitation]}`. Admin only sees invitations. |
| POST | `/api/family/invitations` | Admin only. `{email, role?: "member"}` → `201 Invitation` with `code`. |
| POST | `/api/family/invitations/accept` | `{code}` → `200 {message, family: {...}}`. |
| POST | `/api/family/members/{user_id}/approve` | Admin only → `200 User`. |
| DELETE | `/api/family/members/{user_id}` | Admin only → `204`. Cannot remove self. |
| GET | `/api/family/shared` | `200 {folders: [Folder], files: [File]}` at shared root. |
| POST | `/api/family/shared` | Admin/member (active). `{name, parent_id?: uuid|null}` → `201 Folder` in shared scope. |

`Invitation`: `{id, email, code, role, status: "pending"|"accepted"|"expired", created_at, expires_at}`.

## Storage & activity

| Method | Path | Response |
|---|---|---|
| GET | `/api/storage/usage` | `{used_bytes, limit_bytes, shared_used_bytes, shared_limit_bytes, breakdown: {image, video, document, archive, other}}` |
| GET | `/api/activity?page=1&page_size=20` | Paged activity items `{id, action, target_type, target_name, created_at}` |
| GET | `/health/live` | `{status: "ok"}` — lightweight process liveness, no dependency checks |
| GET | `/health` | `{status: "ok", version: "1.0.0", checks: {firestore: "ok", storage: "ok"}}` — dependency readiness; no infrastructure details |

## Storage layout (server-side only, never exposed to clients)

```
famdrive/
  users/{USER_ID}/{Photos,Videos,Documents,Other}/{uuid}.{ext}
  shared/{family_photos,family_documents,family_memories}/{uuid}.{ext}
```

Generated storage filenames are UUID-based; original filenames live only in PostgreSQL.
Path traversal (`..`, absolute paths, encoded separators) must be rejected.
Storage backend is configurable: `local` (dev/test), `sftp`, `ftps`, `ftp` (insecure — must be explicit).
