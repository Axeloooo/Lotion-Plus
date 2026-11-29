"""Shared authentication helper for the Lotion Lambdas.

Shipped to all three functions through a Lambda layer (see terraform/main.tf),
so the files in this directory end up on the functions' Python path.

The frontend sends the Google ID token it gets from "Sign in with Google" in
the ``Authorization: Bearer <token>`` header. We verify the token's signature,
expiry, issuer and audience (our own OAuth client ID), then use the email in
the verified token as the user's identity. Nothing the caller sends in the
query string is trusted for identity.
"""

import os

from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

# Reused across invocations of a warm Lambda container.
_request = google_requests.Request()


class Unauthorized(Exception):
    """The request did not carry a valid ID token for this app."""


def _client_id():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        # Without an audience, google-auth skips the audience check entirely,
        # which would accept tokens issued to any app. Fail closed instead.
        raise RuntimeError("GOOGLE_CLIENT_ID is not configured")
    return client_id


def _bearer_token(headers):
    # Lambda function URLs lower-case header names, but be lenient anyway.
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    scheme, _, token = headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise Unauthorized("missing bearer token")
    return token.strip()


def verified_email(event):
    """Return the verified email of the caller, or raise Unauthorized."""
    token = _bearer_token(event.get("headers"))
    audience = _client_id()
    try:
        claims = id_token.verify_oauth2_token(token, _request, audience)
    except (ValueError, google_exceptions.GoogleAuthError) as error:
        raise Unauthorized(f"invalid token: {error}") from error

    email = claims.get("email")
    if not email or claims.get("email_verified") is not True:
        raise Unauthorized("token has no verified email")
    return email
