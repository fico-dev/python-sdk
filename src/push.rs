//! The hand-written binding of `Platform::push_workspace`, which reports its
//! progress to a Python callback, set with `with_push_progress` on a copy of
//! the root for the call (plan §5.3).

use std::path::PathBuf;

use fico_sdk::decision::platform::{PushEvent, PushProgress, WorkspacePushParams};
use pyo3::prelude::*;
use pyo3::types::PyBytes;

use crate::callback::{self, Sink};
use crate::platform::PyPlatform;
use crate::runtime;

/// `Platform.push_workspace`: `Platform::push_workspace` on `root`, or, with
/// `progress`, on a copy of it whose progress sink sends each event to
/// `progress` as JSON bytes, on the calling thread, in order.
///
/// # Errors
///
/// Raises the push's error, and the exception that `progress` raises, after
/// cancelling the push.
#[pyfunction]
fn platform_push_workspace(
    py: Python<'_>,
    root: &Bound<'_, PyPlatform>,
    workspace_id: String,
    src: Option<PathBuf>,
    manifest: Option<PathBuf>,
    no_cache: bool,
    progress: Option<Py<PyAny>>,
) -> PyResult<()> {
    let platform = root.get().0.clone();
    let params = WorkspacePushParams {
        src,
        manifest,
        no_cache,
    };
    let Some(progress) = progress else {
        return runtime::block_on(py, async move {
            platform.push_workspace(&workspace_id, params).await
        });
    };
    runtime::block_on_events(
        py,
        |sink: Sink<Vec<u8>>| {
            let sink = PushProgress::new(move |event| send(&sink, event));
            let platform = platform.with_push_progress(sink);
            async move { platform.push_workspace(&workspace_id, params).await }
        },
        move |py, event| callback::call(py, &progress, PyBytes::new(py, &event)),
    )
}

/// Sends `event` to `sink`, as JSON bytes.
fn send(sink: &Sink<Vec<u8>>, event: &PushEvent) {
    // An event holds only strings, numbers and booleans, which serde always
    // writes.
    if let Ok(event) = serde_json::to_vec(event) {
        sink.send(event);
    }
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(platform_push_workspace, module)?)?;
    Ok(())
}
