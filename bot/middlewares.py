from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot.clients import APIClient

# Этот код работает "между" Телеграмом и хендлером.
# Задача: взять созданный в main.py объект api_client и положить его в коробочку data. # noqa
# Благодаря этому не нужно создавать APIClient в каждом файле, он просто появляется там, где нужен. # noqa


class ApiClientMiddleware(BaseMiddleware):
    def __init__(self, api_client: APIClient):
        self.api_client = api_client

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        # Внедряем клиент в data, чтобы он был доступен в хендлерах и диалогах
        data["api_client"] = self.api_client
        return await handler(event, data)
