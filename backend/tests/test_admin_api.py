import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-only-admin-secret-key-at-least-32-characters"

import unittest
from unittest.mock import patch
from datetime import datetime
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.words import router as words_router
from app.core.security import create_access_token, get_password_hash
from app.database import Base, get_db
from app.config import get_settings
from app.models.admin import AdminAccount, AdminAuditLog
from app.models.invitation import InvitationCode
from app.models.user import User


class AdminApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password_hash = get_password_hash("admin-test-password")

    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine)
        with self.sessions() as db:
            db.add(AdminAccount(username="manager", password_hash=self.password_hash))
            db.add(User(username="learner", email="learner@example.com", password_hash=self.password_hash))
            db.commit()
        app = FastAPI()
        app.include_router(admin_router)
        app.include_router(auth_router)
        app.include_router(words_router)

        def test_db():
            with self.sessions() as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def admin_headers(self):
        response = self.client.post("/api/admin/login", json={"username": "manager", "password": "admin-test-password"})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['token']}"}

    def test_anonymous_and_learner_cannot_manage(self):
        headers = {"Authorization": f"Bearer {create_access_token({'sub': '1'})}"}
        for path in ("/system/user/list", "/invitations/list", "/audit/list", "/getInfo", "/getRouters"):
            self.assertEqual(self.client.get("/api/admin" + path).status_code, 401)
            self.assertEqual(self.client.get("/api/admin" + path, headers=headers).status_code, 401)
        self.assertEqual(self.client.post("/api/admin/invitations", json={}, headers=headers).status_code, 401)
        self.assertEqual(self.client.put("/api/admin/system/user/changeStatus", json={"userId": 1, "status": "1"}, headers=headers).status_code, 401)

    def test_invitation_lifecycle_and_no_secret_in_list_or_audit(self):
        headers = self.admin_headers()
        response = self.client.post("/api/admin/invitations", headers=headers, json={"count": 2, "days": 7})
        codes = response.json()["data"]["codes"]
        self.assertEqual(len(codes), 2)
        listing = self.client.get("/api/admin/invitations/list", headers=headers)
        self.assertEqual(listing.json()["total"], 2)
        self.assertNotIn(codes[0], listing.text)
        invitation_id = listing.json()["rows"][0]["id"]
        self.assertEqual(self.client.delete(f"/api/admin/invitations/{invitation_id}", headers=headers).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/admin/invitations/{invitation_id}", headers=headers).status_code, 409)
        with self.sessions() as db:
            self.assertLessEqual(db.get(InvitationCode, invitation_id).expires_at, datetime.utcnow())
            self.assertTrue(db.query(AdminAuditLog).count() >= 3)
        revoked_registration = self.client.post("/api/auth/register", json={"username": "revoked", "email": "revoked@example.com", "password": "password", "invitation_code": codes[1]})
        self.assertEqual(revoked_registration.status_code, 400)
        logs = self.client.get("/api/admin/audit/list", headers=headers)
        self.assertNotIn(codes[0], logs.text)
        # The other generated code is accepted by the existing registration API.
        response = self.client.post("/api/auth/register", json={"username": "invited", "email": "invited@example.com", "password": "password", "invitation_code": codes[0]})
        self.assertEqual(response.status_code, 201, response.text)
        response = self.client.post("/api/auth/register", json={"username": "reused", "email": "reused@example.com", "password": "password", "invitation_code": codes[0]})
        self.assertEqual(response.status_code, 400)

    def test_disabling_user_blocks_login_and_existing_token(self):
        headers = self.admin_headers()
        learner_headers = {"Authorization": f"Bearer {create_access_token({'sub': '1'})}"}
        response = self.client.get("/api/words/progress?chapter=test", headers=learner_headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.put("/api/admin/system/user/changeStatus", json={"userId": 1, "status": "1"}, headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/words/progress?chapter=test", headers=learner_headers).status_code, 401)
        response = self.client.post("/api/auth/login", data={"username": "learner", "password": "admin-test-password"})
        self.assertEqual(response.status_code, 400)
        self.client.put("/api/admin/system/user/changeStatus", json={"userId": 1, "status": "0"}, headers=headers)
        self.assertEqual(self.client.post("/api/auth/login", data={"username": "learner", "password": "admin-test-password"}).status_code, 200)

    def test_logout_revokes_admin_token(self):
        headers = self.admin_headers()
        self.assertEqual(self.client.post("/api/admin/logout", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/admin/getInfo", headers=headers).status_code, 401)

    def test_admin_token_is_not_learner_token(self):
        self.assertEqual(self.client.get("/api/auth/me", headers=self.admin_headers()).status_code, 401)

    def test_failed_admin_login_is_throttled(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/api/admin/login", json={"username": "manager", "password": "wrong"}).status_code, 401)
        self.assertEqual(self.client.post("/api/admin/login", json={"username": "manager", "password": "admin-test-password"}).status_code, 429)

    def test_default_secret_cannot_enable_admin(self):
        with patch.object(get_settings(), "SECRET_KEY", "your-secret-key-change-this"):
            response = self.client.post("/api/admin/login", json={"username": "manager", "password": "admin-test-password"})
            self.assertEqual(response.status_code, 503)

    def test_pagination_and_batch_limits(self):
        headers = self.admin_headers()
        self.assertEqual(self.client.get("/api/admin/system/user/list?pageSize=1000", headers=headers).status_code, 422)
        self.assertEqual(self.client.post("/api/admin/invitations", json={"count": 21}, headers=headers).status_code, 422)
        response = self.client.get("/api/admin/system/user/list?userName=learner", headers=headers)
        self.assertEqual(response.json()["total"], 1)
        self.assertNotIn("password", response.text)


if __name__ == "__main__":
    unittest.main()
