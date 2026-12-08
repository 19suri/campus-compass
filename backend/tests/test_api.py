def test_sample_jobs_are_labelled_fictional(client):
    response = client.get("/api/jobs", params={"include_demo": True, "audience": "all"})

    assert response.status_code == 200
    jobs = response.json()
    assert len(jobs) == 10
    assert all(job["is_fictional"] for job in jobs)
    assert all(job["source"] == "Fictional sample listing" for job in jobs)
    assert all(job["description"].startswith("[FICTIONAL SAMPLE") for job in jobs)


def test_profile_is_editable_and_persistent_for_requests(client):
    profile = {
        "degree": "Bachelor of Science",
        "field_of_study": "Computer Science",
        "graduation_year": 2027,
        "skills": [" Python ", "React"],
        "experience": "Campus coding club project",
        "preferred_roles": ["Software intern"],
        "locations": ["Boston, MA"],
        "remote_preference": "hybrid",
        "weekly_availability_hours": 20,
        "work_authorization": None,
    }

    saved = client.put("/api/profile", json=profile)

    assert saved.status_code == 200
    assert saved.json()["skills"] == ["Python", "React"]
    assert client.get("/api/profile").json()["graduation_year"] == 2027


def test_job_search_and_filters(client):
    response = client.get("/api/jobs", params={"q": "data", "work_mode": "Remote", "include_demo": True, "audience": "all"})

    assert response.status_code == 200
    assert {job["external_id"] for job in response.json()} == {
        "fictional-002",
        "fictional-008",
    }


def test_save_job_and_track_status(client):
    created = client.post("/api/jobs/1/applications", json={"status": "saved", "notes": ""})

    assert created.status_code == 201
    application_id = created.json()["id"]
    updated = client.patch(
        f"/api/applications/{application_id}",
        json={"status": "interview", "notes": "Technical interview next week"},
    )

    assert updated.status_code == 200
    assert updated.json()["status"] == "interview"
    tracked = client.get("/api/applications", params={"status": "interview"})
    assert len(tracked.json()) == 1
    assert tracked.json()[0]["job"]["id"] == 1


def test_application_status_is_validated(client):
    response = client.post(
        "/api/jobs/1/applications",
        json={"status": "hired", "notes": ""},
    )

    assert response.status_code == 422
