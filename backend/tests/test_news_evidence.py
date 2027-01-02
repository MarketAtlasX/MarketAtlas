from datetime import datetime

from app.schemas.live_event import LiveEventCreate
from app.services.headline_evidence import analyze, countries, related_reports
from app.services.live_event_service import LiveEventService
from app.services.official_feeds import parse_headlines


def test_countries_and_evidence_checks():
    assert countries("Chadian soldiers join us in South Sudan") == ["TD", "SS"]
    assert countries("US and Israeli officials visit Iran") == ["US", "IL", "IR"]
    assert countries("Businesses discuss software") == []
    a = analyze("Nvidia chip export ban in China", "BBC World", "https://www.bbc.com/news", True)
    assert a["companies"] == ["NVDA"]
    assert a["coverage"] == 0.833
    assert a["channels"][0]["trigger"] == "export ban"
    assert not analyze("New year celebrations", "test", "", None)["channels"]


def test_related_headlines_require_different_publishers_and_similar_text():
    a = dict(title="Japan earthquake disrupts coastal shipping", url="https://a.test/1",
             domain="A", seendate="2026-12-01T12:00:00Z")
    b = dict(a, url="https://b.test/1", domain="B")
    assert related_reports(a, [a, b, dict(b, title="Japan opens new park")]) == [b]
    assert not related_reports(a, [dict(b, seendate="2026-12-04T12:00:00Z")])


def test_publisher_domains_and_summary_country_tags():
    rss = b"""<rss><channel><item><title>Leaders meet</title><description>Officials from Chad</description>
    <link>https://www.bbc.com/news/one</link><pubDate>Thu, 01 Jan 2026 10:00:00 GMT</pubDate>
    </item></channel></rss>"""
    assert parse_headlines("BBC World", rss)[0]["places"] == ["TD"]
    assert not parse_headlines("BBC World", rss.replace(b"www.bbc.com", b"www.bbc.com.example.org"))


async def test_country_selection_finds_multicountry_reports_and_marks_hypotheses(client, db_session):
    title = "Chadian officials discuss trade tariffs with Sudan"
    url = "https://www.france24.com/en/test"
    data = analyze(title, "France 24", url, True)
    await LiveEventService(db_session).create(LiveEventCreate(
        title=title, event_type="economic", source="France 24", source_urls=[{"url": url}],
        event_date=datetime(2025, 1, 2), extra_meta={"analysis": data, "raw_event_id": 2},
    ))
    for params in ({"query": "Chad"}, {"countryCode": "SD"}):
        response = await client.get("/api/v1/live-events/observation", params=params)
        assert response.status_code == 200
        payload = response.json()
        assert payload["provenance"]["provider"] == "France 24"
        assert payload["sources"][0]["url"] == url
        assert payload["confidence"] == data["coverage"]
        assert payload["causal_chain"][0]["kind"] == "hypothesis"
        assert payload["status"] == "stale"


def test_reported_causes_are_explicit_and_attributed():
    from app.services.headline_evidence import reported_link

    url = "https://news.un.org/en/example"
    claim = reported_link("Port closed due to heavy flooding", "UN News", url)
    assert claim["source"] == "heavy flooding"
    assert claim["target"] == "Port closed"
    assert claim["kind"] == "reported" and claim["source_url"] == url
    assert not reported_link("Markets fall after summit", "Publisher", url)
    assert not reported_link("Security forces meet for talks", "Publisher", url)
    assert not reported_link("Could the storm cause outages?", "Publisher", url)


def test_country_section_tags_survive_without_headline_country():
    rss = b"""<rss><channel><item><title>Central bank announces rate cut</title>
    <link>https://www.bbc.com/news/test</link><pubDate>Thu, 01 Jan 2026 10:00:00 GMT</pubDate>
    </item></channel></rss>"""
    assert parse_headlines("BBC India", rss)[0]["places"] == ["IN"]
    assert parse_headlines("BBC World", rss)[0]["places"] == []
