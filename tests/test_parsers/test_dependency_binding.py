"""Which imports become dependencies, for every language.

Two rules hold across the parsers:

* a use counts wherever it is written, also in file-level code outside any
  function or class;
* an import binds to the file it names. One that resolves to nothing in the
  project (a library) never binds to a declaration that shares its last name.
"""

import time
from pathlib import Path

import pytest

from arcade_agent.tools.parse import parse

# Grammars from the optional "languages" extra, by the language that needs them.
_OPTIONAL_GRAMMARS = {
    "typescript": ("tree_sitter_typescript",),
    "go": ("tree_sitter_go",),
    "kotlin": ("tree_sitter_kotlin",),
    "rust": ("tree_sitter_rust",),
    "c": ("tree_sitter_c", "tree_sitter_cpp"),
    "multi": ("tree_sitter_kotlin",),
}

_PY_STORE = {"store/s.py": "class Store:\n    def all(self):\n        return 1\n"}
_TS_STORE = {"store/s.ts": "export class Store { all() { return 1; } }\n"}
_GO_STORE = {
    "go.mod": "module acme.io/shop\n",
    "store/s.go": "package store\ntype Store struct{}\nfunc New() *Store { return nil }\n",
}
_KT_STORE = {"store/S.kt": "package store\nopen class Store { fun get() = 1 }\n"}
_JAVA_REPO = {
    "store/Repo.java": "package store;\npublic class Repo {\n"
    "  public static int MAX = 1;\n  public static int load() { return 1; }\n"
    "  public static class Row {}\n}\n"
}
_RS_STORE = {
    "Cargo.toml": '[package]\nname = "x"\n',
    "src/lib.rs": "mod api;\nmod store;\n",
    "src/store/mod.rs": "pub const fn load() -> i32 { 1 }\n",
}

