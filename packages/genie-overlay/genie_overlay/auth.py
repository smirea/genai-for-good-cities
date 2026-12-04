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


DEFAULT_DEV_SECRET = "genie-local-dev-secret-change-in-prod"


class KeycloakTokenValidator:
    """GENIE.AI-compatible OIDC Resource Server validator.

    Production mode (`GENIE_AUTH_MODE=keycloak`) mirrors upstream `keycloak_token_validator.py`:
    - Validates RS256 signature via Keycloak JWKS (`KEYCLOAK_INTERNAL_URL`), `iss`
      (`KEYCLOAK_ISSUER_URL` or `${KEYCLOAK_INTERNAL_URL}/realms/${KEYCLOAK_REALM}`), and `exp`.
    - Sets `verify_aud=False` and skips `azp` so web and mobile clients share one resource server.
    - Requires a matching `city_scope` claim on every authenticated token.

    Local dev mode (`GENIE_AUTH_MODE=dev`) accepts signed HS256 dev JWTs only (no unsigned header auth)
    and must be opted into explicitly via `auth_mode="dev"` or `GENIE_AUTH_MODE=dev`.
    """

    def __init__(
        self,
        *,
        auth_mode: str | None = None,
        keycloak_url: str | None = None,
        keycloak_realm: str | None = None,
        keycloak_issuer_url: str | None = None,
        dev_secret: str | None = None,
        city_id: str | None = None,
    ) -> None:
        raw_mode = auth_mode if auth_mode is not None else os.getenv("GENIE_AUTH_MODE")
        self.auth_mode = (raw_mode or "").strip().lower()
        self.keycloak_url = (keycloak_url or os.getenv("KEYCLOAK_INTERNAL_URL", "")).rstrip("/")
        self.keycloak_realm = keycloak_realm or os.getenv("KEYCLOAK_REALM", "genie-cities")
        self.keycloak_issuer_url = (
            keycloak_issuer_url or os.getenv("KEYCLOAK_ISSUER_URL", "")
        ).rstrip("/")
        self.dev_secret = dev_secret or os.getenv("GENIE_DEV_JWT_SECRET") or ""
        self.city_id = city_id
        self._jwks_cache: dict[str, Any] | None = None

    def validate_startup(self) -> None:
        """Fail fast at server startup when authentication configuration is missing or unsafe."""
        if self.auth_mode not in {"dev", "keycloak"}:
            raise RuntimeError(
                "GENIE_AUTH_MODE must be explicitly set to 'keycloak' or 'dev' "
                f"(got {self.auth_mode!r}). Refusing implicit fallback to dev auth."
            )
        if self.auth_mode == "keycloak":
            if not self.keycloak_url:
                raise RuntimeError("KEYCLOAK_INTERNAL_URL is required when GENIE_AUTH_MODE=keycloak.")
            if self.dev_secret == DEFAULT_DEV_SECRET:
                raise RuntimeError("Default dev JWT secret must not be configured in keycloak mode.")
        if self.auth_mode == "dev" and not self.dev_secret:
            if os.getenv("NODE_ENV", "").lower() == "production" or os.getenv("GENIE_ENV", "").lower() == "production":
                raise RuntimeError("GENIE_DEV_JWT_SECRET must be set explicitly in production.")
            self.dev_secret = DEFAULT_DEV_SECRET

    def _effective_dev_secret(self) -> str:
        if self.auth_mode != "dev":
            raise RuntimeError("Dev JWT secret is unavailable outside explicit GENIE_AUTH_MODE=dev.")
        return self.dev_secret or DEFAULT_DEV_SECRET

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

    def _check_city_scope(self, city_scope: str | None) -> None:
        if self.city_id and city_scope != self.city_id:
            raise HTTPException(status_code=403, detail="CITY_SCOPE_MISMATCH")

    def validate_bearer(self, authorization: str | None) -> AuthenticatedActor:
        self.validate_startup()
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
                expected_iss = self.keycloak_issuer_url or f"{self.keycloak_url}/realms/{self.keycloak_realm}"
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
            city_scope = payload.get("city_scope")
            if not isinstance(city_scope, str) or not city_scope.strip():
                city_scope = None
            self._check_city_scope(city_scope)
            return AuthenticatedActor(
                sub=str(payload.get("sub", "unknown")),
                name=str(payload.get("name") or payload.get("preferred_username") or "User"),
                roles=frozenset(roles),
                city_scope=city_scope,
                auth_mode="keycloak",
            )

        try:
            payload = jwt.decode(
                token,
                self._effective_dev_secret(),
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="TOKEN_INVALID") from exc

        roles = set(payload.get("roles", []))
        roles.update(payload.get("realm_access", {}).get("roles", []))
        city_scope = payload.get("city_scope")
        if not isinstance(city_scope, str) or not city_scope.strip():
            city_scope = None
        self._check_city_scope(city_scope)
        return AuthenticatedActor(
            sub=str(payload.get("sub", "dev-user")),
            name=str(payload.get("name") or "Dev User"),
            roles=frozenset(roles),
            city_scope=city_scope,
            auth_mode="dev-jwt",
        )

    def authenticate_request(
        self,
        request: Request,
        *,
        allow_anonymous: bool = False,
    ) -> AuthenticatedActor:
        self.validate_startup()
        auth_header = request.headers.get("authorization")
        if auth_header:
            return self.validate_bearer(auth_header)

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
        self._check_city_scope(actor.city_scope)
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
    signing_secret = secret or os.getenv("GENIE_DEV_JWT_SECRET") or DEFAULT_DEV_SECRET
    payload: dict[str, Any] = {
        "sub": sub,
        "name": name,
        "roles": roles,
        "iss": "http://localhost:8080/realms/genie-cities",
    }
    if city_scope:
        payload["city_scope"] = city_scope
    return jwt.encode(payload, signing_secret, algorithm="HS256")
