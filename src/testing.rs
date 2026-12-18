//! `fico_sdk._core._testing`: helpers that the bridge's tests call, built
//! only with the `testing` feature, so the wheels leave them out.
//!
//! No scaffold call panics on purpose, and every callback binding is still a
//! stub, so these reach the panic, callback and wait paths of `runtime.rs`
//! directly, and the `ToolError`s that no catalog tool raises on purpose.

use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use fico_sdk::tool::ToolError;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::add_functions;
use crate::callback;
use crate::runtime;
use crate::tool;

/// How many `emit` calls were dropped before they sent every event.
static EMITS_CANCELLED: AtomicU64 = AtomicU64::new(0);

/// Panics with `message`, in a call on the runtime if `in_runtime`, else on
/// the calling thread.
#[pyfunction]
fn panic(py: Python<'_>, message: String, in_runtime: bool) -> PyResult<()> {
    if in_runtime {
        runtime::block_on(py, async move { fail(message) })
    } else {
        runtime::call_sync(|| fail(message)).map(|_| ())
    }
}

/// Panics with `message`, as a call that returns a `Result` would.
fn fail(message: String) -> fico_sdk::Result<()> {
    std::panic::panic_any(message)
}

/// Waits `seconds` on the runtime.
#[pyfunction]
fn sleep(py: Python<'_>, seconds: f64) -> PyResult<()> {
    runtime::block_on(py, async move {
        tokio::time::sleep(Duration::from_secs_f64(seconds)).await;
        Ok(())
    })
}

/// Sends `0..count` to `callback`, one every `delay` seconds, from a call on
/// the runtime, and returns `count`.
#[pyfunction]
fn emit(py: Python<'_>, count: u64, delay: f64, callback: Py<PyAny>) -> PyResult<u64> {
    runtime::block_on_events(
        py,
        |sink| async move {
            let mut guard = Cancelled(true);
            for event in 0..count {
                sink.send(event);
                tokio::time::sleep(Duration::from_secs_f64(delay)).await;
            }
            guard.0 = false;
            Ok(count)
        },
        move |py, event| callback::call(py, &callback, event),
    )
}

/// How many `emit` calls were dropped before they sent every event.
#[pyfunction]
fn emits_cancelled() -> u64 {
    EMITS_CANCELLED.load(Ordering::SeqCst)
}

/// How many times a wait on Python's main thread woke on its timer.
#[pyfunction]
fn wakeups() -> u64 {
    runtime::WAKEUPS.load(Ordering::SeqCst)
}

/// Raises the exception for a `ToolError` of `kind`, `invalid_arguments` or
/// `panicked`, holding `message`, as `Tool.call` raises it: no catalog tool
/// panics on purpose.
#[pyfunction]
fn tool_error(py: Python<'_>, kind: &str, message: String) -> PyResult<()> {
    let error = match kind {
        "invalid_arguments" => ToolError::InvalidArguments(message),
        "panicked" => ToolError::Panicked(message),
        other => return Err(PyValueError::new_err(format!("unknown kind `{other}`"))),
    };
    Err(tool::to_py(py, error))
}

/// Counts an `emit` that is dropped while it is still `true`.
struct Cancelled(bool);

impl Drop for Cancelled {
    fn drop(&mut self) {
        if self.0 {
            EMITS_CANCELLED.fetch_add(1, Ordering::SeqCst);
        }
    }
}

/// Registers `_testing` as a submodule of `module`.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    let testing = &PyModule::new(module.py(), "_testing")?;
    add_functions!(
        testing,
        panic,
        sleep,
        emit,
        emits_cancelled,
        wakeups,
        tool_error
    )?;
    // An attribute, not an `add_submodule`, so it stays out of `__all__`.
    module.setattr("_testing", testing)?;
    Ok(())
}