LINKED = {
    # --- file-level use -----------------------------------------------------
    "python-file-level": ("python", _PY_STORE | {
        "api/a.py": "from store.s import Store\nst = Store()\ndef h():\n    return 1\n"}),
    "python-main-guard": ("python", _PY_STORE | {
        "api/a.py": "from store.s import Store\ndef h():\n    return 1\n"
                    'if __name__ == "__main__":\n    Store()\n'}),
    "python-decorator": ("python", _PY_STORE | {
        "api/a.py": "from store.s import Store\n@Store\ndef h():\n    return 1\n"}),
    "python-module-alias-file-level": ("python", _PY_STORE | {
        "api/a.py": "import store.s as s\nst = s.Store()\ndef h():\n    return 1\n"}),
    "typescript-file-level": ("typescript", _TS_STORE | {
        "api/a.ts": "import { Store } from '../store/s';\nconst st = new Store();\n"
                    "export function h() { return 1; }\n"}),
    "typescript-export-decorator": ("typescript", _TS_STORE | {
        "api/a.ts": "import { Store } from '../store/s';\n"
                    "@Use(Store)\nexport class A { h() { return 1; } }\n"}),
    "typescript-object-literal": ("typescript", _TS_STORE | {
        "api/a.ts": "import { Store } from '../store/s';\n"
                    "export const svc = { h: () => new Store() };\n"
                    "export function k() { return 1; }\n"}),
    "typescript-side-effect-import": ("typescript", _TS_STORE | {
        "api/a.ts": "import '../store/s';\nexport function h() { return 1; }\n"}),
    "go-package-variable": ("go", _GO_STORE | {
        "api/a.go": 'package api\nimport "acme.io/shop/store"\n'
                    "var st = store.New()\nfunc H() int { return 1 }\n"}),
    "go-only-variables": ("go", _GO_STORE | {
        "api/a.go": 'package api\nimport "acme.io/shop/store"\nvar St = store.New()\n'}),
    "go-blank-import": ("go", _GO_STORE | {
        "api/a.go": 'package api\nimport _ "acme.io/shop/store"\nfunc H() int { return 1 }\n'}),
    "kotlin-only-properties": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport store.Store\nval st = Store()\n"}),
    "rust-static": ("rust", _RS_STORE | {
        "src/api/mod.rs": "use crate::store::load;\nstatic S: i32 = load();\n"
                          "pub fn h() -> i32 { 1 }\n"}),
    # --- imports that name their target in another form ---------------------
    "python-dotted-module": ("python", _PY_STORE | {
        "api/a.py": "import store.s\ndef h():\n    return store.s.Store()\n"}),
    "python-submodule": ("python", _PY_STORE | {
        "api/a.py": "from store import s\ndef h():\n    return s.Store()\n"}),
    "python-star-import": ("python", _PY_STORE | {
        "api/a.py": "from store.s import *\ndef h():\n    return Store()\n"}),
    "python-src-layout": ("python", {
        "src/app/store/s.py": "class Store:\n    pass\n",
        "src/app/api/a.py": "import app.store.s as s\ndef h():\n    return s.Store()\n"}),
    "python-submodule-of-package": ("python", _PY_STORE | {
        "api/a.py": "import store\ndef h():\n    return store.s.Store()\n"}),
    "go-package-named-unlike-its-folder": ("go", {
        "go.mod": "module acme.io/shop\n",
        "store/s.go": "package db\nfunc New() int { return 1 }\n",
        "api/a.go": 'package api\nimport "acme.io/shop/store"\n'
                    "func H() int { return db.New() }\n"}),
    "kotlin-nested-type": ("kotlin", {
        "store/S.kt": "package store\nclass Order { enum class Status { NEW } }\n",
        "api/A.kt": "package api\nimport store.Order.Status\nfun h() = Status.NEW\n"}),
    "kotlin-companion-member": ("kotlin", {
        "store/S.kt": "package store\nclass Order {\n    companion object {\n"
                      "        fun of() = 1\n    }\n}\n",
        "api/A.kt": "package api\nimport store.Order.Companion.of\nfun h() = of()\n"}),
    "kotlin-top-level-property": ("kotlin", {
        "store/S.kt": "package store\nval LIMIT = 3\nfun load() = 1\n",
        "api/A.kt": "package api\nimport store.LIMIT\nfun h() = LIMIT\n"}),
    "kotlin-wildcard": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport store.*\nfun h() = Store()\n"}),
    "kotlin-wildcard-superclass": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport store.*\nclass A : Store()\n"}),
    "java-static-method": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport static store.Repo.load;\n"
                      "class A { int a = load(); }\n"}),
    "java-static-field": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport static store.Repo.MAX;\nclass A { int a = MAX; }\n"}),
    "java-nested-type": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport store.Repo.Row;\nclass A { Row r; }\n"}),
    "java-wildcard": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport store.*;\nclass A { Repo r; }\n"}),
    "java-wildcard-superclass": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport store.*;\nclass A extends Repo { }\n"}),
    "c-relative-include": ("c", {
        "store/s.h": "struct row { int x; };\n",
        "api/a.c": '#include "../store/s.h"\nstruct a { int x; };\n'}),
    "c-include-path": ("c", {
        "store/s.h": "struct row { int x; };\n",
        "api/a.c": '#include "s.h"\nstruct a { int x; };\n'}),
    "c-own-header-in-angle-brackets": ("c", {
        "store/include/shop/s.h": "struct row { int x; };\n",
        "api/a.c": "#include <shop/s.h>\nstruct a { int x; };\n"}),
    "c-include-inside-guard": ("c", {
        "store/s.h": "struct row { int x; };\n",
        "api/a.h": '#ifndef A_H\n#define A_H\n#include "../store/s.h"\n'
                   "struct a { int x; };\n#endif\n"}),
    "c-header-implemented-elsewhere": ("c", {
        "include/shop/s.h": "int load(void);\n",
        "store/s.c": "#include <shop/s.h>\nint load(void) { return 1; }\n",
        "api/a.c": "#include <shop/s.h>\nint a(void) { return load(); }\n"}),
    "c-header-outside-the-parsed-folder": ("c", {
        "store/s.c": "#include <shop/s.h>\nint load(void) { return 1; }\n",
        "api/a.c": "#include <shop/s.h>\nint a(void) { return load(); }\n"}),
    "python-file-level-in-init": ("python", _PY_STORE | {
        "api/__init__.py": "from store.s import Store\nROUTES = {'x': Store}\n"}),
    "python-value-of-init": ("python", {
        "store/__init__.py": "db = 1\n",
        "api/a.py": "from store import db\ndef h():\n    return db\n"}),
    "python-reexport-under-source-root": ("python", {
        "src/store/__init__.py": "from .s import Store as Main\n",
        "src/store/s.py": "class Store:\n    pass\n",
        "src/api/a.py": "from store import Main\ndef h():\n    return Main()\n"}),
    "python-member-of-package-with-variables": ("python", _PY_STORE | {
        "api/a.py": "from shop import db\ndef h():\n    return db.Store()\n",
        "shop/__init__.py": "",
        "shop/db/__init__.py": "from store.s import Store\nversion = 3\n"}),
    "python-star-through-init": ("python", _PY_STORE | {
        "store/__init__.py": "from .s import Store\n",
        "api/a.py": "from store import *\ndef h():\n    return Store()\n"}),
    "python-source-root-with-init": ("python", {
        "src/__init__.py": "", "src/store/__init__.py": "", "src/api/__init__.py": "",
        "src/store/s.py": "class Store:\n    pass\n",
        "src/api/a.py": "from store.s import Store\ndef h():\n    return Store()\n"}),
    "kotlin-alias-beside-wildcard": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport org.lib.Store as LibStore\nimport store.*\n"
                    "class A : Store()\n"}),
    "kotlin-function-with-alias-beside-wildcard": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport org.lib.Store as LibStore\nimport store.*\n"
                    "fun a() = Store()\n"}),
    "mixed-alias-beside-wildcard": ("multi", {
        "store/Store.java": "package store;\npublic class Store {}\n",
        "api/A.kt": "package api\nimport org.lib.Store as LibStore\nimport store.*\n"
                    "class A : Store()\n"}),
    "kotlin-property-through-wildcard": ("kotlin", {
        "store/S.kt": "package store\nval LIMIT = 2\nfun load() = 1\n",
        "api/A.kt": "package api\nimport store.*\nfun a() = LIMIT\n"}),
    "go-variable-of-another-package": ("go", _GO_STORE | {
        "store/errors.go": "package store\nvar ErrNotFound = 1\n",
        "api/a.go": "package api\nimport \"acme.io/shop/store\"\n"
                    "func A(e int) bool { return e == store.ErrNotFound }\n"}),
    "go-constant-in-a-group": ("go", {
        "go.mod": "module acme.io/shop\n",
        "store/c.go": "package store\nconst (\n\tMin = 1\n\tMax = 2\n)\n",
        "api/a.go": "package api\nimport \"acme.io/shop/store\"\nvar W = store.Max\n"}),
    "go-dot-import": ("go", _GO_STORE | {
        "api/a.go": "package api\nimport . \"acme.io/shop/store\"\n"
                    "func A() { New() }\n"}),
    "go-module-line-in-parentheses": ("go", _GO_STORE | {
        "go.mod": "module (\n\tacme.io/shop\n)\n",
        "api/a.go": "package api\nimport \"acme.io/shop/store\"\n"
                    "func A() { store.New() }\n"}),
    "go-unrelated-nested-module": ("go", {
        "store/s.go": _GO_STORE["store/s.go"],
        "tools/go.mod": "module acme.io/tools\n",
        "tools/t.go": "package tools\nfunc T() {}\n",
        "api/a.go": "package api\nimport \"acme.io/shop/store\"\n"
                    "func A() { store.New() }\n"}),
    "rust-constant-of-another-module": ("rust", _RS_STORE | {
        "src/store/mod.rs": "pub const MAX: i32 = 3;\npub fn load() -> i32 { 1 }\n",
        "src/api/mod.rs": "use crate::store::MAX;\npub fn a() -> i32 { MAX }\n"}),
    "c-variable-defined-elsewhere": ("c", {
        "store/s.c": "#include <shop/s.h>\nint limit = 3;\n",
        "api/a.c": "#include <shop/s.h>\nint a(void) { return limit; }\n"}),
    "cpp-class-implemented-elsewhere": ("c", {
        "store/s.cpp": "#include <shop/s.hpp>\nnamespace shop {\n"
                       "int Repo::load() { return 1; }\n}\n",
        "api/a.cpp": "#include <shop/s.hpp>\nint a() { shop::Repo r; return r.load(); }\n"}),
    "cpp-base-through-umbrella-header": ("c", {
        "store/b.h": "class Base { public: int x; };\n",
        "all.h": '#include "store/b.h"\n',
        "api/a.cpp": '#include "all.h"\nclass A : public Base { };\n'}),
    "cpp-base-through-include": ("c", {
        "store/b.hpp": "class Base { };\n",
        "api/a.cpp": '#include "../store/b.hpp"\nclass A : public Base { };\n'}),
}

