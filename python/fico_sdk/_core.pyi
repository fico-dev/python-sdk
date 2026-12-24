"""Type stubs for `fico_sdk._core`, the extension module built from the Rust bridge in `src/`.

Each binding is one Rust SDK function or method, named `<root>_<method>` or `<module>_<function>`. Arguments cross as
Python gives them: strings, paths, `bool`, `int` and `float` as they are, models and other data as JSON `bytes`, and raw
binary data as a `bytearray`. Results come back as JSON `bytes`, or as `None`, `bool`, `str` and `Path`.
"""

import builtins
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final, Protocol, Self, final, type_check_only

from _typeshed import StrPath

__all__ = [
    "ACCOUNT_HEADER",
    "API_KEY_ENV",
    "BROWSER_TIMEOUT",
    "Client",
    "DEFAULT_CALLBACK_PORT",
    "DEFAULT_ENDPOINT",
    "DEFAULT_ENVIRONMENT_ID",
    "DEFAULT_SESSION",
    "ENDPOINT_ENV",
    "HOME_ENV",
    "LATEST_ENVIRONMENT_ID",
    "Local",
    "PROFILE_ENV",
    "PendingLogin",
    "Platform",
    "RUST_SDK_VERSION",
    "Response",
    "RetryPolicy",
    "SCOPES",
    "Tool",
    "UV_ENV",
    "UV_VERSION",
    "VERSION",
    "auth_ensure_token",
    "auth_list_teams",
    "auth_login",
    "auth_login_profiles",
    "auth_logout",
    "auth_logout_profiles",
    "auth_resolve_team",
    "auth_sessions",
    "auth_sso_provider",
    "cache_clear",
    "cache_info",
    "client_paginate",
    "client_request",
    "config_config_delete_profile",
    "config_config_endpoint_oidc",
    "config_config_load",
    "config_config_masked",
    "config_config_path",
    "config_config_resolve",
    "config_config_save",
    "config_config_set_endpoint_oidc",
    "config_config_set_profile",
    "config_create_profile",
    "config_delete_profile",
    "config_email_domain",
    "config_env_from_process",
    "config_get_profile",
    "config_home_dir",
    "config_list_profiles",
    "config_mask_api_key",
    "experiment_status_is_terminal",
    "integration_without_provider_config",
    "local_clone_run",
    "local_compare_runs",
    "local_create_run",
    "local_delete_workspace",
    "local_execute_run",
    "local_follow_run_logs",
    "local_get_run",
    "local_get_run_information",
    "local_get_run_input",
    "local_get_run_logs",
    "local_get_run_visuals",
    "local_get_workspace",
    "local_list_runs",
    "local_list_workspaces",
    "local_register_workspace",
    "local_sync_workspace",
    "local_update_workspace",
    "local_workspace_registered",
    "manifest_init",
    "manifest_validate",
    "manifest_write",
    "mcp_serve_http",
    "mcp_serve_stdio",
    "platform_build_exists",
    "platform_cancel_run",
    "platform_clone_run",
    "platform_compare_runs",
    "platform_create_acceptance",
    "platform_create_account",
    "platform_create_build",
    "platform_create_ensemble",
    "platform_create_environment",
    "platform_create_input_set",
    "platform_create_integration",
    "platform_create_managed_input",
    "platform_create_run",
    "platform_create_scenario",
    "platform_create_secrets",
    "platform_create_shadow",
    "platform_create_sso",
    "platform_create_switchback",
    "platform_create_upload",
    "platform_create_workspace",
    "platform_delete_acceptance",
    "platform_delete_account",
    "platform_delete_build",
    "platform_delete_ensemble",
    "platform_delete_environment",
    "platform_delete_input_set",
    "platform_delete_integration",
    "platform_delete_managed_input",
    "platform_delete_run",
    "platform_delete_run_asset",
    "platform_delete_scenario",
    "platform_delete_secrets",
    "platform_delete_shadow",
    "platform_delete_sso",
    "platform_delete_sso_domain",
    "platform_delete_switchback",
    "platform_delete_workspace",
    "platform_disable_sso",
    "platform_enable_sso",
    "platform_environment_exists",
    "platform_follow_run_logs",
    "platform_from_profile",
    "platform_get_acceptance",
    "platform_get_account",
    "platform_get_build",
    "platform_get_ensemble",
    "platform_get_environment",
    "platform_get_input_set",
    "platform_get_integration",
    "platform_get_integration_health",
    "platform_get_managed_input",
    "platform_get_run",
    "platform_get_run_asset",
    "platform_get_run_information",
    "platform_get_run_input",
    "platform_get_run_logs",
    "platform_get_scenario",
    "platform_get_scenario_metadata",
    "platform_get_secrets",
    "platform_get_shadow",
    "platform_get_shadow_metadata",
    "platform_get_sso",
    "platform_get_switchback",
    "platform_get_switchback_metadata",
    "platform_get_workspace",
    "platform_integration_exists",
    "platform_list_acceptances",
    "platform_list_builds",
    "platform_list_ensembles",
    "platform_list_environments",
    "platform_list_input_sets",
    "platform_list_integrations",
    "platform_list_managed_inputs",
    "platform_list_run_assets",
    "platform_list_runs",
    "platform_list_scenarios",
    "platform_list_secrets",
    "platform_list_shadows",
    "platform_list_switchbacks",
    "platform_list_workspaces",
    "platform_push_workspace",
    "platform_run_console_url",
    "platform_start_shadow",
    "platform_start_switchback",
    "platform_stop_shadow",
    "platform_stop_switchback",
    "platform_track_run",
    "platform_update_acceptance",
    "platform_update_account",
    "platform_update_build",
    "platform_update_ensemble",
    "platform_update_environment",
    "platform_update_input_set",
    "platform_update_integration",
    "platform_update_managed_input",
    "platform_update_run",
    "platform_update_scenario",
    "platform_update_secrets",
    "platform_update_shadow",
    "platform_update_sso",
    "platform_update_switchback",
    "platform_update_workspace",
    "platform_upload_data",
    "platform_workspace_console_url",
    "platform_workspace_exists",
    "run_status_is_terminal",
    "runtime_load",
    "runtime_log",
    "runtime_write",
    "secrets_collection_without_values",
    "tool_call",
    "tool_tools",
    "uv_install",
    "uv_path",
]

