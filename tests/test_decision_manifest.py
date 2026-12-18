"""`fico_sdk.decision.manifest` and the manifest models, through the Rust SDK.

The Rust SDK's own tests cover the manifest's rules; these check that every parameter reaches it, that its results
and errors come back, and that the models read and write the JSON that it reads and writes.
"""

import errno
import inspect
import itertools
import json
import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk import IoError, ManifestError, _core
from fico_sdk.decision import (
    AccountMemberRole,
    ContentFormat,
    ControlType,
    Manifest,
    ManifestBuild,
    ManifestConfiguration,
    ManifestContent,
    ManifestContentMultiFile,
    ManifestContentMultiFileInput,
    ManifestContentMultiFileOutput,
    ManifestExecution,
    ManifestOption,
    ManifestOptions,
    ManifestOptionType,
    ManifestOptionUi,
    ManifestPython,
    ManifestPythonArch,
    ManifestRuntime,
    ManifestType,
    ManifestValidation,
    manifest,
)

FORMATS = [ContentFormat.JSON, ContentFormat.MULTI_FILE]

# A multi-file Python workspace's manifest, with every section, the YAML keys and their other spellings.
FULL = """\
type: python
runtime: ghcr.io/nextmv-io/runtime/pyomo:latest
python:
  pip_requirements: [pyomo==6.9.2, highspy]
  arch: amd64
  version: "3.12"
files:
  - main.py
  - src/
  - "!src/scratch.py"
configuration:
  options:
    strict: true
    validation: {enforce: all}
    items:
      - name: duration
        type: int
        default: 30
        description: Time limit of the solve, in seconds.
        required: false
        additional_attributes: {min: 1, max: 300, step: 1}
        ui:
          control_type: slider
          hidden_from: [viewer]
          display_name: Duration
      - name: solver
        option_type: string
        default: highs
        local_only: true
        additional_attributes: {values: [highs, cbc]}
        ui: {control_type: select}
    format: ["--{{name}}={{value}}"]
  content:
    format: multi-file
    multi_file:
      input: {path: data/}
build:
  command: python build.py
  environment: {MODE: release, LEVEL: "02"}
pre_push: python check.py
execution:
  entrypoint: ./main.py
  cwd: ./
"""

# `FULL`, as the models hold it once the Rust SDK reads it.
FULL_MODEL = Manifest(
    manifest_type=ManifestType.PYTHON,
    runtime=ManifestRuntime.PYOMO,
    python=ManifestPython(pip_requirements=["pyomo==6.9.2", "highspy"], arch=ManifestPythonArch.AMD64, version="3.12"),
    files=["main.py", "src/", "!src/scratch.py"],
    configuration=ManifestConfiguration(
        options=ManifestOptions(
            strict=True,
            validation=ManifestValidation(enforce="all"),
            items=[
                ManifestOption(
                    name="duration",
                    option_type=ManifestOptionType.INT,
                    default=30,
                    description="Time limit of the solve, in seconds.",
                    additional_attributes={"min": 1, "max": 300, "step": 1},
                    ui=ManifestOptionUi(
                        control_type=ControlType.SLIDER,
                        hidden_from=[AccountMemberRole.VIEWER],
                        display_name="Duration",
                    ),
                ),
                ManifestOption(
                    name="solver",
                    option_type=ManifestOptionType.STRING,
                    default="highs",
                    local_only=True,
                    additional_attributes={"values": ["highs", "cbc"]},
                    ui=ManifestOptionUi(control_type=ControlType.SELECT),
                ),
            ],
            format=["--{{name}}={{value}}"],
        ),
        content=ManifestContent(
            format=ContentFormat.MULTI_FILE,
            multi_file=ManifestContentMultiFile(input=ManifestContentMultiFileInput(path="data/")),
        ),
    ),
    build=ManifestBuild(command="python build.py", environment={"MODE": "release", "LEVEL": "02"}),
    pre_push="python check.py",
    execution=ManifestExecution(entrypoint="./main.py", cwd="./"),
)


