//! The hand-written bindings of `fico_sdk::config`, and `Platform.from_profile`,
//! which composes `Config::load`, `Config::resolve` and
//! `Resolved::client_builder` (plan §5.2).
//!
//! A stub until its task: each function raises `NotImplementedError`.

use std::path::PathBuf;

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

// TODO(config-and-profiles): bind `Platform.from_profile` and every function
// and type of `fico_sdk::config`.
/// `Platform.from_profile`, a stub.
#[pyfunction]
fn platform_from_profile(profile: Option<String>, home: Option<PathBuf>) -> PyResult<()> {
    let _ = (profile, home);
    Err(PyNotImplementedError::new_err(
        "`Platform.from_profile` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(platform_from_profile, module)?)?;
    Ok(())
}