VERSION: Final[str]
"""The version of this package, `fico-sdk`, from the bridge crate's `Cargo.toml`."""

RUST_SDK_VERSION: Final[str]
"""The version of the Rust SDK, `fico-sdk`, that the bridge is built on."""

# http.rs

@final
class Client:
    """A `fico_sdk::Client`."""

    def __new__(
        cls,
        base_url: str,
        bearer_token: str | None,
        user_agent: str | None,
        headers: Sequence[tuple[str, str]],
        timeout: float | None,
        connect_timeout: float | None,
        read_timeout: float | None,
        retry: RetryPolicy | None,
    ) -> Self: ...
    def with_bearer_token(self, token: str) -> Client: ...

@final
class RetryPolicy:
    """A `fico_sdk::RetryPolicy`."""

    def __new__(
        cls,
        max_retries: int | None,
        max_transport_retries: int | None,
        backoff_factor: float | None,
        jitter: float | None,
        max_backoff: float | None,
        statuses: Sequence[int] | None,
        methods: Sequence[str] | None,
    ) -> Self: ...
    @staticmethod
    def none() -> RetryPolicy: ...
    def __eq__(self, value: object, /) -> bool: ...

@final
class Response:
    """A `fico_sdk::Response`."""

    def status(self) -> int: ...
    def url(self) -> str: ...
    def header(self, name: str) -> str | None: ...
    def bytes(self) -> builtins.bytes: ...
    def text(self) -> str: ...
    def json(self) -> builtins.bytes: ...

def client_request(
    client: Client,
    method: str,
    path: str,
    query: bytes | None,
    json: bytes | None,
    body: bytes | None,
    headers: Sequence[tuple[str, str | None]],
    bearer_token: str | None,
    no_auth: bool,
    timeout: float | None,
    read_timeout: float | None,
    retry: RetryPolicy | None,
) -> Response: ...
def client_paginate(
    client: Client,
    path: str,
    query: bytes | None,
    headers: Sequence[tuple[str, str | None]],
    bearer_token: str | None,
    no_auth: bool,
    timeout: float | None,
    read_timeout: float | None,
    retry: RetryPolicy | None,
    items_key: str | None,
    max_pages: int | None,
) -> bytes: ...

