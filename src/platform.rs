//! The bindings of `Platform`: its constructor, one `bind!` line per method,
//! in the order of the Rust SDK's files, and the constants of
//! `decision::platform`.
//!
//! `push_workspace` and `follow_run_logs` take callbacks, so they are
//! hand-written, in `push.rs` and `logs.rs`.

use std::ops::Deref;
use std::path::PathBuf;

use fico_sdk::decision::platform::*;
use fico_sdk::decision::*;
use pyo3::Borrowed;
use pyo3::prelude::*;
use serde_json::Value;

use crate::http::PyClient;
use crate::{add_functions, bind};

/// `_core.Platform`: a `fico_sdk::decision::platform::Platform`. Cheap to
/// clone, and safe to share between threads.
#[pyclass(frozen, module = "fico_sdk._core", name = "Platform")]
pub(crate) struct PyPlatform(pub(crate) Platform);

#[pymethods]
impl PyPlatform {
    /// `Platform::new(client)`, then `with_home`, `with_uv` and
    /// `with_console_url` for the arguments that are set. Makes no request.
    #[new]
    fn new(
        client: &Bound<'_, PyClient>,
        home: Option<PathBuf>,
        uv: Option<PathBuf>,
        console_url: Option<String>,
    ) -> Self {
        let mut platform = Platform::new(client.get().0.clone());
        if let Some(home) = home {
            platform = platform.with_home(home);
        }
        if let Some(uv) = uv {
            platform = platform.with_uv(uv);
        }
        if let Some(console_url) = console_url {
            platform = platform.with_console_url(console_url);
        }
        PyPlatform(platform)
    }
}

/// A `_core.Platform` argument, cloned so that the call owns it. It
/// dereferences to the `Platform`.
pub(crate) struct PlatformArg(Platform);

impl Deref for PlatformArg {
    type Target = Platform;

    fn deref(&self) -> &Platform {
        &self.0
    }
}

impl FromPyObject<'_, '_> for PlatformArg {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, '_, PyAny>) -> PyResult<Self> {
        let platform = value.cast::<PyPlatform>().map_err(|_| {
            pyo3::exceptions::PyTypeError::new_err("`platform` must be a `_core.Platform`")
        })?;
        Ok(PlatformArg(platform.get().0.clone()))
    }
}

// acceptance.rs

bind!(platform platform_create_acceptance = create_acceptance(workspace_id: String) {
    AcceptanceCreateParams { acceptance_id, name, description, baseline_environment_id, candidate_environment_id, input_set_id, metrics }
} -> AcceptanceTest);
bind!(platform platform_get_acceptance = get_acceptance(workspace_id: String, acceptance_id: String) {
    AcceptanceGetParams { polling }
} -> AcceptanceTest);
bind!(platform platform_list_acceptances = list_acceptances(workspace_id: String) -> Vec<AcceptanceTest>);
bind!(platform platform_update_acceptance = update_acceptance(workspace_id: String, acceptance_id: String) {
    AcceptanceUpdateParams { name, description }
} -> AcceptanceTest);
bind!(platform platform_delete_acceptance = delete_acceptance(workspace_id: String, acceptance_id: String) {
    AcceptanceDeleteParams { polling }
} -> ());

// account.rs

bind!(platform platform_create_account = create_account() {
    AccountCreateParams { name, admins }
} -> Account);
bind!(platform platform_get_account = get_account(account_id: String) -> Account);
bind!(platform platform_update_account = update_account(account_id: String) {
    AccountUpdateParams { name }
} -> Account);
bind!(platform platform_delete_account = delete_account(account_id: String) -> ());

// build.rs

bind!(platform platform_create_build = create_build(workspace_id: String) {
    BuildCreateParams { build_id, name, description, exist_ok }
} -> Build);
bind!(platform platform_get_build = get_build(workspace_id: String, build_id: String) -> Build);
bind!(platform platform_build_exists = build_exists(workspace_id: String, build_id: String) -> bool);
bind!(platform platform_list_builds = list_builds(workspace_id: String) -> Vec<Build>);
bind!(platform platform_update_build = update_build(workspace_id: String, build_id: String) {
    BuildUpdateParams { name, description }
} -> Build);
bind!(platform platform_delete_build = delete_build(workspace_id: String, build_id: String) -> ());

