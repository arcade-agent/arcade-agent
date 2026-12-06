"""Build exhibit records."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..domain.models import Exhibit

if TYPE_CHECKING:
    from ..domain.models import Curator


def make_exhibit(title: str, curator: Curator) -> Exhibit:
    return Exhibit(_normalize(title or curator.name))


def _normalize(title: str) -> str:
    return title.strip()
