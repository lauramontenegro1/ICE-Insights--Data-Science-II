import csv
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402
import storage  # noqa: E402

REFERENCE = storage.REPO_ROOT / "datasets" / "profiles" / "profile_SYN001.json"


@pytest.fixture
def profiles_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "PROFILES_DIR", tmp_path)
    monkeypatch.delenv("PROFILE_API_KEY", raising=False)
    return tmp_path


@pytest.fixture
def client(profiles_dir):
    return TestClient(main.app)


def form_profile(**changes):
    """A profile as the form sends it: profileId empty, no submittedAt."""
    profile = {
        "profileId": "",
        "consent": True,
        "hrView": False,
        "cvName": "",
        "skipCv": True,
        "area": "IT",
        "occupationId": "2512.4",
        "occupation": "Software developer",
        "occupationOther": "",
        "tasks": [{"id": "1", "text": "Write code."}],
        "jobTitle": "Backend Developer",
        "seniority": "Mid-level",
        "totalYears": "5",
        "occupationYears": "3",
        "qualification": "Master's degree",
        "study": "Computer Science",
        "certifications": "None",
        "languages": [{"language": "English", "other": "", "level": "C1", "preferred": True, "fromCv": False}],
        "department": "",
        "skills": [{"label": "Python", "origin": "custom"}],
        "skillsChecked": False,
        "targetOccupations": [{"label": "Data engineer", "custom": False}],
        "ratings": {"Python": 4, "AI literacy": 2},
        "topSkills": ["Python"],
        "aiFamiliarity": "Somewhat familiar",
        "aiInterest": "Yes",
        "aiRoles": ["ai-product-owner"],
        "aiRoleOther": "",
        "generalInterests": ["Security"],
        "generalInterestOther": "",
    }
    profile.update(changes)
    return profile


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_create_assigns_id_and_timestamp(client, profiles_dir):
    response = client.post("/api/profiles", json=form_profile(profileId="IGNORED", submittedAt="1999-01-01T00:00:00Z"))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["profileId"] == "CV01"
    assert response.headers["location"] == "/api/profiles/CV01"
    assert body["submittedAt"].endswith("Z") and body["submittedAt"] != "1999-01-01T00:00:00Z"
    assert body["submittedDate"] and body["submittedTime"] and body["timeZone"].startswith("UTC")

    saved = json.loads((profiles_dir / "profile_CV01.json").read_text(encoding="utf-8"))
    assert saved["profileId"] == "CV01" and saved["submittedAt"] == body["submittedAt"]
    assert saved["jobTitle"] == "Backend Developer" and saved["ratings"] == {"Python": 4, "AI literacy": 2}
    # Same fields in the same order as the existing profile files
    assert list(saved) == list(json.loads(REFERENCE.read_text(encoding="utf-8")))


def test_ids_continue_after_existing_files(client, profiles_dir):
    (profiles_dir / "profile_CV07.json").write_text("{}", encoding="utf-8")
    (profiles_dir / "profile_SYN001.json").write_text("{}", encoding="utf-8")
    ids = [client.post("/api/profiles", json=form_profile()).json()["profileId"] for _ in range(2)]
    assert ids == ["CV08", "CV09"]


def test_list_returns_timestamps_oldest_first_and_writes_csv(client, profiles_dir):
    (profiles_dir / "profile_OLD.json").write_text(
        json.dumps({"profileId": "OLD", "submittedAt": "2026-01-01T08:00:00.000Z"}), encoding="utf-8"
    )
    (profiles_dir / "profile_NOTIME.json").write_text("{}", encoding="utf-8")
    first = client.post("/api/profiles", json=form_profile()).json()
    second = client.post("/api/profiles", json=form_profile()).json()

    rows = client.get("/api/profiles").json()
    assert [r["profileId"] for r in rows] == ["OLD", "CV01", "CV02", "NOTIME"]
    assert rows[1] == first and rows[2] == second
    assert rows[0]["submittedAt"] == "2026-01-01T08:00:00.000Z" and rows[0]["submittedDate"]
    assert rows[3]["submittedAt"] == "" and rows[3]["submittedDate"] == ""

    with open(profiles_dir / "submissions.csv", encoding="utf-8-sig", newline="") as f:
        assert [r["profileId"] for r in csv.DictReader(f)] == ["OLD", "CV01", "CV02", "NOTIME"]


def test_get_profile(client):
    client.post("/api/profiles", json=form_profile())
    response = client.get("/api/profiles/CV01")
    assert response.status_code == 200 and response.json()["jobTitle"] == "Backend Developer"
    assert client.get("/api/profiles/CV99").status_code == 404
    assert client.get("/api/profiles/..%2Fsecret").status_code in (404, 422)


@pytest.mark.parametrize(
    "changes",
    [
        {"consent": False},
        {"ratings": {"Python": 5}},
        {"skills": [{"label": "Python", "origin": "unknown"}]},
        {"unexpectedField": "x"},
        {"jobTitle": "x" * 301},
    ],
)
def test_invalid_profiles_are_refused(client, profiles_dir, changes):
    assert client.post("/api/profiles", json=form_profile(**changes)).status_code == 422
    assert not list(profiles_dir.glob("profile_*.json"))


def test_api_key(client, monkeypatch):
    monkeypatch.setenv("PROFILE_API_KEY", "secret")
    assert client.get("/api/profiles").status_code == 401
    assert client.get("/api/profiles", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/profiles", headers={"X-API-Key": "secret"}).status_code == 200
    assert client.get("/api/health").status_code == 200