// console.rs

bind!(sync platform platform_run_console_url = run_console_url(workspace_id: String, run_id: String) -> Option<String>);
bind!(sync platform platform_workspace_console_url = workspace_console_url(workspace_id: String) -> Option<String>);

// data.rs

bind!(platform platform_upload_data = upload_data() {
    DataUploadParams { upload_url, data, data_file, data_dir, bytes }
} -> ());

// ensemble.rs

bind!(platform platform_create_ensemble = create_ensemble(workspace_id: String) {
    EnsembleCreateParams { ensemble_id, name, description, run_groups, rules }
} -> EnsembleDefinition);
bind!(platform platform_get_ensemble = get_ensemble(workspace_id: String, ensemble_id: String) -> EnsembleDefinition);
bind!(platform platform_list_ensembles = list_ensembles(workspace_id: String) -> Vec<EnsembleDefinition>);
bind!(platform platform_update_ensemble = update_ensemble(workspace_id: String, ensemble_id: String) {
    EnsembleUpdateParams { name, description }
} -> EnsembleDefinition);
bind!(platform platform_delete_ensemble = delete_ensemble(workspace_id: String, ensemble_id: String) -> ());

// environment.rs

bind!(platform platform_create_environment = create_environment(workspace_id: String, build_id: String) {
    EnvironmentCreateParams { environment_id, name, description, configuration, exist_ok }
} -> Environment);
bind!(platform platform_get_environment = get_environment(workspace_id: String, environment_id: String) -> Environment);
bind!(platform platform_environment_exists = environment_exists(workspace_id: String, environment_id: String) -> bool);
bind!(platform platform_list_environments = list_environments(workspace_id: String) -> Vec<Environment>);
bind!(platform platform_update_environment = update_environment(workspace_id: String, environment_id: String) {
    EnvironmentUpdateParams { name, description, build_id, configuration, locked }
} -> Environment);
bind!(platform platform_delete_environment = delete_environment(workspace_id: String, environment_id: String) -> ());

// input_set.rs

bind!(platform platform_create_input_set = create_input_set(workspace_id: String) {
    InputSetCreateParams { input_set_id, name, description, environment_id, start_time, end_time, maximum_runs, run_ids, inputs }
} -> InputSet);
bind!(platform platform_get_input_set = get_input_set(workspace_id: String, input_set_id: String) -> InputSet);
bind!(platform platform_list_input_sets = list_input_sets(workspace_id: String) -> Vec<InputSet>);
bind!(platform platform_update_input_set = update_input_set(workspace_id: String, input_set_id: String) {
    InputSetUpdateParams { name, description, inputs }
} -> InputSet);
bind!(platform platform_delete_input_set = delete_input_set(workspace_id: String, input_set_id: String) {
    InputSetDeleteParams { polling }
} -> ());

// integration.rs

bind!(platform platform_create_integration = create_integration() {
    IntegrationCreateParams { integration_id, name, description, is_global, workspace_ids, integration_type, executable_types, provider, provider_config, exist_ok }
} -> Integration);
bind!(platform platform_get_integration = get_integration(integration_id: String) -> Integration);
bind!(platform platform_integration_exists = integration_exists(integration_id: String) -> bool);
bind!(platform platform_list_integrations = list_integrations() -> Vec<Integration>);
bind!(platform platform_update_integration = update_integration(integration_id: String) {
    IntegrationUpdateParams { name, description, is_global, workspace_ids, executable_types, provider_config }
} -> Integration);
bind!(platform platform_delete_integration = delete_integration(integration_id: String) -> ());
bind!(platform platform_get_integration_health = get_integration_health(integration_id: String) -> IntegrationHealth);

// managed_input.rs

