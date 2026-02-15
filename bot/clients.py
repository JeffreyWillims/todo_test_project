import base64
import hashlib
import json
import logging
import os
import secrets
import time
from typing import Any, List, Optional
from urllib.parse import urlencode, urljoin, urlparse, urlunparse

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
    """Общая ошибка API"""

    pass


class ClientError(APIError):
    """Ошибка 4xx (не нужно повторять запрос)"""

    pass


class ServerError(APIError):
    """Ошибка 5xx (можно повторить)"""

    pass


class APIClient:
    def __init__(self):
        # 1. Загрузка и валидация конфигурации (Fail Fast)
        self.base_url = os.getenv("API_BASE_URL")
        self.client_id = os.getenv("OAUTH_CLIENT_ID")  # <--- ВЕРНУЛИ ЭТО
        self.redirect_uri = os.getenv("OAUTH_REDIRECT_URI")  # <--- И ЭТО

        missing_vars = []
        if not self.base_url:
            missing_vars.append("API_BASE_URL")
        if not self.client_id:
            missing_vars.append("OAUTH_CLIENT_ID")
        if not self.redirect_uri:
            missing_vars.append("OAUTH_REDIRECT_URI")

        if missing_vars:
            raise ValueError(
                f"Missing required env variables: {', '.join(missing_vars)}"
            )

        # Гарантируем слеш в конце base_url для корректного urljoin
        if not self.base_url.endswith("/"):
            self.base_url += "/"

        # Redis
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
                trust_env=False,  # Игнорируем прокси системы, если они есть
                headers={"User-Agent": "AppleTodoBot/2.1"},
            )
        return self.session

    async def close(self):
        if self.session:
            await self.session.close()
        await self.redis.close()

    # --- RETRY LOGIC ---
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type((aiohttp.ClientError, ServerError)),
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

        if telegram_id <= 0:
            raise ValueError("Invalid telegram_id")

        headers = {
            "X-Telegram-ID": str(telegram_id),
            "Content-Type": "application/json",
        }

        # OAuth Token Injection
        token = await self._get_valid_token(telegram_id)
        if token:
            headers["Authorization"] = f"Bearer {token}"

        # Формирование URL
        if endpoint.startswith("http"):
            url = endpoint
        else:
            url = urljoin(self.base_url, endpoint)

        logger.info(
            f"📡 Request: {method} {url} (Auth: {'Bearer' if token else 'Header'})"
        )

        async with session.request(
            method, url, json=data, params=params, headers=headers
        ) as response:
            # Читаем тело ответа для логов
            response_text = ""
            try:
                response_text = await response.text()
            except Exception:
                pass

            if response.status >= 500:
                logger.error(f"❌ Server Error {response.status}: {response_text}")
                raise ServerError(f"Server Error {response.status}")

            if response.status >= 400:
                logger.error(f"❌ Client Error {response.status}: {response_text}")
                # Для эндпоинтов линковки возвращаем None,
                # чтобы логика бота обработала это.
                if "api/link" in url or "oauth_link" in url:
                    return None

                # Кидаем исключение, чтобы Tenacity НЕ ретраил клиентские ошибки
                raise ClientError(f"API Error {response.status}: {response_text}")

            if response.status == 204:
                return None

            return await response.json()

    # --- OAUTH ---

    async def get_login_url(self, user_telegram_id: int) -> str:
        # 1. Генерация PKCE
        code_verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(code_verifier.encode()).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")

        # 2. Сохраняем verifier в Redis (TTL 10 минут)
        await self.redis.setex(f"pkce:{user_telegram_id}", 600, code_verifier)

        # 3. Параметры запроса
        params = {
            "client_id": self.client_id,  # Теперь это поле существует
            "response_type": "code",
            "redirect_uri": self.redirect_uri,  # И это тоже
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "scope": "read write bot",
            "state": str(user_telegram_id),
        }

        # 4. Формирование Base URL для браузера
        # Логика: берем API_BASE_URL, отрезаем "api/v1/"
        # и получаем корень сайта
        # Если API_BASE_URL="http://backend:8000/api/v1/",
        # то root="http://backend:8000/"

        parsed_api = urlparse(self.base_url)
        # Убираем /api/v1/ из пути
        new_path = parsed_api.path.replace("/api/v1/", "/")
        root_url = urlunparse(
            (parsed_api.scheme, parsed_api.netloc, new_path, "", "", "")
        )

        # Хак для локальной разработки в Docker:
        # Браузер пользователя не видит хост "backend",
        # ему нужен "127.0.0.1" или "localhost"
        if "backend" in root_url:
            root_url = root_url.replace("backend", "127.0.0.1")

        # Итоговый URL: http://127.0.0.1:8000/o/authorize/?...
        auth_url = urljoin(root_url, "o/authorize/")
        full_url = f"{auth_url}?{urlencode(params)}"

        logger.info(f"Generated Login URL: {full_url}")
        return full_url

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

        # Формируем URL токена (внутренний, docker-to-docker,
        # поэтому оставляем 'backend' если есть)
        parsed_api = urlparse(self.base_url)
        new_path = parsed_api.path.replace("/api/v1/", "/")
        root_url = urlunparse(
            (parsed_api.scheme, parsed_api.netloc, new_path, "", "", "")
        )

        token_url = urljoin(root_url, "o/token/")

        try:
            session = await self.get_session()
            async with session.post(token_url, data=data) as resp:
                if resp.status == 200:
                    tokens = await resp.json()
                    await self._save_tokens(user_telegram_id, tokens)
                    return True
                else:
                    text = await resp.text()
                    logger.error(f"Token exchange failed: {text}")
                    return False
        except Exception as e:
            logger.error(f"Exchange Exception: {e}")
            return False

    async def finalize_oauth_link(self, telegram_id: int) -> bool:
        # Формируем URL (внутренний)
        parsed_api = urlparse(self.base_url)
        new_path = parsed_api.path.replace("/api/v1/", "/")
        root_url = urlunparse(
            (parsed_api.scheme, parsed_api.netloc, new_path, "", "", "")
        )

        target_url = urljoin(root_url, "auth/api/oauth_link/")

        logger.info(f"🔗 Finalizing OAuth link: {target_url}")

        try:
            # Очищаем кэш категорий
            await self.redis.delete(f"user:{telegram_id}:categories")

            # Здесь _request сам подставит Bearer token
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
        # Храним 30 дней (или сколько живет refresh token)
        pipeline.expire(key, 86400 * 30)
        await pipeline.execute()

    async def _get_valid_token(self, user_telegram_id: int) -> Optional[str]:
        key = f"user:{user_telegram_id}:oauth"
        data = await self.redis.hgetall(key)

        if not data:
            return None

        expires_at = float(data.get("expires_at", 0))

        # Если токен жив
        if time.time() < expires_at:
            return data["access_token"]

        # Если протух - пробуем обновить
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

        # Формируем URL
        parsed_api = urlparse(self.base_url)
        new_path = parsed_api.path.replace("/api/v1/", "/")
        root_url = urlunparse(
            (parsed_api.scheme, parsed_api.netloc, new_path, "", "", "")
        )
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
        # Если API вернул ошибку или None (из-за 404 например), results может быть None
        if results is None:
            results = []

        if results:
            await self.redis.setex(cache_key, 300, json.dumps(results))

        return [CategorySchema(**item) for item in results]

    async def link_account(self, telegram_id: int, token: str) -> bool:
        # Legacy метод
        parsed_api = urlparse(self.base_url)
        new_path = parsed_api.path.replace("/api/v1/", "/")
        root_url = urlunparse(
            (parsed_api.scheme, parsed_api.netloc, new_path, "", "", "")
        )
        target_url = urljoin(root_url, "auth/api/link/")

        try:
            await self.redis.delete(f"user:{telegram_id}:categories")
            data = await self._request(
                "POST",
                target_url,
                telegram_id=telegram_id,
                data={"token": token, "telegram_id": telegram_id},
            )
            return data is not None and data.get("status") in ["ok", "already_linked"]
        except Exception:
            return False
