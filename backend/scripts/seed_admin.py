#!/usr/bin/env python3
"""Promote an already-registered Firestore user to the initial family admin."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.base import utcnow
from app.db.firestore import FirestoreStore
from app.models.user import FamilyMembership, User


def promote_admin(email: str) -> None:
    normalized_email = email.strip().lower()
    store = FirestoreStore()
    user = store.first(User, {"email": normalized_email})
    if user is None:
        raise SystemExit(
            "No matching account found. Register and sign in with Firebase first, then retry."
        )

    user.role = "admin"
    user.status = "active"
    user.is_verified = True
    membership = store.first(
        FamilyMembership,
        {"user_id": user.id, "family_id": "primary"},
    )
    if membership is None:
        membership = FamilyMembership(
            user_id=user.id,
            family_id="primary",
            role="admin",
            status="active",
            approved_at=utcnow(),
        )
        store.add(membership)
    else:
        membership.role = "admin"
        membership.status = "active"
        membership.approved_at = utcnow()
    store.commit()
    print(f"Promoted {normalized_email} to the FamDrive family admin.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Email of an existing Firebase account")
    args = parser.parse_args()
    promote_admin(args.email)


if __name__ == "__main__":
    main()
