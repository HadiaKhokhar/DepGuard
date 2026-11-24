"""Importing the models here lets Alembic discover every table."""
from app.models.tables import (  # noqa: F401
    Dependency, DependencyEdge, Finding, Repository, Scan, ScanReport, Vulnerability,
)
