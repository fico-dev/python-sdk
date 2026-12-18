//! The bindings of the HTTP transport: `fico_sdk::Client` and its builder,
//! its requests and their `Response`, `paginate` and `RetryPolicy`.
//!
//! The builders' methods become arguments: each binding calls the builder
//! method of every argument that is set, in the order of the arguments, as
//! a chain of those calls would, and leaves the Rust default for the others.
//! Times cross as `float` seconds.

use std::time::Duration;

use fico_sdk::{Client, Method, RequestBuilder, Response, RetryPolicy};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use serde_json::Value;
use serde_json::value::RawValue;

use crate::convert::{self, Json};
use crate::{add_functions, errors, runtime};

/// `_core.Client`: a `fico_sdk::Client`. Cheap to clone, and safe to share
/// between threads. It never shows its bearer token.
#[pyclass(frozen, module = "fico_sdk._core", name = "Client")]
pub(crate) struct PyClient(pub(crate) Client);

#[pymethods]
impl PyClient {
    /// `Client::builder(base_url)`, then the builder method of each argument
    /// that is set, and `build`. `headers` are `(name, value)` pairs, each
    /// one a `header` call. Makes no request.
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        py: Python<'_>,
        base_url: &str,
        bearer_token: Option<String>,
        user_agent: Option<String>,
        headers: Vec<(String, String)>,
        timeout: Option<f64>,
        connect_timeout: Option<f64>,
        read_timeout: Option<f64>,
        retry: Option<&Bound<'_, PyRetryPolicy>>,
    ) -> PyResult<Self> {
        let mut builder = Client::builder(base_url);
        if let Some(token) = bearer_token {
            builder = builder.bearer_token(token);
        }
        if let Some(user_agent) = user_agent {
            builder = builder.user_agent(user_agent);
        }
        for (name, value) in headers {
            builder = builder.header(name, value);
        }
        if let Some(timeout) = timeout {
            builder = builder.timeout(duration(timeout, "timeout")?);
        }
        if let Some(timeout) = connect_timeout {
            builder = builder.connect_timeout(duration(timeout, "connect_timeout")?);
        }
        if let Some(timeout) = read_timeout {
            builder = builder.read_timeout(duration(timeout, "read_timeout")?);
        }
        if let Some(retry) = retry {
            builder = builder.retry(retry.get().0.clone());
        }
        builder
            .build()
            .map(PyClient)
            .map_err(|error| errors::to_py(py, error))
    }

    /// `Client::with_bearer_token`.
    fn with_bearer_token(&self, py: Python<'_>, token: &str) -> PyResult<Self> {
        self.0
            .with_bearer_token(token)
            .map(PyClient)
            .map_err(|error| errors::to_py(py, error))
    }
}

/// `_core.RetryPolicy`: a `fico_sdk::RetryPolicy`, compared with its
/// `PartialEq`.
#[pyclass(frozen, eq, module = "fico_sdk._core", name = "RetryPolicy")]
#[derive(PartialEq)]
pub(crate) struct PyRetryPolicy(RetryPolicy);

#[pymethods]
impl PyRetryPolicy {
    /// `RetryPolicy::default()`, then the builder method of each argument
    /// that is set. `methods` are `Method` names, such as `GET`.
    #[new]
    fn new(
        max_retries: Option<u32>,
        max_transport_retries: Option<u32>,
        backoff_factor: Option<f64>,
        jitter: Option<f64>,
        max_backoff: Option<f64>,
        statuses: Option<Vec<u16>>,
        methods: Option<Vec<String>>,
    ) -> PyResult<Self> {
        let mut policy = RetryPolicy::default();
        if let Some(max_retries) = max_retries {
            policy = policy.max_retries(max_retries);
        }
        if let Some(max_transport_retries) = max_transport_retries {
            policy = policy.max_transport_retries(max_transport_retries);
        }
        if let Some(backoff_factor) = backoff_factor {
            policy = policy.backoff_factor(duration(backoff_factor, "backoff_factor")?);
        }
        if let Some(jitter) = jitter {
            policy = policy.jitter(duration(jitter, "jitter")?);
        }
        if let Some(max_backoff) = max_backoff {
            policy = policy.max_backoff(duration(max_backoff, "max_backoff")?);
        }
        if let Some(statuses) = statuses {
            policy = policy.statuses(&statuses);
        }
        if let Some(methods) = methods {
            let methods = methods
                .iter()
                .map(|name| method(name))
                .collect::<PyResult<Vec<_>>>()?;
            policy = policy.methods(&methods);
        }
        Ok(PyRetryPolicy(policy))
    }

    /// `RetryPolicy::none()`.
    #[staticmethod]
    fn none() -> Self {
        PyRetryPolicy(RetryPolicy::none())
    }
}

/// `_core.Response`: a `fico_sdk::Response`, with its body in memory.
#[pyclass(frozen, module = "fico_sdk._core", name = "Response")]
pub(crate) struct PyResponse(Response);

#[pymethods]
impl PyResponse {
    /// `Response::status`.
    fn status(&self) -> u16 {
        self.0.status()
    }

    /// `Response::url`.
    fn url(&self) -> &str {
        self.0.url()
    }

    /// `Response::header`.
    fn header(&self, name: &str) -> Option<&str> {
        self.0.header(name)
    }

