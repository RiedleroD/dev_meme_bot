import traceback
from datetime import datetime
from anyio import open_file
from pathlib import Path

from telegram import User, Update
from telegram.constants import MessageLimit, ParseMode
from telegram.error import NetworkError
from telegram.ext import ContextTypes, Application

from .common import escape_md

LOG_FP = '/var/log/riedlersdevbot.log'

try:
	with Path(LOG_FP).open('a+') as f:
		# mainly just an easy way to check if the file is writable
		f.write(f'started at {datetime.now().strftime('%F %T')}')  # noqa: DTZ005
except Exception as e:
	raise OSError(f"could not write to log file {LOG_FP}") from e


async def error_handler(chat_id: int, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
	"""
	Log the error and send a telegram message to notify the developer.

	Largely based on the errorhandlerbot example.
	"""
	if context.error is not None:
		tb_list = traceback.format_exception(None, context.error, context.error.__traceback__)
		tb_string = "".join(tb_list)
	else:
		tb_string = "<no traceback lol get rekt>"

	update_str = update.to_dict() if isinstance(update, Update) else str(update)
	async with await open_file(LOG_FP, "a+") as f:
		await f.write(f"""
error at {datetime.now().strftime('%F %T')}
TRACEBACK
{tb_string}
UPDATE
{update_str}
CHAT CONTEXT
{context.chat_data}
USER CONTEXT
{context.user_data}
""")  # noqa: DTZ005

	if update is None and context.job is None and isinstance(context.error, NetworkError):
		return # polling was interrupted, it retries on its own

	mommy = User(388037461, "Lisa", False, "Riedler", "RiedleroD")
	ment = mommy.mention_markdown_v2()
	intro = "Whoops, I shat myself ':3\n```traceback\n"
	outro = f"\n```{ment}, {ment}, {ment} please clean up my mess \\>\\.\\<"
	tb_max_length = MessageLimit.MAX_TEXT_LENGTH - (len(intro) + len(outro))

	# truncate error for tg if necessary - log still has the full variant
	tb_end = "…" + tb_string[1 - tb_max_length:]\
		if len(tb_string) > tb_max_length else \
			tb_string

	await context.bot.send_message(
		chat_id=chat_id, text=f"{intro}{escape_md(tb_end)}{outro}", parse_mode=ParseMode.MARKDOWN_V2,
	)

def add_error_handler(app: Application, chat_id: int) -> None:
	app.add_error_handler(lambda u, c: error_handler(chat_id, u, c))
