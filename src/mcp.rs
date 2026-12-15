//! The hand-written bindings of `fico_sdk::mcp`: the MCP server over stdio and
//! HTTP, served from a profile as `fico mcp serve` does (plan §5.8).
//!
//! A stub until its task: each function raises `NotImplementedError`.

use std::path::PathBuf;

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

// TODO(mcp-server-and-tool-catalog): bind `mcp::serve_stdio` and
// `mcp::serve_http` over a `ProfileProvider` with a `Local`.
/// `mcp.serve_stdio`, a stub.
#[pyfunction]
fn mcp_serve_stdio(profile: Option<String>, home: Option<PathBuf>) -> PyResult<()> {
    let _ = (profile, home);
    Err(PyNotImplementedError::new_err(
        "`mcp.serve_stdio` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(mcp_serve_stdio, module)?)?;
    Ok(())
}