def workspace(directory: Path, yaml: str) -> Path:
    """Write `yaml` as the `workspace.yaml` of `directory`, and return its path."""
    path = directory / "workspace.yaml"
    path.write_text(yaml)
    return path


def rust_json(directory: Path) -> Any:  # noqa: ANN401
    """The JSON that the Rust SDK emits for the `workspace.yaml` of `directory`."""
    return json.loads(_core.manifest_validate(directory))


# init


@pytest.mark.parametrize(
    ("manifest_type", "content_format", "with_options"),
    list(itertools.product(ManifestType, FORMATS, [False, True])),
)
def test_init_writes_a_valid_sample_for_every_type_format_and_options(
    tmp_path: Path, manifest_type: ManifestType, content_format: ContentFormat, with_options: bool
) -> None:
    path = manifest.init(
        workspace_dir=tmp_path,
        manifest_type=manifest_type,
        content_format=content_format,
        with_options=with_options,
        overwrite=False,
    )
    assert path == tmp_path / "workspace.yaml"
    sample = manifest.validate(workspace_dir=tmp_path)
    # The Go sample builds a binary, so its type is `binary`.
    expected_type = ManifestType.BINARY if manifest_type is ManifestType.GO else manifest_type
    assert sample.manifest_type is expected_type
    assert sample.configuration.content.format is content_format
    options = sample.configuration.options
    assert (options is not None and bool(options.items)) is with_options
    # The models read every field of every sample, and write it back as the Rust SDK does.
    assert sample.to_dict() == rust_json(tmp_path)


def test_init_defaults_to_a_python_json_sample_with_options_in_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    path = manifest.init()
    assert path.resolve() == (tmp_path / "workspace.yaml").resolve()
    sample = manifest.validate()
    assert sample.manifest_type is ManifestType.PYTHON
    assert sample.configuration.content.format is ContentFormat.JSON
    assert sample.configuration.options is not None
    assert sample.configuration.options.items


def test_init_keeps_a_manifest_without_overwrite_and_replaces_it_with_it(tmp_path: Path) -> None:
    path = workspace(tmp_path, "files: [solve.py]\n")
    with pytest.raises(IoError) as caught:
        manifest.init(workspace_dir=tmp_path, manifest_type=ManifestType.JAVA)
    # `errno` is the raw OS error: on Windows, the Win32 code ERROR_FILE_EXISTS.
    assert caught.value.errno == (80 if os.name == "nt" else errno.EEXIST)
    assert caught.value.path == path
    assert path.read_text() == "files: [solve.py]\n"

    assert manifest.init(workspace_dir=tmp_path, manifest_type=ManifestType.JAVA, overwrite=True) == path
    assert manifest.validate(workspace_dir=tmp_path).manifest_type is ManifestType.JAVA


def test_init_creates_the_directory(tmp_path: Path) -> None:
    directory = tmp_path / "workspaces" / "routing"
    assert manifest.init(workspace_dir=str(directory), with_options=False) == directory / "workspace.yaml"
    assert manifest.validate(workspace_dir=directory).configuration.options is None


def test_init_rejects_the_unknown_content_format(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="content_format"):
        manifest.init(workspace_dir=tmp_path, content_format=ContentFormat.UNKNOWN)
    assert not (tmp_path / "workspace.yaml").exists()


def test_init_reports_a_directory_it_cannot_create(tmp_path: Path) -> None:
    file = workspace(tmp_path, "files: [main.py]\n")
    with pytest.raises(IoError) as caught:
        manifest.init(workspace_dir=file)
    assert caught.value.path == file


# validate


def test_validate_reads_every_field(tmp_path: Path) -> None:
    workspace(tmp_path, FULL)
    assert manifest.validate(workspace_dir=tmp_path) == FULL_MODEL


