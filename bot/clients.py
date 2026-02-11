import base64
import hashlib
import json
import logging
import os
import secrets
import time
from typing import Any, List, Optional
from urllib.parse import urlencode, urljoin

import aiohttp
from redis.asyncio import Redis
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .schemas import CategorySchema, TaskSchema

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Кастомное исключение для ошибок API"""

    pass


class APIClient:
    def __init__(self):
        self.base_url = os.getenv("API_BASE_URL")
        self.client_id = os.getenv("OAUTH_CLIENT_ID")
        self.redirect_uri = os.getenv("OAUTH_REDIRECT_URI")

        if not all([self.base_url, self.client_id, self.redirect_uri]):
            raise ValueError(
                "API_BASE_URL, OAUTH_CLIENT_ID, and OAUTH_REDIRECT_URI are required!"
            )

        # AIOHTTP ТРЕБУЕТ слеш в конце base_url!
        if not self.base_url.endswith("/"):
            self.base_url += "/"

        redis_url = os.getenv("REDIS_URL", "redis://redis:6379/1")
        self.redis = Redis.from_url(redis_url, decode_responses=True)

        self.session: Optional[aiohttp.ClientSession] = None

        logger.info(f"🚀 API Client configured. URL: {self.base_url}")

    async def get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            # Увеличенный таймаут для стабильности
            timeout = aiohttp.ClientTimeout(total=60, connect=10)
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                trust_env=False,
                headers={"User-Agent": "AppleTodoBot/2.0"},
            )
        return self.session

    async def close(self):
        if self.session:
            await self.session.close()
        await self.redis.close()

    # --- OAUTH 2.0 METHODS ---

    async def get_login_url(self, user_telegram_id: int) -> str:
        code_verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(code_verifier.encode()).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")

        await self.redis.setex(f"pkce:{user_telegram_id}", 600, code_verifier)

        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "scope": "read write bot",
            "state": str(user_telegram_id),
        }

        # Формируем URL для браузера (внешний адрес, не docker!)
        root_url = self.base_url.rsplit("api/v1/", 1)[0]

        # Хак для локальной разработки: если бот видит 'backend', юзер должен видеть '127.0.0.1' # noqa
        if "backend" in root_url:
            root_url = root_url.replace("backend", "127.0.0.1")

        auth_url = urljoin(root_url, "o/authorize/")
        return f"{auth_url}?{urlencode(params)}"

    async def exchange_code_for_token(self, user_telegram_id: int, code: str) -> bool:
        code_verifier = await self.redis.get(f"pkce:{user_telegram_id}")
        if not code_verifier:
            logger.error("PKCE Verifier not found or expired")
            return False

        data = {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier,
        }

        root_url = self.base_url.rsplit("api/v1/", 1)[0]
        token_url = urljoin(root_url, "o/token/")

        try:
            session = await self.get_session()
            async with session.post(token_url, data=data) as resp:
                if resp.status == 200:
                    tokens = await resp.json()
                    await self._save_tokens(user_telegram_id, tokens)
                    return True
                else:
                    err = await resp.text()
                    logger.error(f"Token exchange failed: {err}")
                    return False
        except Exception as e:
            logger.error(f"Exchange Exception: {e}")
            return False

    async def finalize_oauth_link(self, telegram_id: int) -> bool:
        """
        Сообщает бэкенду, что нужно связать Telegram ID с текущим OAuth токеном.
        """
        # Формируем URL к нашему новому API
        root_url = self.base_url.rsplit("api/v1/", 1)[0]
        target_url = urljoin(root_url, "auth/api/oauth_link/")

        logger.info(f"🔗 Finalizing OAuth link: {target_url}")

        try:
            # Здесь _request сам подставит Bearer token, так как он уже есть в Redis # noqa
            await self._request(
                "POST",
                target_url,
                telegram_id=telegram_id,
                data={"telegram_id": telegram_id},
            )
            return True
        except Exception as e:
            logger.error(f"Finalize Link Error: {e}")
            return False

    async def _save_tokens(self, user_telegram_id: int, tokens: dict):
        pipeline = self.redis.pipeline()
        key = f"user:{user_telegram_id}:oauth"

        pipeline.hset(
            key,
            mapping={
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
                "expires_at": int(time.time()) + tokens["expires_in"] - 60,
            },
        )
        pipeline.expire(key, 86400 * 30)
        await pipeline.execute()

    async def _get_valid_token(self, user_telegram_id: int) -> Optional[str]:
        key = f"user:{user_telegram_id}:oauth"
        data = await self.redis.hgetall(key)

        if not data:
            return None

        expires_at = float(data.get("expires_at", 0))

        if time.time() < expires_at:
            return data["access_token"]

        return await self._refresh_token(user_telegram_id, data.get("refresh_token"))

    async def _refresh_token(
        self, user_telegram_id: int, refresh_token: str
    ) -> Optional[str]:
        if not refresh_token:
            return None

        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self.client_id,
        }
        root_url = self.base_url.rsplit("api/v1/", 1)[0]
        token_url = urljoin(root_url, "o/token/")

        try:
            session = await self.get_session()
            async with session.post(token_url, data=data) as resp:
                if resp.status == 200:
                    tokens = await resp.json()
                    await self._save_tokens(user_telegram_id, tokens)
                    return tokens["access_token"]
                return None
        except Exception:
            return None

    # --- CORE REQUEST ---

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type(aiohttp.ClientError),
        reraise=True,
    )
    async def _request(
        self,
        method: str,
        endpoint: str,
        telegram_id: int,
        data: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Any:
        session = await self.get_session()
        token = await self._get_valid_token(telegram_id)

        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        else:
            headers["X-Telegram-ID"] = str(telegram_id)

        if endpoint.startswith("http"):
            url = endpoint
        else:
            url = urljoin(self.base_url, endpoint)

        logger.info(
            f"📡 Request: {method} {url} (Auth: {'Bearer' if token else 'Header'})"  # noqa
        )

        async with session.request(
            method, url, json=data, params=params, headers=headers
        ) as response:
            if response.status >= 400:
                try:
                    text = await response.text()
                except Exception:
                    text = "Unknown error"

                # Игнорируем ошибки при линковке, возвращаем None
                if "api/link" in url or "oauth_link" in url:
                    logger.error(f"Link API Error: {response.status} {text}")
                    raise APIError(f"API Error {response.status}")

                response.raise_for_status()

            if response.status == 204:
                return None
            return await response.json()

    # --- BUSINESS LOGIC ---

    async def get_tasks(self, user_telegram_id: int) -> List[TaskSchema]:
        tasks_data = []
        endpoint = "tasks/"
        params = {"page_size": 100}

        while endpoint:
            response = await self._request(
                "GET", endpoint, user_telegram_id, params=params
            )
            if response and "results" in response:
                tasks_data.extend(response["results"])
                endpoint = response.get("next")
                params = None
            else:
                tasks_data.extend(response if isinstance(response, list) else [])
                endpoint = None
        return [TaskSchema(**item) for item in tasks_data]

    async def create_task(
        self, user_telegram_id: int, title: str, category_id: Optional[str] = None
    ) -> TaskSchema:
        payload = {"title": title}
        if category_id:
            payload["category_id"] = category_id
        data = await self._request(
            "POST", "tasks/", telegram_id=user_telegram_id, data=payload
        )
        return TaskSchema(**data)

    async def get_categories(self, user_telegram_id: int) -> List[CategorySchema]:
        cache_key = f"user:{user_telegram_id}:categories"
        cached_data = await self.redis.get(cache_key)
        if cached_data:
            return [CategorySchema(**item) for item in json.loads(cached_data)]

        response = await self._request(
            "GET", "categories/", telegram_id=user_telegram_id
        )
        results = (
            response.get("results", []) if isinstance(response, dict) else response
        )

        if results:
            await self.redis.setex(cache_key, 300, json.dumps(results))
        return [CategorySchema(**item) for item in results]

    async def link_account(self, telegram_id: int, token: str) -> bool:
        """Legacy метод (Deep Link)"""
        root_url = self.base_url.rsplit("api/v1/", 1)[0]
        target_url = urljoin(root_url, "auth/api/link/")
        try:
            data = await self._request(
                "POST",
                target_url,
                telegram_id=telegram_id,
                data={"token": token, "telegram_id": telegram_id},
            )
            return data is not None and data.get("status") in ["ok", "already_linked"]
        except Exception:
            return False
