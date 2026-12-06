"""Check the architecture of a temporary layered Python project."""

from pathlib import Path
from tempfile import TemporaryDirectory

from arcade_agent.tools.guard import (
    check_architecture,
    init_spec,
    preview_impact,
    propose_placement,
)

SOURCES = {
    "domain/book.py": "class Book:\n    title = 'A sample book'\n",
    "repository/books.py": (
        "from domain.book import Book\n\n"
        "def load_books():\n"
        "    return [Book()]\n"
    ),
    "service/catalog.py": (
        "from repository.books import load_books\n\n"
        "def list_books():\n"
        "    return load_books()\n"
    ),
    "api/catalog.py": (
        "from service.catalog import list_books\n\n"
        "def get_books():\n"
        "    return list_books()\n"
    ),
}


def main() -> int:
    """Set up a layered spec, preview imports, and check the finished scaffold."""
    with TemporaryDirectory(prefix="arcade-guard-") as source_path:
        spec = init_spec(source_path, template="layered")
        print(f"Created {Path(spec['spec_path']).name} ({spec['template']} template)")

        placement = propose_placement("an API endpoint that lists books", source_path=source_path)
        print(f"Suggested component: {placement['suggested_component']}")
        print(f"Path convention: {placement['path_convention']}")

        for target in ("service", "repository"):
            preview = preview_impact("presentation", target, source_path=source_path)
            status = "allowed" if preview["allowed"] else "forbidden"
            print(f"Preview presentation -> {target}: {status}")
            for problem in preview["problems"]:
                print(f"  {problem['message']}")

        for relative_path, source in SOURCES.items():
            path = Path(source_path) / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")

        result = check_architecture(source_path, language="python", use_cache=False)
        print(f"Architecture check: {result['verdict']}")
        for edge in result["component_edges"]:
            print(f"  {edge['from']} -> {edge['to']}")
        for violation in result["violations"]:
            print(f"  {violation['message']}")
        return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
