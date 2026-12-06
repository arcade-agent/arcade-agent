"""Parse a temporary directory containing Java and Python source files."""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from arcade_agent.tools.parse import parse


def main() -> None:
    """Auto-detect both languages and summarize the merged dependency graph."""
    with TemporaryDirectory(prefix="arcade-polyglot-") as source_path:
        root = Path(source_path)
        (root / "Catalog.java").write_text(
            "package demo;\npublic class Catalog {}\n",
            encoding="utf-8",
        )
        (root / "catalog.py").write_text(
            "def title():\n"
            "    return 'A sample book'\n\n"
            "def display_title():\n"
            "    return title().upper()\n",
            encoding="utf-8",
        )

        graph = parse(source_path, language="multi", use_cache=False)
        counts = Counter(entity.language for entity in graph.entities.values())
        print(f"Total entities: {graph.num_entities}")
        print(f"Dependency edges: {graph.num_edges}")
        for language, count in sorted(counts.items()):
            print(f"  {language}: {count}")


if __name__ == "__main__":
    main()
