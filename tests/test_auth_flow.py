import os
import unittest
from pathlib import Path
from uuid import uuid4

TEST_DB_PATH = Path(__file__).resolve().parent / "test_omnichannel.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["SQLITE_DB_PATH"] = str(TEST_DB_PATH)
os.environ["JWT_SECRET_KEY"] = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
os.environ["JWT_ACCESS_TOKEN_TTL_MINUTES"] = "60"
os.environ["JWT_ISSUER"] = "test-suite"
os.environ["JWT_AUDIENCE"] = "test-api"

from fastapi.testclient import TestClient

from app.api import routes
from app.core.security import create_access_token
from app.main import app
from app.models.schemas import Role, UserCreate


class AuthFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        routes.repository.bootstrap()
        cls.admin = routes.repository.create_user(
            str(uuid4()),
            UserCreate(
                email="admin@test.local",
                full_name="Admin User",
                role=Role.admin,
                password="AdminPassword123!",
            ),
        )
        cls.operator = routes.repository.create_user(
            str(uuid4()),
            UserCreate(
                email="operator@test.local",
                full_name="Operator User",
                role=Role.operator,
                password="OperatorPassword123!",
            ),
        )
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()

    def login(self, email: str, password: str) -> str:
        response = self.client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["token_type"], "bearer")
        self.assertEqual(payload["expires_in"], 3600)
        return payload["access_token"]

    def test_login_returns_bearer_token(self) -> None:
        token = self.login("admin@test.local", "AdminPassword123!")
        self.assertTrue(token)

    def test_admin_can_list_users(self) -> None:
        token = self.login("admin@test.local", "AdminPassword123!")
        response = self.client.get(
            "/api/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 2)

    def test_operator_cannot_list_users(self) -> None:
        token = self.login("operator@test.local", "OperatorPassword123!")
        response = self.client.get(
            "/api/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(response.status_code, 403)

    def test_operator_can_create_conversation(self) -> None:
        token = self.login("operator@test.local", "OperatorPassword123!")
        response = self.client.post(
            "/api/conversations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "customer_id": "cust-auth-test",
                "channel": "sms",
                "customer_name": "Customer",
                "customer_contact": "+15550001111",
                "language": "en",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["channel"], "sms")

    def test_role_mismatch_token_is_rejected(self) -> None:
        forged_token = create_access_token(
            user_id=self.operator.id,
            role=Role.admin,
            email=self.operator.email,
        )
        response = self.client.get(
            "/api/users",
            headers={"Authorization": f"Bearer {forged_token}"},
        )
        self.assertEqual(response.status_code, 403)

    def test_customer_public_flow_preserves_context_across_channels(self) -> None:
        first = self.client.post(
            "/public/customer/messages",
            json={
                "customer_id": "cust-cross-channel",
                "channel": "sms",
                "content": "My order is delayed.",
                "customer_name": "Ada Customer",
                "customer_contact": "+15550002222",
                "language": "en",
            },
        )
        self.assertEqual(first.status_code, 200)
        first_payload = first.json()

        second = self.client.post(
            "/public/customer/messages",
            json={
                "customer_id": "cust-cross-channel",
                "channel": "whatsapp",
                "content": "I am continuing the same issue on WhatsApp.",
                "customer_name": "Ada Customer",
                "customer_contact": "+15550002222",
                "language": "en",
            },
        )
        self.assertEqual(second.status_code, 200)
        second_payload = second.json()

        third = self.client.post(
            "/public/customer/messages",
            json={
                "customer_id": "cust-cross-channel",
                "channel": "whatsapp",
                "content": "Can you give me another update?",
                "customer_name": "Ada Customer",
                "customer_contact": "+15550002222",
                "language": "en",
            },
        )
        self.assertEqual(third.status_code, 200)
        third_payload = third.json()

        self.assertNotEqual(
            first_payload["conversation"]["id"],
            second_payload["conversation"]["id"],
        )
        self.assertEqual(
            second_payload["conversation"]["id"],
            third_payload["conversation"]["id"],
        )
        self.assertGreaterEqual(second_payload["result"]["memory_messages_used"], 3)
        self.assertGreaterEqual(third_payload["result"]["memory_messages_used"], 5)


if __name__ == "__main__":
    unittest.main()
