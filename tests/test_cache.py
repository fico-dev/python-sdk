"""`fico_sdk.cache`: reading and clearing the dependency cache of a temporary FICO home."""

import json
from pathlib import Path

import pytest

from fico_sdk import IoError, cache
from fico_sdk.cache import CacheCleared, CachedDependency, CacheInfo


def write_entry(home: Path, key: str, name: str, last_used_at: str, tarball: bytes) -> Path:
    """Write a cache entry, as push stores one, into the dependency cache of `home`, and return its directory."""
    entry = home / "cache" / "deps" / key
    entry.mkdir(parents=True)
    description = {
        "created_at": "2026-01-01T00:00:00.000000Z",
        "last_used_at": last_used_at,
        "name": name,
        "version": "1.2.3",
        "python_version": "3.11",
        "platform": "x86_64-manylinux_2_28",
    }
    (entry / "cache_info.json").write_text(json.dumps(description))
    (entry / "installed.tar.gz").write_bytes(tarball)
    return entry


def size(entry: Path) -> int:
    """The size of every file in `entry`, in bytes."""
    return sum(file.stat().st_size for file in entry.iterdir())


def test_an_empty_home_has_an_empty_cache(home: Path) -> None:
    assert cache.info(home=home) == CacheInfo(
        path=home / "cache" / "deps",
        num_dependencies=0,
        total_size_bytes=0,
        dependencies=[],
    )


def test_info_lists_the_entries_most_recently_used_first(home: Path) -> None:
    older = write_entry(home, "key-older", "example-older", "2026-01-02T00:00:00.000000Z", b"older files")
    newer = write_entry(home, "key-newer", "example-newer", "2026-01-03T00:00:00.000000Z", b"newer files!")

    info = cache.info(home=home)

    assert info.path == home / "cache" / "deps"
    assert info.num_dependencies == 2
    assert info.total_size_bytes == size(older) + size(newer)
    assert info.dependencies == [
        CachedDependency(
            key="key-newer",
            name="example-newer",
            version="1.2.3",
            python_version="3.11",
            platform="x86_64-manylinux_2_28",
            last_used_at="2026-01-03T00:00:00.000000Z",
            size_bytes=len(b"newer files!"),
        ),
        CachedDependency(
            key="key-older",
            name="example-older",
            version="1.2.3",
            python_version="3.11",
            platform="x86_64-manylinux_2_28",
            last_used_at="2026-01-02T00:00:00.000000Z",
            size_bytes=len(b"older files"),
        ),
    ]


def test_an_entry_without_last_used_at_reads_as_empty(home: Path) -> None:
    entry = write_entry(home, "key", "example", "2026-01-02T00:00:00.000000Z", b"files")
    description = json.loads((entry / "cache_info.json").read_text())
    del description["last_used_at"]
    (entry / "cache_info.json").write_text(json.dumps(description))

    [dependency] = cache.info(home=home).dependencies

    assert dependency.last_used_at == ""


def test_a_home_of_none_is_fico_home(home: Path) -> None:
    write_entry(home, "key", "example", "2026-01-02T00:00:00.000000Z", b"files")

    assert cache.info() == cache.info(home=home)
    assert cache.info().num_dependencies == 1


def test_clear_deletes_every_entry_and_leaves_an_empty_cache(home: Path) -> None:
    first = write_entry(home, "key-first", "example-first", "2026-01-02T00:00:00.000000Z", b"first files")
    second = write_entry(home, "key-second", "example-second", "2026-01-03T00:00:00.000000Z", b"second files")
    total = size(first) + size(second)

    cleared = cache.clear(home=home)

    assert cleared == CacheCleared(deleted_dependencies=2, deleted_bytes=total)
    assert cache.info(home=home).num_dependencies == 0
    assert (home / "cache" / "deps").is_dir()


def test_clear_with_a_home_of_none_clears_fico_home(home: Path) -> None:
    write_entry(home, "key", "example", "2026-01-02T00:00:00.000000Z", b"files")

    assert cache.clear().deleted_dependencies == 1
    assert cache.info(home=home).num_dependencies == 0


def test_clearing_a_missing_cache_gives_zeros(home: Path) -> None:
    assert cache.clear(home=home) == CacheCleared(deleted_dependencies=0, deleted_bytes=0)


def test_an_unreadable_cache_is_an_io_error(home: Path) -> None:
    deps = home / "cache" / "deps"
    deps.parent.mkdir()
    deps.write_text("not a directory")

    with pytest.raises(IoError) as raised:
        cache.info(home=home)

    assert raised.value.path == deps
