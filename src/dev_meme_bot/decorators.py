from sys import stderr
from collections.abc import Callable

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import CallbackContext, Application, CommandHandler, MessageHandler, MessageReactionHandler, filters

from .common import escape_md

def filter_chat(chat_id: int, chat: str) -> Callable[[Callable], Callable]:
	"""
	Filter messages for a specific chat.

	chat_id: id of a chat
	chat: chat handle
	"""
	def decorator(function: Callable) -> Callable:
		async def wrapper(update: Update, context: CallbackContext) -> None:
			if update.message is None:
				return
			if update.message.chat_id != chat_id:
				try:
					await update.message.chat.send_message(
						f'''This feature only works in chat @{escape_md(chat)}

If you want to use this bot outside that group, please contact the developer: \
[@RiedleroD](tg://user?id=388037461)''',
						parse_mode=ParseMode.MARKDOWN_V2,
					)
				except TelegramError as e:
					print(f"couldn't reply in chat {update.message.chat_id}: {e.message}", file=stderr)
			else:
				await function(update, context)
		return wrapper
	return decorator


def on_command(application: Application, name: str) -> Callable[[Callable], Callable]:
	def add_it(func: Callable) -> Callable:
		application.add_handler(CommandHandler(name, func, filters.UpdateType.MESSAGE))
		return func
	return add_it

def on_message(application: Application, filters: filters.BaseFilter, group: int) -> Callable[[Callable], Callable]:
	def add_it(func: Callable) -> Callable:
		application.add_handler(MessageHandler(filters, func), group)
		return func
	return add_it

def on_reaction(application: Application, chat_id: int) -> Callable[[Callable], Callable]:
	def add_it(func: Callable) -> Callable:
		application.add_handler(MessageReactionHandler(func, chat_id))
		return func
	return add_it