    /// `Response::bytes`, copied into `bytes`.
    fn bytes<'py>(&self, py: Python<'py>) -> Bound<'py, PyBytes> {
        PyBytes::new(py, self.0.bytes())
    }

    /// `Response::text`.
    fn text(&self, py: Python<'_>) -> PyResult<&str> {
        self.0.text().map_err(|error| errors::to_py(py, error))
    }

    /// `Response::json`, as the body's own JSON text: a `RawValue` keeps the
    /// order of the keys and the integers that a `Value` would not.
    fn json<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        let raw: Box<RawValue> = self.0.json().map_err(|error| errors::to_py(py, error))?;
        Ok(PyBytes::new(py, raw.get().as_bytes()))
    }
}

/// The options that every request takes after its query and body, as
/// their `RequestBuilder` methods.
struct Options {
    headers: Vec<(String, Option<String>)>,
    bearer_token: Option<String>,
    no_auth: bool,
    timeout: Option<f64>,
    read_timeout: Option<f64>,
    retry: Option<RetryPolicy>,
}

impl Options {
    /// Calls the `RequestBuilder` method of each option that is set, in
    /// order: `header`, or `remove_header` for a header without a value,
    /// `bearer_token`, `no_auth`, `timeout`, `read_timeout` and `retry`.
    fn apply(self, mut request: RequestBuilder) -> PyResult<RequestBuilder> {
        for (name, value) in self.headers {
            request = match value {
                Some(value) => request.header(name, value),
                None => request.remove_header(name),
            };
        }
        if let Some(token) = self.bearer_token {
            request = request.bearer_token(token);
        }
        if self.no_auth {
            request = request.no_auth();
        }
        if let Some(timeout) = self.timeout {
            request = request.timeout(duration(timeout, "timeout")?);
        }
        if let Some(timeout) = self.read_timeout {
            request = request.read_timeout(duration(timeout, "read_timeout")?);
        }
        if let Some(retry) = self.retry {
            request = request.retry(retry);
        }
        Ok(request)
    }
}

/// `Client::request(method, path)`, with `query`, `json` and `body`, then
/// the other options, and `send`. `query` and `json` are JSON bytes, and
/// `headers` are `(name, value)` pairs. `json` is sent as it is, a
/// `RawValue`, so the order of its keys and its integers are kept.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn client_request(
    py: Python<'_>,
    client: &Bound<'_, PyClient>,
    method: &str,
    path: &str,
    query: Option<Json<Value>>,
    json: Option<Json<Box<RawValue>>>,
    body: Option<&Bound<'_, PyBytes>>,
    headers: Vec<(String, Option<String>)>,
    bearer_token: Option<String>,
    no_auth: bool,
    timeout: Option<f64>,
    read_timeout: Option<f64>,
    retry: Option<&Bound<'_, PyRetryPolicy>>,
) -> PyResult<PyResponse> {
    let mut request = client.get().0.request(self::method(method)?, path);
    if let Some(query) = query {
        request = request.query(&*query);
    }
    if let Some(json) = json {
        request = request.json(&*json);
    }
    if let Some(body) = body {
        request = request.body(body.as_bytes().to_vec());
    }
    let options = Options {
        headers,
        bearer_token,
        no_auth,
        timeout,
        read_timeout,
        retry: retry.map(|retry| retry.get().0.clone()),
    };
    let request = options.apply(request)?;
    runtime::block_on(py, request.send()).map(PyResponse)
}

/// `Client::get(path)`, with `query`, then the other options, and
/// `paginate` with `items_key` and `max_pages`, collected. The items cross
/// as JSON bytes.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn client_paginate<'py>(
    py: Python<'py>,
    client: &Bound<'py, PyClient>,
    path: &str,
    query: Option<Json<Value>>,
    headers: Vec<(String, Option<String>)>,
    bearer_token: Option<String>,
    no_auth: bool,
    timeout: Option<f64>,
    read_timeout: Option<f64>,
    retry: Option<&Bound<'py, PyRetryPolicy>>,
    items_key: Option<String>,
    max_pages: Option<usize>,
) -> PyResult<Bound<'py, PyAny>> {
    let mut request = client.get().0.get(path);
    if let Some(query) = query {
        request = request.query(&*query);
    }
    let options = Options {
        headers,
        bearer_token,
        no_auth,
        timeout,
        read_timeout,
        retry: retry.map(|retry| retry.get().0.clone()),
    };
    let mut pages = options.apply(request)?.paginate::<Value>();
    if let Some(items_key) = items_key {
        pages = pages.items_key(items_key);
    }
    if let Some(max_pages) = max_pages {
        pages = pages.max_pages(max_pages);
    }
    let items = runtime::block_on(py, pages.collect())?;
    convert::json(py, &items)
}

/// The `Method` named `name`, such as `GET`.
fn method(name: &str) -> PyResult<Method> {
    match name {
        "GET" => Ok(Method::Get),
        "POST" => Ok(Method::Post),
        "PUT" => Ok(Method::Put),
        "PATCH" => Ok(Method::Patch),
        "DELETE" => Ok(Method::Delete),
        _ => Err(PyValueError::new_err(format!(
            "invalid `method`: {name:?} is not GET, POST, PUT, PATCH or DELETE"
        ))),
    }
}

/// `seconds` as a `Duration`, for the argument `name`.
fn duration(seconds: f64, name: &str) -> PyResult<Duration> {
    Duration::try_from_secs_f64(seconds)
        .map_err(|error| PyValueError::new_err(format!("invalid `{name}`: {error}")))
}

/// Registers the classes and every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PyClient>()?;
    module.add_class::<PyRetryPolicy>()?;
    module.add_class::<PyResponse>()?;
    add_functions!(module, client_request, client_paginate)
}
