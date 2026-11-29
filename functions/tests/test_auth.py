"""Unit tests for the ID-token check shared by the three Lambdas.

Run from the repo root:
    pip install -r functions/requirements-dev.txt
    python -m unittest discover -s functions/tests -v

Tokens are real RS256 JWTs signed with a key generated per test run. Only the
download of Google's public certificates is mocked (it returns our test key),
so signature, expiry, issuer and audience checks run through google-auth.
"""

import importlib.util
import json
import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt

FUNCTIONS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FUNCTIONS / "shared" / "python"))
os.environ.setdefault("AWS_DEFAULT_REGION", "ca-central-1")

import lotion_auth  # noqa: E402

CLIENT_ID = "lotion-client.apps.googleusercontent.com"
KEY_ID = "test-key"

_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_PEM = _private_key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
PUBLIC_PEM = _private_key.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()


def make_token(**overrides):
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "azp": CLIENT_ID,
        "sub": "1234567890",
        "email": "alice@example.com",
        "email_verified": True,
        "iat": now,
        "exp": now + 3600,
    }
    claims.update(overrides)
    signer = crypt.RSASigner.from_string(PRIVATE_PEM, key_id=KEY_ID)
    return jwt.encode(signer, claims).decode()


def event_with(token, query=None, body=None):
    return {
        "headers": {"authorization": f"Bearer {token}"},
        "queryStringParameters": query,
        "body": body,
    }


def load_handler(name):
    spec = importlib.util.spec_from_file_location(
        f"lambda_{name.replace('-', '_')}", FUNCTIONS / name / "main.py"
    )
    module = importlib.util.module_from_spec(spec)
    with mock.patch("boto3.resource"):
        spec.loader.exec_module(module)
    module.table = mock.MagicMock()
    return module


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        certs = mock.patch(
            "google.oauth2.id_token._fetch_certs",
            return_value={KEY_ID: PUBLIC_PEM},
        )
        certs.start()
        self.addCleanup(certs.stop)
        env = mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": CLIENT_ID})
        env.start()
        self.addCleanup(env.stop)


class VerifiedEmailTests(AuthTestCase):
    def test_valid_token_returns_email_from_token(self):
        email = lotion_auth.verified_email(event_with(make_token()))
        self.assertEqual(email, "alice@example.com")

    def test_token_for_another_app_is_rejected(self):
        token = make_token(aud="some-other-app.apps.googleusercontent.com")
        with self.assertRaises(lotion_auth.Unauthorized):
            lotion_auth.verified_email(event_with(token))

    def test_non_google_issuer_is_rejected(self):
        token = make_token(iss="https://evil.example.com")
        with self.assertRaises(lotion_auth.Unauthorized):
            lotion_auth.verified_email(event_with(token))

    def test_expired_token_is_rejected(self):
        past = int(time.time()) - 7200
        token = make_token(iat=past, exp=past + 3600)
        with self.assertRaises(lotion_auth.Unauthorized):
            lotion_auth.verified_email(event_with(token))

    def test_tampered_signature_is_rejected(self):
        header, payload, signature = make_token().split(".")
        forged = ".".join([header, payload, signature[::-1]])
        with self.assertRaises(lotion_auth.Unauthorized):
            lotion_auth.verified_email(event_with(forged))

    def test_unverified_email_is_rejected(self):
        token = make_token(email_verified=False)
        with self.assertRaises(lotion_auth.Unauthorized):
            lotion_auth.verified_email(event_with(token))

    def test_missing_or_malformed_header_is_rejected(self):
        for headers in (None, {}, {"authorization": ""},
                        {"authorization": make_token()},
                        {"access-token": make_token()}):
            with self.subTest(headers=headers):
                with self.assertRaises(lotion_auth.Unauthorized):
                    lotion_auth.verified_email({"headers": headers})

    def test_missing_client_id_fails_closed(self):
        with mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": ""}):
            with self.assertRaises(RuntimeError):
                lotion_auth.verified_email(event_with(make_token()))


class HandlerTests(AuthTestCase):
    def test_get_notes_queries_token_email_not_query_param(self):
        handler = load_handler("get-notes")
        handler.table.query.return_value = {"Items": []}
        res = handler.lambda_handler(
            event_with(make_token(), query={"email": "victim@example.com"}), None
        )
        self.assertEqual(res["statusCode"], 200)
        condition = handler.table.query.call_args.kwargs["KeyConditionExpression"]
        self.assertEqual(condition.get_expression()["values"][1], "alice@example.com")

    def test_save_note_writes_under_token_email(self):
        handler = load_handler("save-note")
        body = json.dumps({"title": "t", "body": "b", "lastModified": 1})
        res = handler.lambda_handler(
            event_with(make_token(),
                       query={"email": "victim@example.com", "id": "n1"},
                       body=body),
            None,
        )
        self.assertEqual(res["statusCode"], 200)
        item = handler.table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["email"], "alice@example.com")
        self.assertEqual(item["id"], "n1")

    def test_delete_note_deletes_under_token_email(self):
        handler = load_handler("delete-note")
        res = handler.lambda_handler(
            event_with(make_token(),
                       query={"email": "victim@example.com", "id": "n1"}),
            None,
        )
        self.assertEqual(res["statusCode"], 200)
        handler.table.delete_item.assert_called_once_with(
            Key={"email": "alice@example.com", "id": "n1"}
        )

    def test_handlers_reject_token_for_another_app(self):
        token = make_token(aud="some-other-app.apps.googleusercontent.com")
        for name in ("get-notes", "save-note", "delete-note"):
            with self.subTest(handler=name):
                handler = load_handler(name)
                res = handler.lambda_handler(
                    event_with(token, query={"id": "n1"}, body="{}"), None
                )
                self.assertEqual(res["statusCode"], 401)
                self.assertFalse(handler.table.method_calls)

    def test_handlers_return_500_without_client_id(self):
        with mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": ""}):
            handler = load_handler("get-notes")
            res = handler.lambda_handler(event_with(make_token()), None)
        self.assertEqual(res["statusCode"], 500)
        self.assertFalse(handler.table.method_calls)


if __name__ == "__main__":
    unittest.main()
