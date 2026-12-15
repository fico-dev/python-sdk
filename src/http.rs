//! The bindings of the HTTP transport, `fico_sdk::Client` and its request
//! builder.
//!
//! The scaffold builds a `Client` from its base URL and bearer token, which
//! every test needs; the rest of the client is a stub.

use fico_sdk::Client;
use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;

use crate::errors;

/// `_core.Client`: a `fico_sdk::Client`. Cheap to clone, and safe to share
/// between threads. It never shows its bearer token.
#[pyclass(frozen, module = "fico_sdk._core", name = "Client")]
pub(crate) struct PyClient(pub(crate) Client);

#[pymethods]
impl PyClient {
    /// `Client::builder(base_url)`, with `bearer_token` if it is set. Makes
    /// no request.
    #[new]
    fn new(py: Python<'_>, base_url: &str, bearer_token: Option<String>) -> PyResult<Self> {
        let mut builder = Client::builder(base_url);
        if let Some(token) = bearer_token {
            builder = builder.bearer_token(token);
        }
        builder
            .build()
            .map(PyClient)
            .map_err(|error| errors::to_py(py, error))
    }
}

// TODO(http-client): bind `Client::request`, its builder's options, the
// response and `paginate`.
/// `Client::request`, a stub.
#[pyfunction]
fn client_request(client: &Bound<'_, PyClient>, method: &str, path: &str) -> PyResult<()> {
    let _ = (client, method, path);
    Err(PyNotImplementedError::new_err(
        "`Client.request` is not implemented yet",
    ))
}

/// Registers `Client` and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyClient>()?;
    module.add_function(wrap_pyfunction!(client_request, module)?)?;
    Ok(())
}
