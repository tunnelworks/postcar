import pathlib
import typing as t
import pytest
from postcar._types import Module
from postcar.db import lookups
from postcar.utils import fs


if t.TYPE_CHECKING:
    from postcar._types import Connection


@pytest.mark.db
async def test_find_missing_migrations(
    connection: "Connection",
    namespace: str,
    package: str,
    migration_name: str,
) -> None:
    result = await lookups.find_missing_migrations(
        connection=connection,
        package=package,
        namespace=namespace,
    )

    assert Module(name=migration_name, package=package) in result


@pytest.mark.db
async def test_missing_migrations_keep_the_order_of_the_files(
    connection: "Connection",
    namespace: str,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    package = "pending"
    root = tmp_path / package
    root.mkdir()
    (root / "__init__.py").touch()

    for index in range(1, 33):
        (root / f"{index:04}_step.py").touch()

    monkeypatch.syspath_prepend(str(tmp_path))

    async with connection.transaction(force_rollback=True):
        # A join that hashes the files returns the missing ones in the order of their
        # hashes. The planner picks that join once the applied migrations outnumber
        # the files.
        await connection.execute(
            f"""--sql
              insert into {namespace}."_migration" ("package", "name")
                select 'applied', "index"::text
                from generate_series(1, 2000) as "index";
            """
        )
        await connection.execute(f'analyze {namespace}."_migration"')

        result = await lookups.find_missing_migrations(
            connection=connection,
            package=package,
            namespace=namespace,
        )

    assert result == fs.find_migrations(package=package)
