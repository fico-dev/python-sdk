//! The bridge between the FICO® Python SDK and the Rust SDK, `fico-sdk`.
//!
//! maturin builds this crate into the extension module `fico_sdk._core`,
//! which the Python package `fico_sdk` wraps. It holds no logic of its own:
//! every behavior is the Rust SDK's.

use pyo3::prelude::*;

/// The extension module `fico_sdk._core`.
///
/// It declares `gil_used = false`, so the free-threaded build of CPython
/// keeps the GIL off when it imports it.
#[pymodule(gil_used = false)]
fn _core(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("VERSION", env!("CARGO_PKG_VERSION"))?;
    module.add("RUST_SDK_VERSION", fico_sdk::VERSION)?;
    Ok(())
}
