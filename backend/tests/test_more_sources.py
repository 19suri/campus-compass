import json
from datetime import datetime, timezone

import pytest

from app.career_sources import parse_yc, yc_links, parse_remote_ok

NOW = datetime.now(timezone.utc)
YC_URL = "https://www.ycombinator.com/companies/example/jobs/123-python-intern"


def test_yc_uses_public_description_and_prioritizes_student_links():
    html = '<a href="/companies/example/jobs/456-senior">Senior Engineer</a><a href="' + YC_URL + '">Python Intern</a><a href="https://evil.example/companies/a/jobs/b">Intern</a>'
    assert yc_links(html)[0] == YC_URL
    assert len(yc_links(html)) == 2
    body = {"@type": "JobPosting", "title": "Python Intern", "description": r"\u003cp\u003eCurrently pursuing B.Tech. Python required.\u003c/p\u003e",
            "hiringOrganization": {"name": "Example"}, "jobLocationType": "TELECOMMUTE", "employmentType": "INTERN",
            "jobLocation": [{"address": {"addressCountry": "IN"}}]}
    row = parse_yc('<script type="application/ld+json">' + json.dumps(body) + '</script>', YC_URL, NOW)[0]
    assert row['company'] == 'Example'
    assert row['description'] == 'Currently pursuing B.Tech. Python required.'
    assert row['work_mode'] == 'Remote' and row['employment_type'] == 'Internship'
    assert row['source_evidence']['company_type'] == 'startup'
    with pytest.raises(ValueError):
        parse_yc('<h1>Sign in</h1>', YC_URL, NOW)


def test_remote_ok_skips_metadata_and_external_urls():
    row = {'id': 123, 'position': 'Junior Python Developer', 'company': 'Example', 'description': '<p>Python</p>',
           'url': 'https://remoteok.com/remote-jobs/123', 'tags': ['python']}
    jobs = parse_remote_ok([{'legal': 'feed terms'}, row, {**row, 'url': 'https://evil.example/123'}], NOW)
    assert len(jobs) == 1 and jobs[0]['description'] == 'Python'
    assert jobs[0]['original_url'] == row['url']
    with pytest.raises(ValueError):
        parse_remote_ok({'error': 'blocked'}, NOW)


def imported(**changes):
    return {'url': 'https://www.linkedin.com/jobs/view/123', 'title': 'Python Intern', 'company': 'Example',
            'description': 'Python software engineering internship for currently pursuing B.Tech students.', **changes}


def test_import_is_idempotent_grounded_and_enters_matching(client):
    first = client.post('/api/job-imports', json=imported())
    assert first.status_code == 200, first.text
    row = first.json()
    assert row['source'] == 'LinkedIn' and row['is_fictional'] is False
    again = client.post('/api/job-imports', json=imported(title='Python Development Intern')).json()
    assert again['id'] == row['id']
    jobs = client.get('/api/jobs?source=LinkedIn').json()
    assert len(jobs) == 1 and jobs[0]['id'] == row['id']
    assert client.get('/api/submissions').json() == []
    assert client.get('/api/job-feeds').json()['manual_sources'][0]['name'] == 'LinkedIn'


@pytest.mark.parametrize('url', ['javascript:alert(1)', 'http://example.com/jobs/1', 'https://127.0.0.1/job', 'https://a.local/job', 'https://user:password@example.com/job'])
def test_import_rejects_non_public_listing_urls(client, url):
    assert client.post('/api/job-imports', json=imported(url=url)).status_code == 422


def test_partial_yc_refresh_keeps_unseen_jobs_and_imports(client, monkeypatch):
    from app.main import app
    from app.database import get_db
    from app.models import JobFeedState
    monkeypatch.setattr('app.job_feeds.SOURCES', {'Y Combinator': 'https://www.ycombinator.com/jobs'})
    monkeypatch.setattr('app.settings.settings.live_jobs_enabled', True)
    monkeypatch.setattr('app.settings.settings.career_sources_enabled', True)
    from app.career_sources import listing
    index = [1]
    monkeypatch.setattr('app.job_feeds.download_career_source', lambda source, now: [listing(source, str(index[0]), 'Python Intern', 'Example', 'Python internship for currently pursuing B.Tech students.', 'India', YC_URL, now)])
    first = client.get('/api/jobs?source=Y%20Combinator').json()[0]
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    db.get(JobFeedState, 'Y Combinator').data = {'last_attempt': 0}
    db.commit()
    generator.close()
    index[0] = 2
    jobs = client.get('/api/jobs?source=Y%20Combinator').json()
    assert len(jobs) == 2 and first['id'] in [job['id'] for job in jobs]
