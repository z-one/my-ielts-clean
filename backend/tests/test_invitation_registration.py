"""Isolated in-memory database; never imports app.main or connects to production."""
import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.api.auth import register
from app.core.invitations import hash_invitation
from app.database import Base, engine, SessionLocal
from app.models.invitation import InvitationCode
from app.models.user import User
from app.schemas.user import UserCreate


class InvitationRegistrationTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.create_all(engine)
        self.db = SessionLocal()
        self.db.add(InvitationCode(
            code_hash=hash_invitation("test-invite"),
            expires_at=datetime.utcnow() + timedelta(days=1),
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(engine)

    def payload(self, code="test-invite", username="alice"):
        return UserCreate(username=username, email=f"{username}@example.com",
                          password="test-password", invitation_code=code)

    def test_missing_code_is_rejected(self):
        with self.assertRaises(ValidationError):
            UserCreate(username="alice", email="alice@example.com", password="secret")

    def test_invalid_code_creates_no_user(self):
        with self.assertRaises(HTTPException):
            register(self.payload("wrong"), self.db)
        self.assertEqual(self.db.query(User).count(), 0)

    def test_expired_code_is_rejected(self):
        self.db.query(InvitationCode).update({"expires_at": datetime.utcnow() - timedelta(seconds=1)})
        self.db.commit()
        with self.assertRaises(HTTPException):
            register(self.payload(), self.db)

    def test_success_consumes_code_and_reuse_is_rejected(self):
        user = register(self.payload(" test-invite "), self.db)
        self.assertEqual(user.username, "alice")
        self.assertIsNotNone(self.db.query(InvitationCode).first().used_at)
        with self.assertRaises(HTTPException):
            register(self.payload(username="bob"), self.db)
        self.assertEqual(self.db.query(User).count(), 1)

    def test_failed_commit_does_not_consume_code(self):
        with patch.object(self.db, "commit", side_effect=IntegrityError("insert", {}, Exception())):
            with self.assertRaises(HTTPException):
                register(self.payload(), self.db)
        self.assertIsNone(self.db.query(InvitationCode).first().used_at)
        self.assertEqual(self.db.query(User).count(), 0)


if __name__ == "__main__":
    unittest.main()
