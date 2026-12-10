"""Tests for the Go parser."""

from pathlib import Path

import pytest

go = pytest.importorskip("tree_sitter_go")
from arcade_agent.parsers.go import GoParser  # noqa: E402
from arcade_agent.tools.parse import parse  # noqa: E402

GO_FIXTURE_DIR = Path(__file__).parent.parent / "fixtures" / "go_project"


def _project(tmp_path):
    (tmp_path / "store").mkdir()
    (tmp_path / "auth").mkdir()
    (tmp_path / "store" / "db.go").write_text(
        "package store\n"
        "type DB struct { Host string }\n"
        "func Open() *DB { return &DB{} }\n"
    )
    (tmp_path / "auth" / "auth.go").write_text(
        "package auth\n"
        'import "example.com/app/store"\n'
        "type User struct { ID int }\n"
        "func Login(s *store.DB) *User { return New(1) }\n"
        "func New(id int) *User { return &User{ID: id} }\n"
    )
    return list(tmp_path.rglob("*.go"))


def test_go_parser_properties():
    parser = GoParser()
    assert parser.language == "go"
    assert ".go" in parser.file_extensions


def test_go_parser_entities(tmp_path):
    parser = GoParser()
    graph = parser.parse(_project(tmp_path), tmp_path)
    names = {e.name for e in graph.entities.values()}
    assert {"DB", "Open", "User", "Login", "New"} <= names
    kinds = {e.name: e.kind for e in graph.entities.values()}
    assert kinds["DB"] == "struct"
    assert kinds["Login"] == "function"


def test_go_parser_packages_are_directories(tmp_path):
    parser = GoParser()
    graph = parser.parse(_project(tmp_path), tmp_path)
    assert "store" in graph.packages
    assert "auth" in graph.packages


def test_go_parser_cross_and_intra_package_edges(tmp_path):
    parser = GoParser()
    graph = parser.parse(_project(tmp_path), tmp_path)
    rels = {(e.source.split(".")[-1], e.target.split(".")[-1]) for e in graph.edges}
    assert ("Login", "DB") in rels   # cross-package via qualified type *store.DB
    assert ("Login", "New") in rels  # intra-package call


def test_go_fixture_packages_entities_and_receivers():
    graph = parse(str(GO_FIXTURE_DIR), language="go", use_cache=False, exclude_tests=True)

    assert sorted(graph.packages) == ["cmd.app", "internal.service", "pkg.model"]

    expected_kinds = {
        "pkg.model.AuditMeta": "struct",
        "pkg.model.Identifiable": "interface",
        "pkg.model.User": "struct",
        "pkg.model.NewUser": "function",
        "pkg.model.User.DisplayName": "method",
        "pkg.model.User.Rename": "method",
        "internal.service.UserStore": "interface",
        "internal.service.InMemoryStore": "struct",
        "internal.service.InMemoryStore.Get": "method",
        "internal.service.InMemoryStore.Save": "method",
        "internal.service.UserService": "struct",
        "internal.service.NewUserService": "function",
        "internal.service.UserService.Register": "method",
        "cmd.app.Run": "function",
        "cmd.app.main": "function",
    }
    for fqn, kind in expected_kinds.items():
        assert fqn in graph.entities
        assert graph.entities[fqn].kind == kind

    # Both value-receiver and pointer-receiver methods attach to the same owner struct.
    assert graph.entities["pkg.model.User.DisplayName"].properties["owner"] == "pkg.model.User"
    assert graph.entities["pkg.model.User.Rename"].properties["owner"] == "pkg.model.User"


def test_go_fixture_cross_package_imports_and_edges():
    graph = parse(str(GO_FIXTURE_DIR), language="go", use_cache=False, exclude_tests=True)

    assert graph.entities["internal.service.UserService"].imports == [
        "example.com/go_project/pkg/model",
    ]
    assert set(graph.entities["cmd.app.Run"].imports) == {
        "example.com/go_project/internal/service",
        "example.com/go_project/pkg/model",
    }

    edges = {(e.source, e.target, e.relation) for e in graph.edges}
    assert ("cmd.app.Run", "internal.service.NewUserService", "uses") in edges
    assert ("cmd.app.Run", "internal.service.InMemoryStore", "uses") in edges
    assert ("cmd.app.Run", "pkg.model.User", "uses") in edges
    assert ("internal.service.UserService.Register", "pkg.model.NewUser", "uses") in edges
    assert ("internal.service.UserService.Register", "pkg.model.User", "uses") in edges
    assert ("internal.service.UserStore", "pkg.model.User", "uses") in edges
    assert ("pkg.model.User", "pkg.model.AuditMeta", "uses") in edges


def test_go_fixture_excludes_test_files_without_dropping_package():
    graph = parse(str(GO_FIXTURE_DIR), language="go", use_cache=False, exclude_tests=True)

    assert "pkg.model" in graph.packages
    assert "pkg.model.User" in graph.entities

    entity_names = {e.name for e in graph.entities.values()}
    file_paths = {e.file_path for e in graph.entities.values()}
    assert not any(fp.endswith("_test.go") for fp in file_paths)
    assert {"TestUserFixture", "helperForUserTests", "TestUserRename"}.isdisjoint(entity_names)
