# dev_meme_bot

## install dependencies

```shell
pip install .
```

## hatch quickref

This project uses [hatch](https://hatch.pypa.io/) for a few things:

- typecheck: `hatch check types`
- lint: `hatch check code`
- test: `hatch test` (NOTE: -a for testing all python distributions, -c for measuring coverage)
- run: `hatch run python3 -m dev_meme_bot`

## config
if there's no config yet, the script will create an example one for you. Simply edit that one with your preferred values.

## systemd service
simply replace the relevant paths in `riedlersdevbot.service` and drop the file into /etc/systemd/system/ .

uncomment and set the user field if your setup doesn't work system-wide.

## OpenRC service
replace relevant paths and the user in `riedlersdevbot.rcservice` and drop the file as `riedlersdevbot` into /etc/init.d/ .

## commands:

The bot sends its command list to Telegram on every start, so nothing has to be set in BotFather. Admin commands are only suggested to admins. To change a description, edit the `@on_command` line in `main.py`.

- `{user_joins}` - greets them
- `/ping` - check latency (hidden from the command list)
- `/warns` - check your warns or warns of a person you replied to
- `/leaderboard` - shows the current leaderboard
- `/myrank` - shows the rank and score of the user

### for trusted users:

- `/votekick` - vote to kick a user (bot will ban after 3 votes) ((votes timeout after 24h))
- `/sus` - check susness level of a user

### for admins:

- `/warn` - add a warn to person
- `/unwarn` - removes 1 warn from person
- `/clearwarns` - clears all warns
- `/trust` - adds a user to the trusted list and gives them the tag "trusted"
- `/untrust` - remove a user from the trusted list and take the tag away

The bot needs the admin right to manage tags. On every start it tags trusted users who don't have a tag yet, so restart it after giving it the right. Tags that were set by hand stay, and admins can't be tagged by a bot.

## other features

The bot will greet new users with a welcome message when they join (TODO: make configurable)
If a user exceeds a certain susness threshhold, they get banned instead, unless they're trusted or an admin.
A banned link or mention in their bio is enough for that.

It remembers what hyperlinks are associated with votekicks and looks through the last 100 messages, as well as all future ones, when it decides that a link is spam.
