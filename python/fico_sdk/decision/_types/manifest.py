"""
The manifest models of `fico_sdk.decision`, from the Rust SDK's `decision/types/manifest.rs`.

A workspace's manifest, `workspace.yaml`, says how to build, push and run it. Users write manifests, so these
models are mutable and take the Rust SDK's defaults. Fields use the YAML keys: a field that the Rust SDK renames
reads both names and writes the YAML one, e.g. `manifest_type` as `type`. `ControlType` and `ManifestOptionType`
read a value they don't know as `UNKNOWN`, as a build's options need, but a manifest can't use it: the Rust SDK
refuses it in a file and in `write`.

- `Manifest`: a workspace's manifest.
- `ManifestType`, `ManifestRuntime` and `ManifestPythonArch`: its type, runtime image and CPU architecture.
- `ManifestPython`, `ManifestPipRequirements` and `ManifestBuild`: how to bundle and build it.
- `ManifestConfiguration`, `ManifestOptions`, `ManifestOption`, `ManifestOptionUi`, `ManifestValidation`,
  `ControlType` and `ManifestOptionType`: its options.
- `ManifestContent`, `ManifestContentMultiFile`, `ManifestContentMultiFileInput` and
  `ManifestContentMultiFileOutput`: the format of its input and output.
- `ManifestExecution`: how to run it.
"""

from enum import StrEnum
from typing import Any, TypeAlias

from pydantic import AliasChoices, Field

from fico_sdk._models import FicoModel, OrUnknown
from fico_sdk.decision._types.account import AccountMemberRole
from fico_sdk.decision._types.run import ContentFormat

__all__ = [
    "ControlType",
    "Manifest",
    "ManifestBuild",
    "ManifestConfiguration",
    "ManifestContent",
    "ManifestContentMultiFile",
    "ManifestContentMultiFileInput",
    "ManifestContentMultiFileOutput",
    "ManifestExecution",
    "ManifestOption",
    "ManifestOptionType",
    "ManifestOptionUi",
    "ManifestOptions",
    "ManifestPipRequirements",
    "ManifestPython",
    "ManifestPythonArch",
    "ManifestRuntime",
    "ManifestType",
    "ManifestValidation",
]


class ManifestType(StrEnum):
    """
    Language or kind of a workspace.

    You can import `ManifestType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestType
    ```

    Attributes
    ----------
    PYTHON : str
        A Python workspace.
    GO : str
        A Go workspace.
    JAVA : str
        A Java workspace.
    BINARY : str
        A prebuilt binary.
    """

    PYTHON = "python"
    """A Python workspace."""
    GO = "go"
    """A Go workspace."""
    JAVA = "java"
    """A Java workspace."""
    BINARY = "binary"
    """A prebuilt binary."""


class ManifestRuntime(StrEnum):
    """
    Runtime image a workspace runs in.

    You can import `ManifestRuntime` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestRuntime
    ```

    Attributes
    ----------
    DEFAULT : str
        The default runtime, for binaries.
    PYTHON : str
        Python 3.11.
    JAVA : str
        Java.
    PYOMO : str
        Python with Pyomo.
    CUOPT : str
        Python with NVIDIA cuOpt.
    GAMSPY : str
        Python with GAMSPy.
    """

    DEFAULT = "ghcr.io/nextmv-io/runtime/default:latest"
    """The default runtime, for binaries."""
    PYTHON = "ghcr.io/nextmv-io/runtime/python:3.11"
    """Python 3.11."""
    JAVA = "ghcr.io/nextmv-io/runtime/java:latest"
    """Java."""
    PYOMO = "ghcr.io/nextmv-io/runtime/pyomo:latest"
    """Python with Pyomo."""
    CUOPT = "ghcr.io/nextmv-io/runtime/cuopt:latest"
    """Python with NVIDIA cuOpt."""
    GAMSPY = "ghcr.io/nextmv-io/runtime/gamspy:latest"
    """Python with GAMSPy."""


class ManifestPythonArch(StrEnum):
    """
    CPU architecture to bundle Python dependencies for.

    You can import `ManifestPythonArch` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestPythonArch
    ```

    Attributes
    ----------
    ARM64 : str
        64-bit ARM.
    AMD64 : str
        64-bit x86.
    """

    ARM64 = "arm64"
    """64-bit ARM."""
    AMD64 = "amd64"
    """64-bit x86."""


