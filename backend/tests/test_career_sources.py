from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.career_sources import parse_internshala, parse_kpmg, parse_pwc, parse_rss
from app.student_rules import fits_stage

NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)


def test_internshala_public_cards_preserve_source_facts():
    html = '''<div class="individual_internship" internshipId="123" employment_type="internship">
      <a class="job-title-href" href="/internship/detail/python-intern-123">Python Development</a>
      <p class="company-name">Example Company</p><div class="locations">Work From Home</div>
      <span class="stipend">₹ 10,000 /month</span><span class="job_skill">Python</span></div>'''
    row = parse_internshala(html, NOW)[0]
    assert row["title"] == "Python Development Intern"
    assert row["work_mode"] == "Remote"
    assert row["requirements"] == ["Python"]
    assert row["is_fictional"] is False
    assert row["original_url"].startswith("https://internshala.com/internship/detail/")
    assert fits_stage(SimpleNamespace(**row), "third_year")
    with pytest.raises(ValueError):
        parse_internshala("<h1>Access denied</h1>", NOW)


def test_internshala_external_links_are_not_accepted():
    html = '''<div class="individual_internship" internshipid="123" employment_type="internship">
      <a class="job-title-href" href="https://unrelated.example/internship/detail/123">Python</a>
      <p class="company-name">Company</p></div>'''
    with pytest.raises(ValueError):
        parse_internshala(html, NOW)


def test_big_four_rss_uses_stable_ids_and_preserves_full_description():
    xml = '''<rss><channel><item><title>Software Engineering Intern (Bengaluru, IN)</title>
      <link>https://southasiacareers.deloitte.com/job/software-intern/123/?utm_source=rss</link>
      <description>&lt;p&gt;Currently pursuing engineering. Python skills.&lt;/p&gt;</description>
      <pubDate>Tue, 08 Dec 2026</pubDate></item></channel></rss>'''
    row = parse_rss("Deloitte", xml, NOW)[0]
    assert row["external_id"] == "deloitte:123"
    assert row["location"] == "Bengaluru, IN"
    assert "?" not in row["application_url"]
    assert fits_stage(SimpleNamespace(**row), "third_year")
    assert parse_rss("Deloitte", "<rss><channel><item><title>No jobs available</title></item></channel></rss>", NOW) == []
    with pytest.raises(ValueError):
        parse_rss("EY", "<html>Blocked</html>", NOW)


def test_kpmg_and_pwc_requisition_summaries_are_not_fabricated():
    row = parse_kpmg({"items": [{"requisitionList": [{"Id": "123", "Title": "Technology Graduate Trainee",
                         "PrimaryLocation": "Bengaluru, India", "ShortDescriptionStr": "Python and data engineering"}]}]}, NOW)[0]
    assert row["company"] == "KPMG"
    assert row["application_url"].endswith("/job/123")
    assert fits_stage(SimpleNamespace(**row), "final_semester")
    pwc = parse_pwc({"jobPostings": [{"title": "Software Intern", "locationsText": "India",
                                      "externalPath": "/job/India/Software-Intern_123"}]}, NOW)[0]
    assert pwc["company"] == "PwC"
    assert pwc["employment_type"] == "Internship"
    with pytest.raises(ValueError):
        parse_pwc({"error": "rate limited"}, NOW)
