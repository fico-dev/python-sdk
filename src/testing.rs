//! `fico_sdk._core._testing`: helpers that the bridge's tests call, built
//! only with the `testing` feature, so the wheels leave them out.
//!
//! No scaffold call panics on purpose, and the callback bindings need a
//! workspace, a run or a login, so these reach the panic, callback and wait
//! paths of `runtime.rs` directly, and the `ToolError`s that no catalog tool
//! raises on purpose.
//!
//! `schema` and `round_trip` serve the drift tests (`tests/drift/`), which
//! compare each Python model with its Rust type, by the type's name.

use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use fico_sdk::tool::ToolError;
use pyo3::exceptions::{PyKeyError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use serde::Serialize;
use serde::de::DeserializeOwned;

use crate::add_functions;
use crate::callback;
use crate::convert;
use crate::runtime;
use crate::tool;

/// How many `emit` calls were dropped before they sent every event.
static EMITS_CANCELLED: AtomicU64 = AtomicU64::new(0);

/// Panics with `message`, in a call on the runtime if `in_runtime`, else on
/// the calling thread.
#[pyfunction]
fn panic(py: Python<'_>, message: String, in_runtime: bool) -> PyResult<()> {
    if in_runtime {
        runtime::block_on(py, async move { fail(message) })
    } else {
        runtime::call_sync(|| fail(message)).map(|_| ())
    }
}

/// Panics with `message`, as a call that returns a `Result` would.
fn fail(message: String) -> fico_sdk::Result<()> {
    std::panic::panic_any(message)
}

/// Waits `seconds` on the runtime.
#[pyfunction]
fn sleep(py: Python<'_>, seconds: f64) -> PyResult<()> {
    runtime::block_on(py, async move {
        tokio::time::sleep(Duration::from_secs_f64(seconds)).await;
        Ok(())
    })
}

/// Sends `0..count` to `callback`, one every `delay` seconds, from a call on
/// the runtime, and returns `count`.
#[pyfunction]
fn emit(py: Python<'_>, count: u64, delay: f64, callback: Py<PyAny>) -> PyResult<u64> {
    runtime::block_on_events(
        py,
        |sink| async move {
            let mut guard = Cancelled(true);
            for event in 0..count {
                sink.send(event);
                tokio::time::sleep(Duration::from_secs_f64(delay)).await;
            }
            guard.0 = false;
            Ok(count)
        },
        move |py, event| callback::call(py, &callback, event),
    )
}

/// How many `emit` calls were dropped before they sent every event.
#[pyfunction]
fn emits_cancelled() -> u64 {
    EMITS_CANCELLED.load(Ordering::SeqCst)
}

/// How many times a wait on Python's main thread woke on its timer.
#[pyfunction]
fn wakeups() -> u64 {
    runtime::WAKEUPS.load(Ordering::SeqCst)
}

/// Raises the exception for a `ToolError` of `kind`, `invalid_arguments` or
/// `panicked`, holding `message`, as `Tool.call` raises it: no catalog tool
/// panics on purpose.
#[pyfunction]
fn tool_error(py: Python<'_>, kind: &str, message: String) -> PyResult<()> {
    let error = match kind {
        "invalid_arguments" => ToolError::InvalidArguments(message),
        "panicked" => ToolError::Panicked(message),
        other => return Err(PyValueError::new_err(format!("unknown kind `{other}`"))),
    };
    Err(tool::to_py(py, error))
}

/// Declares `schema_of` and `round_trip_of` over the Rust types that the
/// drift tests compare with the Python models, by name: every type of
/// `decision::types`, which all derive `JsonSchema`, and the root-module
/// types that serde reads and writes but that have no JSON Schema.
macro_rules! drift_types {
    (
        schema: { $($decision:ident),* $(,)? }
        round_trip: { $($name:ident = $type:ty),* $(,)? }
    ) => {
        /// The JSON Schema of the Rust type `type_name`, `Some(None)` if it
        /// has none, or `None` if the bridge doesn't know the type.
        fn schema_of(type_name: &str) -> Option<Option<schemars::Schema>> {
            match type_name {
                $(stringify!($decision) => Some(Some(schemars::schema_for!(fico_sdk::decision::$decision))),)*
                $(stringify!($name) => Some(None),)*
                _ => None,
            }
        }

        /// `data` read into the Rust type `type_name` and written back, or
        /// `None` if the bridge doesn't know the type.
        fn round_trip_of(type_name: &str, data: &[u8]) -> Option<serde_json::Result<Vec<u8>>> {
            match type_name {
                $(stringify!($decision) => Some(through::<fico_sdk::decision::$decision>(data)),)*
                $(stringify!($name) => Some(through::<$type>(data)),)*
                _ => None,
            }
        }
    };
}

drift_types! {
    schema: {
        // decision/types/acceptance.rs
        MetricType, StatisticType, Comparison, MetricToleranceType, MetricTolerance, MetricParams,
        Metric, ComparisonEnvironment, DistributionSummaryStatistics, DistributionPercentiles,
        ResultStatistics, MetricStatistics, MetricResult, AcceptanceTestResults, AcceptanceTest,
        AcceptanceResultsStatus,
        // decision/types/account.rs
        Account, AccountMember, AccountMemberRole,
        // decision/types/build.rs
        Build, BuildExecutable, BuildExecutableRequirements, BuildOptions, BuildOptionsValidation,
        BuildOptionsFormat, BuildOption, BuildOptionUi, BuildIoConfiguration, BuildMultiFile,
        BuildMultiFileOutput,
        // decision/types/ensemble.rs
        EnsembleDefinition, RunGroup, RuleObjective, RuleToleranceType, RuleTolerance,
        EvaluationRule,
        // decision/types/environment.rs
        Environment, EnvironmentConfiguration,
        // decision/types/experiment.rs
        ExperimentStatus,
        // decision/types/input_set.rs
        InputSet, ManagedInput,
        // decision/types/integration.rs
        Integration, IntegrationType, IntegrationProvider, ExecutableType, IntegrationHealth,
        IntegrationHealthStatus,
        // decision/types/local_workspace.rs
        LocalWorkspace, LocalWorkspaceRef,
        // decision/types/manifest.rs
        Manifest, ManifestType, ManifestRuntime, ManifestPythonArch, ManifestBuild, ManifestPython,
        ManifestPipRequirements, ControlType, ManifestOptionType, ManifestOptionUi, ManifestOption,
        ManifestValidation, ManifestOptions, ManifestContentMultiFileInput,
        ManifestContentMultiFileOutput, ManifestContentMultiFile, ManifestContent,
        ManifestConfiguration, ManifestExecution,
        // decision/types/polling.rs
        PollingOptions,
        // decision/types/run.rs
        RunStatus, ContentFormat, RunType, TrackedRunStatus, Format, FormatInput, FormatOutput,
        RunTypeConfiguration, RunQueuing, RunConfiguration, ExternalRunResult, TrackedRun, Run,
        SwitchbackExperimentRef, RunAsset, RunAssetVisual, RunAssetError, RunAssetContent,
        MetricsIndicator, RunInfoMetrics, OptionsSummaryItem, RunTrackingMetadata, OptionSummary,
        RunOptions, RunIntegration, Metadata, SyncedRun, RunInformation, ErrorLog, RunResult,
        RunLog, TimestampedRunLog, ComparisonValues, RunComparison, RunCreated, WorkspaceSynced,
        RunSyncResult, RunSyncOutcome,
        // decision/types/scenario.rs
        ScenarioTest, ScenarioTestMetadata, ScenarioTestInformation, ScenarioTestCreated,
        ScenarioConfiguration, ScenarioInputType, ScenarioInput, Scenario,
        // decision/types/secrets.rs
        SecretsCollectionSummary, SecretsCollection, SecretType, Secret,
        // decision/types/shadow.rs
        ShadowTest, ShadowTestMetadata, TestComparison, StartEvents, TerminationEvents, StopIntent,
        // decision/types/sso.rs
        SsoConfiguration,
        // decision/types/switchback.rs
        SwitchbackTest, SwitchbackTestMetadata, TestComparisonSingle, SwitchbackPlanUnit,
        SwitchbackPlan,
        // decision/types/upload.rs
        UploadUrl,
        // decision/types/workspace.rs
        Workspace, WorkspaceSettings, WorkspaceLink, WorkspaceType,
    }
    round_trip: {
        RuntimeRun = fico_sdk::decision::runtime::RuntimeRun,
        CacheInfo = fico_sdk::cache::CacheInfo,
        CachedDependency = fico_sdk::cache::CachedDependency,
        CacheCleared = fico_sdk::cache::CacheCleared,
        UvInstalled = fico_sdk::uv::UvInstalled,
        Config = fico_sdk::config::Config,
        Profile = fico_sdk::config::Profile,
        EndpointOidc = fico_sdk::config::EndpointOidc,
        Team = fico_sdk::auth::Team,
    }
}

/// `data` read into `T` and written back.
fn through<T: Serialize + DeserializeOwned>(data: &[u8]) -> serde_json::Result<Vec<u8>> {
    serde_json::to_vec(&serde_json::from_slice::<T>(data)?)
}

/// The JSON Schema of the Rust type `type_name`, as JSON bytes, or `None` if
/// the type has none.
///
/// # Errors
///
/// Raises `KeyError` if the bridge doesn't know the type.
#[pyfunction]
fn schema<'py>(py: Python<'py>, type_name: &str) -> PyResult<Option<Bound<'py, PyAny>>> {
    match schema_of(type_name) {
        Some(Some(schema)) => convert::json(py, &schema).map(Some),
        Some(None) => Ok(None),
        None => Err(PyKeyError::new_err(type_name.to_owned())),
    }
}

