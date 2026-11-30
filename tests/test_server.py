import http.cookiejar
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import server


class StorefrontApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.previous_database = server.DATABASE
        cls.previous_database_url = server.DATABASE_URL
        cls.previous_admin_password = server.ADMIN_PASSWORD
        server.DATABASE = Path(cls.temp_dir.name) / "store.sqlite3"
        server.DATABASE_URL = None
        server.ADMIN_PASSWORD = "test-admin-password-123"
        server.initialize_database()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.DemoHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.httpd.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        server.DATABASE = cls.previous_database
        server.DATABASE_URL = cls.previous_database_url
        server.ADMIN_PASSWORD = cls.previous_admin_password
        cls.temp_dir.cleanup()

    def setUp(self):
        self.cookies = http.cookiejar.CookieJar()
        self.client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def request(self, method, path, payload=None):
        headers = {"Origin": self.base_url}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path, data=body, headers=headers, method=method
        )
        try:
            with self.client.open(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_server_cart_and_order_use_catalog_price_and_stock(self):
        _, state = self.request("GET", "/api/state")
        product = state["products"][0]
        _, cart = self.request(
            "PUT",
            "/api/cart",
            {"items": [{"productId": product["id"], "quantity": 2}]},
        )
        self.assertEqual(cart["items"], [{"id": product["id"], "qty": 2}])
        self.assertEqual(cart["total"], product["price"] * 2)

        status, result = self.request(
            "POST",
            "/api/orders",
            {
                "firstName": "Test",
                "lastName": "Buyer",
                "items": [{"productId": product["id"], "quantity": 2}],
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(result["order"]["total"], product["price"] * 2)
        self.assertEqual(result["order"]["payment_status"], "unpaid")
        self.assertEqual(result["products"][0]["stock"], product["stock"] - 2)
        _, cart_after_order = self.request("GET", "/api/cart")
        self.assertEqual(cart_after_order["items"], [])

    def test_cart_and_order_reject_invalid_or_unavailable_quantities(self):
        _, state = self.request("GET", "/api/state")
        product = state["products"][0]
        status, _ = self.request(
            "PUT",
            "/api/cart",
            {"items": [{"productId": product["id"], "quantity": product["stock"] + 1}]},
        )
        self.assertEqual(status, 400)
        status, _ = self.request(
            "POST",
            "/api/orders",
            {
                "firstName": "Test",
                "lastName": "Buyer",
                "items": [{"productId": product["id"], "quantity": 1.5}],
            },
        )
        self.assertEqual(status, 400)

    def test_admin_login_uses_database_hash_and_logout_revokes_session(self):
        with server.connect_database() as db:
            encoded = server.execute(
                db, "SELECT password_hash FROM admin_credentials WHERE id=1"
            ).fetchone()["password_hash"]
        self.assertTrue(encoded.startswith("pbkdf2_sha256$"))
        status, _ = self.request(
            "POST", "/api/auth/login", {"password": server.ADMIN_PASSWORD}
        )
        self.assertEqual(status, 200)
        _, state = self.request("GET", "/api/state")
        self.assertTrue(state["authenticated"])
        status, _ = self.request("POST", "/api/auth/logout", {})
        self.assertEqual(status, 200)
        _, state = self.request("GET", "/api/state")
        self.assertFalse(state["authenticated"])
        status, _ = self.request(
            "POST",
            "/api/products",
            {
                "name": "Test Product",
                "category": "Home",
                "price": 12,
                "stock": 2,
                "description": "A test product description.",
            },
        )
        self.assertEqual(status, 401)

    def test_customer_registration_login_and_logout(self):
        registration = {
            "name": "Sample Customer",
            "email": "  CUSTOMER@example.com ",
            "password": "customer-password-456",
        }
        status, result = self.request("POST", "/api/customer/register", registration)
        self.assertEqual(status, 201)
        self.assertEqual(result["customer"]["email"], "customer@example.com")
        _, state = self.request("GET", "/api/state")
        self.assertEqual(state["customer"]["name"], "Sample Customer")
        self.assertFalse(state["authenticated"])

        with server.connect_database() as db:
            row = server.execute(
                db, "SELECT password_hash FROM customers WHERE email=?",
                ("customer@example.com",),
            ).fetchone()
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertNotEqual(row["password_hash"], registration["password"])

        status, _ = self.request("POST", "/api/customer/register", registration)
        self.assertEqual(status, 409)
        self.request("POST", "/api/customer/logout")
        _, state = self.request("GET", "/api/state")
        self.assertIsNone(state["customer"])

        status, result = self.request(
            "POST",
            "/api/customer/login",
            {"email": "CUSTOMER@example.com", "password": registration["password"]},
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["customer"]["email"], "customer@example.com")
        status, _ = self.request(
            "POST",
            "/api/customer/login",
            {"email": "customer@example.com", "password": "not-the-right-password"},
        )
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
