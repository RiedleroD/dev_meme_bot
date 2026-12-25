#!/usr/bin/env python3
from sys import stderr
from math import floor, log10
from datetime import datetime
from collections.abc import Callable
from pathlib import Path

from telegram import Update, Bot, User, Chat, ChatMember, \
	Message, MessageOriginUser, MessageOriginChat, MessageOriginChannel, \
	BotCommandScope, BotCommandScopeDefault, BotCommandScopeChat, BotCommandScopeChatAdministrators
from telegram.constants import ParseMode
from telegram.ext import Application, CallbackContext, ChatMemberHandler, filters
from telegram.error import TelegramError

from . import database
from .config import CONFIG
from .errors import add_error_handler
from .tags import sync_tag_or_complain, tag_untagged
from .sus import get_sussy_data, sussy_rater
from .decorators import filter_chat, on_command as __on_command, on_message as __on_message, \
	on_reaction as __on_reaction
from .common import escape_md, get_urls_from_message, hashdigest, get_mention, is_admin, get_reply_target, \
	check_admin_to_user_action, kick_message, ban_user, Leaderboard, \
	BannableUser, BannableChat, BannableChatWithObj, BannableUserWithObj, BannableUserWithBoth, BannableWithObj
from . import common

private_chat_id: int = CONFIG['private_chat_id']
private_chat_username: str = CONFIG['private_chat_username']

print('loading/creating database')
db = database.UserDB(Path(CONFIG['database_path']))

print("initializing commands")
EVERYWHERE = BotCommandScopeDefault()
MAIN_CHAT = BotCommandScopeChat(private_chat_id)
MAIN_CHAT_ADMINS = BotCommandScopeChatAdministrators(private_chat_id)
menu: dict[BotCommandScope, list[tuple[str, str]]] = {EVERYWHERE: [], MAIN_CHAT: [], MAIN_CHAT_ADMINS: []}

async def set_commands(app: Application) -> None:
	commands: list[tuple[str, str]] = []
	for scope, scope_commands in menu.items():
		# telegram only shows the list of the narrowest scope, so it has to include the commands of the wider ones
		commands = scope_commands + commands
		try:
			await app.bot.set_my_commands(commands, scope)
		except TelegramError as e:
			# not worth stopping the bot, telegram keeps showing the previous list
			print(f"couldn't set commands for scope {scope.type}: {e.message}", file=stderr)

application = Application.builder().token(CONFIG["token"]).post_init(set_commands).build()

if application.job_queue is None:
	raise RuntimeError("missing requirement: python-telegram-bot[job-queue]")


async def delete_vk_messages(context: CallbackContext) -> None:
	db.cleanup_votekicks()
	msgs = db.pop_expired_messages()
	if msgs:
		await context.bot.delete_messages(private_chat_id, msgs)

async def check_sneaky_bitches(context: CallbackContext) -> None:
	toban = []

	bot: Bot = context.bot # needed because my LSP doesn't see the type of context.bot otherwise
	for i, (msgid, _bannable) in enumerate(common.join_messages):
		# checks whether message exists
		success = await bot.set_message_reaction(private_chat_id, msgid, None)
		if not success:
			toban.append(i)

	print(f"banning {len(toban)} sneaky bitches out of {len(common.join_messages)}")

	for i in reversed(toban):
		msgid, bannable = common.join_messages.pop(i)
		await common.ban_user(context, private_chat_id, bannable)

	if len(toban) > 0:
		await bot.send_message(private_chat_id, f"banned {len(toban)} sneaky bitches")

async def cleanup(context: CallbackContext) -> None:
	await delete_vk_messages(context)
	await check_sneaky_bitches(context)

application.job_queue.run_once(
	lambda context: tag_untagged(context, db, db.get_all_trusted()),
	when=0,
	job_kwargs={'misfire_grace_time': None}, # by default it's skipped if connecting takes longer than a second
)

if CONFIG['autodelete_every_seconds'] is not None:
	application.job_queue.run_repeating(cleanup, interval=CONFIG['autodelete_every_seconds'], first=0)

def on_command(
	name: str,
	description: str | None = None,
	scope: BotCommandScope = MAIN_CHAT,
) -> Callable[[Callable], Callable]:
	"""
	Decorate command listener function.

	description: shown in telegram's command list. commands without one aren't listed, e.g. aliases
	scope: where the command is shown
	"""
	if description is not None:
		menu[scope].append((name, description))
	return __on_command(application, name)