def test_validate_fills_in_the_defaults(tmp_path: Path) -> None:
    workspace(tmp_path, "files: [main.py]\n")
    read = manifest.validate(workspace_dir=tmp_path)
    assert read == Manifest(files=["main.py"])
    assert read.manifest_type is ManifestType.PYTHON
    assert read.runtime is ManifestRuntime.PYTHON
    assert read.configuration == ManifestConfiguration(content=ManifestContent(format=ContentFormat.JSON))

    # A multi-file workspace that leaves its locations out gets the default ones.
    workspace(tmp_path, "files: [main]\nconfiguration: {content: {format: multi-file}}\n")
    multi_file = manifest.validate(workspace_dir=tmp_path).configuration.content.multi_file
    assert multi_file == ManifestContentMultiFile()
    assert multi_file is not None
    assert multi_file.input.path == "inputs/"
    assert multi_file.output == ManifestContentMultiFileOutput(
        metrics="outputs/metrics.json", assets="outputs/assets.json", solutions="outputs/solutions/"
    )


def test_the_models_write_the_json_that_the_rust_sdk_emits(tmp_path: Path) -> None:
    workspace(tmp_path, FULL)
    emitted = rust_json(tmp_path)
    # The Rust SDK writes each field's main key: `pre-push` for the file's `pre_push`, `option_type` for `type`.
    assert emitted["pre-push"] == "python check.py"
    assert emitted["python"]["pip-requirements"] == ["pyomo==6.9.2", "highspy"]
    assert emitted["configuration"]["content"]["multi-file"]["input"] == {"path": "data/"}
    assert emitted["configuration"]["options"]["items"][0]["option_type"] == "int"
    assert FULL_MODEL.to_dict() == emitted
    assert json.loads(FULL_MODEL.to_json()) == emitted
    assert Manifest.from_dict(emitted) == FULL_MODEL


def test_validate_reports_an_invalid_manifest_with_its_line_and_column(tmp_path: Path) -> None:
    path = workspace(tmp_path, "files: [a]\nconfiguration:\n  options:\n    items:\n      - name: x\n")
    with pytest.raises(ManifestError) as caught:
        manifest.validate(workspace_dir=tmp_path)
    assert isinstance(caught.value, ValueError)
    assert caught.value.path == path
    assert caught.value.reason == "missing field `option_type` at line 5, column 9"
    assert str(caught.value) == f"invalid manifest `{path}`: missing field `option_type` at line 5, column 9"

    workspace(tmp_path, "files: [main.py\ntype: python\n")
    with pytest.raises(ManifestError, match="at line 2"):
        manifest.validate(workspace_dir=tmp_path)


def test_validate_reports_a_manifest_that_breaks_a_rule(tmp_path: Path) -> None:
    workspace(tmp_path, "files: []\n")
    with pytest.raises(ManifestError) as caught:
        manifest.validate(workspace_dir=tmp_path)
    assert caught.value.reason == "`files` must list at least one file"


def test_validate_reports_a_missing_manifest_as_an_io_error(tmp_path: Path) -> None:
    with pytest.raises(IoError) as caught:
        manifest.validate(workspace_dir=tmp_path)
    assert isinstance(caught.value, OSError)
    assert caught.value.errno == errno.ENOENT
    assert caught.value.path == tmp_path / "workspace.yaml"


# write


def test_write_writes_a_manifest_that_reads_back(tmp_path: Path) -> None:
    workspace(tmp_path, "files: [old.py]\n")
    path = manifest.write(workspace_dir=tmp_path, manifest=FULL_MODEL)
    assert path == tmp_path / "workspace.yaml"
    assert manifest.validate(workspace_dir=tmp_path) == FULL_MODEL
    # The file goes in through a rename: no temporary file is left.
    assert os.listdir(tmp_path) == ["workspace.yaml"]


def test_write_fills_in_the_defaults_on_reading_back(tmp_path: Path) -> None:
    written = Manifest(manifest_type=ManifestType.GO, files=["main", "configs/*.json"])
    written.configuration.content.format = ContentFormat.MULTI_FILE
    manifest.write(workspace_dir=str(tmp_path / "go"), manifest=written)
    written.configuration.content.multi_file = ManifestContentMultiFile()
    assert manifest.validate(workspace_dir=tmp_path / "go") == written


