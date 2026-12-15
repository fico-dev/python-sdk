//! The bindings of `Local`: its constructor, one `bind!` line per method, in
//! the order of the Rust SDK's files, and `execute_run`, which only the
//! detached executor calls (`fico_sdk.decision._executor`).
//!
//! `follow_run_logs` takes a callback, so it is hand-written, in `logs.rs`.

use std::path::PathBuf;

use fico_sdk::decision::local::*;
use fico_sdk::decision::*;
use pyo3::prelude::*;
use serde_json::Value;

use crate::errors;
use crate::platform::PlatformArg;
use crate::{add_functions, bind};

/// `_core.Local`: a `fico_sdk::decision::local::Local`. Cheap to clone, and
/// safe to share between threads.
#[pyclass(frozen, module = "fico_sdk._core", name = "Local")]
pub(crate) struct PyLocal(pub(crate) Local);

#[pymethods]
impl PyLocal {
    /// `Local::with_home(home)`, or `Local::new()` without a `home`, then
    /// `with_uv` and `with_executor` for the arguments that are set. The
    /// executor is the program and the arguments that run a detached local
    /// run. Does no I/O beyond resolving the home.
    #[new]
    fn new(
        py: Python<'_>,
        home: Option<PathBuf>,
        uv: Option<PathBuf>,
        executor: Option<(PathBuf, Vec<String>)>,
    ) -> PyResult<Self> {
        let mut local = match home {
            Some(home) => Local::with_home(home),
            None => Local::new().map_err(|error| errors::to_py(py, error))?,
        };
        if let Some(uv) = uv {
            local = local.with_uv(uv);
        }
        if let Some((program, args)) = executor {
            local = local.with_executor(program, args);
        }
        Ok(PyLocal(local))
    }
}

// run.rs

bind!(local local_create_run = create_run(@workspace) {
    RunCreateParams { input, input_file, input_dir, content_format, name, description, options }
} -> RunCreated);
bind!(local local_get_run = get_run(@workspace, run_id: String) {
    RunGetParams { polling, output_dir }
} -> RunResult);
bind!(local local_get_run_information = get_run_information(@workspace, run_id: String) -> RunInformation);
bind!(local local_get_run_input = get_run_input(@workspace, run_id: String) {
    RunInputGetParams { output_dir }
} -> Option<Value>);
bind!(local local_get_run_logs = get_run_logs(@workspace, run_id: String) {
    RunLogsGetParams { polling }
} -> RunLog);
bind!(local local_list_runs = list_runs(@workspace) {
    RunListParams { status }
} -> Vec<Run>);
bind!(local local_clone_run = clone_run(@workspace, run_id: String) {
    RunCloneParams { input, input_file, input_dir, content_format, name, description, options }
} -> RunCreated);
bind!(local local_compare_runs = compare_runs(@workspace) {
    RunCompareParams { run_ids }
} -> RunComparison);
bind!(local local_get_run_visuals = get_run_visuals(@workspace, run_id: String) -> Vec<PathBuf>);

// workspace.rs

bind!(local local_delete_workspace = delete_workspace(@workspace) -> ());
bind!(local local_get_workspace = get_workspace(@workspace) -> LocalWorkspace);
bind!(local local_list_workspaces = list_workspaces() -> Vec<LocalWorkspace>);
bind!(local local_register_workspace = register_workspace() {
    WorkspaceRegisterParams { src, workspace_id, description }
} -> LocalWorkspace);
bind!(local local_workspace_registered = workspace_registered(@workspace) -> bool);
bind!(local local_update_workspace = update_workspace(@workspace) {
    WorkspaceUpdateParams { description, new_workspace_id }
} -> LocalWorkspace);
bind!(local local_sync_workspace = sync_workspace(@workspace, platform: PlatformArg, platform_workspace_id: String) {
    WorkspaceSyncParams { run_ids, environment_id }
} -> WorkspaceSynced);

// executor.rs
bind!(local local_execute_run = execute_run(payload: String) -> ());

/// Registers `Local` and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyLocal>()?;
    add_functions!(
        module,
        local_create_run,
        local_get_run,
        local_get_run_information,
        local_get_run_input,
        local_get_run_logs,
        local_list_runs,
        local_clone_run,
        local_compare_runs,
        local_get_run_visuals,
        local_delete_workspace,
        local_get_workspace,
        local_list_workspaces,
        local_register_workspace,
        local_workspace_registered,
        local_update_workspace,
        local_sync_workspace,
        local_execute_run,
    )
}