# platform.rs

@final
class Platform:
    """A `fico_sdk::decision::platform::Platform`."""

    def __new__(cls, client: Client, home: StrPath | None, uv: StrPath | None, console_url: str | None) -> Self: ...

DEFAULT_ENVIRONMENT_ID: Final[str]
"""ID of a workspace's default environment."""

LATEST_ENVIRONMENT_ID: Final[str]
"""ID of the environment that runs a workspace's latest build."""

# acceptance.rs
def platform_create_acceptance(
    root: Platform,
    workspace_id: str,
    acceptance_id: str | None,
    name: str | None,
    description: str | None,
    baseline_environment_id: str,
    candidate_environment_id: str,
    input_set_id: str,
    metrics: bytes,
) -> bytes: ...
def platform_get_acceptance(root: Platform, workspace_id: str, acceptance_id: str, polling: bytes | None) -> bytes: ...
def platform_list_acceptances(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_acceptance(
    root: Platform,
    workspace_id: str,
    acceptance_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_acceptance(
    root: Platform,
    workspace_id: str,
    acceptance_id: str,
    polling: bytes | None,
) -> None: ...

# account.rs
def platform_create_account(root: Platform, name: str, admins: bytes) -> bytes: ...
def platform_get_account(root: Platform, account_id: str) -> bytes: ...
def platform_update_account(root: Platform, account_id: str, name: str | None) -> bytes: ...
def platform_delete_account(root: Platform, account_id: str) -> None: ...

# build.rs
def platform_create_build(
    root: Platform,
    workspace_id: str,
    build_id: str | None,
    name: str | None,
    description: str | None,
    exist_ok: bool,
) -> bytes: ...
def platform_get_build(root: Platform, workspace_id: str, build_id: str) -> bytes: ...
def platform_build_exists(root: Platform, workspace_id: str, build_id: str) -> bool: ...
def platform_list_builds(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_build(
    root: Platform,
    workspace_id: str,
    build_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_build(root: Platform, workspace_id: str, build_id: str) -> None: ...

# console.rs
def platform_run_console_url(root: Platform, workspace_id: str, run_id: str) -> str | None: ...
def platform_workspace_console_url(root: Platform, workspace_id: str) -> str | None: ...

# data.rs
def platform_upload_data(
    root: Platform,
    upload_url: str,
    data: bytes | None,
    data_file: StrPath | None,
    data_dir: StrPath | None,
    bytes: bytearray | None,
) -> None: ...

# ensemble.rs
def platform_create_ensemble(
    root: Platform,
    workspace_id: str,
    ensemble_id: str | None,
    name: str | None,
    description: str | None,
    run_groups: bytes,
    rules: bytes,
) -> bytes: ...
def platform_get_ensemble(root: Platform, workspace_id: str, ensemble_id: str) -> bytes: ...
def platform_list_ensembles(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_ensemble(
    root: Platform,
    workspace_id: str,
    ensemble_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_ensemble(root: Platform, workspace_id: str, ensemble_id: str) -> None: ...

# environment.rs
def platform_create_environment(
    root: Platform,
    workspace_id: str,
    build_id: str,
    environment_id: str | None,
    name: str | None,
    description: str | None,
    configuration: bytes | None,
    exist_ok: bool,
) -> bytes: ...
def platform_get_environment(root: Platform, workspace_id: str, environment_id: str) -> bytes: ...
def platform_environment_exists(root: Platform, workspace_id: str, environment_id: str) -> bool: ...
def platform_list_environments(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_environment(
    root: Platform,
    workspace_id: str,
    environment_id: str,
    name: str | None,
    description: str | None,
    build_id: str | None,
    configuration: bytes | None,
    locked: bool | None,
) -> bytes: ...
def platform_delete_environment(root: Platform, workspace_id: str, environment_id: str) -> None: ...

# input_set.rs
def platform_create_input_set(
    root: Platform,
    workspace_id: str,
    input_set_id: str | None,
    name: str | None,
    description: str | None,
    environment_id: str | None,
    start_time: str | None,
    end_time: str | None,
    maximum_runs: int | None,
    run_ids: bytes | None,
    inputs: bytes | None,
) -> bytes: ...
def platform_get_input_set(root: Platform, workspace_id: str, input_set_id: str) -> bytes: ...
def platform_list_input_sets(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_input_set(
    root: Platform,
    workspace_id: str,
    input_set_id: str,
    name: str | None,
    description: str | None,
    inputs: bytes | None,
) -> bytes: ...
def platform_delete_input_set(root: Platform, workspace_id: str, input_set_id: str, polling: bytes | None) -> None: ...

# integration.rs
def platform_create_integration(
    root: Platform,
    integration_id: str | None,
    name: str | None,
    description: str | None,
    is_global: bool,
    workspace_ids: bytes,
    integration_type: str,
    executable_types: bytes,
    provider: str,
    provider_config: bytes,
    exist_ok: bool,
) -> bytes: ...
def platform_get_integration(root: Platform, integration_id: str) -> bytes: ...
def platform_integration_exists(root: Platform, integration_id: str) -> bool: ...
def platform_list_integrations(root: Platform) -> bytes: ...
def platform_update_integration(
    root: Platform,
    integration_id: str,
    name: str | None,
    description: str | None,
    is_global: bool | None,
    workspace_ids: bytes | None,
    executable_types: bytes | None,
    provider_config: bytes | None,
) -> bytes: ...
def platform_delete_integration(root: Platform, integration_id: str) -> None: ...
def platform_get_integration_health(root: Platform, integration_id: str) -> bytes: ...

# managed_input.rs
def platform_create_managed_input(
    root: Platform,
    workspace_id: str,
    managed_input_id: str | None,
    name: str | None,
    description: str | None,
    upload_id: str | None,
    run_id: str | None,
    content_format: str | None,
) -> bytes: ...
def platform_get_managed_input(root: Platform, workspace_id: str, managed_input_id: str) -> bytes: ...
def platform_list_managed_inputs(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_managed_input(
    root: Platform,
    workspace_id: str,
    managed_input_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_managed_input(root: Platform, workspace_id: str, managed_input_id: str) -> None: ...

# run.rs
def platform_get_run(
    root: Platform,
    workspace_id: str,
    run_id: str,
    polling: bytes | None,
    output_dir: StrPath | None,
) -> bytes: ...
def platform_get_run_information(root: Platform, workspace_id: str, run_id: str) -> bytes: ...
def platform_get_run_input(root: Platform, workspace_id: str, run_id: str, output_dir: StrPath | None) -> bytes: ...
def platform_get_run_logs(root: Platform, workspace_id: str, run_id: str, polling: bytes | None) -> bytes: ...
def platform_list_runs(
    root: Platform,
    workspace_id: str,
    status: str | None,
    limit: int | None,
    start_time: str | None,
    end_time: str | None,
    include_experiment_runs: bool | None,
    include_shadow_runs: bool | None,
    include_ensemble_runs: bool | None,
) -> bytes: ...
def platform_update_run(
    root: Platform,
    workspace_id: str,
    run_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_cancel_run(root: Platform, workspace_id: str, run_id: str) -> None: ...
def platform_delete_run(root: Platform, workspace_id: str, run_id: str, polling: bytes | None) -> None: ...
def platform_create_run(
    root: Platform,
    workspace_id: str,
    input: bytes | None,
    input_file: StrPath | None,
    input_dir: StrPath | None,
    managed_input_id: str | None,
    upload_id: str | None,
    environment_id: str | None,
    name: str | None,
    description: str | None,
    options: bytes,
    configuration: bytes | None,
) -> bytes: ...
def platform_clone_run(
    root: Platform,
    workspace_id: str,
    run_id: str,
    input: bytes | None,
    input_file: StrPath | None,
    input_dir: StrPath | None,
    managed_input_id: str | None,
    upload_id: str | None,
    environment_id: str | None,
    name: str | None,
    description: str | None,
    options: bytes,
    configuration: bytes | None,
) -> bytes: ...
def platform_compare_runs(root: Platform, workspace_id: str, run_ids: bytes) -> bytes: ...
def platform_track_run(
    root: Platform,
    workspace_id: str,
    tracked_run: bytes,
    environment_id: str | None,
    content_format: str | None,
) -> bytes: ...

# run_asset.rs
def platform_list_run_assets(root: Platform, workspace_id: str, run_id: str) -> bytes: ...
def platform_get_run_asset(
    root: Platform,
    workspace_id: str,
    run_id: str,
    asset_id: str,
    output_file: StrPath | None,
) -> bytes: ...
def platform_delete_run_asset(root: Platform, workspace_id: str, run_id: str, asset_id: str) -> None: ...

# scenario.rs
def platform_create_scenario(
    root: Platform,
    workspace_id: str,
    scenario_id: str | None,
    name: str | None,
    description: str | None,
    scenarios: bytes,
    repetitions: int | None,
) -> bytes: ...
def platform_get_scenario(root: Platform, workspace_id: str, scenario_id: str, polling: bytes | None) -> bytes: ...
def platform_list_scenarios(root: Platform, workspace_id: str) -> bytes: ...
def platform_get_scenario_metadata(root: Platform, workspace_id: str, scenario_id: str) -> bytes: ...
def platform_update_scenario(
    root: Platform,
    workspace_id: str,
    scenario_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_scenario(root: Platform, workspace_id: str, scenario_id: str, polling: bytes | None) -> None: ...

# secrets.rs
def platform_create_secrets(
    root: Platform,
    workspace_id: str,
    collection_id: str | None,
    name: str | None,
    description: str | None,
    secrets: bytes,
) -> bytes: ...
def platform_get_secrets(root: Platform, workspace_id: str, collection_id: str) -> bytes: ...
def platform_list_secrets(root: Platform, workspace_id: str) -> bytes: ...
def platform_update_secrets(
    root: Platform,
    workspace_id: str,
    collection_id: str,
    name: str | None,
    description: str | None,
    secrets: bytes | None,
    keep_existing: bool,
) -> bytes: ...
def platform_delete_secrets(root: Platform, workspace_id: str, collection_id: str) -> None: ...

# shadow.rs
def platform_create_shadow(
    root: Platform,
    workspace_id: str,
    shadow_id: str | None,
    name: str | None,
    description: str | None,
    comparisons: bytes,
    termination_events: bytes,
    start_events: bytes | None,
) -> bytes: ...
def platform_get_shadow(root: Platform, workspace_id: str, shadow_id: str) -> bytes: ...
def platform_list_shadows(root: Platform, workspace_id: str) -> bytes: ...
def platform_get_shadow_metadata(root: Platform, workspace_id: str, shadow_id: str) -> bytes: ...
def platform_start_shadow(root: Platform, workspace_id: str, shadow_id: str) -> None: ...
def platform_stop_shadow(
    root: Platform,
    workspace_id: str,
    shadow_id: str,
    intent: str,
    polling: bytes | None,
) -> None: ...
def platform_update_shadow(
    root: Platform,
    workspace_id: str,
    shadow_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_shadow(root: Platform, workspace_id: str, shadow_id: str, polling: bytes | None) -> None: ...

# sso.rs
def platform_create_sso(
    root: Platform,
    allow_non_domain_users: bool,
    enabled: bool,
    metadata_url: str | None,
    metadata_document: str | None,
) -> None: ...
def platform_get_sso(root: Platform) -> bytes: ...
def platform_enable_sso(root: Platform) -> None: ...
def platform_disable_sso(root: Platform) -> None: ...
def platform_update_sso(
    root: Platform,
    metadata_url: str | None,
    metadata_document: str | None,
    enabled: bool | None,
    allow_non_domain_users: bool | None,
) -> None: ...
def platform_delete_sso(root: Platform) -> None: ...
def platform_delete_sso_domain(root: Platform, domain: str) -> None: ...

# switchback.rs
def platform_create_switchback(
    root: Platform,
    workspace_id: str,
    switchback_id: str | None,
    name: str | None,
    description: str | None,
    comparison: bytes,
    unit_duration_minutes: float,
    units: int,
    start: str | None,
) -> bytes: ...
def platform_get_switchback(root: Platform, workspace_id: str, switchback_id: str) -> bytes: ...
def platform_list_switchbacks(root: Platform, workspace_id: str) -> bytes: ...
def platform_get_switchback_metadata(root: Platform, workspace_id: str, switchback_id: str) -> bytes: ...
def platform_start_switchback(root: Platform, workspace_id: str, switchback_id: str) -> None: ...
def platform_stop_switchback(
    root: Platform,
    workspace_id: str,
    switchback_id: str,
    intent: str,
    polling: bytes | None,
) -> None: ...
def platform_update_switchback(
    root: Platform,
    workspace_id: str,
    switchback_id: str,
    name: str | None,
    description: str | None,
) -> bytes: ...
def platform_delete_switchback(
    root: Platform,
    workspace_id: str,
    switchback_id: str,
    polling: bytes | None,
) -> None: ...

# upload.rs
def platform_create_upload(root: Platform, workspace_id: str) -> bytes: ...

# workspace.rs
def platform_create_workspace(
    root: Platform,
    workspace_id: str | None,
    name: str | None,
    description: str | None,
    is_workflow: bool | None,
    default_environment_id: str | None,
    default_experiment_environment: str | None,
    exist_ok: bool,
) -> bytes: ...
def platform_get_workspace(root: Platform, workspace_id: str) -> bytes: ...
def platform_workspace_exists(root: Platform, workspace_id: str) -> bool: ...
def platform_list_workspaces(root: Platform) -> bytes: ...
def platform_update_workspace(
    root: Platform,
    workspace_id: str,
    name: str | None,
    description: str | None,
    default_environment_id: str | None,
    default_experiment_environment: str | None,
    settings: bytes | None,
    locked: bool | None,
) -> bytes: ...
def platform_delete_workspace(root: Platform, workspace_id: str, polling: bytes | None) -> None: ...

# local.rs

@final
class Local:
    """A `fico_sdk::decision::local::Local`."""

    def __new__(
        cls,
        home: StrPath | None,
        uv: StrPath | None,
        executor: tuple[StrPath, list[str]] | None,
    ) -> Self: ...

# run.rs
def local_create_run(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    input: bytes | None,
    input_file: StrPath | None,
    input_dir: StrPath | None,
    content_format: str | None,
    name: str | None,
    description: str | None,
    options: bytes,
) -> bytes: ...
def local_get_run(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    run_id: str,
    polling: bytes | None,
    output_dir: StrPath | None,
) -> bytes: ...
def local_get_run_information(root: Local, workspace_id: str | None, src: StrPath | None, run_id: str) -> bytes: ...
def local_get_run_input(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    run_id: str,
    output_dir: StrPath | None,
) -> bytes: ...
def local_get_run_logs(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    run_id: str,
    polling: bytes | None,
) -> bytes: ...
def local_list_runs(root: Local, workspace_id: str | None, src: StrPath | None, status: str | None) -> bytes: ...
def local_clone_run(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    run_id: str,
    input: bytes | None,
    input_file: StrPath | None,
    input_dir: StrPath | None,
    content_format: str | None,
    name: str | None,
    description: str | None,
    options: bytes,
) -> bytes: ...
def local_compare_runs(root: Local, workspace_id: str | None, src: StrPath | None, run_ids: bytes) -> bytes: ...
def local_get_run_visuals(root: Local, workspace_id: str | None, src: StrPath | None, run_id: str) -> bytes: ...

# workspace.rs
def local_delete_workspace(root: Local, workspace_id: str | None, src: StrPath | None) -> None: ...
def local_get_workspace(root: Local, workspace_id: str | None, src: StrPath | None) -> bytes: ...
def local_list_workspaces(root: Local) -> bytes: ...
def local_register_workspace(root: Local, src: StrPath, workspace_id: str | None, description: str | None) -> bytes: ...
def local_workspace_registered(root: Local, workspace_id: str | None, src: StrPath | None) -> bool: ...
def local_update_workspace(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    description: str | None,
    new_workspace_id: str | None,
) -> bytes: ...
def local_sync_workspace(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    platform: Platform,
    platform_workspace_id: str,
    run_ids: bytes,
    environment_id: str | None,
) -> bytes: ...

# executor.rs
def local_execute_run(root: Local, payload: str) -> None: ...

# modules.rs

UV_VERSION: Final[str]
"""The version of the SDK's pinned `uv`."""

UV_ENV: Final[str]
"""The environment variable that names the `uv` binary to use instead of the SDK's own."""

def manifest_init(
    workspace_dir: StrPath | None,
    manifest_type: str,
    content_format: str,
    with_options: bool,
    overwrite: bool,
) -> Path: ...
def manifest_validate(workspace_dir: StrPath | None) -> bytes: ...
def manifest_write(workspace_dir: StrPath, manifest: bytes) -> Path: ...
def cache_info(home: StrPath | None) -> bytes: ...
def cache_clear(home: StrPath | None) -> bytes: ...
def uv_install(home: StrPath | None) -> bytes: ...
def uv_path(home: StrPath | None) -> Path | None: ...
def runtime_load(workspace_dir: StrPath | None, args: bytes | None, input_path: StrPath | None) -> bytes: ...
def runtime_write(
    workspace_dir: StrPath | None,
    output: bytes | None,
    output_files: bytes,
    metrics: bytes | None,
    assets: bytes | None,
    options: bytes | None,
    output_dir: StrPath | None,
) -> None: ...
def runtime_log(message: str) -> None: ...
def secrets_collection_without_values(collection: bytes) -> bytes: ...
def integration_without_provider_config(integration: bytes) -> bytes: ...
def run_status_is_terminal(status: str) -> bool: ...
def experiment_status_is_terminal(status: str) -> bool: ...

# config.rs

DEFAULT_ENDPOINT: Final[str | None]
"""The default platform endpoint, or `None` when there is none."""

ACCOUNT_HEADER: Final[str]
"""The header that carries a PKCE profile's team ID."""

DEFAULT_SESSION: Final[str]
"""The session of PKCE profiles that set none."""

HOME_ENV: Final[str]
"""The environment variable with the FICO home."""

PROFILE_ENV: Final[str]
"""The environment variable with a profile name."""

ENDPOINT_ENV: Final[str]
"""The environment variable with an endpoint."""

API_KEY_ENV: Final[str]
"""The environment variable with an API key."""

def config_home_dir() -> Path: ...
def config_env_from_process() -> tuple[str | None, str | None, str | None]: ...
def config_config_path(home: StrPath | None) -> Path: ...
def config_config_load(home: StrPath | None) -> bytes: ...
def config_config_save(config: bytes, home: StrPath | None) -> None: ...
def config_config_masked(config: bytes) -> bytes: ...
def config_config_set_profile(config: bytes, name: str, profile: bytes, make_default: bool) -> tuple[bytes, bytes]: ...
def config_config_delete_profile(config: bytes, name: str, new_default: str | None) -> tuple[bytes, bytes]: ...
def config_config_set_endpoint_oidc(config: bytes, endpoint: str, oidc: bytes) -> tuple[bytes, bool]: ...
def config_config_endpoint_oidc(config: bytes, endpoint: str) -> bytes | None: ...
def config_config_resolve(
    config: bytes,
    profile: str | None,
    env_profile: str | None,
    env_endpoint: str | None,
    env_api_key: str | None,
) -> bytes | None: ...
def config_mask_api_key(api_key: str) -> str: ...
def config_email_domain(email: str) -> str | None: ...
def config_get_profile(home: StrPath | None, name: str) -> bytes: ...
def config_list_profiles(home: StrPath | None) -> bytes: ...
def config_create_profile(
    home: StrPath | None,
    name: str,
    api_key: str | None,
    endpoint: str | None,
    auth_session: str | None,
    sso_email: str | None,
    oidc_discovery_url: str | None,
    client_id: str | None,
    team: str | None,
    make_default: bool,
    on_login: Callable[[PendingLogin], object] | None,
) -> tuple[bytes, BaseException | None]: ...
def config_delete_profile(
    home: StrPath | None, name: str, new_default: str | None
) -> tuple[bytes, BaseException | None]: ...
def platform_from_profile(
    profile: str | None,
    home: StrPath | None,
    env_profile: str | None,
    env_endpoint: str | None,
    env_api_key: str | None,
) -> Platform: ...

# auth.rs

BROWSER_TIMEOUT: Final[float]
"""How long a login waits for the browser, in seconds."""

DEFAULT_CALLBACK_PORT: Final[int]
"""The login's callback port when the endpoint's OIDC settings set none."""

SCOPES: Final[str]
"""The scopes a login asks for."""

@final
class PendingLogin:
    """A `fico_sdk::auth::PendingLogin`, or the snapshot of one that `on_login` gets, which can't complete."""

    @property
    def authorization_url(self) -> str: ...
    @property
    def redirect_uri(self) -> str: ...
    @property
    def sso_lookup_failed(self) -> bool: ...
    @property
    def session(self) -> bytes: ...
    def with_timeout(self, timeout: float) -> None: ...
    def complete(self) -> bytes: ...

def auth_sessions(config: bytes, profile: str | None) -> bytes: ...
def auth_login(home: StrPath | None, session: bytes, force: bool) -> PendingLogin: ...
def auth_ensure_token(home: StrPath | None, session: bytes) -> str: ...
def auth_logout(home: StrPath | None, session: str) -> bool: ...
def auth_sso_provider(endpoint: str, domain: str) -> str | None: ...
def auth_list_teams(client: Client) -> bytes: ...
def auth_resolve_team(teams: bytes, name: str) -> bytes: ...
def auth_login_profiles(
    home: StrPath | None,
    profile: str | None,
    force: bool,
    on_login: Callable[[PendingLogin], object] | None,
) -> tuple[bytes, list[BaseException | None]]: ...
def auth_logout_profiles(home: StrPath | None, profile: str | None) -> tuple[bytes, list[BaseException | None]]: ...

# logs.rs

def platform_follow_run_logs(
    root: Platform,
    workspace_id: str,
    run_id: str,
    polling: bytes | None,
    on_entry: Callable[[bytes], object] | None,
) -> None: ...
def local_follow_run_logs(
    root: Local,
    workspace_id: str | None,
    src: StrPath | None,
    run_id: str,
    polling: bytes | None,
    on_line: Callable[[str], object] | None,
) -> None: ...

# push.rs

def platform_push_workspace(
    root: Platform,
    workspace_id: str,
    src: StrPath | None,
    manifest: StrPath | None,
    no_cache: bool,
    progress: Callable[[bytes], object] | None,
) -> None: ...

# mcp.rs

def mcp_serve_stdio(
    local: Local, profile: str | None, home: StrPath | None, mode: str, read_only: bool, admin: bool
) -> None: ...
def mcp_serve_http(
    host: str,
    port: int,
    allowed_hosts: Sequence[str] | None,
    allowed_origins: Sequence[str] | None,
    profile: str | None,
    home: StrPath | None,
    mode: str,
    read_only: bool,
    admin: bool,
) -> None: ...

# tool.rs

@final
class Tool:
    """A `fico_sdk::tool::Tool`, one row of the catalog."""

    @property
    def name(self) -> str: ...
    @property
    def title(self) -> str | None: ...
    @property
    def description(self) -> str: ...
    @property
    def input_schema(self) -> bytes: ...
    @property
    def is_local_only(self) -> bool: ...
    @property
    def is_read_only(self) -> bool: ...
    @property
    def is_read_only_in_remote_mode(self) -> bool: ...
    @property
    def is_destructive(self) -> bool: ...

def tool_tools() -> list[Tool]: ...
def tool_call(tool: Tool, arguments: bytes | None, platform: Platform | None, local: Local | None) -> bytes: ...

# testing.rs, built with the `testing` feature only

@type_check_only
class _Testing(Protocol):
    def panic(self, message: str, in_runtime: bool) -> None: ...
    def sleep(self, seconds: float) -> None: ...
    def emit(self, count: int, delay: float, callback: Callable[[int], object]) -> int: ...
    def emits_cancelled(self) -> int: ...
    def wakeups(self) -> int: ...
    def tool_error(self, kind: str, message: str) -> None: ...
    def schema(self, type_name: str) -> bytes | None: ...
    def round_trip(self, type_name: str, data: bytes) -> bytes: ...

_testing: _Testing
"""The bridge's test helpers (`src/testing.rs`)."""