bind!(platform platform_create_managed_input = create_managed_input(workspace_id: String) {
    ManagedInputCreateParams { managed_input_id, name, description, upload_id, run_id, content_format }
} -> ManagedInput);
bind!(platform platform_get_managed_input = get_managed_input(workspace_id: String, managed_input_id: String) -> ManagedInput);
bind!(platform platform_list_managed_inputs = list_managed_inputs(workspace_id: String) -> Vec<ManagedInput>);
bind!(platform platform_update_managed_input = update_managed_input(workspace_id: String, managed_input_id: String) {
    ManagedInputUpdateParams { name, description }
} -> ManagedInput);
bind!(platform platform_delete_managed_input = delete_managed_input(workspace_id: String, managed_input_id: String) -> ());

// run.rs

bind!(platform platform_get_run = get_run(workspace_id: String, run_id: String) {
    RunGetParams { polling, output_dir }
} -> RunResult);
bind!(platform platform_get_run_information = get_run_information(workspace_id: String, run_id: String) -> RunInformation);
bind!(platform platform_get_run_input = get_run_input(workspace_id: String, run_id: String) {
    RunInputGetParams { output_dir }
} -> Option<Value>);
bind!(platform platform_get_run_logs = get_run_logs(workspace_id: String, run_id: String) {
    RunLogsGetParams { polling }
} -> RunLog);
bind!(platform platform_list_runs = list_runs(workspace_id: String) {
    RunListParams { status, limit, start_time, end_time, include_experiment_runs, include_shadow_runs, include_ensemble_runs }
} -> Vec<Run>);
bind!(platform platform_update_run = update_run(workspace_id: String, run_id: String) {
    RunUpdateParams { name, description }
} -> RunInformation);
bind!(platform platform_cancel_run = cancel_run(workspace_id: String, run_id: String) -> ());
bind!(platform platform_delete_run = delete_run(workspace_id: String, run_id: String) {
    RunDeleteParams { polling }
} -> ());
bind!(platform platform_create_run = create_run(workspace_id: String) {
    RunCreateParams { input, input_file, input_dir, managed_input_id, upload_id, environment_id, name, description, options, configuration }
} -> RunCreated);
bind!(platform platform_clone_run = clone_run(workspace_id: String, run_id: String) {
    RunCloneParams { input, input_file, input_dir, managed_input_id, upload_id, environment_id, name, description, options, configuration }
} -> RunCreated);
bind!(platform platform_compare_runs = compare_runs(workspace_id: String) {
    RunCompareParams { run_ids }
} -> RunComparison);
bind!(platform platform_track_run = track_run(workspace_id: String) {
    RunTrackParams { tracked_run, environment_id, content_format }
} -> RunCreated);

// run_asset.rs

bind!(platform platform_list_run_assets = list_run_assets(workspace_id: String, run_id: String) -> Vec<RunAsset>);
bind!(platform platform_get_run_asset = get_run_asset(workspace_id: String, run_id: String, asset_id: String) {
    RunAssetGetParams { output_file }
} -> RunAssetContent);
bind!(platform platform_delete_run_asset = delete_run_asset(workspace_id: String, run_id: String, asset_id: String) -> ());

// scenario.rs

bind!(platform platform_create_scenario = create_scenario(workspace_id: String) {
    ScenarioCreateParams { scenario_id, name, description, scenarios, repetitions }
} -> ScenarioTestCreated);
bind!(platform platform_get_scenario = get_scenario(workspace_id: String, scenario_id: String) {
    ScenarioGetParams { polling }
} -> ScenarioTest);
bind!(platform platform_list_scenarios = list_scenarios(workspace_id: String) -> Vec<ScenarioTestMetadata>);
bind!(platform platform_get_scenario_metadata = get_scenario_metadata(workspace_id: String, scenario_id: String) -> ScenarioTestMetadata);
bind!(platform platform_update_scenario = update_scenario(workspace_id: String, scenario_id: String) {
    ScenarioUpdateParams { name, description }
} -> ScenarioTestInformation);
bind!(platform platform_delete_scenario = delete_scenario(workspace_id: String, scenario_id: String) {
    ScenarioDeleteParams { polling }
} -> ());

// secrets.rs

