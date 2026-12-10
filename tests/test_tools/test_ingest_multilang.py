"""Multi-language ingest discovery (roadmap #18)."""

from __future__ import annotations

from pathlib import Path

import pytest

from arcade_agent.tools.ingest import ingest


def test_ingest_languages_discovers_both_maven_roots(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    repo = ingest(str(root), languages=["java", "kotlin"])

    suffixes = {p.suffix for p in repo.source_files}
    assert ".java" in suffixes
    assert ".kt" in suffixes
    assert sorted(repo.languages) == ["java", "kotlin"]
    # Project root kept so both Maven source trees remain visible.
    assert repo.path.resolve() == root.resolve()


def test_ingest_language_multi_finds_java_and_kotlin(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    repo = ingest(str(root), language="multi")
    assert "java" in repo.languages
    assert "kotlin" in repo.languages
    assert any(p.name == "JavaGreeter.java" for p in repo.source_files)
    assert any(p.name == "KotlinGreeter.kt" for p in repo.source_files)


def test_ingest_single_language_still_narrows_to_matching_root(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    java_repo = ingest(str(root), language="java")
    assert all(p.suffix == ".java" for p in java_repo.source_files)
    assert java_repo.language == "java"
    assert java_repo.languages == ["java"]


def test_ingest_polyglot_excludes_jvm_test_source_sets_by_default(
    jvm_project_with_tests: Path,
):
    repo = ingest(
        str(jvm_project_with_tests),
        languages=["java", "kotlin"],
    )

    relative_files = {
        path.relative_to(jvm_project_with_tests).as_posix()
        for path in repo.source_files
    }
    assert relative_files == {
        "src/latest/java/com/example/LatestJava.java",
        "src/main/java/com/example/MainJava.java",
        "src/main/kotlin/com/example/MainKotlin.kt",
    }


def test_ingest_polyglot_can_include_jvm_test_source_sets(
    jvm_project_with_tests: Path,
):
    repo = ingest(
        str(jvm_project_with_tests),
        languages=["java", "kotlin"],
        exclude_tests=False,
    )

    relative_files = {
        path.relative_to(jvm_project_with_tests).as_posix()
        for path in repo.source_files
    }
    assert "src/test/java/com/example/UnitJavaTest.java" in relative_files
    assert "src/test/kotlin/com/example/UnitKotlinTest.kt" in relative_files
    assert (
        "src/integrationTest/java/com/example/IntegrationJavaTest.java"
        in relative_files
    )
    assert (
        "src/testFixtures/kotlin/com/example/FixtureKotlin.kt"
        in relative_files
    )


def test_ingest_excludes_exact_custom_directories(
    jvm_project_with_custom_layout: Path,
):
    repo = ingest(
        str(jvm_project_with_custom_layout),
        languages=["java", "kotlin"],
        exclude_dirs=["integrationTest", "src/e2e", "modules/api/spec"],
    )

    relative_files = {
        path.relative_to(jvm_project_with_custom_layout).as_posix()
        for path in repo.source_files
    }
    assert relative_files == {
        "integrationTesting/java/com/example/ProductionSupport.java",
        "src/main/java/com/example/Main.java",
    }
    assert repo.exclude_tests is True
    assert repo.exclude_dirs == [
        "integrationTest",
        "modules/api/spec",
        "src/e2e",
    ]


def test_ingest_custom_directories_apply_when_default_policy_is_disabled(
    jvm_project_with_custom_layout: Path,
):
    repo = ingest(
        str(jvm_project_with_custom_layout),
        languages=["java", "kotlin"],
        exclude_tests=False,
        exclude_dirs=["integrationTest"],
    )

    relative_files = {
        path.relative_to(jvm_project_with_custom_layout).as_posix()
        for path in repo.source_files
    }
    assert "integrationTest/java/com/example/CustomIntegration.java" not in relative_files
    assert "src/e2e/kotlin/com/example/E2eScenario.kt" in relative_files
    assert repo.exclude_tests is False
    assert repo.exclude_dirs == ["integrationTest"]


def test_ingest_multi_detection_ignores_language_only_in_custom_exclusion(
    jvm_project_with_custom_layout: Path,
):
    repo = ingest(
        str(jvm_project_with_custom_layout),
        language="multi",
        exclude_dirs=["src/e2e"],
    )

    assert repo.language == "java"
    assert repo.languages == ["java"]


def test_ingest_auto_detection_ignores_test_only_language(tmp_path: Path):
    java_main = tmp_path / "src/main/java/com/example/Main.java"
    java_main.parent.mkdir(parents=True)
    java_main.write_text("package com.example; public class Main {}\n")
    kotlin_test = tmp_path / "src/test/kotlin/com/example/OnlyInTests.kt"
    kotlin_test.parent.mkdir(parents=True)
    kotlin_test.write_text("package com.example\nclass OnlyInTests\n")

    repo = ingest(str(tmp_path))

    assert repo.language == "java"
    assert repo.languages == ["java"]
    assert repo.source_files == [java_main]


def test_ingest_multi_detection_ignores_test_only_language(tmp_path: Path):
    java_main = tmp_path / "src/main/java/com/example/Main.java"
    java_main.parent.mkdir(parents=True)
    java_main.write_text("package com.example; public class Main {}\n")
    kotlin_test = tmp_path / "src/test/kotlin/com/example/OnlyInTests.kt"
    kotlin_test.parent.mkdir(parents=True)
    kotlin_test.write_text("package com.example\nclass OnlyInTests\n")

    repo = ingest(str(tmp_path), language="multi")

    assert repo.language == "java"
    assert repo.languages == ["java"]
    assert repo.source_files == [java_main]


def test_ingest_rejects_language_and_languages_together(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    with pytest.raises(ValueError, match="language and languages"):
        ingest(str(root), language="java", languages=["kotlin"])


def test_ingest_rejects_unknown_languages(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    with pytest.raises(ValueError, match="Unknown language"):
        ingest(str(root), languages=["java", "cobol"])


def test_ingest_rejects_unknown_single_language(fixtures_dir: Path):
    root = fixtures_dir / "maven_java_kotlin"
    with pytest.raises(ValueError, match="Unknown language"):
        ingest(str(root), language="cobol")


def test_ingest_spring_style_multimodule_root_src_discovers_modules(tmp_path: Path):
    """Regression for #181: root src/ with docs/tests must not drop Gradle modules."""
    (tmp_path / "settings.gradle").write_text(
        'include "spring-core"\ninclude "spring-beans"\nrootProject.name = "spring"\n'
    )
    (tmp_path / "src/docs").mkdir(parents=True)
    (tmp_path / "src/docs/overview.adoc").write_text("= Docs\n")
    (tmp_path / "src/checkstyle").mkdir(parents=True)
    (tmp_path / "src/checkstyle/checkstyle.xml").write_text("<module/>\n")
    root_test = tmp_path / "src/test/java/org/springframework/RootTest.java"
    root_test.parent.mkdir(parents=True)
    root_test.write_text("package org.springframework; class RootTest {}\n")

    core_main = tmp_path / "spring-core/src/main/java/org/springframework/core/Core.java"
    core_main.parent.mkdir(parents=True)
    core_main.write_text("package org.springframework.core; public class Core {}\n")
    core_test = tmp_path / "spring-core/src/test/java/org/springframework/core/CoreTest.java"
    core_test.parent.mkdir(parents=True)
    core_test.write_text("package org.springframework.core; class CoreTest {}\n")
    core_fixture = (
        tmp_path / "spring-core/src/testFixtures/java/org/springframework/core/CoreFixture.java"
    )
    core_fixture.parent.mkdir(parents=True)
    core_fixture.write_text("package org.springframework.core; class CoreFixture {}\n")

    beans_main = tmp_path / "spring-beans/src/main/java/org/springframework/beans/Bean.java"
    beans_main.parent.mkdir(parents=True)
    beans_main.write_text("package org.springframework.beans; public class Bean {}\n")

    default_repo = ingest(str(tmp_path), language="java", exclude_tests=True)
    assert default_repo.path.resolve() == tmp_path.resolve()
    assert set(default_repo.source_files) == {core_main, beans_main}

    full_repo = ingest(str(tmp_path), language="java", exclude_tests=False)
    assert set(full_repo.source_files) == {
        root_test,
        core_main,
        core_test,
        core_fixture,
        beans_main,
    }

    module_repo = ingest(str(tmp_path / "spring-core"), language="java", exclude_tests=True)
    assert module_repo.path.resolve() == (tmp_path / "spring-core/src/main/java").resolve()
    assert module_repo.source_files == [core_main]


def test_ingest_skips_test_only_root_src_without_build_file(tmp_path: Path):
    """Generic candidate roots with zero non-excluded files must fall back to root."""
    root_test = tmp_path / "src/test/java/com/example/RootTest.java"
    root_test.parent.mkdir(parents=True)
    root_test.write_text("package com.example; class RootTest {}\n")

    mod_main = tmp_path / "module-a/src/main/java/com/example/App.java"
    mod_main.parent.mkdir(parents=True)
    mod_main.write_text("package com.example; public class App {}\n")

    repo = ingest(str(tmp_path), language="java", exclude_tests=True)
    assert repo.path.resolve() == tmp_path.resolve()
    assert repo.source_files == [mod_main]


def test_ingest_maven_multimodule_with_root_src_keeps_all_modules(tmp_path: Path):
    """Maven aggregator pom.xml with <modules> must not narrow to root src/main/java."""
    (tmp_path / "pom.xml").write_text(
        '<project xmlns="http://maven.apache.org/POM/4.0.0">\n'
        "  <modules><module>mod-a</module></modules>\n"
        "</project>\n"
    )
    root_main = tmp_path / "src/main/java/com/example/RootApp.java"
    root_main.parent.mkdir(parents=True)
    root_main.write_text("package com.example; public class RootApp {}\n")

    mod_main = tmp_path / "mod-a/src/main/java/com/example/ModA.java"
    mod_main.parent.mkdir(parents=True)
    mod_main.write_text("package com.example; public class ModA {}\n")
    mod_test = tmp_path / "mod-a/src/test/java/com/example/ModATest.java"
    mod_test.parent.mkdir(parents=True)
    mod_test.write_text("package com.example; class ModATest {}\n")

    repo = ingest(str(tmp_path), language="java", exclude_tests=True)
    assert repo.path.resolve() == tmp_path.resolve()
    assert set(repo.source_files) == {root_main, mod_main}


def test_ingest_single_module_gradle_with_commented_include_still_narrows(tmp_path: Path):
    """Single-module Gradle repos (even with commented include) keep source-root narrowing."""
    (tmp_path / "settings.gradle").write_text(
        'rootProject.name = "single"\n// include "ignored"\n/* include "also-ignored" */\n'
    )
    main_java = tmp_path / "src/main/java/com/example/App.java"
    main_java.parent.mkdir(parents=True)
    main_java.write_text("package com.example; public class App {}\n")
    test_java = tmp_path / "src/test/java/com/example/AppTest.java"
    test_java.parent.mkdir(parents=True)
    test_java.write_text("package com.example; class AppTest {}\n")

    repo = ingest(str(tmp_path), language="java", exclude_tests=True)
    assert repo.path.resolve() == (tmp_path / "src/main/java").resolve()
    assert repo.source_files == [main_java]
