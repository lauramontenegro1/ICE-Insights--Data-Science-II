"""
Profile API: the backend of the employee profile form.

    cd backend
    pip install -r requirements.txt
    uvicorn main:app --reload

Interactive docs: http://127.0.0.1:8000/docs

Endpoints
    GET  /api/health                  is the backend up?
    POST /api/profiles                save a submitted profile; returns its ID and timestamp
    GET  /api/profiles                timestamp record of every submission, oldest first
    GET  /api/profiles/{profileId}    one saved profile

If the PROFILE_API_KEY environment variable is set, the /api/profiles endpoints need
an X-API-Key header with that value.
"""

import os
import secrets
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Response, status

import storage
from schemas import Health, ProfileIn, Submission

app = FastAPI(
    title="ICE Insights profile API",
    version="1.0.0",
    description="Stores employee profiles from the profile form and the time each was submitted.",
)


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    expected = os.environ.get("PROFILE_API_KEY")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or wrong X-API-Key header.")


@app.get("/api/health", response_model=Health, tags=["health"])
def health() -> Health:
    return Health()


@app.post(
    "/api/profiles",
    response_model=Submission,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
    tags=["profiles"],
    summary="Save a submitted profile",
)
def create_profile(profile: ProfileIn, response: Response) -> Submission:
    """Saves the profile under the next free ID (CV01, CV02, ...) and records when it was submitted."""
    try:
        saved = storage.save_profile(profile.to_record())
    except OSError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, f"The profile could not be stored: {error}")
    response.headers["Location"] = f"/api/profiles/{saved['profileId']}"
    return Submission(**saved)


@app.get(
    "/api/profiles",
    response_model=List[Submission],
    dependencies=[Depends(require_api_key)],
    tags=["profiles"],
    summary="List submissions with their timestamps",
)
def list_profiles() -> List[Submission]:
    """One record per submitted profile, oldest first: its ID and the date and time it was submitted."""
    return [Submission(**row) for row in storage.list_submissions()]


@app.get(
    "/api/profiles/{profile_id}",
    dependencies=[Depends(require_api_key)],
    tags=["profiles"],
    summary="Get one saved profile",
)
def get_profile(profile_id: str = Path(pattern=storage.PROFILE_ID_PATTERN, examples=["CV01"])) -> dict:
    profile = storage.get_profile(profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No profile with ID {profile_id}.")
    return profile
