//! The hand-written binding of `Platform::push_workspace`, which reports its
//! progress to a Python callback, set with `with_push_progress` on a copy of
//! the root for the call (plan §5.3).
//!
//! A stub until its task: it raises `NotImplementedError`.

use std::path::PathBuf;

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

use crate::platform::PyPlatform;

// TODO(workspace-push): bind `Platform::push_workspace` with its `progress`
// callback, over `runtime::block_on_events`.
/// `Platform.push_workspace`, a stub.
#[pyfunction]
fn platform_push_workspace(
    root: &Bound<'_, PyPlatform>,
    workspace_id: &str,
    src: Option<PathBuf>,
    manifest: Option<PathBuf>,
    no_cache: bool,
    progress: &Bound<'_, PyAny>,
) -> PyResult<()> {
    let _ = (root, workspace_id, src, manifest, no_cache, progress);
    Err(PyNotImplementedError::new_err(
        "`Platform.push_workspace` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(platform_push_workspace, module)?)?;
    Ok(())
}
