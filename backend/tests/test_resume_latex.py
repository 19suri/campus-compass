from io import BytesIO
from zipfile import ZipFile

import httpx

from app.resume_latex import escape_latex, resume_latex
from test_personal_workspace import profile, prefs


def test_latex_treats_commands_special_characters_and_unicode_as_text():
    value = r"\input{secret} 90% A&B C# x_y $ ~ ^^" + " caf\u00e9"
    output = resume_latex({"name": value, "skills": ["C++", "Python"], "cgpa": 0})
    assert r"\input{secret}" not in output
    assert r"\textbackslash{}input\{secret\}" in output
    assert r"90\% A\&B C\# x\_y \$ \textasciitilde{} \textasciicircum{}\textasciicircum{}" in output
    assert "caf\u00e9" in output
    assert "CGPA: 0/10" in output
    assert "None" not in output
    assert output.count(r"\begin{document}") == 1
    assert output.count(r"\end{document}") == 1
    assert escape_latex("a\x00b") == "ab"


def test_master_latex_and_overleaf_zip_do_not_change_saved_master(client):
    profile(client, cgpa=8.2, graduation_year=2027, college="A&B Institute")
    before = client.get("/api/resume").json()
    response = client.get("/api/resume/latex")
    assert response.status_code == 200
    assert 'filename="master-resume.tex"' in response.headers["content-disposition"]
    assert r"A\&B Institute" in response.text
    assert "CGPA: 8.2/10" in response.text
    assert "2027" in response.text
    assert "Pottery" in response.text
    zip_response = client.get("/api/resume/latex?format=zip")
    assert zip_response.headers["cache-control"] == "no-store"
    with ZipFile(BytesIO(zip_response.content)) as archive:
        assert archive.namelist() == ["main.tex", "HOW_TO_USE.txt"]
        assert archive.read("main.tex").decode() == response.text
        assert "XeLaTeX" in archive.read("HOW_TO_USE.txt").decode()
    draft = {**before, "name": "Unsaved draft"}
    assert "Unsaved draft" in client.post("/api/resume/latex", json=draft).text
    assert client.get("/api/resume").json() == before
    assert client.get("/api/resume/latex?format=pdf").status_code == 422


def test_tailored_latex_uses_frozen_selection_not_full_or_current_master(client):
    profile(client)
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    item = client.get("/api/submissions").json()[0]
    url = f"/api/submissions/{item['id']}/resume?format=tex"
    before = client.get(url)
    assert before.status_code == 200
    assert "React" in before.text
    assert "Pottery" not in before.text
    assert "Ceramics" not in before.text
    assert "alex@example.com" in before.text
    profile(client, name="Changed master", skills=["Completely different"])
    assert client.get(url).text == before.text
    with ZipFile(BytesIO(client.get(url.replace("format=tex", "format=zip")).content)) as archive:
        assert archive.read("main.tex").decode() == before.text
    assert client.get("/api/submissions/999/resume?format=tex").status_code == 404


def test_live_batch_sends_prepared_latex_once_and_requires_receipt(client, monkeypatch):
    profile(client)
    prefs(client, connector_url="https://connector.example/apply")
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    sent = []
    def connector(url, **kwargs):
        payload = kwargs["json"]
        assert "source_resume" not in payload
        assert payload["latex_compiler"] == "xelatex"
        assert "Pottery" not in payload["tailored_latex"]
        assert payload["tailored_latex"] == resume_latex(payload["resume"])
        sent.append(kwargs)
        return httpx.Response(200, json={"submitted": True, "reference": "ATS-LATEX-1"}, request=httpx.Request("POST", url))
    monkeypatch.setattr("app.autopilot.httpx.post", connector)
    # Batch live mode must also process existing prepared drafts, not only new jobs.
    result = client.post("/api/autopilot/run", json={"mode": "live"})
    assert result.json()["outcomes"]["submitted"] == 1
    assert len(sent) == 1
    assert client.post("/api/autopilot/run", json={"mode": "live"}).json()["created"] == 0
    assert len(sent) == 1
    assert client.get("/api/submissions").json()[0]["status"] == "submitted"


def test_failed_tailoring_cannot_export_unfiltered_snapshot(client, monkeypatch):
    profile(client)
    prefs(client, ai_provider="compatible", ai_model="offline-model")
    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr("app.tailoring.httpx.post", offline)
    client.post("/api/autopilot/run", json={"mode": "prepare", "job_id": 1})
    item = client.get("/api/submissions").json()[0]
    assert item["status"] == "tailoring_failed"
    assert client.get(f"/api/submissions/{item['id']}/resume?format=tex").status_code == 422
