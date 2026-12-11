"""
eBay OAuth 2.0 Client

Handles client credentials flow for the eBay Browse API.
Caches the token in memory, shared by every EbayClient in the process
(one token serves all searches for ~2 hours), and refreshes before expiry.
Other Buy APIs (Marketplace Insights) need a different OAuth scope: get_token(scope=...)
caches one token per extra scope; the default scope path is unchanged.
Never instantiated when EBAY_STUB=true.
"""

import base64
import logging
import time

import httpx

from config import settings

logger = logging.getLogger(__name__)

EBAY_OAUTH_URL = "https://api.ebay.com/identity/v1/oauth2/token"
EBAY_BROWSE_API_BASE = "https://api.ebay.com/buy/browse/v1"
EBAY_OAUTH_SCOPE = "https://api.ebay.com/oauth/api_scope"


class EbayAuthError(Exception):
    """Raised when eBay authentication fails or credentials are missing."""


class EbayClient:
    """Authenticated HTTP client for the eBay Browse API."""

    # Shared across instances: adapters create clients per call, the token is the same
    _token: str | None = None
    _token_expiry: float = 0.0
    # Tokens for non-default scopes: scope -> (token, expiry)
    _scoped_tokens: dict[str, tuple[str, float]] = {}

    def __init__(self) -> None:
        self._http = httpx.AsyncClient(timeout=30.0)

    async def get_token(self, scope: str = EBAY_OAUTH_SCOPE) -> str:
        """Returns a valid Bearer token for the scope (default: Browse), refreshing if needed."""
        if scope != EBAY_OAUTH_SCOPE:
            cached = EbayClient._scoped_tokens.get(scope)
            if cached and time.time() < cached[1] - 60:
                return cached[0]
        elif self._token and time.time() < self._token_expiry - 60:
            return self._token

        if not settings.ebay_app_id or not settings.ebay_cert_id:
            raise EbayAuthError("EBAY_APP_ID and EBAY_CERT_ID must be set")

        credentials = f"{settings.ebay_app_id}:{settings.ebay_cert_id}"
        encoded = base64.b64encode(credentials.encode()).decode()

        response = await self._http.post(
            EBAY_OAUTH_URL,
            headers={
                "Authorization": f"Basic {encoded}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={
                "grant_type": "client_credentials",
                "scope": scope,
            },
        )

        if response.status_code != 200:
            raise EbayAuthError(
                f"eBay OAuth failed: {response.status_code} — {response.text}"
            )

        data = response.json()
        if scope != EBAY_OAUTH_SCOPE:
            EbayClient._scoped_tokens[scope] = (data["access_token"], time.time() + data["expires_in"])
            logger.info("eBay token refreshed for scope %s, expires in %ds", scope, data["expires_in"])
            return data["access_token"]
        EbayClient._token = data["access_token"]
        EbayClient._token_expiry = time.time() + data["expires_in"]
        logger.info("eBay token refreshed, expires in %ds", data["expires_in"])
        return EbayClient._token

    async def get(self, path: str, params: dict) -> dict:
        """Authenticated GET against the eBay Browse API."""
        token = await self.get_token()
        response = await self._http.get(
            f"{EBAY_BROWSE_API_BASE}{path}",
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_GB",
            },
        )
        response.raise_for_status()
        return response.json()

    async def get_url(self, url: str, params: dict, scope: str = EBAY_OAUTH_SCOPE) -> dict:
        """Authenticated GET against any eBay Buy API URL (EBAY_GB), with the scope's token."""
        token = await self.get_token(scope)
        response = await self._http.get(
            url,
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_GB",
            },
        )
        response.raise_for_status()
        return response.json()

    async def get_item(self, item_id: str) -> dict:
        """Fetch full item data from eBay Browse API by item ID."""
        token = await self.get_token()
        response = await self._http.get(
            f"{EBAY_BROWSE_API_BASE}/item/{item_id}",
            headers={
                "Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_GB",
            },
        )
        response.raise_for_status()
        return response.json()
