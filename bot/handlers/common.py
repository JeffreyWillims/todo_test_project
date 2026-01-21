from aiogram import Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from bot.clients import APIClient
from bot.states import TaskSG

router = Router()


@router.message(CommandStart())
async def start(
    message: Message, dialog_manager: DialogManager, command: CommandObject
):

    token = command.args

    if token:
        api: APIClient = dialog_manager.middleware_data["api_client"]
        try:
            success = await api.link_account(message.from_user.id, token)
            if success:
                await message.answer(
                    "🚀 <b>Аккаунты успешно связаны!</b>\n"
                    "Теперь вы видите задачи с сайта."
                )
            else:
                await message.answer("⚠️ Ссылка устарела или аккаунт уже привязан.")
        except Exception:  # <--- УБРАЛИ "as e", так как мы его не используем
            await message.answer("❌ Ошибка при связывании аккаунтов.")

    await dialog_manager.start(TaskSG.list, mode=StartMode.RESET_STACK)
