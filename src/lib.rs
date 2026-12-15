//! The bridge between the FICO® Python SDK and the Rust SDK, `fico-sdk`.
//!
//! maturin builds this crate into the extension module `fico_sdk._core`,
//! which the Python package `fico_sdk` wraps. It holds no logic of its own:
//! every behavior is the Rust SDK's. Each public Rust function has one
//! function here, named `<root>_<method>` or `<module>_<function>`, most of
//! them declared with `bind!`.

use pyo3::prelude::*;

mod auth;
mod callback;
mod config;
mod convert;
mod errors;
mod http;
mod local;
mod logs;
mod mcp;
mod modules;
mod platform;
mod push;
mod runtime;
#[cfg(feature = "testing")]
mod testing;
mod tool;

/// Declares the PyO3 function `name` that calls a Rust SDK method or
/// function, in one line per binding:
///
/// ```text
/// bind!(platform platform_get_run = get_run(workspace_id: String, run_id: String) {
///     RunGetParams { polling, output_dir }
/// } -> RunResult);
/// bind!(platform platform_delete_build = delete_build(workspace_id: String, build_id: String) -> ());
/// bind!(local local_get_run = get_run(@workspace, run_id: String) {
///     RunGetParams { polling, output_dir }
/// } -> RunResult);
/// bind!(fn cache_info = fico_sdk::cache::info(home: Home) -> CacheInfo);
/// bind!(sync platform platform_run_console_url = run_console_url(
///     workspace_id: String, run_id: String,
/// ) -> Option<String>);
/// ```
///
/// - The root, `platform` or `local`, is the binding's first argument, a
///   `_core.Platform` or `_core.Local`; `fn` binds a module function.
///   `@workspace` is a `LocalWorkspaceRef`, which Python passes as two
///   arguments, `workspace_id` and `src`.
/// - Positional arguments have a Rust type that PyO3 extracts (`String`,
///   `PathBuf`, `Json<T>`, `Home`, …), and the call borrows them, so a
///   `String` is passed as a `&str`.
/// - The params struct is built field by field, each field read with
///   `convert::arg` into the field's type, with no `..Default::default()`:
///   a field that the Rust SDK adds or retypes breaks the build.
/// - The return is `()`, `bool`, `String`, `PathBuf` or their `Option`,
///   which cross natively, or any other type, which crosses as JSON bytes.
///   It must be the Rust return type, which the build checks.
/// - Every call but a `sync` one runs on the runtime, with the interpreter
///   released (`runtime::block_on`); `sync` calls are the Rust SDK's
///   infallible functions, run on the calling thread.
macro_rules! bind {
    // The return value, converted to Python.
    (@ret $py:ident, $value:ident, ()) => {{
        let () = $value;
        Ok($py.None().into_bound($py))
    }};
    (@ret $py:ident, $value:ident, bool) => {{
        let value: bool = $value;
        Ok(pyo3::types::PyBool::new($py, value).to_owned().into_any())
    }};
    (@ret $py:ident, $value:ident, String) => {{
        let value: String = $value;
        Ok(pyo3::IntoPyObject::into_pyobject(value, $py)?.into_any())
    }};
    (@ret $py:ident, $value:ident, Option<String>) => {{
        let value: Option<String> = $value;
        Ok(pyo3::IntoPyObject::into_pyobject(value, $py)?.into_any())
    }};
    (@ret $py:ident, $value:ident, PathBuf) => {{
        let value: std::path::PathBuf = $value;
        Ok(pyo3::IntoPyObject::into_pyobject(value, $py)?.into_any())
    }};
    (@ret $py:ident, $value:ident, Option<PathBuf>) => {{
        let value: Option<std::path::PathBuf> = $value;
        Ok(pyo3::IntoPyObject::into_pyobject(value, $py)?.into_any())
    }};
    (@ret $py:ident, $value:ident, $($ret:tt)+) => {{
        let value: $($ret)+ = $value;
        $crate::convert::json($py, &value)
    }};

    // A method of `Platform`.
    (platform $name:ident = $method:ident ( $($arg:ident : $type:ty),* $(,)? )
        $( { $params:ident { $($field:ident),* $(,)? } } )? -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        #[allow(clippy::too_many_arguments)]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            root: &pyo3::Bound<'py, $crate::platform::PyPlatform>,
            $($arg: $type,)*
            $($($field: &pyo3::Bound<'py, pyo3::PyAny>,)*)?
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            let root = root.get().0.clone();
            $( let params = $params { $($field: $crate::convert::arg($field, stringify!($field))?,)* }; )?
            let value = $crate::runtime::block_on(py, async move {
                root.$method($(&$arg,)* $({ let params: $params = params; params })?).await
            })?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };

    // A method of `Local` that takes a `LocalWorkspaceRef` first.
    (local $name:ident = $method:ident ( @workspace $(, $arg:ident : $type:ty)* $(,)? )
        $( { $params:ident { $($field:ident),* $(,)? } } )? -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        #[allow(clippy::too_many_arguments)]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            root: &pyo3::Bound<'py, $crate::local::PyLocal>,
            workspace_id: Option<String>,
            src: Option<std::path::PathBuf>,
            $($arg: $type,)*
            $($($field: &pyo3::Bound<'py, pyo3::PyAny>,)*)?
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            let root = root.get().0.clone();
            let workspace = fico_sdk::decision::LocalWorkspaceRef { workspace_id, src };
            $( let params = $params { $($field: $crate::convert::arg($field, stringify!($field))?,)* }; )?
            let value = $crate::runtime::block_on(py, async move {
                root.$method(&workspace, $(&$arg,)* $({ let params: $params = params; params })?).await
            })?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };

    // Any other method of `Local`.
    (local $name:ident = $method:ident ( $($arg:ident : $type:ty),* $(,)? )
        $( { $params:ident { $($field:ident),* $(,)? } } )? -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        #[allow(clippy::too_many_arguments)]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            root: &pyo3::Bound<'py, $crate::local::PyLocal>,
            $($arg: $type,)*
            $($($field: &pyo3::Bound<'py, pyo3::PyAny>,)*)?
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            let root = root.get().0.clone();
            $( let params = $params { $($field: $crate::convert::arg($field, stringify!($field))?,)* }; )?
            let value = $crate::runtime::block_on(py, async move {
                root.$method($(&$arg,)* $({ let params: $params = params; params })?).await
            })?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };

    // An async module function.
    (fn $name:ident = $($function:ident)::+ ( $($arg:ident : $type:ty),* $(,)? )
        $( { $params:ident { $($field:ident),* $(,)? } } )? -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        #[allow(clippy::too_many_arguments)]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            $($arg: $type,)*
            $($($field: &pyo3::Bound<'py, pyo3::PyAny>,)*)?
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            $( let params = $params { $($field: $crate::convert::arg($field, stringify!($field))?,)* }; )?
            let value = $crate::runtime::block_on(py, async move {
                $($function)::+($(&$arg,)* $({ let params: $params = params; params })?).await
            })?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };

    // An infallible, sync method of `Platform`.
    (sync platform $name:ident = $method:ident ( $($arg:ident : $type:ty),* $(,)? ) -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            root: &pyo3::Bound<'py, $crate::platform::PyPlatform>,
            $($arg: $type,)*
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            let root = root.get();
            let value = $crate::runtime::call_sync(|| root.0.$method($(&$arg),*))?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };

    // An infallible, sync module function.
    (sync fn $name:ident = $($function:ident)::+ ( $($arg:ident : $type:ty),* $(,)? ) -> $($ret:tt)+) => {
        #[pyo3::pyfunction]
        pub(crate) fn $name<'py>(
            py: pyo3::Python<'py>,
            $($arg: $type,)*
        ) -> pyo3::PyResult<pyo3::Bound<'py, pyo3::PyAny>> {
            let value = $crate::runtime::call_sync(|| $($function)::+($(&$arg),*))?;
            $crate::bind!(@ret py, value, $($ret)+)
        }
    };
}

pub(crate) use bind;

/// Adds each PyO3 function to `module`.
macro_rules! add_functions {
    ($module:ident, $($function:ident),* $(,)?) => {{
        $( $module.add_function(pyo3::wrap_pyfunction!($function, $module)?)?; )*
        Ok::<(), pyo3::PyErr>(())
    }};
}

pub(crate) use add_functions;

/// The extension module `fico_sdk._core`.
///
/// It declares `gil_used = false`, so the free-threaded build of CPython
/// keeps the GIL off when it imports it. Each binding file registers its own
/// functions, so a task that owns one never edits this file.
#[pymodule(gil_used = false)]
fn _core(module: &Bound<'_, PyModule>) -> PyResult<()> {
    // A panic is raised as `FicoError`, with its message (`errors.rs`), so
    // the default hook's report on stderr would only break the rule that the
    // SDK never prints. Each extension module links its own copy of the
    // standard library, so this hook covers the bridge's panics only.
    std::panic::set_hook(Box::new(|_| {}));
    module.add("VERSION", env!("CARGO_PKG_VERSION"))?;
    module.add("RUST_SDK_VERSION", fico_sdk::VERSION)?;
    http::register(module)?;
    platform::register(module)?;
    local::register(module)?;
    modules::register(module)?;
    config::register(module)?;
    auth::register(module)?;
    logs::register(module)?;
    push::register(module)?;
    mcp::register(module)?;
    tool::register(module)?;
    #[cfg(feature = "testing")]
    testing::register(module)?;
    Ok(())
}
