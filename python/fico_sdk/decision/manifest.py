"""
Read, check and write a workspace's manifest, `workspace.yaml`.

The manifest says how to build, push and run a workspace: its type and runtime, the files to bundle, the options
it accepts and the format of its input and output. Its model is `Manifest`, with the other manifest models and
enums of `fico_sdk.decision`. The Rust SDK reads, checks and writes the file, so a manifest that one host writes
reads the same in every other, the CLI included.

- `init`: write a sample `workspace.yaml`.
- `validate`: read a `workspace.yaml` and check that it is valid.
- `write`: write a `Manifest` as a `workspace.yaml`.

Examples
--------
>>> import tempfile
>>> from fico_sdk.decision import manifest
>>> with tempfile.TemporaryDirectory() as workspace_dir:
...     path = manifest.init(workspace_dir=workspace_dir, with_options=False)
...     manifest.validate(workspace_dir=workspace_dir).files
['main.py']
"""

import os
from pathlib import Path

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._types.manifest import Manifest, ManifestType
from fico_sdk.decision._types.run import ContentFormat

__all__ = ["init", "validate", "write"]


def init(
    workspace_dir: str | os.PathLike[str] | None = None,
    manifest_type: ManifestType = ManifestType.PYTHON,
    content_format: ContentFormat = ContentFormat.JSON,
    with_options: bool = True,
    overwrite: bool = False,
) -> Path:
    """
    Write a sample `workspace.yaml` manifest.

    The sample fits the workspace's type and content format, with sample options unless `with_options` is
    `False`. A `workspace.yaml` already in the directory is replaced only if `overwrite` is `True`.

    Parameters
    ----------
    workspace_dir : str or os.PathLike, optional
        Directory to write `workspace.yaml` into, created if it does not exist. A leading `~` stands for the home
        directory. When `None`, the current directory.
    manifest_type : ManifestType, default=ManifestType.PYTHON
        Language or kind of the workspace.
    content_format : ContentFormat, default=ContentFormat.JSON
        Format of the workspace's input and output.
    with_options : bool, default=True
        Whether to add sample options (parameters) to the manifest.
    overwrite : bool, default=False
        Whether to replace a `workspace.yaml` already in the directory. When `False`, the call leaves it as it is
        and fails.

    Returns
    -------
    Path
        The path of the file it wrote.

    Raises
    ------
    IoError
        If the directory or the file can't be written, e.g. if the directory holds a `workspace.yaml` and
        `overwrite` is `False`. On POSIX, its `errno` is `errno.EEXIST` then; on Windows, `errno` is the raw
        Win32 code (80, `ERROR_FILE_EXISTS`).
    ValueError
        If `manifest_type` or `content_format` is not a value the Rust SDK reads, such as `ContentFormat.UNKNOWN`.

    See Also
    --------
    validate : Read a `workspace.yaml` and check that it is valid.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk.decision import ContentFormat, ManifestType, manifest
    >>> with tempfile.TemporaryDirectory() as workspace_dir:
    ...     path = manifest.init(
    ...         workspace_dir=workspace_dir,
    ...         manifest_type=ManifestType.JAVA,
    ...         content_format=ContentFormat.MULTI_FILE,
    ...     )
    ...     path.name
    'workspace.yaml'
    """
    return _core.manifest_init(workspace_dir, manifest_type, content_format, with_options, overwrite)


def validate(workspace_dir: str | os.PathLike[str] | None = None) -> Manifest:
    """
    Read a `workspace.yaml` manifest and check that it is valid.

    Fields the file leaves out get their defaults: e.g. the `json` content format, or the default input and output
    locations of a `multi-file` workspace. The checks are:

    - `files` lists at least one file;
    - the `multi-file` locations are only set for the `multi-file` format;
    - `enforce` is `none` or `all`;
    - no option is both required and local only;
    - each option's control fits its type, and the option sets the additional attributes that the two require,
      and no others.

    When a key appears twice in a mapping, the last one wins. Keys the manifest doesn't know are ignored.

    Parameters
    ----------
    workspace_dir : str or os.PathLike, optional
        Directory that holds the `workspace.yaml` to read. A leading `~` stands for the home directory. When
        `None`, the current directory.

    Returns
    -------
    Manifest
        The manifest, with its defaults filled in.

    Raises
    ------
    IoError
        If the file can't be read, e.g. if the directory holds no `workspace.yaml`. On POSIX, its `errno` is
        `errno.ENOENT` then. On Windows, `errno` is the raw Win32 code, which differs for some errors (a missing
        directory gives 3, `ERROR_PATH_NOT_FOUND`).
    ManifestError
        If the file is not a valid manifest. Its `reason` says why, with the line and column for YAML that can't
        be read as a manifest.

    See Also
    --------
    write : Write a `Manifest` as a `workspace.yaml`.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> from fico_sdk.decision import manifest
    >>> with tempfile.TemporaryDirectory() as workspace_dir:
    ...     _ = (Path(workspace_dir) / "workspace.yaml").write_text("{type: go, files: [main]}")
    ...     workspace = manifest.validate(workspace_dir=workspace_dir)
    >>> workspace.manifest_type
    <ManifestType.GO: 'go'>
    >>> workspace.configuration.content.format
    <ContentFormat.JSON: 'json'>
    """
    return _parse(Manifest, _core.manifest_validate(workspace_dir))


def write(workspace_dir: str | os.PathLike[str], manifest: Manifest) -> Path:
    """
    Write `manifest` as the `workspace.yaml` of `workspace_dir`, the counterpart of `validate`.

    The YAML is checked first, as `validate` checks a file it reads, so a file this writes always reads back. A
    `workspace.yaml` already there is replaced, and comments are not kept. The file is written to a temporary file
    and renamed into place, so a write that fails leaves the old one as it was.

    Parameters
    ----------
    workspace_dir : str or os.PathLike
        Directory to write `workspace.yaml` into, created if it does not exist. A leading `~` stands for the home
        directory, which must exist.
    manifest : Manifest
        The manifest to write.

    Returns
    -------
    Path
        The path of the file it wrote.

    Raises
    ------
    ManifestError
        If `manifest` is not valid, e.g. its `files` is empty.
    IoError
        If the directory or the file can't be written.
    ValueError
        If `manifest` holds a value the Rust SDK doesn't read, such as an `UNKNOWN` member.

    See Also
    --------
    validate : Read a `workspace.yaml` and check that it is valid.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk.decision import Manifest, ManifestRuntime, ManifestType, manifest
    >>> java = Manifest(manifest_type=ManifestType.JAVA, runtime=ManifestRuntime.JAVA, files=["main.jar"])
    >>> with tempfile.TemporaryDirectory() as workspace_dir:
    ...     path = manifest.write(workspace_dir=workspace_dir, manifest=java)
    ...     print(path.read_text(), end="")
    type: java
    runtime: ghcr.io/nextmv-io/runtime/java:latest
    files:
    - main.jar
    configuration:
      content:
        format: json
    """
    return _core.manifest_write(workspace_dir, manifest.to_json().encode())
