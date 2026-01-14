from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from states import TaskSG

router = Router()


@router.message(CommandStart())
async def start(message: Message, dialog_manager: DialogManager):
    # При старте сразу открываем список задач
    await dialog_manager.start(TaskSG.list, mode=StartMode.RESET_STACK)
