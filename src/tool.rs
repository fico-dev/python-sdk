//! The hand-written bindings of `fico_sdk::tool`: the operation catalog,
//! `decision::tools()`, as callable tools (plan §5.8).
//!
//! A tool's call runs on the runtime, as every call does, in a `Context` with
//! the `Platform` and the `Local` that Python passes. `ToolError::Failed`
//! raises the inner error's own class; the other variants raise
//! `fico_sdk.tool.ToolError`, whose `kind` says which.

use fico_sdk::tool::{Context, Tool, ToolError};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde_json::Value;

use crate::local::PyLocal;
use crate::platform::PyPlatform;
use crate::{add_functions, convert, errors, runtime};

/// `_core.Tool`: a `fico_sdk::tool::Tool`, one row of the catalog. Cheap to
/// clone, and safe to share between threads.
#[pyclass(frozen, module = "fico_sdk._core", name = "Tool")]
pub(crate) struct PyTool(Tool);

#[pymethods]
impl PyTool {
    /// `Tool::name`, e.g. `decision_platform_run_get`.
    #[getter]
    fn name(&self) -> &'static str {
        self.0.name()
    }

    /// `Tool::title`, if the tool sets one.
    #[getter]
    fn title(&self) -> Option<&'static str> {
        self.0.title()
    }

    /// `Tool::description`.
    #[getter]
    fn description(&self) -> &'static str {
        self.0.description()
    }

    /// `Tool::input_schema`, as JSON bytes.
    #[getter]
    fn input_schema<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        convert::json(py, self.0.input_schema())
    }

    /// `Tool::is_local_only`.
    #[getter]
    fn is_local_only(&self) -> bool {
        self.0.is_local_only()
    }

    /// `Tool::is_read_only`.
    #[getter]
    fn is_read_only(&self) -> bool {
        self.0.is_read_only()
    }

    /// `Tool::is_read_only_in_remote_mode`.
    #[getter]
    fn is_read_only_in_remote_mode(&self) -> bool {
        self.0.is_read_only_in_remote_mode()
    }

    /// `Tool::is_destructive`.
    #[getter]
    fn is_destructive(&self) -> bool {
        self.0.is_destructive()
    }
}

/// `decision::tools()`: every row of the catalog.
#[pyfunction]
fn tool_tools() -> PyResult<Vec<PyTool>> {
    runtime::call_sync(|| {
        fico_sdk::decision::tools()
            .into_iter()
            .map(PyTool)
            .collect()
    })
}

/// `Tool::call`, in a context with `platform` and `local` if they are set,
/// with the JSON `arguments`. Returns the result as JSON bytes.
#[pyfunction]
fn tool_call<'py>(
    py: Python<'py>,
    tool: &Bound<'py, PyTool>,
    arguments: &Bound<'py, PyAny>,
    platform: Option<&Bound<'py, PyPlatform>>,
    local: Option<&Bound<'py, PyLocal>>,
) -> PyResult<Bound<'py, PyAny>> {
    let tool = tool.get().0.clone();
    let arguments: Value = convert::arg(arguments, "arguments")?;
    let mut context = Context::new();
    if let Some(platform) = platform {
        context = context.with_platform(platform.get().0.clone());
    }
    if let Some(local) = local {
        context = context.with_local(local.get().0.clone());
    }
    // The tool's own error is not a `fico_sdk::Error`, so the call returns
    // it as its value, and it is raised here.
    let result = runtime::block_on(py, async move { Ok(tool.call(context, arguments).await) })?;
    match result {
        Ok(value) => convert::json(py, &value),
        Err(error) => Err(to_py(py, error)),
    }
}

/// The Python exception for `error`: the inner error's class for
/// `ToolError::Failed`, `fico_sdk.tool.ToolError` for the other variants,
/// and a plain `FicoError` for a variant this bridge doesn't know yet.
pub(crate) fn to_py(py: Python<'_>, error: ToolError) -> PyErr {
    let message = error.to_string();
    let (kind, reason) = match error {
        ToolError::Failed(error) => return errors::to_py(py, error),
        ToolError::InvalidArguments(reason) => ("invalid_arguments", reason),
        ToolError::Panicked(reason) => ("panicked", reason),
        _ => return errors::fico_error(message),
    };
    tool_error(py, message, kind, reason).unwrap_or_else(|failed| failed)
}

/// A `fico_sdk.tool.ToolError` with `message`, `kind` and `reason`.
fn tool_error(py: Python<'_>, message: String, kind: &str, reason: String) -> PyResult<PyErr> {
    let attributes = PyDict::new(py);
    attributes.set_item("kind", kind)?;
    attributes.set_item("reason", reason)?;
    let class = py.import("fico_sdk.tool")?.getattr("ToolError")?;
    Ok(PyErr::from_value(
        class.call((message,), Some(&attributes))?,
    ))
}

/// Registers `Tool` and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyTool>()?;
    add_functions!(module, tool_tools, tool_call)
}
