//! The bindings of the Rust SDK's module functions: `decision::manifest`,
//! `cache`, `uv` and `decision::runtime`, their constants, and the four
//! helper methods of Rust types that the models call.
//!
//! A `home` argument of `None` is the default FICO home, `FICO_HOME` or
//! `$HOME/.fico` (`config::home_dir`), as in the CLI.

use std::path::PathBuf;

use fico_sdk::cache::{CacheCleared, CacheInfo};
use fico_sdk::decision::manifest::{ManifestInitParams, ManifestValidateParams};
use fico_sdk::decision::runtime::{RuntimeLoadParams, RuntimeRun, RuntimeWriteParams};
use fico_sdk::decision::{ExperimentStatus, Integration, Manifest, RunStatus, SecretsCollection};
use fico_sdk::uv::UvInstalled;
use pyo3::prelude::*;

use crate::convert::{self, Home, Json};
use crate::runtime;
use crate::{add_functions, bind};

// decision/manifest.rs
bind!(fn manifest_init = fico_sdk::decision::manifest::init() {
    ManifestInitParams { workspace_dir, manifest_type, content_format, with_options, overwrite }
} -> PathBuf);
bind!(fn manifest_validate = fico_sdk::decision::manifest::validate() {
    ManifestValidateParams { workspace_dir }
} -> Manifest);
bind!(fn manifest_write = fico_sdk::decision::manifest::write(workspace_dir: PathBuf, manifest: Json<Manifest>) -> PathBuf);

// cache.rs
bind!(fn cache_info = fico_sdk::cache::info(home: Home) -> CacheInfo);
bind!(fn cache_clear = fico_sdk::cache::clear(home: Home) -> CacheCleared);

// uv.rs
bind!(fn uv_install = fico_sdk::uv::install(home: Home) -> UvInstalled);
bind!(sync fn uv_path = fico_sdk::uv::path(home: Home) -> Option<PathBuf>);

// decision/runtime.rs
bind!(fn runtime_load = fico_sdk::decision::runtime::load() {
    RuntimeLoadParams { workspace_dir, args, input_path }
} -> RuntimeRun);
bind!(fn runtime_write = fico_sdk::decision::runtime::write() {
    RuntimeWriteParams { workspace_dir, output, output_files, metrics, assets, options, output_dir }
} -> ());
bind!(sync fn runtime_log = fico_sdk::decision::runtime::log(message: String) -> ());

/// `SecretsCollection::without_values`: the collection, as JSON bytes,
/// without its secrets' values.
#[pyfunction]
fn secrets_collection_without_values<'py>(
    py: Python<'py>,
    collection: Json<SecretsCollection>,
) -> PyResult<Bound<'py, PyAny>> {
    let collection = runtime::call_sync(|| SecretsCollection::clone(&collection).without_values())?;
    convert::json(py, &collection)
}

/// `Integration::without_provider_config`: the integration, as JSON bytes,
/// without its `provider_config`.
#[pyfunction]
fn integration_without_provider_config<'py>(
    py: Python<'py>,
    integration: Json<Integration>,
) -> PyResult<Bound<'py, PyAny>> {
    let integration =
        runtime::call_sync(|| Integration::clone(&integration).without_provider_config())?;
    convert::json(py, &integration)
}

/// `RunStatus::is_terminal`: whether a run with `status` is done.
#[pyfunction]
fn run_status_is_terminal(status: String) -> PyResult<bool> {
    // As the Rust SDK reads a response's status: a value that `RunStatus`
    // doesn't read is `Unknown`, which is `skip_deserializing` itself.
    let status =
        serde_json::from_value(serde_json::Value::String(status)).unwrap_or(RunStatus::Unknown);
    runtime::call_sync(|| status.is_terminal())
}

/// `ExperimentStatus::is_terminal`: whether an experiment with `status` is
/// done.
#[pyfunction]
fn experiment_status_is_terminal(status: &Bound<'_, PyAny>) -> PyResult<bool> {
    let status: ExperimentStatus = convert::arg(status, "status")?;
    runtime::call_sync(|| status.is_terminal())
}

/// Registers the constants and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("UV_VERSION", fico_sdk::uv::UV_VERSION)?;
    module.add("UV_ENV", fico_sdk::uv::UV_ENV)?;
    add_functions!(
        module,
        manifest_init,
        manifest_validate,
        manifest_write,
        cache_info,
        cache_clear,
        uv_install,
        uv_path,
        runtime_load,
        runtime_write,
        runtime_log,
        secrets_collection_without_values,
        integration_without_provider_config,
        run_status_is_terminal,
        experiment_status_is_terminal,
    )
}