bind!(platform platform_create_secrets = create_secrets(workspace_id: String) {
    SecretsCreateParams { collection_id, name, description, secrets }
} -> SecretsCollectionSummary);
bind!(platform platform_get_secrets = get_secrets(workspace_id: String, collection_id: String) -> SecretsCollection);
bind!(platform platform_list_secrets = list_secrets(workspace_id: String) -> Vec<SecretsCollectionSummary>);
bind!(platform platform_update_secrets = update_secrets(workspace_id: String, collection_id: String) {
    SecretsUpdateParams { name, description, secrets, keep_existing }
} -> SecretsCollectionSummary);
bind!(platform platform_delete_secrets = delete_secrets(workspace_id: String, collection_id: String) -> ());

// shadow.rs

bind!(platform platform_create_shadow = create_shadow(workspace_id: String) {
    ShadowCreateParams { shadow_id, name, description, comparisons, termination_events, start_events }
} -> ShadowTest);
bind!(platform platform_get_shadow = get_shadow(workspace_id: String, shadow_id: String) -> ShadowTest);
bind!(platform platform_list_shadows = list_shadows(workspace_id: String) -> Vec<ShadowTest>);
bind!(platform platform_get_shadow_metadata = get_shadow_metadata(workspace_id: String, shadow_id: String) -> ShadowTestMetadata);
bind!(platform platform_start_shadow = start_shadow(workspace_id: String, shadow_id: String) -> ());
bind!(platform platform_stop_shadow = stop_shadow(workspace_id: String, shadow_id: String) {
    ShadowStopParams { intent, polling }
} -> ());
bind!(platform platform_update_shadow = update_shadow(workspace_id: String, shadow_id: String) {
    ShadowUpdateParams { name, description }
} -> ShadowTest);
bind!(platform platform_delete_shadow = delete_shadow(workspace_id: String, shadow_id: String) {
    ShadowDeleteParams { polling }
} -> ());

// sso.rs

bind!(platform platform_create_sso = create_sso() {
    SsoCreateParams { allow_non_domain_users, enabled, metadata_url, metadata_document }
} -> ());
bind!(platform platform_get_sso = get_sso() -> SsoConfiguration);
bind!(platform platform_enable_sso = enable_sso() -> ());
bind!(platform platform_disable_sso = disable_sso() -> ());
bind!(platform platform_update_sso = update_sso() {
    SsoUpdateParams { metadata_url, metadata_document, enabled, allow_non_domain_users }
} -> ());
bind!(platform platform_delete_sso = delete_sso() -> ());
bind!(platform platform_delete_sso_domain = delete_sso_domain(domain: String) -> ());

// switchback.rs

bind!(platform platform_create_switchback = create_switchback(workspace_id: String) {
    SwitchbackCreateParams { switchback_id, name, description, comparison, unit_duration_minutes, units, start }
} -> SwitchbackTest);
bind!(platform platform_get_switchback = get_switchback(workspace_id: String, switchback_id: String) -> SwitchbackTest);
bind!(platform platform_list_switchbacks = list_switchbacks(workspace_id: String) -> Vec<SwitchbackTest>);
bind!(platform platform_get_switchback_metadata = get_switchback_metadata(workspace_id: String, switchback_id: String) -> SwitchbackTestMetadata);
bind!(platform platform_start_switchback = start_switchback(workspace_id: String, switchback_id: String) -> ());
bind!(platform platform_stop_switchback = stop_switchback(workspace_id: String, switchback_id: String) {
    SwitchbackStopParams { intent, polling }
} -> ());
bind!(platform platform_update_switchback = update_switchback(workspace_id: String, switchback_id: String) {
    SwitchbackUpdateParams { name, description }
} -> SwitchbackTest);
bind!(platform platform_delete_switchback = delete_switchback(workspace_id: String, switchback_id: String) {
    SwitchbackDeleteParams { polling }
} -> ());

// upload.rs

bind!(platform platform_create_upload = create_upload(workspace_id: String) -> UploadUrl);

// workspace.rs

