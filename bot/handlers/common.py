from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from bot.states import TaskSG

router = Router()


@router.message(CommandStart())
async def start(message: Message, dialog_manager: DialogManager):
    # Mode=RESET_STACK очищает историю окон, чтобы старт был чистым
    await dialog_manager.start(TaskSG.list, mode=StartMode.RESET_STACK)
