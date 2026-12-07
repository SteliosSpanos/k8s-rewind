from pathlib import Path

import pytest

from scraper.sources.ice import IceSource

FIXTURE = Path(__file__).parent / "fixtures" / "ice_feed.xml"

TINY_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>t</title>
<item>
  <title>Ανακοίνωση  εξετάσεων</title>
  <link>https://ice.uniwa.gr/announcement-1/</link>
  <guid isPermaLink="false">https://ice.uniwa.gr/?p=101</guid>
  <pubDate>Mon, 07 Dec 2026 10:00:00 +0000</pubDate>
  <category>Ανακοινώσεις</category>
  <description><![CDATA[<p>Hello &amp; <b>welcome</b></p><script>x()</script>
  The post X first appeared on Site.]]></description>
</item>
<item>
  <title>Empty description</title>
  <link>https://ice.uniwa.gr/announcement-2/</link>
  <guid>https://ice.uniwa.gr/?p=104</guid>
  <description></description>
  <content:encoded><![CDATA[<p>Full body</p>]]></content:encoded>
</item>
<item>
  <title>Bad guid</title>
  <link>https://ice.uniwa.gr/x/</link>
  <guid>https://ice.uniwa.gr/x/</guid>
</item>
<item>
  <title>Foreign link</title>
  <link>https://evil.example/phish</link>
  <guid>https://ice.uniwa.gr/?p=102</guid>
</item>
<item>
  <title>Plain http link</title>
  <link>http://ice.uniwa.gr/y/</link>
  <guid>https://ice.uniwa.gr/?p=103</guid>
</item>
</channel></rss>""".encode()


def test_parses_valid_items_and_skips_bad_ones():
    item, fallback = IceSource().parse(TINY_FEED)
    assert item.external_id == "101"
    assert item.title == "Ανακοίνωση εξετάσεων"
    assert item.url == "https://ice.uniwa.gr/announcement-1/"
    assert item.summary == "Hello & welcome"
    assert item.categories == ("Ανακοινώσεις",)
    assert item.published_at.isoformat() == "2026-12-07T10:00:00+00:00"
    assert fallback.external_id == "104"
    assert fallback.summary == "Full body"


def test_garbage_raises():
    with pytest.raises(ValueError):
        IceSource().parse(b"<html>not a feed")


@pytest.mark.skipif(not FIXTURE.exists(), reason="save real feed to fixtures first")
def test_real_feed_snapshot():
    items = IceSource().parse(FIXTURE.read_bytes())
    assert items
    assert all(item.external_id.isdigit() for item in items)
    assert all(item.published_at is not None for item in items)
    assert all(item.summary for item in items)
    assert not any("first appeared on" in item.summary for item in items)
