import json
import logging
import os
from typing import Any, List, Optional

import httpx
from redis.asyncio import Redis
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .schemas import CategorySchema, TaskSchema

# Настройка логгера
logger = logging.getLogger(__name__)


class APIError(Exception):
    """Кастомное исключение для ошибок API"""

    pass


class APIClient:
    def __init__(self):
        # Fail fast: если URL нет, падаем сразу при старте, а не в рантайме
        self.base_url = os.getenv("API_BASE_URL")
        if not self.base_url:
            raise ValueError("Env variable API_BASE_URL is required!")

        # Redis для кэширования (categories меняются редко)
        redis_url = os.getenv("REDIS_URL", "redis://redis:6379/1")
        self.redis = Redis.from_url(redis_url, decode_responses=True)

        # HTTPX Client c таймаутами
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(10.0, connect=5.0),  # 10s read, 5s connect
        )

    async def close(self):
        """Закрываем соединения graceful shutdown"""
        await self.client.aclose()
        await self.redis.close()

    @retry(
        stop=stop_after_attempt(3),  # Пробуем 3 раза
        wait=wait_exponential(multiplier=1, min=2, max=10),  # Ждем 2с, 4с, 8с
        retry=retry_if_exception_type((httpx.NetworkError, httpx.TimeoutException)),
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
        """
        Универсальная обертка запроса с Retry логикой и обработкой ошибок.
        """
        if telegram_id <= 0:
            raise ValueError("Invalid telegram_id")

        headers = {
            "X-Telegram-ID": str(telegram_id),
            "Content-Type": "application/json",
        }

        try:
            logger.debug(f"Request {method} {endpoint} | User: {telegram_id}")
            response = await self.client.request(
                method, endpoint, json=data, params=params, headers=headers
            )

            # 4xx и 5xx вызовут исключение
            response.raise_for_status()

            if response.status_code == 204:
                return None

            return response.json()

        except httpx.HTTPStatusError as e:
            logger.error(
                f"API HTTP Error: {e.response.status_code} - {e.response.text}"
            )
            # Можно добавить логику: если 401/403 - отправить юзера на регистрацию
            raise APIError(f"HTTP Error: {e.response.status_code}")
        except httpx.RequestError as e:
            logger.error(f"API Network Error: {e}")
            raise  # Tenacity перехватит это

    async def get_tasks(self, user_telegram_id: int) -> List[TaskSchema]:
        """
        Получает ВСЕ задачи, проходя по страницам пагинации.
        """
        tasks_data = []
        # DRF пагинация: endpoint вернет { "next": "url...", "results": [...] }
        # Начинаем с первой страницы
        endpoint = "tasks/"
        params = {"page_size": 100}  # Оптимизация: берем побольше за раз

        while endpoint:
            # Важный момент: если endpoint - это полный URL (из field 'next'),
            # httpx.request обработает его корректно, игнорируя base_url
            response = await self._request(
                "GET", endpoint, user_telegram_id, params=params
            )

            if "results" in response:
                tasks_data.extend(response["results"])
                endpoint = response.get("next")  # URL следующей страницы или None
                params = (
                    None  # Параметры нужны только для первого запроса, дальше они в URL
                )
            else:
                # Если пагинация выключена или массив
                tasks_data.extend(response if isinstance(response, list) else [])
                endpoint = None

        # Валидация через Pydantic
        return [TaskSchema(**item) for item in tasks_data]

    async def create_task(
        self,
        user_telegram_id: int,
        title: str,
        category_id: Optional[str] = None,
    ) -> TaskSchema:
        payload = {"title": title}
        if category_id:
            payload["category_id"] = (
                category_id  # Важно: API ждет category_id для записи
            )

        data = await self._request(
            "POST", "tasks/", telegram_id=user_telegram_id, data=payload
        )
        return TaskSchema(**data)

    async def get_categories(self, user_telegram_id: int) -> List[CategorySchema]:
        """
        Получает категории с кэшированием в Redis (TTL 5 минут).
        """
        cache_key = f"user:{user_telegram_id}:categories"

        # 1. Проверяем кэш
        cached_data = await self.redis.get(cache_key)
        if cached_data:
            logger.info(f"Cache hit for {cache_key}")
            raw_list = json.loads(cached_data)
            return [CategorySchema(**item) for item in raw_list]

        # 2. Если нет в кэше — запрос к API
        response = await self._request(
            "GET", "categories/", telegram_id=user_telegram_id
        )

        # Обработка пагинации (упрощенная, обычно категорий мало)
        results = (
            response.get("results", []) if isinstance(response, dict) else response
        )

        # 3. Сохраняем в кэш
        if results:
            await self.redis.setex(
                cache_key, 300, json.dumps(results)
            )  # 300 sec = 5 min

        return [CategorySchema(**item) for item in results]

    async def link_account(self, telegram_id: int, token: str) -> bool:
        """Отправляет запрос на связывание аккаунтов"""
        # БЫЛО: "../auth/api/link/"
        # СТАЛО: "../../auth/api/link/" (Два раза вверх: v1 -> api -> root)
        endpoint = "../../auth/api/link/"

        try:
            # Остальной код без изменений...
            data = await self._request(
                "POST",
                endpoint,
                telegram_id=telegram_id,
                data={"token": token, "telegram_id": telegram_id},
            )
            return data and data.get("status") in ["ok", "already_linked"]
        except Exception as e:
            logger.error(f"Link Error: {e}")
            return False
