from dev_meme_bot.common import get_urls_from_text

def test_basic() -> None:
	assert get_urls_from_text("https://orf.at/") \
		== ["https://orf.at"]
	assert get_urls_from_text("@riedleroD") \
		== ["https://t.me/riedlerod"]

def test_multiple() -> None:
	assert get_urls_from_text("Hello is this https://orf.at/? No, this is https://riedler.wien/") \
		== ["https://orf.at", "https://riedler.wien"]
	# NOTE: out of scope - if someone is doing https:// it's likely MEANT as a link, even if it's not technically valid.
	# assert get_urls_from_text("https://[x") == []
	assert get_urls_from_text("//[x") == []

def test_trailing_symbols() -> None:
	assert get_urls_from_text("My favourite websites are riedler.wien, orf.at, and lili.lgbt.") \
		== ["https://riedler.wien", "https://orf.at", "https://lili.lgbt"]
	assert get_urls_from_text("My favourite people are @riedlerod, @fakeuser, and @yourmom.") \
		== ["https://t.me/riedlerod", "https://t.me/fakeuser", "https://t.me/yourmom"]
