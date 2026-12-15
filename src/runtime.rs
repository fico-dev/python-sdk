//! The tokio runtime that runs every call, and the blocking wait for a call's
//! result.
//!
//! One multi-threaded runtime per process holds every call. It starts on
//! first use, and again in a child process after `fork`, whose copy of the
//! parent's runtime has no worker threads.
//!
//! A call spawns its future on the runtime, then waits for its result with
//! the interpreter released, so other Python threads run meanwhile. On
//! Python's main thread, the wait wakes every 50 ms to run Python's signal
//! handlers: a Ctrl-C raises `KeyboardInterrupt` and drops the future, which
//! cancels the Rust call. On any other thread, the wait wakes only for the
//! call's result or events, since Python handles signals on the main thread
//! only.

use std::any::Any;
use std::future::Future;
use std::sync::mpsc::{self, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use pyo3::prelude::*;
use pyo3::sync::PyOnceLock;
use tokio::runtime::{Builder, Handle};
use tokio::task::JoinError;

use crate::callback::Sink;
use crate::errors;

/// How often a call on Python's main thread runs the signal handlers.
const SIGNAL_INTERVAL: Duration = Duration::from_millis(50);

/// The runtime's handle, and the process it was started in.
static RUNTIME: Mutex<Option<(u32, Handle)>> = Mutex::new(None);

/// How many times a wait woke on its timer, for `_testing.wakeups`.
#[cfg(feature = "testing")]
pub(crate) static WAKEUPS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);

/// The runtime's handle, starting the runtime if this process has none.
///
/// The runtime is never shut down: it lives as long as the process. A
/// runtime that a child process inherited through `fork` has no threads, so
/// the child starts its own and leaves the copy alone.
fn handle() -> PyResult<Handle> {
    let pid = std::process::id();
    let mut runtime = RUNTIME
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    if let Some((started_in, handle)) = runtime.as_ref()
        && *started_in == pid
    {
        return Ok(handle.clone());
    }
    let built = Builder::new_multi_thread()
        .enable_all()
        .thread_name("fico-sdk")
        .build()
        .map_err(|error| {
            errors::fico_error(format!("could not start the FICO SDK's runtime: {error}"))
        })?;
    let handle = built.handle().clone();
    // Shutting a runtime down joins its threads, which an inherited copy
    // doesn't have, so neither runtime is ever dropped.
    std::mem::forget(built);
    if let Some((_, inherited)) = runtime.replace((pid, handle.clone())) {
        std::mem::forget(inherited);
    }
    Ok(handle)
}

/// What a call sends to the thread that waits for it.
enum Message<T, E> {
    /// An event for the call's Python callback.
    Event(E),
    /// The call's result, or its panic.
    Done(Result<fico_sdk::Result<T>, JoinError>),
}

/// Runs `future` on the runtime and waits for its result, with the
/// interpreter released.
///
/// # Errors
///
/// Returns the call's error as its Python exception, a panic as `FicoError`,
/// and the error of a signal handler, such as `KeyboardInterrupt`, after
/// cancelling the call.
pub(crate) fn block_on<F, T>(py: Python<'_>, future: F) -> PyResult<T>
where
    F: Future<Output = fico_sdk::Result<T>> + Send + 'static,
    T: Send + 'static,
{
    block_on_events(
        py,
        |_: Sink<std::convert::Infallible>| future,
        |_, never| match never {},
    )
}

/// Runs the future that `start` makes on the runtime and waits for its
/// result, with the interpreter released, calling `on_event` on this thread
/// for each event that the future sends to its [`Sink`], in order.
///
/// # Errors
///
/// As [`block_on`], and returns the error of `on_event` after cancelling the
/// call.
pub(crate) fn block_on_events<S, F, T, E, C>(
    py: Python<'_>,
    start: S,
    mut on_event: C,
) -> PyResult<T>
where
    S: FnOnce(Sink<E>) -> F,
    F: Future<Output = fico_sdk::Result<T>> + Send + 'static,
    T: Send + 'static,
    E: Send + 'static,
    C: FnMut(Python<'_>, E) -> PyResult<()> + Send,
{
    let handle = handle()?;
    let main_thread = is_main_thread(py)?;
    let (sender, receiver) = mpsc::channel::<Message<T, E>>();
    let events = sender.clone();
    let sink = Sink::new(Arc::new(move |event| {
        // The receiver is gone only after the call ended or was cancelled.
        let _ = events.send(Message::Event(event));
    }));
    let task = handle.spawn(start(sink));
    let abort = task.abort_handle();
    handle.spawn(async move {
        let _ = sender.send(Message::Done(task.await));
    });

    let done = py.detach(move || {
        loop {
            let message = if main_thread {
                match receiver.recv_timeout(SIGNAL_INTERVAL) {
                    Ok(message) => message,
                    Err(RecvTimeoutError::Timeout) => {
                        #[cfg(feature = "testing")]
                        WAKEUPS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if let Err(error) = Python::attach(|py| py.check_signals()) {
                            abort.abort();
                            return Err(error);
                        }
                        continue;
                    }
                    Err(RecvTimeoutError::Disconnected) => return Err(lost()),
                }
            } else {
                match receiver.recv() {
                    Ok(message) => message,
                    Err(_) => return Err(lost()),
                }
            };
            match message {
                Message::Event(event) => {
                    if let Err(error) = Python::attach(|py| on_event(py, event)) {
                        abort.abort();
                        return Err(error);
                    }
                }
                Message::Done(done) => return Ok(done),
            }
        }
    })?;
    match done {
        Ok(result) => result.map_err(|error| errors::to_py(py, error)),
        // The task is aborted only after the wait returned, so a join error
        // is a panic.
        Err(error) => match error.try_into_panic() {
            Ok(payload) => Err(errors::panic_error(payload)),
            Err(_) => Err(lost()),
        },
    }
}

/// Runs `call` on this thread, raising a panic as `FicoError`.
///
/// # Errors
///
/// Returns a panic of `call` as `FicoError`.
pub(crate) fn call_sync<T>(call: impl FnOnce() -> T) -> PyResult<T> {
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(call)).map_err(errors::panic_error)
}

/// The error of a call whose result never came, which only a bug in the
/// bridge can cause.
fn lost() -> PyErr {
    errors::fico_error("internal error in the FICO SDK: a call ended without a result".to_owned())
}

/// Whether this thread is Python's main thread, the only one that runs
/// signal handlers.
fn is_main_thread(py: Python<'_>) -> PyResult<bool> {
    static THREADING: PyOnceLock<(Py<PyAny>, Py<PyAny>)> = PyOnceLock::new();
    let (main_thread, get_ident) = THREADING.get_or_try_init(py, || -> PyResult<_> {
        let threading = py.import("threading")?;
        Ok((
            threading.getattr("main_thread")?.unbind(),
            threading.getattr("get_ident")?.unbind(),
        ))
    })?;
    let main = main_thread.bind(py).call0()?.getattr("ident")?;
    let current = get_ident.bind(py).call0()?;
    main.eq(current)
}

/// The text of a panic's payload.
pub(crate) fn panic_message(payload: &(dyn Any + Send)) -> String {
    if let Some(message) = payload.downcast_ref::<&str>() {
        (*message).to_owned()
    } else if let Some(message) = payload.downcast_ref::<String>() {
        message.clone()
    } else {
        "a panic with no message".to_owned()
    }
}
