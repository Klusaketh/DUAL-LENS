"""All routes of version 1 of the API."""

from fastapi import APIRouter

from app.api.v1 import (
    audit, evaluations, hackathons, reports, reviews, rubrics, security, studies, submissions, system, users, workspaces,
)

api_router = APIRouter()
for module in (system, users, workspaces, hackathons, rubrics, submissions, evaluations, reviews, reports, audit,
               security, studies):
    api_router.include_router(module.router)