/// The JSON bytes `data` read into the Rust type `type_name` and written
/// back, as JSON bytes.
///
/// # Errors
///
/// Raises `KeyError` if the bridge doesn't know the type, and `ValueError`
/// if serde can't read `data` as one.
#[pyfunction]
fn round_trip<'py>(py: Python<'py>, type_name: &str, data: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    match round_trip_of(type_name, data) {
        Some(Ok(bytes)) => Ok(PyBytes::new(py, &bytes)),
        Some(Err(error)) => Err(PyValueError::new_err(format!(
            "invalid `{type_name}`: {error}"
        ))),
        None => Err(PyKeyError::new_err(type_name.to_owned())),
    }
}

/// Counts an `emit` that is dropped while it is still `true`.
struct Cancelled(bool);

impl Drop for Cancelled {
    fn drop(&mut self) {
        if self.0 {
            EMITS_CANCELLED.fetch_add(1, Ordering::SeqCst);
        }
    }
}

/// Registers `_testing` as a submodule of `module`.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let testing = &PyModule::new(module.py(), "_testing")?;
    add_functions!(
        testing,
        panic,
        sleep,
        emit,
        emits_cancelled,
        wakeups,
        tool_error,
        schema,
        round_trip
    )?;
    // An attribute, not an `add_submodule`, so it stays out of `__all__`.
    module.setattr("_testing", testing)?;
    Ok(())
}
