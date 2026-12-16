//! The hand-written bindings of both `follow_run_logs`, which hand each log
//! entry or line to a Python callback (plan §5.3).
//!
//! A stub until its task: each function raises `NotImplementedError`.

use std::path::PathBuf;

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

use crate::local::PyLocal;
use crate::platform::PyPlatform;

// TODO(following-run-logs): bind `Platform::follow_run_logs` with its
// `on_entry` callback, over `runtime::block_on_events`.
/// `Platform.follow_run_logs`, a stub.
#[pyfunction]
fn platform_follow_run_logs(
    root: &Bound<'_, PyPlatform>,
    workspace_id: &str,
    run_id: &str,
    polling: &Bound<'_, PyAny>,
    on_entry: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let _ = (root, workspace_id, run_id, polling, on_entry);
    Err(PyNotImplementedError::new_err(
        "`Platform.follow_run_logs` is not implemented yet",
    ))
}

// TODO(following-run-logs): bind `Local::follow_run_logs` with its `on_line`
// callback, over `runtime::block_on_events`.
/// `Local.follow_run_logs`, a stub.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn local_follow_run_logs(
    root: &Bound<'_, PyLocal>,
    workspace_id: Option<String>,
    src: Option<PathBuf>,
    run_id: &str,
    polling: &Bound<'_, PyAny>,
    on_line: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let _ = (root, workspace_id, src, run_id, polling, on_line);
    Err(PyNotImplementedError::new_err(
        "`Local.follow_run_logs` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(platform_follow_run_logs, module)?)?;
    module.add_function(wrap_pyfunction!(local_follow_run_logs, module)?)?;
    Ok(())
}
