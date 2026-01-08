import aiohttp
import os
from typing import Optional, Dict, Any


class APIClient:
    def __init__(self):
        # В Docker это будет http://backend:8000/api/v1/
        # Локально это http://localhost:8000/api/v1/
        self.base_url = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1/")

    async def _request(self, method: str, endpoint: str, telegram_id: int, data: dict = None, params: dict = None) -> Dict[str, Any]:
        """
        Выполняет запрос к API.
        telegram_id обязателен для любого запроса, так как это наш ключ авторизации (передается в заголовке).
        """
        # Формируем заголовки для авторизации
        headers = {
            "X-Telegram-ID": str(telegram_id)
        }

        async with aiohttp.ClientSession() as session:
            url = f"{self.base_url}{endpoint}"
            try:
                # Передаем headers в запрос
                async with session.request(method, url, json=data, params=params, headers=headers) as response:
                    response.raise_for_status()
                    # Возвращаем пустой dict для 204 No Content, иначе json
                    if response.status == 204:
                        return {}
                    return await response.json()
            except aiohttp.ClientError as e:
                print(f"API Error at {endpoint}: {e}")
                return {}



    async def get_tasks(self, user_telegram_id: int) -> list:
        response = await self._request("GET", "tasks/", telegram_id=user_telegram_id)
        # Если пришел словарь с ключом 'results', значит это пагинация
        if isinstance(response, dict) and 'results' in response:
            return response['results']
        return response




    async def create_task(self, user_telegram_id: int, title: str, category_id: str = None) -> dict:
        """Создает новую задачу"""
        payload = {
            "title": title,
            # Поле "telegram_id" больше не нужно в теле, бэкенд сам определит юзера по заголовку
        }
        if category_id:
            payload["category"] = category_id

        return await self._request("POST", "tasks/", telegram_id=user_telegram_id, data=payload)




    async def get_categories(self, user_telegram_id: int) -> list:
        response = await self._request("GET", "categories/", telegram_id=user_telegram_id)
        if isinstance(response, dict) and 'results' in response:
            return response['results']
        return response