@pytest.mark.parametrize(
    "invalid",
    [
        Manifest(files=[]),
        Manifest(
            files=["main.py"],
            configuration=ManifestConfiguration(
                options=ManifestOptions(
                    items=[ManifestOption(name="x", option_type=ManifestOptionType.INT, required=True, local_only=True)]
                )
            ),
        ),
    ],
)
def test_write_writes_no_invalid_manifest(tmp_path: Path, invalid: Manifest) -> None:
    path = workspace(tmp_path, "files: [main.py]\n")
    with pytest.raises(ManifestError) as caught:
        manifest.write(workspace_dir=tmp_path, manifest=invalid)
    assert caught.value.path == path
    assert path.read_text() == "files: [main.py]\n"


@pytest.mark.parametrize(
    "unknown",
    [
        ManifestConfiguration(content=ManifestContent(format=ContentFormat.UNKNOWN)),
        ManifestConfiguration(
            options=ManifestOptions(
                items=[
                    ManifestOption(
                        name="x",
                        option_type=ManifestOptionType.INT,
                        ui=ManifestOptionUi(control_type=ControlType.UNKNOWN),
                    )
                ]
            )
        ),
    ],
)
def test_write_rejects_unknown_members(tmp_path: Path, unknown: ManifestConfiguration) -> None:
    path = workspace(tmp_path, "files: [main.py]\n")
    with pytest.raises(ValueError, match="unknown variant `unknown`"):
        manifest.write(workspace_dir=tmp_path, manifest=Manifest(files=["main.py"], configuration=unknown))
    assert path.read_text() == "files: [main.py]\n"


# The models


def test_the_models_read_the_yaml_keys_and_the_attribute_names() -> None:
    by_key = Manifest.model_validate(
        {
            "type": "go",
            "files": ["main"],
            "pre-push": "make",
            "python": {"pip-requirements": "requirements.txt"},
            "configuration": {"content": {"format": "multi-file", "multi-file": {}}},
        }
    )
    by_alias = Manifest.model_validate(
        {
            "type": "go",
            "files": ["main"],
            "pre_push": "make",
            "python": {"pip_requirements": "requirements.txt"},
            "configuration": {"content": {"format": "multi-file", "multi_file": {}}},
        }
    )
    by_name = Manifest(
        manifest_type=ManifestType.GO,
        files=["main"],
        pre_push="make",
        python=ManifestPython(pip_requirements="requirements.txt"),
        configuration=ManifestConfiguration(
            content=ManifestContent(format=ContentFormat.MULTI_FILE, multi_file=ManifestContentMultiFile())
        ),
    )
    assert by_key == by_alias == by_name
    assert by_name.to_dict()["type"] == "go"
    assert by_name.to_dict()["pre-push"] == "make"
    assert ManifestOption.model_validate({"name": "x", "type": "bool"}).option_type is ManifestOptionType.BOOL


def test_the_models_take_the_attribute_names_in_their_signature() -> None:
    parameters = inspect.signature(Manifest).parameters
    assert "manifest_type" in parameters
    assert "pre_push" in parameters
    assert "type" not in parameters


def test_the_models_are_mutable_and_build_their_defaults_per_instance() -> None:
    first, second = Manifest(files=["main.py"]), Manifest(files=["main.py"])
    first.configuration.content.format = ContentFormat.MULTI_FILE
    first.files.append("src/")
    assert second.configuration.content.format is ContentFormat.JSON
    assert second.files == ["main.py"]


def test_the_models_read_enums_strictly() -> None:
    with pytest.raises(ValidationError):
        Manifest.model_validate({"type": "rust", "files": ["main"]})
    with pytest.raises(ValidationError):
        ManifestOption.model_validate({"name": "x"})
    with pytest.raises(ValidationError):
        Manifest.model_validate({})