def on_message(filters: filters.BaseFilter, group: int = 0) -> Callable[[Callable], Callable]:
	return __on_message(application, filters, group)
def on_reaction(chat_id: int) -> Callable[[Callable], Callable]:
	return __on_reaction(application, chat_id)


@on_command("ping")
async def ping(update: Update, _context: CallbackContext) -> None:
	assert update.message is not None
	dt = datetime.now(update.message.date.tzinfo) - update.message.date
	await update.message.reply_text(f'Ping is {dt.total_seconds():.2f}s')

@on_command("sus", "check susness level of a user (for trusted users)", EVERYWHERE)
async def susness(update: Update, ctx: CallbackContext) -> None:
	assert update.message is not None
	assert update.message.from_user is not None
	tmsg = update.message

	from_trusted = db.get_trusted(update.message.from_user.id)
	if not (from_trusted or await is_admin(update.message.chat, update.message.from_user)):
		await tmsg.reply_text('only trusted users can check susness ✋🤨 who are you?')
		return

	target = await get_reply_target(update.message, sendback=None, allow_ment=True)
	tbannable = BannableUserWithObj.from_user(update.message.from_user) if target is None else target[0]

	if isinstance(tbannable, BannableUser):
		tuser = await tbannable.get_obj(ctx.bot)
		sussy = await get_sussy_data(tuser, db)
		score, reasons = sussy_rater(sussy)
		susmsg = "sus" if score > 10 else ("not sus" if score < 0 else "somewhat sus")
		scoremsg = f"{score:+1.0f}"
		reasonmsg = "\n".join(f"{partscore:+1.0f}: {reason}" for reason, partscore in reasons)
		await tmsg.reply_markdown_v2(f"""\
User {get_mention(tuser)} is {escape_md(susmsg)} \\({escape_md(scoremsg)} susness\\)
{escape_md(reasonmsg)}""")
	else:
		await tmsg.reply_text("not a real user, can't measure susness")