NOT_LINKED = {
    # --- imported, never used -----------------------------------------------
    "python-unused": ("python", _PY_STORE | {
        "api/a.py": "from store.s import Store\ndef h():\n    return 1\n"}),
    "typescript-unused": ("typescript", _TS_STORE | {
        "api/a.ts": "import { Store } from '../store/s';\nexport function h() { return 1; }\n"}),
    "typescript-unused-require": ("typescript", _TS_STORE | {
        "api/a.js": "const { Store } = require('../store/s');\nfunction h() { return 1; }\n"}),
    "java-wildcard-unused": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport store.*;\nclass A { }\n"}),
    # --- a library that shares a name with something in the project ---------
    "python-library-module": ("python", {
        "app/__init__.py": "", "app/store/__init__.py": "", "app/api/__init__.py": "",
        "app/store/redis.py": "class Redis:\n    pass\n",
        "app/api/a.py": "from redis import Redis\ndef h():\n    return Redis()\n"}),
    "python-library-module-attribute": ("python", {
        "app/__init__.py": "", "app/store/__init__.py": "", "app/api/__init__.py": "",
        "app/store/redis.py": "class Redis:\n    pass\n",
        "app/api/a.py": "import redis\ndef h():\n    return redis.Redis()\n"}),
    "python-standard-library": ("python", {
        "store/logging.py": "def info():\n    pass\n",
        "api/a.py": "import logging\ndef h():\n    return logging.info()\n"}),
    "go-library-package": ("go", _GO_STORE | {
        "api/a.go": 'package api\nimport "github.com/x/store"\nfunc H() { store.New() }\n'}),
    "kotlin-library-function": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport io.ktor.server.routing.get\nfun h() = get()\n"}),
    "kotlin-library-superclass": ("kotlin", _KT_STORE | {
        "api/A.kt": "package api\nimport org.lib.Store\nclass A : Store()\n"}),
    "kotlin-implicit-superclass": ("kotlin", {
        "store/S.kt": "package store\nopen class Exception\n",
        "api/A.kt": "package api\nclass A : Exception()\n"}),
    "java-library-class": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport org.lib.Repo;\nclass A { Repo r; }\n"}),
    "java-library-superclass": ("java", _JAVA_REPO | {
        "api/A.java": "package api;\nimport org.lib.Repo;\nclass A extends Repo { }\n"}),
    "java-implicit-superclass": ("java", {
        "store/Exception.java": "package store;\npublic class Exception {}\n",
        "api/A.java": "package api;\nclass A extends Exception { }\n"}),
    "c-system-header": ("c", {
        "store/time.h": "struct time { int x; };\n",
        "api/a.c": "#include <time.h>\nint a(void) { return 1; }\n"}),
    "python-star-and-explicit-library-import": ("python", {
        "store/x.py": "def load():\n    return 1\n",
        "api/a.py": "from store.x import *\nfrom json import load\n"
                    "def h():\n    return load()\n"}),
    "python-star-and-own-variable": ("python", {
        "store/x.py": "def helper():\n    return 1\n",
        "api/a.py": "from store.x import *\nhelper = 3\ndef h():\n    return helper\n"}),
    "python-star-does-not-bring-dunder-names": ("python", {
        "store/x.py": "__all__ = ['f']\ndef f():\n    return 1\n",
        "api/a.py": "from store.x import *\ndef h():\n    return __all__\n"}),
    "python-star-of-empty-package": ("python", {
        "store/__init__.py": "", "store/x.py": "def load():\n    return 1\n",
        "api/a.py": "from store import *\ndef h(load):\n    return load\n"}),
    "python-standard-library-submodule": ("python", {
        "app/store/logging/__init__.py": "",
        "app/store/logging/config.py": "class Conf:\n    pass\n",
        "app/api/a.py": "import logging.config\ndef h():\n"
                        "    logging.config.dictConfig({})\n"}),
    "python-init-that-only-reexports": ("python", _PY_STORE | {
        "api/__init__.py": "from store.s import Store\n__all__ = ['Store']\n"
                           "__version__ = '1'\n"}),
    "kotlin-alias-of-a-library-function": ("kotlin", {
        "store/S.kt": "package store\nfun load() = 1\n",
        "api/A.kt": "package api\nimport org.lib.Loader as load\nimport store.*\n"
                    "fun a() = load()\n"}),
    "c-implementation-not-used": ("c", {
        "include/shop/s.h": "#define LIMIT 9\nint load(void);\n",
        "store/s.c": "#include <shop/s.h>\nint load(void) { return LIMIT; }\n",
        "api/a.c": "#include <shop/s.h>\n/* load() is not called */\n"
                   "int a(void) { return LIMIT; }\n"}),
    "c-second-implementation-of-a-header": ("c", {
        "store/s.c": "#include <shop/s.h>\nint load(void) { return 1; }\n",
        "api/s.c": "#include <shop/s.h>\nint load(void) { return 2; }\n"
                   "int twice(void) { return load() * 2; }\n"}),
    "c-static-function-of-the-same-name": ("c", {
        "store/s.c": "#include <shop/s.h>\nstatic int load(void) { return 1; }\n"
                     "int other(void) { return load(); }\n",
        "api/a.c": "#include <shop/s.h>\nint a(void) { return load(); }\n"}),
    "c-library-header": ("c", {
        "store/ssl.h": "struct ssl { int x; };\n",
        "api/a.c": "#include <openssl/ssl.h>\nstruct a { int x; };\n"}),
    "cpp-library-base": ("c", {
        "store/b.cpp": "class Base { };\n",
        "api/a.cpp": "#include <lib/base.h>\nclass A : public Base { };\n"}),
}


