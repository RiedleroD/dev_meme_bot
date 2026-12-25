import sys
import json
from typing import TypedDict
from pathlib import Path

class Config(TypedDict):
	token: str
	private_chat_id: int
	private_chat_username: str
	database_path: str
	message_memory: int
	spam_threshhold: int
	sus_threshhold: float
	spam_minlength: int
	autodelete_every_seconds: int | None
	votes_required: int


defaultconfig: Config = {
	'token': 'Your token goes here',
	'private_chat_id': -1001218939335,
	'private_chat_username': 'devs_chat',
	'database_path': 'memebot.db',
	'message_memory': 100,
	'spam_threshhold': 2,
	'spam_minlength': 20,
	'sus_threshhold': 8,
	'autodelete_every_seconds': None,
	'votes_required': 3,
}

print("reading config")
CURDIR = Path('./')
CONFPATH = Path(CURDIR) / 'config.json'
if not CONFPATH.exists():
	with CONFPATH.open("w") as f:
		json.dump(defaultconfig, f, indent=2)
		print(f'Config was created in {CONFPATH}, please edit it')
		sys.exit(0)

with CONFPATH.open("r") as f:
	CONFIG: Config = json.load(f)

for k, v in defaultconfig.items():
	if k not in CONFIG.keys():
		CONFIG[k] = v  # type: ignore[literal-required]
		print(f"  defaulting to {k}={v}")

CONFIG['database_path'] = str(CURDIR / CONFIG['database_path'])
print(f"looking for DB in {CONFIG['database_path']}")
