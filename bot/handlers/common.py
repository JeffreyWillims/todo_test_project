import logging

from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from bot.clients import APIClient
from bot.states import TaskSG

router = Router()
logger = logging.getLogger(__name__)


# --- Хендлер для команды /login (Начало OAuth) ---
@router.message(Command("login"))
async def login_cmd(message: Message, dialog_manager: DialogManager):
    """
    Генерирует ссылку на вход через Django OAuth2.
    """
    api: APIClient = dialog_manager.middleware_data["api_client"]
    try:
        # Генерируем ссылку (внутри создается PKCE verifier)
        auth_url = await api.get_login_url(message.from_user.id)

        await message.answer(
            "🔐 <b>Авторизация через сайт</b>\n\n"
            "Нажмите кнопку ниже, чтобы войти через браузер. "
            "После входа вы автоматически вернетесь в бота.",
            reply_markup={
                "inline_keyboard": [[{"text": "🌍 Войти через Сайт", "url": auth_url}]]
            },
        )
    except Exception as e:
        logger.error(f"Login URL error: {e}")
        await message.answer(f"❌ Ошибка генерации ссылки: {e}")


# --- Хендлер для команды /start (Финал OAuth или Deep Link) ---
@router.message(CommandStart())
async def start(
    message: Message, dialog_manager: DialogManager, command: CommandObject
):
    args = command.args
    api: APIClient = dialog_manager.middleware_data["api_client"]

    # Если есть аргумент - значит это попытка входа/связывания
    if args:
        status_msg = await message.answer("🔄 Обработка входа...")

        try:
            # СТРАТЕГИЯ АВТОРИЗАЦИИ:
            # 1. Сначала пробуем как OAuth код (современный метод)
            # 2. Если не вышло — пробуем как Hex Token (легаси метод из профиля)

            # --- Попытка 1: OAuth2 ---
            oauth_success = await api.exchange_code_for_token(
                message.from_user.id, args
            )

            if oauth_success:
                # Если токен получен, нужно явно привязать Telegram ID к юзеру на бэкенде # noqa
                link_success = await api.finalize_oauth_link(message.from_user.id)

                if link_success:
                    await status_msg.edit_text(
                        "✅ <b>Вход выполнен!</b>\nАккаунт успешно привязан."
                    )
                else:
                    await status_msg.edit_text(
                        "⚠️ Вход выполнен, но не удалось сохранить связь аккаунтов."
                    )

            else:
                # --- Попытка 2: Legacy Link ---
                legacy_success = await api.link_account(message.from_user.id, args)

                if legacy_success:
                    await status_msg.edit_text(
                        "🚀 <b>Аккаунты связаны!</b> (Ручной ввод)"
                    )
                else:
                    await status_msg.edit_text(
                        "⚠️ Ошибка авторизации. Код недействителен или устарел."
                    )

        except Exception as e:
            # Логируем полный трейсбэк в консоль
            logger.exception("CRITICAL START ERROR")
            # Показываем ошибку пользователю (для отладки)
            await status_msg.edit_text(f"❌ Ошибка: {type(e).__name__}\n{str(e)}")

    # В любом случае открываем главное меню
    await dialog_manager.start(TaskSG.list, mode=StartMode.RESET_STACK)
