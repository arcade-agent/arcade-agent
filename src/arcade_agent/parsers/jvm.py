"""Name binding shared by the Java and Kotlin parsers.

Both languages bind a name the same way: an explicit import first, then the
enclosing scopes up to the package, then wildcard imports. A name that none of
these reach belongs to a library or to the language itself. It must stay
unbound, even when a type somewhere in the project has the same simple name.
"""

from collections.abc import Iterable, Mapping

from arcade_agent.parsers.graph import Entity

_CALLABLE_KINDS = frozenset({"method", "function"})


def resolve_import(name: str, entities: Mapping[str, Entity]) -> str | None:
    """Resolve a fully qualified import to the entity that holds it.

    Members that are not entities themselves (a static field, a nested Java
    type, a companion function) resolve to the closest enclosing type.

    Args:
        name: Imported name as written, e.g. ``store.Repo.MAX``.
        entities: All parsed entities, keyed by FQN.

    Returns:
        The entity's FQN, or None when the import names nothing in the project.
    """
    if name in entities:
        return name
    owner = name
    while "." in owner:
        owner = owner.rsplit(".", 1)[0]
        if owner in entities and entities[owner].kind not in _CALLABLE_KINDS:
            return owner
    return None


def imported_names(
    source: Entity, wildcards: Iterable[str] = (), aliases: Mapping[str, str] | None = None
) -> dict[str, str]:
    """Map each name a file's explicit imports bind to what it stands for.

    ``import x.Foo as Bar`` binds ``Bar`` only: ``Foo`` stays free, and in the
    same file it can mean another type.

    Args:
        source: Entity of the file.
        wildcards: Packages or types the file imports with ``.*``.
        aliases: Kotlin import aliases of the file (alias -> FQN).

    Returns:
        Local name -> imported FQN.
    """
    aliases = aliases or {}
    skipped = {*wildcards, *aliases.values()}
    names = {imp.rsplit(".", 1)[-1]: imp for imp in source.imports if imp not in skipped}
    return {**names, **aliases}


def resolve_type_name(
    name: str,
    source: Entity,
    entities: Mapping[str, Entity],
    wildcards: Iterable[str] = (),
    aliases: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve a type name (a superclass or interface) as the compiler would.

    Args:
        name: Simple or dotted name as written in the source.
        source: Entity that mentions *name*.
        entities: All parsed entities, keyed by FQN.
        wildcards: Packages or types the file imports with ``.*``.
        aliases: Kotlin import aliases of the file (alias -> FQN).

    Returns:
        The type's FQN, or None when it is external or unresolved.
    """
    if "." in name and name in entities:
        return name

    head, _, rest = name.partition(".")

    def member(owner: str) -> str | None:
        """The type *name* denotes once its first segment is bound to *owner*."""
        if rest:
            nested = f"{owner}.{rest}"
            return nested if nested in entities else None
        return resolve_import(owner, entities)

    explicit = imported_names(source, wildcards, aliases)
    if head in explicit:
        return member(explicit[head])

    scope = source.fqn
    while scope != source.package and "." in scope:
        scope = scope.rsplit(".", 1)[0]
        if f"{scope}.{name}" in entities:
            return f"{scope}.{name}"
    if not source.package and name in entities:
        return name

    for package in wildcards:
        if f"{package}.{name}" in entities:
            return f"{package}.{name}"
    return None


def wildcard_targets(
    names: Iterable[str],
    source: Entity,
    entities: Mapping[str, Entity],
    wildcards: Iterable[str],
    aliases: Mapping[str, str] | None = None,
    values: Mapping[str, str] | None = None,
) -> list[str]:
    """Entities that names used in a file reach through its wildcard imports.

    Args:
        names: Simple names used in the code.
        source: Entity using them.
        entities: All parsed entities, keyed by FQN.
        wildcards: Packages or types the file imports with ``.*``.
        aliases: Kotlin import aliases of the file (alias -> FQN).
        values: Declarations that are no entities themselves (Kotlin top-level
            properties), mapped to the entity standing in for them.

    Returns:
        FQNs in a stable order, without names bound by an explicit import or by
        the file's own package, which take precedence.
    """
    wildcards = list(wildcards)
    if not wildcards:
        return []
    values = values or {}
    explicit = imported_names(source, wildcards, aliases)
    targets = []
    for name in sorted(names):
        own = f"{source.package}.{name}" if source.package else name
        if name in explicit or own in entities or own in values:
            continue
        for package in wildcards:
            target = f"{package}.{name}"
            if target in entities and entities[target].kind != "method":
                targets.append(target)
                break
            if target in values:
                targets.append(values[target])
                break
    return targets
