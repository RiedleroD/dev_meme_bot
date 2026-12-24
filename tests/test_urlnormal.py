from dev_meme_bot.common import normalize_url

def test_basic() -> None:
	data = {
		"https://riedler.wien": "https://riedler.wien",
		"https://riedler.wien/": "https://riedler.wien",
		"http://riedler.wien": "https://riedler.wien",
		"http://riedler.wien/": "https://riedler.wien",
		"riedler.wien/": "https://riedler.wien",
		"https://riedler.wien/?": "https://riedler.wien",
		"https://riedler.wien?": "https://riedler.wien",

		"https://riedler.wien?help": "https://riedler.wien?help",
		"https://riedler.wien/?help": "https://riedler.wien?help",
		"https://riedler.wien/?help=imtrapped": "https://riedler.wien?help=imtrapped",
	}

	for k, v in data.items():
		assert normalize_url(k) == v

def test_tme() -> None:
	data = {
		"https://t.me/RiedleroD": "https://t.me/riedlerod",
		"http://t.me/RiedleroD": "https://t.me/riedlerod",
		"https://t.me/RiedleroD/": "https://t.me/riedlerod",
		"http://t.me/RiedleroD/notReal": "https://t.me/riedlerod/notReal",
		"http://t.me/+notReal": "https://t.me/+notReal",
	}

	for k, v in data.items():
		assert normalize_url(k) == v
