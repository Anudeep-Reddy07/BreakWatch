import re

from pydantic import BaseModel, Field, HttpUrl, field_validator


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


class PreviewRequest(BaseModel):
    repo: str = Field(pattern=r"^[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+$", examples=["rany2/edge-tts"])

    @field_validator("repo")
    @classmethod
    def validate_repo(cls, repo: str) -> str:
        if repo.split("/")[1] in {".", ".."}:
            raise ValueError("Invalid repository name")
        return repo.lower()


class PingRequest(BaseModel):
    url: HttpUrl = Field(examples=["https://example.com"])


class PackageCreate(PreviewRequest):
    name: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")
    canary_url: HttpUrl | None = None


class ManifestRequest(BaseModel):
    content: str = Field(examples=["edge-tts==7.0.0\nhttpx>=0.28"])
