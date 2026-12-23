"""Small display-formatting helpers shared across tools and CI scripts."""

import io
import sys
from typing import Any


def use_utf8_output() -> None:
    """Make stdout and stderr UTF-8, for commands that print non-ASCII text.

    On Windows, output that is captured or redirected uses the system code page
    by default, and printing a character it lacks (an arrow, Vietnamese text)
    raises ``UnicodeEncodeError``. Call it first in a command's ``main``.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            # Changing only the encoding would also reset ``errors`` to "strict".
            stream.reconfigure(encoding="utf-8", errors=stream.errors)


def display_value(value: Any) -> Any:
    """Coerce an enum-like value to its plain scalar.

    Several domain fields (e.g. ``SmellInstance.smell_type``) are annotated
    ``str`` but actually hold enum members, so ``str(member)`` would
    otherwise leak as ``"SmellType.DEPENDENCY_CYCLE"`` in rendered markdown
    or any JSON serialisation.

    Args:
        value: A value that may be an enum member or already a plain scalar.

    Returns:
        ``value.value`` if *value* has a ``.value`` attribute (enum member),
        otherwise *value* unchanged.
    """
    return value.value if hasattr(value, "value") else value
