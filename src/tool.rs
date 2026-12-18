//! The hand-written bindings of `fico_sdk::tool`: the operation catalog as
//! callable tools (plan §5.8).
//!
//! A stub until its task: each function raises `NotImplementedError`.

use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

// TODO(mcp-server-and-tool-catalog): bind `decision::tools()`, `Tool` and
// `Tool::call`.
/// `tool.tools`, a stub.
#[pyfunction]
fn tool_tools() -> PyResult<()> {
    Err(PyNotImplementedError::new_err(
        "`tool.tools` is not implemented yet",
    ))
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(tool_tools, module)?)?;
    Ok(())
}
