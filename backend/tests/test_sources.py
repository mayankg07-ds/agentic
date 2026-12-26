"""Filename -> citation metadata. A wrong author or persona here would silently
mis-attribute every citation from that file."""

import pytest

from app.services.ingestion import describe_source


@pytest.mark.parametrize("stem, book, author, tag", [
    ("berkshire_1989", "Berkshire Hathaway Shareholder Letter 1989", "Warren Buffett", "buffett"),
    ("lynch_1989_one-up-on-wall-street", "One Up on Wall Street (1989)", "Peter Lynch", "lynch"),
    ("bridgewater_2012_the-all-weather-story", "The All Weather Story (2012)", "Bridgewater Associates", "dalio"),
    ("pershing_2025", "Pershing Square Holdings Annual Report 2025", "Bill Ackman / Pershing Square", "ackman"),
    ("mit15401_2008_the-capm-and-apt", "MIT 15.401 Finance Theory I: The CAPM and APT", "Andrew W. Lo", "reference"),
])
def test_known_sources(stem, book, author, tag):
    assert describe_source(stem) == {"book": book, "author": author, "persona_tag": tag}


@pytest.mark.parametrize("stem", ["my_notes", "lynch_1989", "unknown_2001_some-title"])
def test_unrecognised_names_fall_back(stem):
    d = describe_source(stem)
    assert d["author"] == "Unknown" and d["persona_tag"] == "general"
