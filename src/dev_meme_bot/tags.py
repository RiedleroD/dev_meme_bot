#!/usr/bin/env python3
from sys import stderr
from collections.abc import Sequence

from telegram import Bot, ChatMemberMember, ChatMemberRestricted, Message
from telegram.error import RetryAfter, TelegramError
from telegram.ext import CallbackContext

from . import database
from .config import CONFIG

TRUSTED_TAG = 'trusted'

async def sync_tag(
	bot: Bot,
	userid: int,
	trusted: bool,
	replace: Sequence[str | None] = (None, TRUSTED_TAG),
) -> None:
	'''
	Gives a user the trusted tag if they're trusted, and takes it away if they aren't.
	Admins are skipped, because bots can't change their tags. So are channels, which can't have any.

	:replace: only change the tag if it's one of these. Others were set by hand.
	Telegram may tell us the tag from before our last change, so the default has both of ours.
	'''
	if userid < 0:
		return
	chatid = CONFIG['private_chat_id']
	member = await bot.get_chat_member(chatid, userid)
	if isinstance(member, (ChatMemberMember, ChatMemberRestricted)) and member.tag in replace:
		await bot.set_chat_member_tag(chatid, userid, TRUSTED_TAG if trusted else None)

async def sync_tag_or_complain(message: Message, userid: int, trusted: bool) -> None:
	try:
		await sync_tag(message.get_bot(), userid, trusted)
	except TelegramError as e:
		await message.reply_text(f"couldn't change their tag, am I allowed to manage tags? ({e.message})")

async def tag_untagged(context: CallbackContext, db: database.UserDB, userids: Sequence[int]) -> None:
	for i, userid in enumerate(userids):
		try:
			await sync_tag(context.bot, userid, True, replace=(None,))
		except RetryAfter as e:
			assert context.job_queue is not None
			context.job_queue.run_once(
				# someone might get untrusted while we wait
				lambda c: tag_untagged(c, db, [u for u in db.get_all_trusted() if u in userids[i:]]), # noqa: B023
				e.retry_after,
			)
			return
		except TelegramError as e:
			print(f"couldn't tag trusted user {userid}: {e.message}", file=stderr)