def _links(root: Path, language: str, files: dict[str, str]) -> set[tuple[str, str, str]]:
    """Edges that start in a file under ``api/`` and end in one under ``store/``."""
    for grammar in _OPTIONAL_GRAMMARS.get(language, ()):
        pytest.importorskip(grammar)
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    graph = parse(str(root), language=language, use_cache=False)

    def under(fqn: str, folder: str) -> bool:
        return folder in Path(graph.entities[fqn].file_path).parts[:-1]

    return {
        (edge.source, edge.target, edge.relation)
        for edge in graph.edges
        if under(edge.source, "api") and under(edge.target, "store")
    }


@pytest.mark.parametrize("case", LINKED)
def test_use_becomes_a_dependency(case: str, tmp_path: Path) -> None:
    language, files = LINKED[case]
    assert _links(tmp_path, language, files)


@pytest.mark.parametrize("case", NOT_LINKED)
def test_no_dependency_is_invented(case: str, tmp_path: Path) -> None:
    language, files = NOT_LINKED[case]
    assert _links(tmp_path, language, files) == set()


@pytest.mark.parametrize("language", ["kotlin", "multi"])
def test_renamed_import_does_not_bind_the_original_name(language: str, tmp_path: Path) -> None:
    links = _links(tmp_path, language, {
        "store/S.kt": "package store\nopen class Store\n",
        "store/J.java": "package store;\npublic class J {}\n",
        "api/A.kt": "package api\nimport org.lib.Store\nimport store.Store as DbStore\n"
                    "class W : Store()\n",
    })
    assert links == {("api.W", "store.Store", "import")}


def test_member_use_keeps_the_edge_to_the_class(tmp_path: Path) -> None:
    links = _links(tmp_path, "python", {
        "store/s.py": "class Repo:\n    @classmethod\n    def create(cls):\n        return cls()\n",
        "api/a.py": "from store.s import Repo\ndef h():\n    return Repo.create()\n",
    })
    assert links == {("api.a.h", "store.s.Repo", "import")}


def test_modules_that_star_import_each_other_stay_fast(tmp_path: Path) -> None:
    """Every unknown name used to walk each path through the group: factorial."""
    names = [f"m{i}" for i in range(14)]
    files = {
        f"store/{name}.py": "".join(
            f"from store.{other} import *\n" for other in names if other != name
        ) + f"def f_{name}(x):\n    return print(len(x), alias)\n"
        for name in names
    }
    # A name that exists somewhere in the project, but not in the group.
    files["other/o.py"] = "def alias():\n    return 1\n"
    files["api/a.py"] = "from store.m0 import *\ndef h():\n    return f_m13(alias)\n"
    started = time.perf_counter()
    links = _links(tmp_path, "python", files)
    assert links == {("api.a.h", "store.m13.f_m13", "import")}
    assert time.perf_counter() - started < 10
