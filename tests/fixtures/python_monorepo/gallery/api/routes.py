"""Render an exhibit preview."""

from __future__ import annotations

from ..domain.models import Curator, Exhibit
from ..service.catalog import make_exhibit


def preview(exhibit: Exhibit) -> str:
    return _headline(exhibit.title)


def _headline(title: str) -> str:
    return f"Exhibit: {title}"


def render(title: str, curator: Curator) -> str:
    return preview(make_exhibit(title, curator))
