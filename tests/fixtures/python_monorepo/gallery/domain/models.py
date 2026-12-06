"""Domain models used by the gallery."""

from dataclasses import dataclass


@dataclass
class Exhibit:
    title: str


@dataclass
class Curator:
    name: str
