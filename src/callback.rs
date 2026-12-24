//! Python callables as Rust callbacks.
//!
//! A Rust callback never touches Python: it sends each event, entry or line
//! to a [`Sink`], and the thread that waits for the call
//! ([`runtime::block_on_events`](crate::runtime::block_on_events)) calls the
//! Python function with it, in order. So a callback runs on the caller's
//! thread, may use anything the caller can, the SDK included, and a slow one
//! never stalls the Rust side. An exception in it cancels the call.

use std::sync::Arc;

use pyo3::prelude::*;

/// Where a call's Rust callback sends its events. Cheap to clone.
///
/// `push.rs` and `logs.rs` are still stubs; `auth.rs` and `config.rs` send
/// events today.
pub(crate) struct Sink<E> {
    send: Arc<dyn Fn(E) + Send + Sync>,
}

impl<E> Clone for Sink<E> {
    fn clone(&self) -> Self {
        Self {
            send: Arc::clone(&self.send),
        }
    }
}

impl<E> Sink<E> {
    /// A sink that hands each event to `send`.
    pub(crate) fn new(send: Arc<dyn Fn(E) + Send + Sync>) -> Self {
        Self { send }
    }

    /// Sends `event` to the waiting thread. After the call ended or was
    /// cancelled, the event is dropped.
    pub(crate) fn send(&self, event: E) {
        (self.send)(event);
    }
}

/// Calls the Python `callback` with `argument`.
///
/// # Errors
///
/// Returns the exception that the callback raised.
pub(crate) fn call<'py, A>(py: Python<'py>, callback: &Py<PyAny>, argument: A) -> PyResult<()>
where
    A: IntoPyObject<'py>,
{
    callback.bind(py).call1((argument,))?;
    Ok(())
}
