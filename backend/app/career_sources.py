"""Public Internshala indexes and official Big Four recruitment feeds.

No login, application submission, CAPTCHA handling, or private endpoints.
"""
import re
import xml.etree.ElementTree as ET
from datetime import date
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

CAREER_SOURCES = {
    "Internshala": "https://internshala.com/internships/computer-science-internship/",
    "Deloitte": "https://southasiacareers.deloitte.com/",
    "EY": "https://careers.ey.com/ey/",
    "KPMG": "https://ejgk.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_3",
    "PwC": "https://pwc.wd3.myworkdayjobs.com/Global_Experienced_Careers",
}
BIG_FOUR = ("Deloitte", "EY", "KPMG", "PwC")
HEADERS = {"User-Agent": "CampusCompass/1.0 (student job discovery)"}


def canonical(url):
    parts = urlparse(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("Invalid listing URL")
    return urlunparse(parts._replace(query="", fragment=""))


def listing(source, key, title, company, description, location, url, now, **extra):
    from app.job_feeds import plain_text
    return dict(source=source, external_id=f"{source.lower()}:{key}"[:120],
                title=plain_text(title)[:200], company=plain_text(company)[:160],
                description=plain_text(description)[:50000], location=location[:160] or "Not specified",
                work_mode="Not specified", employment_type="Not specified", salary=None,
                requirements=[], deadline=None, original_url=canonical(url), application_url=canonical(url),
                state="active", is_fictional=False, fetched_at=now,
                source_evidence={"feed_url": CAREER_SOURCES[source]}, **extra)


def parse_internshala(html, now):
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select(".individual_internship")
    if not cards:
        raise ValueError("Internshala listing layout unavailable")
    jobs = []
    for card in cards:
        title = card.select_one(".job-title-href")
        company = card.select_one(".company-name")
        if title is None or company is None:
            continue
        url = canonical(urljoin("https://internshala.com", title.get("href", "")))
        if urlparse(url).hostname != "internshala.com" or not re.search(r"/(?:internship|job)/detail/", url):
            continue
        key = card.get("internshipid") or card.get("id", "")
        if not key:
            continue
        text = card.get_text(" ", strip=True)
        location = card.select_one(".locations")
        salary = card.select_one(".stipend, .salary")
        internship = card.get("employment_type") == "internship"
        name = title.get_text(" ", strip=True)
        if internship and not re.search(r"\bintern", name, re.I):
            name += " Intern"
        job = listing("Internshala", key, name, company.get_text(" ", strip=True), text,
                      location.get_text(" ", strip=True) if location else "Not specified", url, now)
        job["requirements"] = [e.get_text(" ", strip=True)[:160] for e in card.select(".job_skill")][:50]
        job["employment_type"] = "Internship" if internship else "Full-time"
        job["salary"] = salary.get_text(" ", strip=True)[:120] if salary else None
        if re.search(r"work from home|remote", job["location"], re.I):
            job["work_mode"] = "Remote"
        # Keep only explicitly shown facts; this is a public card summary, not the full job description.
        job["source_evidence"]["description_scope"] = "Public listing summary; verify full requirements on Internshala."
        jobs.append(job)
    if not jobs:
        raise ValueError("No valid Internshala cards found")
    return jobs


def parse_rss(source, xml, now):
    root = ET.fromstring(xml)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Invalid career RSS feed")
    expected_host = "southasiacareers.deloitte.com" if source == "Deloitte" else "careers.ey.com"
    jobs = []
    for item in root.findall("./channel/item"):
        url = item.findtext("link", "")
        key = re.search(r"/(\d+)/?(?:\?|$)", url)
        if not key or urlparse(url).hostname != expected_host:
            continue  # SuccessFactors emits a non-job placeholder when there are no results.
        title = item.findtext("title", "")
        loc = re.search(r"\s+\(([^()]*)\)\s*$", title)
        job = listing(source, key.group(1), title[:loc.start()] if loc else title, source,
                      item.findtext("description", ""), loc.group(1) if loc else "Not specified", url, now)
        if re.search(r"\bintern(?:ship)?\b", title, re.I):
            job["employment_type"] = "Internship"
        job["source_evidence"]["published_at"] = item.findtext("pubDate")
        jobs.append(job)
    return jobs


def parse_kpmg(body, now):
    containers = body.get("items")
    if not isinstance(containers, list) or not containers:
        raise ValueError("Invalid KPMG feed")
    rows = containers[0].get("requisitionList")
    if not isinstance(rows, list):
        raise ValueError("Invalid KPMG requisitions")
    jobs = []
    for row in rows:
        key = str(row.get("Id", ""))
        if not key.isdigit() or not row.get("Title"):
            continue
        url = CAREER_SOURCES["KPMG"] + f"/job/{key}"
        description = "\n".join(str(row.get(k) or "") for k in ("ShortDescriptionStr", "ExternalQualificationsStr", "ExternalResponsibilitiesStr"))
        job = listing("KPMG", key, row["Title"], "KPMG", description,
                      row.get("PrimaryLocation") or "Not specified", url, now)
        if row.get("PostingEndDate"):
            job["deadline"] = date.fromisoformat(row["PostingEndDate"][:10])
        job["source_evidence"].update(published_at=row.get("PostedDate"), description_scope="Public requisition summary; verify full qualifications on KPMG.")
        jobs.append(job)
    return jobs


def parse_pwc(body, now):
    rows = body.get("jobPostings")
    if not isinstance(rows, list):
        raise ValueError("Invalid PwC jobs response")
    jobs = []
    for row in rows:
        path = row.get("externalPath", "")
        if not path.startswith("/job/"):
            continue
        key = path.rsplit("/", 1)[-1]
        job = listing("PwC", key, row.get("title", ""), "PwC", row.get("title", ""),
                      row.get("locationsText") or "Not specified", CAREER_SOURCES["PwC"] + path, now)
        if re.search(r"\bintern(?:ship)?\b", row.get("title", ""), re.I):
            job["employment_type"] = "Internship"
        job["source_evidence"]["description_scope"] = "Public listing summary; verify full qualifications on PwC."
        jobs.append(job)
    return jobs


def download_career_source(source, now):
    with httpx.Client(timeout=20, follow_redirects=True, headers=HEADERS) as client:
        if source == "Internshala":
            jobs = []
            for url in (CAREER_SOURCES[source], "https://internshala.com/jobs/computer-science-jobs/"):
                response = client.get(url)
                response.raise_for_status()
                jobs.extend(parse_internshala(response.text, now))
        elif source in ("Deloitte", "EY"):
            host = "https://southasiacareers.deloitte.com" if source == "Deloitte" else "https://careers.ey.com"
            jobs = []
            for keyword in ("intern", "trainee", "graduate"):
                response = client.get(host + "/services/rss/job/", params={"locale": "en_US", "keywords": keyword})
                response.raise_for_status()
                jobs.extend(parse_rss(source, response.text, now))
        elif source == "KPMG":
            jobs = []
            for keyword in ("intern", "trainee", "graduate"):
                finder = f"findReqs;siteNumber=CX_3,keyword={keyword},limit=100,offset=0"
                response = client.get("https://ejgk.fa.em2.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions",
                                      params={"onlyData": "true", "expand": "requisitionList", "finder": finder})
                response.raise_for_status()
                jobs.extend(parse_kpmg(response.json(), now))
        elif source == "PwC":
            # Public search API. A 403/429 is reported; no bypass or automatic immediate retry.
            jobs = []
            for keyword in ("intern", "graduate", "trainee"):
                response = client.post("https://pwc.wd3.myworkdayjobs.com/wday/cxs/pwc/Global_Experienced_Careers/jobs",
                                       json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": keyword})
                response.raise_for_status()
                jobs.extend(parse_pwc(response.json(), now))
        else:
            raise ValueError("Unknown career source")
    return list({job["external_id"]: job for job in jobs}.values())