class ControlType(OrUnknown):
    """
    Console control that edits an option.

    Which controls fit an option depends on its type, a `ManifestOptionType`.

    You can import `ControlType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ControlType
    ```

    Attributes
    ----------
    INPUT : str
        A text input.
    SELECT : str
        A drop-down list.
    MULTISELECT : str
        A list that allows several values.
    SLIDER : str
        A slider.
    TOGGLE : str
        A toggle.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a build's options. A manifest can't use it.
    """

    INPUT = "input"
    """A text input."""
    SELECT = "select"
    """A drop-down list."""
    MULTISELECT = "multiselect"
    """A list that allows several values."""
    SLIDER = "slider"
    """A slider."""
    TOGGLE = "toggle"
    """A toggle."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a build's options. A manifest can't use it."""


class ManifestOptionType(OrUnknown):
    """
    Type of an option's value.

    You can import `ManifestOptionType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestOptionType
    ```

    Attributes
    ----------
    STRING : str
        A string.
    BOOL : str
        A boolean.
    INT : str
        An integer.
    FLOAT : str
        A floating-point number.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a build's options. A manifest can't use it.
    """

    STRING = "string"
    """A string."""
    BOOL = "bool"
    """A boolean."""
    INT = "int"
    """An integer."""
    FLOAT = "float"
    """A floating-point number."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a build's options. A manifest can't use it."""


class ManifestBuild(FicoModel):
    """
    How to build the workspace: a command and its environment.

    You can import `ManifestBuild` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestBuild
    ```

    Attributes
    ----------
    command : str, optional
        Command that builds the workspace before it is pushed, before the pre-push command. It runs directly, not
        through a shell, and must exit with status 0 for the push to go on.
    environment : dict of str to str, optional
        Environment variables to set for the build command, with their values as written, e.g. `3.10` or `017`.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestBuild
    >>> build = ManifestBuild(command="go build -o main .", environment={"GOOS": "linux"})
    >>> build.to_dict()
    {'command': 'go build -o main .', 'environment': {'GOOS': 'linux'}}
    """

    command: str | None = None
    """
    Command that builds the workspace before it is pushed, before the pre-push command.

    It runs directly, not through a shell, and must exit with status 0 for the push to go on.
    """
    environment: dict[str, str] | None = None
    """Environment variables to set for the build command, with their values as written, e.g. `3.10` or `017`."""


ManifestPipRequirements: TypeAlias = str | list[str]
"""
Python packages to bundle with a workspace.

Either the path of a `requirements.txt` or `pyproject.toml` file, relative to the workspace's directory, or a list
of package specifiers, e.g. `ortools==9.12.4544`.
"""


class ManifestPython(FicoModel):
    """
    Python settings of the workspace: requirements, architecture and version.

    You can import `ManifestPython` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestPython
    ```

    Attributes
    ----------
    pip_requirements : str or list of str, optional
        Python packages to bundle with the workspace: the path of a `requirements.txt` or `pyproject.toml` file,
        or a list of packages (API: `pip-requirements`, also read from `pip_requirements`).
    arch : ManifestPythonArch, optional
        CPU architecture the workspace runs on. `ARM64` when it is not set.
    version : str, optional
        Python version the workspace runs with, e.g. `3.12`. `3.11` when it is not set.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestPython, ManifestPythonArch
    >>> python = ManifestPython(pip_requirements="requirements.txt", arch=ManifestPythonArch.AMD64)
    >>> python.to_dict()
    {'pip-requirements': 'requirements.txt', 'arch': 'amd64'}
    """

    pip_requirements: ManifestPipRequirements | None = Field(
        default=None,
        validation_alias=AliasChoices("pip-requirements", "pip_requirements"),
        serialization_alias="pip-requirements",
    )
    """
    Python packages to bundle with the workspace (API: `pip-requirements`, also read from `pip_requirements`).

    The path of a `requirements.txt` or `pyproject.toml` file, or a list of packages.
    """
    arch: ManifestPythonArch | None = None
    """CPU architecture the workspace runs on. `ARM64` when it is not set."""
    version: str | None = None
    """Python version the workspace runs with, e.g. `3.12`. `3.11` when it is not set."""


class ManifestOptionUi(FicoModel):
    """
    How the console shows an option.

    You can import `ManifestOptionUi` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestOptionUi
    ```

    Attributes
    ----------
    control_type : ControlType, optional
        Console control that edits the option. Which controls fit depends on the option's type.
    hidden_from : list of AccountMemberRole, optional
        Account roles that the console hides the option from.
    display_name : str, optional
        Name that the console shows for the option.

    Examples
    --------
    >>> from fico_sdk.decision import ControlType, ManifestOptionUi
    >>> ui = ManifestOptionUi(control_type=ControlType.SLIDER, display_name="Duration")
    >>> ui.to_dict()
    {'control_type': 'slider', 'display_name': 'Duration'}
    """

    control_type: ControlType | None = None
    """Console control that edits the option. Which controls fit depends on the option's type."""
    hidden_from: list[AccountMemberRole] | None = None
    """Account roles that the console hides the option from."""
    display_name: str | None = None
    """Name that the console shows for the option."""


