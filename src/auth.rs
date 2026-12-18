//! The hand-written bindings of `fico_sdk::auth`: PKCE logins, their
//! sessions and tokens, and the login callback (plan §5.3).
//!
//! A stub until its task: each function raises `NotImplementedError`.

use std::path::PathBuf;

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

// TODO(auth): bind every function and type of `fico_sdk::auth`, with the
// `on_login` callback.
/// `auth.sessions`, a stub.
#[pyfunction]
fn auth_sessions(home: Option<PathBuf>) -> PyResult<()> {
    let _ = home;
    Err(PyNotImplementedError::new_err(
        "`auth.sessions` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(auth_sessions, module)?)?;
    Ok(())
}
