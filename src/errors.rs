//! The Rust SDK's errors as the Python exceptions of `fico_sdk.errors` (plan
//! §5.5).
//!
//! Each `Error` variant raises its class, with the Rust `Display` text as its
//! message and the variant's fields as attributes. The Rust `source()` chain
//! becomes the `__cause__` chain, each link a `FicoError` with its text. A
//! variant this bridge doesn't know yet is a plain `FicoError`, and a panic
//! is a `FicoError` too, never PyO3's `PanicException`.

use std::any::Any;
use std::error::Error as _;

use fico_sdk::{Error, ProfileProblem};
use pyo3::exceptions::{PyNotImplementedError, PyRuntimeError};
use pyo3::prelude::*;
use pyo3::types::PyDict;

/// The Python exception for `error`.
pub(crate) fn to_py(py: Python<'_>, error: Error) -> PyErr {
    exception(py, &error).unwrap_or_else(|failed| failed)
}

/// A `FicoError` with `message`.
pub(crate) fn fico_error(message: String) -> PyErr {
    Python::attach(
        |py| match instance(py, "FicoError", message.clone(), None) {
            Ok(error) => error,
            // Only a broken install has no `fico_sdk.errors`.
            Err(_) => PyRuntimeError::new_err(message),
        },
    )
}

/// The `FicoError` for a panic with `payload`.
pub(crate) fn panic_error(payload: Box<dyn Any + Send>) -> PyErr {
    fico_error(format!(
        "internal error in the FICO SDK: {}",
        crate::runtime::panic_message(payload.as_ref())
    ))
}

/// Builds the exception for `error`, with its `__cause__` chain.
fn exception(py: Python<'_>, error: &Error) -> PyResult<PyErr> {
    let message = error.to_string();
    let attributes = PyDict::new(py);
    let class = match error {
        Error::InvalidUrl { url, reason, .. } => {
            attributes.set_item("url", url)?;
            attributes.set_item("reason", reason)?;
            "InvalidUrlError"
        }
        Error::InvalidHeader { name, .. } => {
            attributes.set_item("name", name)?;
            "InvalidHeaderError"
        }
        Error::Encode { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "EncodeError"
        }
        Error::Init { .. } => "InitError",
        Error::Connect { url, .. } => {
            attributes.set_item("url", url)?;
            "ConnectError"
        }
        Error::Timeout { url, after, .. } => {
            attributes.set_item("url", url)?;
            attributes.set_item("after", after.as_secs_f64())?;
            "RequestTimeoutError"
        }
        Error::Request { url, .. } => {
            attributes.set_item("url", url)?;
            "RequestError"
        }
        Error::Status {
            status, url, body, ..
        } => {
            attributes.set_item("status", status)?;
            attributes.set_item("url", url)?;
            attributes.set_item("body", body)?;
            "StatusError"
        }
        Error::Redirect {
            status,
            url,
            location,
            ..
        } => {
            attributes.set_item("status", status)?;
            attributes.set_item("url", url)?;
            attributes.set_item("location", location)?;
            "RedirectError"
        }
        Error::Decode { url, .. } => {
            attributes.set_item("url", url)?;
            "DecodeError"
        }
        Error::Pagination { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "PaginationError"
        }
        Error::Invalid { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "InvalidError"
        }
        Error::Io { path, source, .. } => {
            attributes.set_item("path", path)?;
            attributes.set_item("errno", source.raw_os_error())?;
            attributes.set_item("strerror", source.to_string())?;
            "IoError"
        }
        Error::Manifest { path, reason, .. } => {
            attributes.set_item("path", path)?;
            attributes.set_item("reason", reason)?;
            "ManifestError"
        }
        Error::Command {
            program,
            status,
            stderr,
            ..
        } => {
            attributes.set_item("program", program)?;
            attributes.set_item("status", status)?;
            attributes.set_item("stderr", stderr)?;
            "CommandError"
        }
        Error::NotFound { kind, id, .. } => {
            attributes.set_item("kind", kind)?;
            attributes.set_item("id", id)?;
            "NotFoundError"
        }
        Error::NotLoggedIn { session, .. } => {
            attributes.set_item("session", session)?;
            "NotLoggedInError"
        }
        Error::Login { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "LoginError"
        }
        Error::Profile {
            profile, problem, ..
        } => {
            attributes.set_item("profile", profile)?;
            attributes.set_item("problem", profile_problem(py, problem)?)?;
            "ProfileError"
        }
        Error::Wait { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "WaitError"
        }
        Error::Serve { reason, .. } => {
            attributes.set_item("reason", reason)?;
            "ServeError"
        }
        Error::Unimplemented { .. } => return Ok(PyNotImplementedError::new_err(message)),
        _ => "FicoError",
    };
    let exception = instance(py, class, message, Some(&attributes))?;
    exception.set_cause(py, causes(py, error)?);
    Ok(exception)
}

/// The `__cause__` chain of `error`'s sources, each a `FicoError` with its
/// text, outermost first.
fn causes(py: Python<'_>, error: &Error) -> PyResult<Option<PyErr>> {
    let mut texts = Vec::new();
    let mut source = error.source();
    while let Some(cause) = source {
        texts.push(cause.to_string());
        source = cause.source();
    }
    let mut chain: Option<PyErr> = None;
    for text in texts.into_iter().rev() {
        let link = instance(py, "FicoError", text, None)?;
        link.set_cause(py, chain);
        chain = Some(link);
    }
    Ok(chain)
}

/// An instance of the class `class` of `fico_sdk.errors`, built with
/// `message` and the keyword arguments `attributes`.
fn instance(
    py: Python<'_>,
    class: &str,
    message: String,
    attributes: Option<&Bound<'_, PyDict>>,
) -> PyResult<PyErr> {
    let class = py.import("fico_sdk.errors")?.getattr(class)?;
    Ok(PyErr::from_value(class.call((message,), attributes)?))
}

/// The `fico_sdk.errors.ProfileProblem` model for `problem`.
fn profile_problem<'py>(py: Python<'py>, problem: &ProfileProblem) -> PyResult<Bound<'py, PyAny>> {
    let fields = PyDict::new(py);
    let kind = match problem {
        ProfileProblem::NotPkce { auth_type, .. } => {
            fields.set_item("auth_type", auth_type)?;
            "not_pkce"
        }
        ProfileProblem::NoEndpoint => "no_endpoint",
        ProfileProblem::NoSession { endpoint, .. } => {
            fields.set_item("endpoint", endpoint)?;
            "no_session"
        }
        ProfileProblem::NoOidc { endpoint, .. } => {
            fields.set_item("endpoint", endpoint)?;
            "no_oidc"
        }
        ProfileProblem::Team {
            endpoint,
            team,
            teams,
            ..
        } => {
            fields.set_item("endpoint", endpoint)?;
            fields.set_item("team", team)?;
            fields.set_item("teams", teams)?;
            "team"
        }
        ProfileProblem::NewDefaultNeeded { profiles, .. } => {
            fields.set_item("profiles", profiles)?;
            "new_default_needed"
        }
        _ => "unknown",
    };
    fields.set_item("kind", kind)?;
    py.import("fico_sdk.errors")?
        .getattr("ProfileProblem")?
        .call_method1("model_validate", (fields,))
}