class ManifestOption(FicoModel):
    """
    An option that the workspace accepts.

    You can import `ManifestOption` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestOption
    ```

    Attributes
    ----------
    name : str
        Name of the option.
    option_type : ManifestOptionType
        Type of the option's value (also read from `type`).
    default : Any, optional
        Default value of the option.
    description : str, default=""
        Description of the option.
    required : bool, default=False
        Whether runs must set the option.
    local_only : bool, default=False
        Whether only local runs use the option, so it is never sent to the platform. A required option can't be
        local only.
    additional_attributes : dict, optional
        Attributes that constrain the option's value in the console, by option type and control: `min_length` and
        `max_length` for a string input; `min`, `max` and `step` for a number input or slider (required for a
        slider); `values` for a select or multiselect (required).
    ui : ManifestOptionUi, optional
        How the console shows the option.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestOption, ManifestOptionType
    >>> option = ManifestOption(name="duration", option_type=ManifestOptionType.INT, default=30)
    >>> option.to_dict()["option_type"], option.to_dict()["default"]
    ('int', 30)
    """

    name: str
    """Name of the option."""
    option_type: ManifestOptionType = Field(validation_alias=AliasChoices("option_type", "type"))
    """Type of the option's value (also read from `type`)."""
    default: Any = None
    """Default value of the option."""
    description: str = ""
    """Description of the option."""
    required: bool = False
    """Whether runs must set the option."""
    local_only: bool = False
    """
    Whether only local runs use the option, so it is never sent to the platform.

    A required option can't be local only.
    """
    additional_attributes: dict[str, Any] | None = None
    """
    Attributes that constrain the option's value in the console, by option type and control.

    `min_length` and `max_length` for a string input; `min`, `max` and `step` for a number input or slider
    (required for a slider); `values` for a select or multiselect (required).
    """
    ui: ManifestOptionUi | None = None
    """How the console shows the option."""


class ManifestValidation(FicoModel):
    """
    How strictly the workspace's options are validated.

    You can import `ManifestValidation` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestValidation
    ```

    Attributes
    ----------
    enforce : str, default="none"
        Which option rules a run must follow to be created: `none` checks no rule, and `all` checks every rule.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestValidation
    >>> ManifestValidation(enforce="all").to_dict()
    {'enforce': 'all'}
    """

    enforce: str = "none"
    """Which option rules a run must follow to be created: `none` checks no rule, and `all` checks every rule."""


class ManifestOptions(FicoModel):
    """
    Options that the workspace accepts, and how they are validated.

    You can import `ManifestOptions` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestOptions
    ```

    Attributes
    ----------
    strict : bool, default=False
        Whether runs may only set the listed options.
    validation : ManifestValidation, optional
        How strictly the options are validated.
    items : list of ManifestOption, optional
        The options.
    format : list of str, optional
        How runs pass the options to the workspace as command-line arguments: for each option, every entry becomes
        an argument, with `{{name}}` and `{{value}}` replaced by the option's name and value. For example,
        `["--{{name}}={{value}}"]` passes `--duration=30`. When it is not set, local runs pass `-duration 30`, and
        the platform `-duration=30`.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestOption, ManifestOptions, ManifestOptionType
    >>> options = ManifestOptions(
    ...     strict=True,
    ...     items=[ManifestOption(name="duration", option_type=ManifestOptionType.INT)],
    ...     format=["--{{name}}={{value}}"],
    ... )
    >>> options.to_dict()["format"]
    ['--{{name}}={{value}}']
    """

    strict: bool = False
    """Whether runs may only set the listed options."""
    validation: ManifestValidation | None = None
    """How strictly the options are validated."""
    items: list[ManifestOption] | None = None
    """The options."""
    format: list[str] | None = None
    """
    How runs pass the options to the workspace as command-line arguments.

    For each option, every entry becomes an argument, with `{{name}}` and `{{value}}` replaced by the option's
    name and value. For example, `["--{{name}}={{value}}"]` passes `--duration=30`. When it is not set, local runs
    pass `-duration 30`, and the platform `-duration=30`.
    """


