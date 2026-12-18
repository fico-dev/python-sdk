"""The build models of `fico_sdk.decision`, from the Rust SDK's `decision/types/build.rs`."""

from datetime import datetime
from typing import Any

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.account import AccountMemberRole
from fico_sdk.decision._types.manifest import ControlType, ManifestOptionType
from fico_sdk.decision._types.run import ContentFormat

__all__ = [
    "Build",
    "BuildExecutable",
    "BuildExecutableRequirements",
    "BuildIoConfiguration",
    "BuildMultiFile",
    "BuildMultiFileOutput",
    "BuildOption",
    "BuildOptionUi",
    "BuildOptions",
    "BuildOptionsFormat",
    "BuildOptionsValidation",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class BuildMultiFileOutput(FicoModel):
    """
    Where a multi-file build writes its output.

    You can import `BuildMultiFileOutput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildMultiFileOutput
    ```

    Attributes
    ----------
    metrics_path : str, optional
        File the binary writes its metrics to.
    assets_path : str, optional
        File the binary writes its assets to.
    solutions_path : str, optional
        Directory the binary writes its solution files to.
    """

    model_config = ConfigDict(frozen=True)

    metrics_path: str | None = None
    """File the binary writes its metrics to."""
    assets_path: str | None = None
    """File the binary writes its assets to."""
    solutions_path: str | None = None
    """Directory the binary writes its solution files to."""


class BuildMultiFile(FicoModel):
    """
    Where a multi-file build reads its input and writes its output.

    You can import `BuildMultiFile` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildMultiFile
    ```

    Attributes
    ----------
    input_path : str, optional
        Directory the binary reads its input files from, relative to its
        working directory.
    output_configuration : BuildMultiFileOutput, optional
        Where the binary writes its output.
    """

    model_config = ConfigDict(frozen=True)

    input_path: str | None = None
    """Directory the binary reads its input files from, relative to its working directory."""
    output_configuration: BuildMultiFileOutput | None = None
    """Where the binary writes its output."""


class BuildIoConfiguration(FicoModel):
    """
    Format of a build's input and output.

    You can import `BuildIoConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildIoConfiguration
    ```

    Attributes
    ----------
    format : ContentFormat
        Format of the input and output.
    multi_file : BuildMultiFile, optional
        Where a multi-file binary reads its input and writes its output.
    """

    model_config = ConfigDict(frozen=True)

    format: ContentFormat
    """Format of the input and output."""
    multi_file: BuildMultiFile | None = None
    """Where a multi-file binary reads its input and writes its output."""


class BuildOptionUi(FicoModel):
    """
    How the console shows a build's option.

    You can import `BuildOptionUi` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildOptionUi
    ```

    Attributes
    ----------
    control_type : ControlType, optional
        Console control that edits the option.
    hidden_from : list of AccountMemberRole, optional
        Account roles that the console hides the option from.
    display_name : str, optional
        Name that the console shows for the option.
    """

    model_config = ConfigDict(frozen=True)

    control_type: ControlType | None = None
    """Console control that edits the option."""
    hidden_from: list[AccountMemberRole] | None = None
    """Account roles that the console hides the option from."""
    display_name: str | None = None
    """Name that the console shows for the option."""


class BuildOption(FicoModel):
    """
    An option that a build's binary accepts.

    You can import `BuildOption` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildOption
    ```

    Attributes
    ----------
    name : str
        Name of the option.
    description : str, default=""
        Description of the option.
    option_type : ManifestOptionType
        Type of the option's value.
    required : bool, default=False
        Whether runs must set the option.
    default : Any, optional
        Default value of the option.
    additional_attributes : dict, optional
        Attributes that constrain the option's value in the console, such as
        `min` and `max`.
    ui : BuildOptionUi, optional
        How the console shows the option.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the option."""
    description: str = ""
    """Description of the option."""
    option_type: ManifestOptionType
    """Type of the option's value."""
    required: bool = False
    """Whether runs must set the option."""
    default: Any = None
    """Default value of the option."""
    additional_attributes: dict[str, Any] | None = None
    """Attributes that constrain the option's value in the console, such as `min` and `max`."""
    ui: BuildOptionUi | None = None
    """How the console shows the option."""


class BuildOptionsFormat(FicoModel):
    """
    How runs pass a build's options to its binary as command-line arguments.

    You can import `BuildOptionsFormat` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildOptionsFormat
    ```

    Attributes
    ----------
    template : list of str
        For each option, every entry becomes an argument, with `{{name}}` and
        `{{value}}` replaced by the option's name and value.
    """

    model_config = ConfigDict(frozen=True)

    template: list[str]
    """For each option, every entry becomes an argument, with `{{name}}` and `{{value}}` replaced by the option's name
    and value."""


class BuildOptionsValidation(FicoModel):
    """
    How strictly a build's options are validated.

    You can import `BuildOptionsValidation` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildOptionsValidation
    ```

    Attributes
    ----------
    enforce : str
        Which option rules a run must follow to be created: `none` checks no
        rule, and `all` checks every rule.
    """

    model_config = ConfigDict(frozen=True)

    enforce: str
    """Which option rules a run must follow to be created: `none` checks no rule, and `all` checks every rule."""


class BuildOptions(FicoModel):
    """
    Options that a build's binary accepts, and how they are validated.

    You can import `BuildOptions` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildOptions
    ```

    Attributes
    ----------
    strict : bool, default=False
        Whether runs may only set the listed options.
    validation : BuildOptionsValidation, optional
        How strictly the options are validated.
    format : BuildOptionsFormat, optional
        How runs pass the options to the binary as command-line arguments.
    items : list of BuildOption, default=[]
        The options.
    """

    model_config = ConfigDict(frozen=True)

    strict: bool = False
    """Whether runs may only set the listed options."""
    validation: BuildOptionsValidation | None = None
    """How strictly the options are validated."""
    format: BuildOptionsFormat | None = None
    """How runs pass the options to the binary as command-line arguments."""
    items: list[BuildOption] = []
    """The options."""


class BuildExecutableRequirements(FicoModel):
    """
    What a build's binary needs to run.

    Its type, runtime, entry point, options and the format of its input and
    output, as push sent them from the manifest.

    You can import `BuildExecutableRequirements` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildExecutableRequirements
    ```

    Attributes
    ----------
    executable_type : str
        Type of the binary, from the manifest's `type`, e.g. `go` or
        `python`.
    runtime : str
        Runtime the binary runs in, from the manifest's `runtime`, e.g.
        `ghcr.io/nextmv-io/runtime/default:latest`.
    entrypoint : str, optional
        File that runs the binary, relative to its directory, from the
        manifest's `execution.entrypoint`.
    working_directory : str, optional
        Directory the binary runs in, relative to its directory, from the
        manifest's `execution.cwd`.
    options : BuildOptions, optional
        Options the binary accepts, from the manifest's
        `configuration.options`, without the local-only ones.
    io_configuration : BuildIoConfiguration, optional
        Format of the binary's input and output, from the manifest's
        `configuration.content`.
    """

    model_config = ConfigDict(frozen=True)

    executable_type: str
    """Type of the binary, from the manifest's `type`, e.g. `go` or `python`."""
    runtime: str
    """Runtime the binary runs in, from the manifest's `runtime`, e.g. `ghcr.io/nextmv-io/runtime/default:latest`."""
    entrypoint: str | None = None
    """File that runs the binary, relative to its directory, from the manifest's `execution.entrypoint`."""
    working_directory: str | None = None
    """Directory the binary runs in, relative to its directory, from the manifest's `execution.cwd`."""
    options: BuildOptions | None = None
    """Options the binary accepts, from the manifest's `configuration.options`, without the local-only ones."""
    io_configuration: BuildIoConfiguration | None = None
    """Format of the binary's input and output, from the manifest's `configuration.content`."""


class BuildExecutable(FicoModel):
    """
    The binary a build runs.

    You can import `BuildExecutable` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildExecutable
    ```

    Attributes
    ----------
    executable_id : str
        ID of the binary (API: `id`).
    user_email : str
        Email of the user who uploaded the binary.
    uploaded_at : datetime
        When the binary was uploaded.
    requirements : BuildExecutableRequirements
        What the binary needs to run.
    """

    model_config = ConfigDict(frozen=True)

    executable_id: str = Field(validation_alias=AliasChoices("id", "executable_id"), serialization_alias="id")
    """ID of the binary (API: `id`)."""
    user_email: str
    """Email of the user who uploaded the binary."""
    uploaded_at: datetime
    """When the binary was uploaded."""
    requirements: BuildExecutableRequirements
    """What the binary needs to run."""


class Build(FicoModel):
    """
    A build: an immutable snapshot of a workspace's binary (a version in the API).

    `Platform.create_build` makes one from the binary of the workspace's
    last push, and an environment runs it.

    You can import `Build` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Build
    ```

    Attributes
    ----------
    build_id : str
        ID of the build (API: `id`).
    workspace_id : str
        ID of the workspace the build belongs to (API: `application_id`).
    name : str
        Name of the build.
    description : str
        Description of the build.
    executable : BuildExecutable, optional
        The binary the build runs. The platform leaves it out when the build
        has none.
    created_at : datetime
        When the build was created.
    updated_at : datetime
        When the build was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import Build
    >>> build = Build.from_dict(
    ...     {
    ...         "id": "build-1",
    ...         "application_id": "routing",
    ...         "name": "First build",
    ...         "description": "",
    ...         "created_at": "2026-10-01T12:00:00Z",
    ...         "updated_at": "2026-10-01T12:00:00Z",
    ...     }
    ... )
    >>> build.build_id, build.workspace_id
    ('build-1', 'routing')
    >>> build.created_at.year
    2026
    """

    model_config = ConfigDict(frozen=True)

    build_id: str = Field(validation_alias=AliasChoices("id", "build_id"), serialization_alias="id")
    """ID of the build (API: `id`)."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace the build belongs to (API: `application_id`)."""
    name: str
    """Name of the build."""
    description: str
    """Description of the build."""
    executable: BuildExecutable | None = None
    """The binary the build runs. The platform leaves it out when the build has none."""
    created_at: datetime
    """When the build was created."""
    updated_at: datetime
    """When the build was last updated."""
