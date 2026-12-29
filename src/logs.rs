//! The hand-written bindings of both `follow_run_logs`, which hand each log
//! entry or line to a Python callback (plan §5.3).
//!
//! The Rust callback only sends a copy of each entry or line to the call's
//! [`Sink`], and only when Python passed a callback; the thread that waits
//! for the call hands it to the Python function, in order (`callback.rs`).
//! An entry crosses as JSON bytes, which the Python side reads into its
//! model, and a line as a `str`. Both results cross as JSON bytes.

use std::path::PathBuf;

use fico_sdk::decision::{LocalWorkspaceRef, TimestampedRunLog, local, platform};
use pyo3::prelude::*;

use crate::callback::{self, Sink};
use crate::convert;
use crate::local::PyLocal;
use crate::platform::PyPlatform;
use crate::runtime;

/// `Platform::follow_run_logs`: follows the logs of the run `run_id` until
/// it reaches a terminal state, calling `on_entry` with each new entry's
/// JSON bytes, and returns every entry as JSON bytes.
///
/// # Errors
///
/// Returns the Rust call's error as its Python exception, `ValueError` if
/// `polling` isn't a `PollingOptions`, and the exception of `on_entry`,
/// after cancelling the call.
#[pyfunction]
fn platform_follow_run_logs<'py>(
    py: Python<'py>,
    root: &Bound<'py, PyPlatform>,
    workspace_id: String,
    run_id: String,
    polling: &Bound<'py, PyAny>,
    on_entry: Option<Py<PyAny>>,
) -> PyResult<Bound<'py, PyAny>> {
    let root = root.get().0.clone();
    let params = platform::RunLogsFollowParams {
        polling: convert::arg(polling, "polling")?,
    };
    let forward = on_entry.is_some();
    let entries = runtime::block_on_events(
        py,
        |sink: Sink<TimestampedRunLog>| async move {
            root.follow_run_logs(&workspace_id, &run_id, params, |entry| {
                if forward {
                    sink.send(entry.clone());
                }
            })
            .await
        },
        move |py, entry| match &on_entry {
            Some(on_entry) => callback::call(py, on_entry, convert::json(py, &entry)?),
            None => Ok(()),
        },
    )?;
    convert::json(py, &entries)
}

/// `Local::follow_run_logs`: follows the logs of the local run `run_id`, of
/// the workspace that `workspace_id` or `src` identifies, until it is final,
/// calling `on_line` with each new line, and returns every line as JSON
/// bytes.
///
/// # Errors
///
/// Returns the Rust call's error as its Python exception, `ValueError` if
/// `polling` isn't a `PollingOptions`, and the exception of `on_line`, after
/// cancelling the call.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn local_follow_run_logs<'py>(
    py: Python<'py>,
    root: &Bound<'py, PyLocal>,
    workspace_id: Option<String>,
    src: Option<PathBuf>,
    run_id: String,
    polling: &Bound<'py, PyAny>,
    on_line: Option<Py<PyAny>>,
) -> PyResult<Bound<'py, PyAny>> {
    let root = root.get().0.clone();
    let workspace = LocalWorkspaceRef { workspace_id, src };
    let params = local::RunLogsFollowParams {
        polling: convert::arg(polling, "polling")?,
    };
    let forward = on_line.is_some();
    let lines = runtime::block_on_events(
        py,
        |sink: Sink<String>| async move {
            root.follow_run_logs(&workspace, &run_id, params, |line| {
                if forward {
                    sink.send(line.to_owned());
                }
            })
            .await
        },
        move |py, line| match &on_line {
            Some(on_line) => callback::call(py, on_line, line),
            None => Ok(()),
        },
    )?;
    convert::json(py, &lines)
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(platform_follow_run_logs, module)?)?;
    module.add_function(wrap_pyfunction!(local_follow_run_logs, module)?)?;
    Ok(())
}