@on_message(filters.StatusUpdate.NEW_CHAT_MEMBERS)
@filter_chat(private_chat_id, private_chat_username)
async def new_chat_member(update: Update, context: CallbackContext) -> None:
	await on_text_message(update, context)
	assert update.message is not None
	newmembers = []
	for member in update.message.new_chat_members:
		sussydata = await get_sussy_data(member, db)
		score = sussy_rater(sussydata)[0]
		if score > CONFIG['sus_threshhold']:
			await ban_user(context, private_chat_id, BannableUserWithObj.from_user(member), True)
		else:
			if score > 0:
				await update.message.reply_text("sus")
			newmembers.append(member)
	if len(newmembers) > 0:
		handles = ", ".join(get_mention(member) for member in newmembers)
		await update.message.reply_text(
			f"""{handles},
いらっしゃいませ\\! \\[Welcome\\!\\]
Welcome to this chat\\! Please read the rules\\.
Добро пожаловать в чат\\! Прочти правила, пожалуйста\\.
このチャットへようこそ！ ルールをお読みください。

[rules](https://t\\.me/dev\\_meme/3667)""",  # noqa: RUF001
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	else:
		await update.message.delete()

@on_command("spamkick", "instantly ban a user for spam", MAIN_CHAT_ADMINS)
@on_command("kickspam")
@filter_chat(private_chat_id, private_chat_username)
async def spamkick(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	assert update.message.from_user is not None
	# TODO: refactor this bullshit. I don't want to call both here
	if await check_admin_to_user_action(update.message, 'spamkick', usable_on_bots=True) is None:
		return
	target = await get_reply_target(update.message, 'spamkick', allow_ment=True)
	if target is None:
		return
	tuser, tmsg = target

	for voterid in db.get_votekicks(tuser.id):
		if voterid != update.message.from_user.id:
			db.increment_vkscore(voterid)

	db.increment_vkscore(update.message.from_user.id)

	if tmsg is not None:
		await kick_message(tmsg, context, db, mark_as_spam=True)
	else:
		await ban_user(context, update.message.chat.id, bannable=tuser, del_messages=True)

@on_command("warn", "add a warn to a user", MAIN_CHAT_ADMINS)
@filter_chat(private_chat_id, private_chat_username)
async def warn_member(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	target = await check_admin_to_user_action(update.message, 'warn')
	if target is None:
		return

	warns = db.get_warns(target.id) + 1
	db.set_warns(target.id, warns)
	await update.message.chat.send_message(
		f'*{get_mention(await target.with_obj(context.bot))}* recieved a warn\\! Now they have {warns} warns',
		parse_mode=ParseMode.MARKDOWN_V2,
	)


@on_command("unwarn", "remove 1 warn from a user", MAIN_CHAT_ADMINS)
@filter_chat(private_chat_id, private_chat_username)
async def unwarn_member(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	target = await check_admin_to_user_action(update.message, 'unwarn')
	if target is None:
		return

	warns = db.get_warns(target.id)
	if warns > 0:
		warns -= 1
	db.set_warns(target.id, warns)
	reply = f'*{get_mention(await target.with_obj(context.bot))}* has been a good hooman\\! '
	if warns == 0:
		reply += 'Now they don\'t have any warns'
	else:
		reply += f'Now they have {warns} warns'
	await update.message.chat.send_message(reply, parse_mode=ParseMode.MARKDOWN_V2)


@on_command("clearwarns", "clear all warns of a user", MAIN_CHAT_ADMINS)
@filter_chat(private_chat_id, private_chat_username)
async def clear_member_warns(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	target = await check_admin_to_user_action(update.message, 'clearwarns')
	if target is None:
		return

	db.set_warns(target.id, 0)
	await update.message.chat.send_message(
		f"*{get_mention(await target.with_obj(context.bot))}*'s warns were cleared",
		parse_mode=ParseMode.MARKDOWN_V2,
	)


@on_command("warns", "check your warns or the warns of a user you reply to")
@filter_chat(private_chat_id, private_chat_username)
async def get_member_warns(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	assert update.message.from_user is not None
	target = await get_reply_target(update.message)
	if target is not None:
		tuser, tmsg = target
	if target is None or tuser.id == update.message.from_user.id:
		warns = db.get_warns(update.message.from_user.id)
		await update.message.reply_text(
			f'You have {"no" if warns == 0 else warns} warns',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
		return
	warns = db.get_warns(tuser.id)
	tuser = await tuser.with_obj(context.bot)
	if tuser.is_bot and tmsg.sender_chat is None:
		await update.message.reply_text("Bots don't have warns", parse_mode=ParseMode.MARKDOWN_V2)
		return

	await update.message.reply_text(
		f'*{escape_md(tuser.full_name)}* has {"no" if warns == 0 else warns} warns',
		parse_mode=ParseMode.MARKDOWN_V2,
	)


@on_command("trust", "add a user to the trusted list", MAIN_CHAT_ADMINS)
@filter_chat(private_chat_id, private_chat_username)
async def add_trusted_user(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	target = await check_admin_to_user_action(update.message, 'trust')
	if target is None:
		return

	trusted = db.get_trusted(target.id)
	target = await target.with_obj(context.bot)
	if trusted:
		await update.message.chat.send_message(
			f'*{get_mention(target)}* is already trusted, silly',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	else:
		db.set_trusted(target.id, True)
		if await is_admin(update.message.chat, target):
			await update.message.chat.send_message(
				f'*{get_mention(target)}* is already a moderater, but sure lmao',
				parse_mode=ParseMode.MARKDOWN_V2,
			)
		else:
			await update.message.chat.send_message(
				f'*{get_mention(target)}* is now amongst the ranks of the _Trusted Users_\\!',
				parse_mode=ParseMode.MARKDOWN_V2,
			)

	await sync_tag_or_complain(update.message, target.id, True)


@on_command("untrust", "remove a user from the trusted list", MAIN_CHAT_ADMINS)
@filter_chat(private_chat_id, private_chat_username)
async def del_trusted_user(update: Update, context: CallbackContext) -> None:
	assert update.message is not None
	target = await check_admin_to_user_action(update.message, 'untrust')
	if target is None:
		return

	trusted = db.get_trusted(target.id)
	target = await target.with_obj(context.bot)
	if not trusted:
		await update.message.chat.send_message(
			f'*{get_mention(target)}* wasn\'t trusted in the first place',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	else:
		db.set_trusted(target.id, False)
		if await is_admin(update.message.chat, target):
			await update.message.chat.send_message(
				f'*{get_mention(target)}* is a moderater, but sure lmao',
				parse_mode=ParseMode.MARKDOWN_V2,
			)
		else:
			await update.message.chat.send_message(
				f'*{get_mention(target)}* has fallen off hard, no cap on god frfr',
				parse_mode=ParseMode.MARKDOWN_V2,
			)

	await sync_tag_or_complain(update.message, target.id, False)


@on_command("votekick", "vote to kick a user (for trusted users)")
@on_command("kickvote")
@filter_chat(private_chat_id, private_chat_username)
async def votekick(update: Update, context: CallbackContext) -> None:
	assert update.message is not None

	target = await get_reply_target(update.message, 'votekick', allow_ment=True)
	if target is None:
		return
	tuser, tmsg = target
	voter = update.message.from_user
	chat = update.message.chat

	assert voter is not None
	assert chat is not None

	is_chat = isinstance(tuser, BannableChat)

	if not (db.get_trusted(voter.id) or await is_admin(chat, voter)):
		await update.message.reply_text(
			'Only trusted users can votekick someone',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	elif db.get_trusted(tuser.id) and not is_chat:
		await update.message.reply_text(
			'You can\'t votekick another trusted user',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	elif await is_admin(chat, tuser):
		await update.message.reply_text(
			'You can\'t votekick an admin',
			parse_mode=ParseMode.MARKDOWN_V2,
		)
	else:
		votes_required = CONFIG['votes_required']
		tuser = await tuser.with_obj(context.bot)

		had_enough_votes = len(db.get_votekicks(tuser.id)) >= votes_required
		db.add_votekick(voter.id, tuser.id)
		votes = db.get_votekicks(tuser.id)
		votec = len(votes)

		appendix = "\nthat constitutes a ban\\!" if votec >= votes_required else ""
		pronoun = 'Channel' if is_chat else 'User'
		reply = await update.message.reply_text(
			f'{pronoun} {get_mention(tuser)} now has {votec}/{votes_required} votes against them\\.{appendix}',
			parse_mode=ParseMode.MARKDOWN_V2,
		)

		if votec >= votes_required:
			# don't remove the bot's final message
			db.add_vk_messages(tuser.id, [update.message.message_id])

			if tmsg is not None:
				await kick_message(tmsg, context, db)
			else:
				await ban_user(context, chat.id, tuser)

			# award score to all eligible users, but only once per ban
			if not had_enough_votes:
				for userid in votes:
					db.increment_vkscore(userid)
		else:
			db.add_vk_messages(tuser.id, [update.message.message_id, reply.message_id])

	# immediately delete instead of queueing deletion if config says so
	if CONFIG['autodelete_every_seconds'] is None:
		await delete_vk_messages(context)

@on_command("leaderboard", "show the votekick leaderboard")
@filter_chat(private_chat_id, private_chat_username)
async def leaderboard(update: Update, context: CallbackContext) -> None:
	assert update.message is not None

	reply = await update.message.reply_text("loading leaderboard…", disable_notification=True)

	lb = Leaderboard(db)
	if len(lb.scores) == 0:
		await reply.edit_text("no scores yet")
		return
	scoredigits = floor(log10(lb.scores[0])) + 1

	lines = []

	for user in lb.users:
		if user.rank > 5:
			break

		try:
			usermention = get_mention((await context.bot.get_chat_member(update.message.chat_id, user.userid)).user)
		except TelegramError:
			# couldn't find user… weird.
			usermention = f"user `{user.userid}` \\(not found\\)"

		lines.append(f"{user.rank}\\. `{user.score:{scoredigits}d}` \\- {usermention}")

	await reply.edit_text(
		f"Leaderboard\\!\n–––\n{'\n'.join(lines)}",  # noqa: RUF001
		parse_mode=ParseMode.MARKDOWN_V2,
	)

@on_command("crash")
@filter_chat(private_chat_id, private_chat_username)
async def crash(_update: Update, _context: CallbackContext) -> None:
	raise RuntimeError('this is an exception for testing the error handler')

@on_command("myrank", "show your votekick rank and score", EVERYWHERE)
async def myrank(update: Update, _context: CallbackContext) -> None:
	assert update.message is not None
	assert update.message.from_user is not None

	lb = Leaderboard(db)
	user = None
	for _user in lb.users:
		if _user.userid == update.message.from_user.id:
			user = _user
			break

	if user is None:
		text = (
			"You're not on the leaderboard yet\\. "
			"Your score will increase with each successful votekick you participate in\\."
		)
		if not db.get_trusted(update.message.from_user.id):
			text += "\nYou have to be a trusted user to participate in votekicks though\\."
	else:
		text = f"You're rank {user.rank} with {user.score} successful votekicks"
	await update.message.reply_text(text, ParseMode.MARKDOWN_V2)


@on_message(filters.TEXT)
@filter_chat(private_chat_id, private_chat_username)
async def on_text_message(update: Update, context: CallbackContext) -> None:
	if update.message is not None and update.message.text is not None:
		assert update.message.from_user is not None
		message_links: set[str] = get_urls_from_message(update.message)
		for link in message_links:
			link_hash: bytes = hashdigest(link)
			link_badness: int = db.check_message_badness(link_hash)
			if link_badness >= CONFIG['spam_threshhold']:
				await kick_message(update.message, context, db)
				break
			elif len(update.message.new_chat_members) > 0: # join message
				await common.register_joinmsg(update.message)

				if CONFIG['autodelete_every_seconds'] is None:
					assert application.job_queue is not None
					if not len(application.job_queue.get_jobs_by_name(check_sneaky_bitches.__name__)) > 0:
						application.job_queue.run_once(check_sneaky_bitches, 10)
			else:
				target: BannableWithObj
				if update.message.sender_chat is not None:
					target = BannableChatWithObj.from_chat(update.message.sender_chat)
				else:
					target = BannableUserWithObj.from_user(update.message.from_user)
				common.recent_message_links.append((
					update.message.id,
					link_hash,
					target,
				))
			common.trunc_msgmem(common.recent_message_links)


# only one handler per group runs, so this needs its own to see every message
@on_message(filters.Chat(private_chat_id), group=-1)
@on_reaction(private_chat_id)
async def on_any_message(update: Update, _context: CallbackContext) -> None:
	# remembering users we've come across
	users_to_search: list[BannableUserWithBoth | BannableChatWithObj] = []

	def add_tuser(tuser: User | None) -> None:
		if tuser is not None and tuser.username is not None:
			users_to_search.append(BannableUserWithBoth.from_user(tuser))

	def add_tchat(tchat: Chat | None) -> None:
		if tchat is not None and tchat.username is not None:
			users_to_search.append(BannableChatWithObj.from_chat(tchat))

	def add_tmessage(tmessage: Message | None) -> None:
		if tmessage is not None:
			if tmessage.sender_chat is not None:
				add_tchat(tmessage.sender_chat)
			else:
				add_tuser(tmessage.from_user)
			add_tuser(tmessage.via_bot)
			add_tuser(tmessage.sender_business_bot)
			add_tuser(tmessage.guest_bot_caller_user)
			add_tchat(tmessage.guest_bot_caller_chat)
			if tmessage.new_chat_members is not None:
				for member in tmessage.new_chat_members:
					add_tuser(member)
			if tmessage.forward_origin is not None:
				if isinstance(tmessage.forward_origin, MessageOriginUser):
					add_tuser(tmessage.forward_origin.sender_user)
				if isinstance(tmessage.forward_origin, MessageOriginChat):
					add_tchat(tmessage.forward_origin.sender_chat)
				if isinstance(tmessage.forward_origin, MessageOriginChannel):
					add_tchat(tmessage.forward_origin.chat)
			if tmessage.reply_to_story is not None:
				add_tchat(tmessage.reply_to_story.chat)
			add_tmessage(tmessage.reply_to_message)
			if tmessage.pinned_message is not None and isinstance(tmessage.pinned_message, Message):
				add_tmessage(tmessage.pinned_message)

	if update.message_reaction is not None:
		add_tuser(update.message_reaction.user)
		add_tchat(update.message_reaction.actor_chat)
	add_tmessage(update.message)
	add_tmessage(update.edited_message)

	for search_bannable in users_to_search:
		for i, bannable in enumerate(common.recent_message_users):
			if bannable.handle == search_bannable.handle:
				del common.recent_message_users[i]
				break
		else:
			print(f"saw new user: {search_bannable.id} => {search_bannable.handle}")
		# the list is truncated from the front, so whoever was seen last goes to the end
		common.recent_message_users.append(search_bannable)

		common.trunc_msgmem(common.recent_message_users)

async def on_member_update(update: Update, _context: CallbackContext) -> None:
	assert update.chat_member is not None
	member = update.chat_member.new_chat_member
	# check if got unbanned - clear votekicks if so
	if update.chat_member.old_chat_member.status == ChatMember.BANNED and member.status != ChatMember.BANNED:
		db.clear_votekicks(member.user.id)

application.add_handler(ChatMemberHandler(on_member_update, ChatMemberHandler.CHAT_MEMBER, chat_id=private_chat_id))

print("starting polling")
add_error_handler(application, private_chat_id)
application.run_polling(allowed_updates=Update.ALL_TYPES, bootstrap_retries=-1)
print("exiting")