bind!(platform platform_create_workspace = create_workspace() {
    WorkspaceCreateParams { workspace_id, name, description, is_workflow, default_environment_id, default_experiment_environment, exist_ok }
} -> Workspace);
bind!(platform platform_get_workspace = get_workspace(workspace_id: String) -> Workspace);
bind!(platform platform_workspace_exists = workspace_exists(workspace_id: String) -> bool);
bind!(platform platform_list_workspaces = list_workspaces() -> Vec<Workspace>);
bind!(platform platform_update_workspace = update_workspace(workspace_id: String) {
    WorkspaceUpdateParams { name, description, default_environment_id, default_experiment_environment, settings, locked }
} -> Workspace);
bind!(platform platform_delete_workspace = delete_workspace(workspace_id: String) {
    WorkspaceDeleteParams { polling }
} -> ());

/// Registers `Platform`, its constants and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyPlatform>()?;
    module.add("DEFAULT_CONSOLE_URL", DEFAULT_CONSOLE_URL)?;
    module.add("DEFAULT_ENVIRONMENT_ID", DEFAULT_ENVIRONMENT_ID)?;
    module.add("LATEST_ENVIRONMENT_ID", LATEST_ENVIRONMENT_ID)?;
    add_functions!(
        module,
        platform_create_acceptance,
        platform_get_acceptance,
        platform_list_acceptances,
        platform_update_acceptance,
        platform_delete_acceptance,
        platform_create_account,
        platform_get_account,
        platform_update_account,
        platform_delete_account,
        platform_create_build,
        platform_get_build,
        platform_build_exists,
        platform_list_builds,
        platform_update_build,
        platform_delete_build,
        platform_run_console_url,
        platform_workspace_console_url,
        platform_upload_data,
        platform_create_ensemble,
        platform_get_ensemble,
        platform_list_ensembles,
        platform_update_ensemble,
        platform_delete_ensemble,
        platform_create_environment,
        platform_get_environment,
        platform_environment_exists,
        platform_list_environments,
        platform_update_environment,
        platform_delete_environment,
        platform_create_input_set,
        platform_get_input_set,
        platform_list_input_sets,
        platform_update_input_set,
        platform_delete_input_set,
        platform_create_integration,
        platform_get_integration,
        platform_integration_exists,
        platform_list_integrations,
        platform_update_integration,
        platform_delete_integration,
        platform_get_integration_health,
        platform_create_managed_input,
        platform_get_managed_input,
        platform_list_managed_inputs,
        platform_update_managed_input,
        platform_delete_managed_input,
        platform_get_run,
        platform_get_run_information,
        platform_get_run_input,
        platform_get_run_logs,
        platform_list_runs,
        platform_update_run,
        platform_cancel_run,
        platform_delete_run,
        platform_create_run,
        platform_clone_run,
        platform_compare_runs,
        platform_track_run,
        platform_list_run_assets,
        platform_get_run_asset,
        platform_delete_run_asset,
        platform_create_scenario,
        platform_get_scenario,
        platform_list_scenarios,
        platform_get_scenario_metadata,
        platform_update_scenario,
        platform_delete_scenario,
        platform_create_secrets,
        platform_get_secrets,
        platform_list_secrets,
        platform_update_secrets,
        platform_delete_secrets,
        platform_create_shadow,
        platform_get_shadow,
        platform_list_shadows,
        platform_get_shadow_metadata,
        platform_start_shadow,
        platform_stop_shadow,
        platform_update_shadow,
        platform_delete_shadow,
        platform_create_sso,
        platform_get_sso,
        platform_enable_sso,
        platform_disable_sso,
        platform_update_sso,
        platform_delete_sso,
        platform_delete_sso_domain,
        platform_create_switchback,
        platform_get_switchback,
        platform_list_switchbacks,
        platform_get_switchback_metadata,
        platform_start_switchback,
        platform_stop_switchback,
        platform_update_switchback,
        platform_delete_switchback,
        platform_create_upload,
        platform_create_workspace,
        platform_get_workspace,
        platform_workspace_exists,
        platform_list_workspaces,
        platform_update_workspace,
        platform_delete_workspace,
    )
}