class ManifestContentMultiFileInput(FicoModel):
    """
    Where a multi-file workspace reads its input.

    You can import `ManifestContentMultiFileInput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestContentMultiFileInput
    ```

    Attributes
    ----------
    path : str, default="inputs/"
        Directory the workspace reads its input files from, relative to the workspace.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestContentMultiFileInput
    >>> ManifestContentMultiFileInput().path
    'inputs/'
    """

    path: str = "inputs/"
    """Directory the workspace reads its input files from, relative to the workspace. Defaults to `inputs/`."""


class ManifestContentMultiFileOutput(FicoModel):
    """
    Where a multi-file workspace writes its metrics, assets and solutions.

    You can import `ManifestContentMultiFileOutput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestContentMultiFileOutput
    ```

    Attributes
    ----------
    metrics : str, default="outputs/metrics.json"
        File the workspace writes its metrics to, relative to the workspace.
    assets : str, default="outputs/assets.json"
        File the workspace writes its assets to, relative to the workspace.
    solutions : str, default="outputs/solutions/"
        Directory the workspace writes its solution files to, relative to the workspace.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestContentMultiFileOutput
    >>> ManifestContentMultiFileOutput(solutions="results/").to_dict()
    {'metrics': 'outputs/metrics.json', 'assets': 'outputs/assets.json', 'solutions': 'results/'}
    """

    metrics: str = "outputs/metrics.json"
    """File the workspace writes its metrics to, relative to the workspace. Defaults to `outputs/metrics.json`."""
    assets: str = "outputs/assets.json"
    """File the workspace writes its assets to, relative to the workspace. Defaults to `outputs/assets.json`."""
    solutions: str = "outputs/solutions/"
    """Directory the workspace writes its solution files to, relative to it. Defaults to `outputs/solutions/`."""


class ManifestContentMultiFile(FicoModel):
    """
    Input and output locations of a multi-file workspace.

    You can import `ManifestContentMultiFile` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestContentMultiFile
    ```

    Attributes
    ----------
    input : ManifestContentMultiFileInput, default=ManifestContentMultiFileInput()
        Where the workspace reads its input.
    output : ManifestContentMultiFileOutput, default=ManifestContentMultiFileOutput()
        Where the workspace writes its output.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestContentMultiFile, ManifestContentMultiFileInput
    >>> ManifestContentMultiFile(input=ManifestContentMultiFileInput(path="data/")).to_dict()["input"]
    {'path': 'data/'}
    """

    input: ManifestContentMultiFileInput = Field(default_factory=ManifestContentMultiFileInput)
    """Where the workspace reads its input."""
    output: ManifestContentMultiFileOutput = Field(default_factory=ManifestContentMultiFileOutput)
    """Where the workspace writes its output."""


class ManifestContent(FicoModel):
    """
    Format of the workspace's input and output content.

    You can import `ManifestContent` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestContent
    ```

    Attributes
    ----------
    format : ContentFormat, default=ContentFormat.JSON
        Format of the workspace's input and output: `JSON` reads JSON from stdin and writes it to stdout, and
        `MULTI_FILE` reads and writes files.
    multi_file : ManifestContentMultiFile, optional
        Where a `MULTI_FILE` workspace reads and writes its files. Only for the `MULTI_FILE` format, which uses the
        default locations when it is not set (API: `multi-file`, also read from `multi_file`).

    Examples
    --------
    >>> from fico_sdk.decision import ContentFormat, ManifestContent
    >>> ManifestContent(format=ContentFormat.MULTI_FILE).to_dict()
    {'format': 'multi-file'}
    """

    format: ContentFormat = ContentFormat.JSON
    """
    Format of the workspace's input and output. Defaults to `JSON`.

    `JSON` reads JSON from stdin and writes it to stdout, and `MULTI_FILE` reads and writes files.
    """
    multi_file: ManifestContentMultiFile | None = Field(
        default=None,
        validation_alias=AliasChoices("multi-file", "multi_file"),
        serialization_alias="multi-file",
    )
    """
    Where a `MULTI_FILE` workspace reads and writes its files (API: `multi-file`, also read from `multi_file`).

    Only for the `MULTI_FILE` format, which uses the default locations when it is not set.
    """


class ManifestConfiguration(FicoModel):
    """
    Configuration of the workspace: its options and content format.

    You can import `ManifestConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestConfiguration
    ```

    Attributes
    ----------
    options : ManifestOptions, optional
        Options that the workspace accepts.
    content : ManifestContent, default=ManifestContent()
        Format of the workspace's input and output.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestConfiguration
    >>> ManifestConfiguration().to_dict()
    {'content': {'format': 'json'}}
    """

    options: ManifestOptions | None = None
    """Options that the workspace accepts."""
    content: ManifestContent = Field(default_factory=ManifestContent)
    """Format of the workspace's input and output."""


