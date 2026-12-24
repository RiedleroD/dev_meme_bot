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
	assert get_urls_from_text("Some braces (like orf.at) or [riedler.wien], crucial.ly: even w/ comma or colon") \
		== ["https://orf.at", "https://riedler.wien", "https://crucial.ly"]

def test_weird() -> None:
	""" NOTE: these corner-cases are not vital for operation and can be dropped if deemed too complex to impl """
	assert get_urls_from_text("What if I capitalized Http://orf.at?") \
		== ["https://orf.at"]

def test_regress() -> None:
	""" NOTE: these specifically cover various regressions - every test a story """
	assert get_urls_from_text("A lone . should not crash.") == []
	assert get_urls_from_text("Also, an emoticon like wO.o should not get detected") == []
	assert get_urls_from_text("However, x.com? very much real.") == ["https://x.com"]
	assert get_urls_from_text("you-wont-believe.it") == ["https://you-wont-believe.it"]
