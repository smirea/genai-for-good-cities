# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from fastapi import HTTPException, Request


@dataclass(frozen=True)
class AuthenticatedActor:
    sub: str
    name: str
    roles: frozenset[str]
    city_scope: str | None
    auth_mode: str


class KeycloakTokenValidator:
    """GENIE.AI-compatible OIDC Resource Server validator.

    Production mode mirrors upstream `keycloak_token_validator.py`:
    - Validates signature via Keycloak JWKS, `iss`, and `exp`.
    - Sets `verify_aud=False` and intentionally skips `azp` so web and mobile
      clients share one resource server posture.
    - Adds explicit defense-in-depth city role checks at domain write endpoints.

    Local dev mode (`GENIE_AUTH_MODE=dev`) accepts signed HS256 dev tokens using
    `GENIE_DEV_JWT_SECRET` (or trusted BFF forwarded headers when explicitly
    enabled for local demos) while rejecting anonymous access to protected routes.
    """

    def __init__(
        self,
        *,
        auth_mode: str | None = None,
        keycloak_url: str | None = None,
        keycloak_realm: str | None = None,
        dev_secret: str | None = None,
        city_id: str | None = None,
    ) -> None:
        self.auth_mode = (auth_mode or os.getenv("GENIE_AUTH_MODE", "dev")).lower()
        self.keycloak_url = (keycloak_url or os.getenv("KEYCLOAK_INTERNAL_URL", "")).rstrip("/")
        self.keycloak_realm = keycloak_realm or os.getenv("KEYCLOAK_REALM", "genie-ai")
        self.dev_secret = dev_secret or os.getenv("GENIE_DEV_JWT_SECRET", "genie-local-dev-secret-change-in-prod")
        self.city_id = city_id
        self._jwks_cache: dict[str, Any] | None = None

    def _fetch_jwks(self) -> dict[str, Any]:
        if self._jwks_cache is not None:
            return self._jwks_cache
        if not self.keycloak_url:
            raise HTTPException(status_code=500, detail="KEYCLOAK_INTERNAL_URL is not configured")
        url = f"{self.keycloak_url}/realms/{self.keycloak_realm}/protocol/openid-connect/certs"
        resp = httpx.get(url, timeout=5.0)
        resp.raise_for_status()
        self._jwks_cache = resp.json()
        return self._jwks_cache

    def validate_bearer(self, authorization: str | None) -> AuthenticatedActor:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="UNAUTHENTICATED")
        token = authorization.split(" ", 1)[1].strip()
        if not token:
            raise HTTPException(status_code=401, detail="TOKEN_INVALID")

        if self.auth_mode == "keycloak":
            try:
                jwks = self._fetch_jwks()
                header = jwt.get_unverified_header(token)
                kid = header.get("kid")
                key_data = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
                if not key_data:
                    raise HTTPException(status_code=401, detail="TOKEN_INVALID")
                public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key_data)
                expected_iss = f"{self.keycloak_url}/realms/{self.keycloak_realm}"
                payload = jwt.decode(
                    token,
                    public_key,
                    algorithms=["RS256"],
                    issuer=expected_iss,
                    options={"verify_aud": False},
                )
            except HTTPException:
                raise
            except jwt.InvalidIssuerError as exc:
                raise HTTPException(status_code=401, detail="INVALID_ISSUER") from exc
            except jwt.PyJWTError as exc:
                raise HTTPException(status_code=401, detail="TOKEN_INVALID") from exc
            roles = set(payload.get("realm_access", {}).get("roles", []))
            roles.update(payload.get("roles", []))
            return AuthenticatedActor(
                sub=str(payload.get("sub", "unknown")),
                name=str(payload.get("name") or payload.get("preferred_username") or "User"),
                roles=frozenset(roles),
                city_scope=payload.get("city_scope"),
                auth_mode="keycloak",
            )

        try:
            payload = jwt.decode(
                token,
                self.dev_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="TOKEN_INVALID") from exc

        roles = set(payload.get("roles", []))
        roles.update(payload.get("realm_access", {}).get("roles", []))
        return AuthenticatedActor(
            sub=str(payload.get("sub", "dev-user")),
            name=str(payload.get("name") or "Dev User"),
            roles=frozenset(roles),
            city_scope=payload.get("city_scope"),
            auth_mode="dev-jwt",
        )

    def authenticate_request(
        self,
        request: Request,
        *,
        allow_anonymous: bool = False,
    ) -> AuthenticatedActor:
        auth_header = request.headers.get("authorization")
        if auth_header:
            return self.validate_bearer(auth_header)

        # Trusted local BFF forwarding header (strictly disabled in keycloak mode).
        if self.auth_mode == "dev" and request.headers.get("x-genie-actor-sub"):
            raw_roles = request.headers.get("x-genie-actor-roles", "")
            roles = frozenset(r.strip() for r in raw_roles.split(",") if r.strip())
            return AuthenticatedActor(
                sub=request.headers["x-genie-actor-sub"].strip(),
                name=request.headers.get("x-genie-actor-name", "Municipal User").strip(),
                roles=roles,
                city_scope=request.headers.get("x-genie-city-scope") or self.city_id,
                auth_mode="dev-header",
            )

        if allow_anonymous:
            return AuthenticatedActor(
                sub="anonymous",
                name="Public Visitor",
                roles=frozenset({"public_visitor"}),
                city_scope=self.city_id,
                auth_mode="anonymous",
            )

        raise HTTPException(status_code=401, detail="UNAUTHENTICATED")

    def require_roles(self, actor: AuthenticatedActor, allowed_roles: set[str]) -> None:
        if actor.city_scope and self.city_id and actor.city_scope != self.city_id:
            raise HTTPException(status_code=403, detail="CITY_SCOPE_MISMATCH")
        if not (actor.roles & allowed_roles):
            raise HTTPException(
                status_code=403,
                detail=f"FORBIDDEN: requires one of {sorted(allowed_roles)}",
            )


def mint_dev_token(
    *,
    sub: str,
    name: str,
    roles: list[str],
    city_scope: str | None = None,
    secret: str | None = None,
) -> str:
    signing_secret = secret or os.getenv("GENIE_DEV_JWT_SECRET", "genie-local-dev-secret-change-in-prod")
    payload: dict[str, Any] = {
        "sub": sub,
        "name": name,
        "roles": roles,
        "iss": "http://localhost:8080/realms/genie-ai",
    }
    if city_scope:
        payload["city_scope"] = city_scope
    return jwt.encode(payload, signing_secret, algorithm="HS256")