class ManifestExecution(FicoModel):
    """
    How to run the workspace: its entry point and working directory.

    You can import `ManifestExecution` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManifestExecution
    ```

    Attributes
    ----------
    entrypoint : str, optional
        Entry point of the workspace, relative to the workspace, e.g. `./solve.py`. When it is not set, it is
        `main.py`, `main` or `main.jar`, by the workspace's type.
    cwd : str, optional
        Working directory of the workspace, e.g. `./src/`.

    Examples
    --------
    >>> from fico_sdk.decision import ManifestExecution
    >>> ManifestExecution(entrypoint="./solve.py").to_dict()
    {'entrypoint': './solve.py'}
    """

    entrypoint: str | None = None
    """
    Entry point of the workspace, relative to the workspace, e.g. `./solve.py`.

    When it is not set, it is `main.py`, `main` or `main.jar`, by the workspace's type.
    """
    cwd: str | None = None
    """Working directory of the workspace, e.g. `./src/`."""


class Manifest(FicoModel):
    """
    A workspace manifest, `workspace.yaml`: how to build, push and run a workspace.

    `fico_sdk.decision.manifest.validate` reads one from a workspace's directory, and
    `fico_sdk.decision.manifest.write` writes one there. Only `files` is required: the other fields take the
    Rust SDK's defaults.

    You can import `Manifest` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Manifest
    ```

    Attributes
    ----------
    manifest_type : ManifestType, default=ManifestType.PYTHON
        Language or kind of the workspace (API: `type`).
    runtime : ManifestRuntime, default=ManifestRuntime.PYTHON
        Runtime image the workspace runs in.
    python : ManifestPython, optional
        Python settings, for Python workspaces.
    files : list of str
        Files and directories of the workspace to bundle, relative to the workspace's directory. Globs such as
        `configs/*.json` are supported, a trailing `/` stands for everything in a directory, and a leading `!`
        leaves out the files a pattern matches. At least one is required.
    configuration : ManifestConfiguration, default=ManifestConfiguration()
        Configuration of the workspace: its options and content format.
    build : ManifestBuild, optional
        How to build the workspace before it is pushed.
    pre_push : str, optional
        Command to run before the workspace is pushed, after the build command. It runs through the shell
        (`bash -c` on Linux and macOS, `cmd /c` on Windows) and must exit with status 0 for the push to go on
        (API: `pre-push`, also read from `pre_push`).
    execution : ManifestExecution, optional
        How to run the workspace.

    Examples
    --------
    >>> from fico_sdk.decision import Manifest
    >>> manifest = Manifest(files=["main.py", "src/"])
    >>> manifest.runtime
    <ManifestRuntime.PYTHON: 'ghcr.io/nextmv-io/runtime/python:3.11'>
    >>> manifest.to_dict()["configuration"]
    {'content': {'format': 'json'}}
    """

    manifest_type: ManifestType = Field(
        default=ManifestType.PYTHON,
        validation_alias=AliasChoices("type", "manifest_type"),
        serialization_alias="type",
    )
    """Language or kind of the workspace (API: `type`). Defaults to `PYTHON`."""
    runtime: ManifestRuntime = ManifestRuntime.PYTHON
    """Runtime image the workspace runs in. Defaults to the Python 3.11 runtime."""
    python: ManifestPython | None = None
    """Python settings, for Python workspaces."""
    files: list[str]
    """
    Files and directories of the workspace to bundle, relative to the workspace's directory.

    Globs such as `configs/*.json` are supported, a trailing `/` stands for everything in a directory, and a
    leading `!` leaves out the files a pattern matches. At least one is required.
    """
    configuration: ManifestConfiguration = Field(default_factory=ManifestConfiguration)
    """Configuration of the workspace: its options and content format."""
    build: ManifestBuild | None = None
    """How to build the workspace before it is pushed."""
    pre_push: str | None = Field(
        default=None,
        validation_alias=AliasChoices("pre-push", "pre_push"),
        serialization_alias="pre-push",
    )
    """
    Command to run before the workspace is pushed, after the build command (API: `pre-push`).

    It runs through the shell (`bash -c` on Linux and macOS, `cmd /c` on Windows) and must exit with status 0 for
    the push to go on. Also read from `pre_push`.
    """
    execution: ManifestExecution | None = None
    """How to run the workspace."""
