//! The hand-written bindings of `fico_sdk::mcp`: the MCP server over stdio and
//! HTTP, served from a profile as `fico mcp serve` does (plan §5.8).
//!
//! The profile is resolved once, when the server starts, from
//! `<home>/config.yaml` and the process environment, into a
//! `ProfileProvider`, which builds the context of every call. Over stdio,
//! the context also has the `Local` that Python passes, and without a
//! profile it has only that `Local`, so only the local tools work. Over
//! HTTP, a profile is required. Both block until the transport closes, or
//! until a Ctrl-C on Python's main thread cancels them.

use std::net::{IpAddr, SocketAddr};
use std::path::Path;

use fico_sdk::auth::ProfileProvider;
use fico_sdk::config::{Config, Env};
use fico_sdk::mcp::{self, HttpOptions, Mode, RequestInfo, SurfaceOptions};
use fico_sdk::tool::Context;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::convert::Home;
use crate::local::PyLocal;
use crate::{add_functions, runtime};

/// The tools to advertise: the `Mode` named `mode`, by its Python value,
/// with `read_only` and `admin`.
fn surface(mode: &str, read_only: bool, admin: bool) -> PyResult<SurfaceOptions> {
    let mode = match mode {
        "default" => Mode::Default,
        "minimal" => Mode::Minimal,
        "granular" => Mode::Granular,
        other => {
            return Err(PyValueError::new_err(format!(
                "invalid `mode`: `{other}` is not `default`, `minimal` or `granular`"
            )));
        }
    };
    Ok(SurfaceOptions::default()
        .mode(mode)
        .read_only(read_only)
        .admin(admin))
}

/// The `User-Agent` of the server's platform client, the one that
/// `Platform.from_profile` sends.
fn user_agent() -> String {
    format!(
        "fico-sdk-python/{} fico-sdk/{}",
        env!("CARGO_PKG_VERSION"),
        fico_sdk::VERSION
    )
}

/// The provider for `profile`, resolved from `<home>/config.yaml` and the
/// process environment, or `None` when nothing is configured. Reads the
/// file and makes no request.
async fn provider(home: &Path, profile: Option<&str>) -> fico_sdk::Result<Option<ProfileProvider>> {
    let config = Config::load(home).await?;
    let Some(resolved) = config.resolve(profile, &Env::from_process())? else {
        return Ok(None);
    };
    ProfileProvider::new(home, &resolved, |builder| builder.user_agent(user_agent())).map(Some)
}

/// `mcp::serve_stdio`, over the provider of `profile` with `local`, or with
/// `local` only when nothing is configured.
#[pyfunction]
fn mcp_serve_stdio(
    py: Python<'_>,
    local: &Bound<'_, PyLocal>,
    profile: Option<String>,
    home: Home,
    mode: &str,
    read_only: bool,
    admin: bool,
) -> PyResult<()> {
    let surface = surface(mode, read_only, admin)?;
    let local = local.get().0.clone();
    let home = home.to_path_buf();
    runtime::block_on(py, async move {
        match provider(&home, profile.as_deref()).await? {
            Some(provider) => {
                let provider = provider.with_local(local);
                mcp::serve_stdio(move |info| provider.context(info), surface).await
            }
            None => {
                let provider = move |_: RequestInfo| {
                    let context = Context::new().with_local(local.clone());
                    async move { Ok(context) }
                };
                mcp::serve_stdio(provider, surface).await
            }
        }
    })
}

/// `mcp::serve_http` on `host` and `port`, over the provider of `profile`.
/// `allowed_hosts` and `allowed_origins` replace the defaults of
/// `HttpOptions` when they are set.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn mcp_serve_http(
    py: Python<'_>,
    host: &str,
    port: u16,
    allowed_hosts: Option<Vec<String>>,
    allowed_origins: Option<Vec<String>>,
    profile: Option<String>,
    home: Home,
    mode: &str,
    read_only: bool,
    admin: bool,
) -> PyResult<()> {
    let host: IpAddr = host
        .parse()
        .map_err(|error| PyValueError::new_err(format!("invalid `host`: {error}")))?;
    let addr = SocketAddr::new(host, port);
    let mut options = HttpOptions::default().surface(surface(mode, read_only, admin)?);
    if let Some(hosts) = allowed_hosts {
        options = options.allowed_hosts(hosts);
    }
    if let Some(origins) = allowed_origins {
        options = options.allowed_origins(origins);
    }
    let home = home.to_path_buf();
    runtime::block_on(py, async move {
        let provider = match provider(&home, profile.as_deref()).await? {
            Some(provider) => provider,
            // Nothing is configured: the Rust SDK's own constructor fails
            // with the error that says so.
            None => {
                ProfileProvider::from_profile(&home, profile.as_deref(), &Env::from_process())
                    .await?
            }
        };
        mcp::serve_http(move |info| provider.context(info), addr, options).await
    })
}

/// Registers every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    add_functions!(module, mcp_serve_stdio, mcp_serve_http)
}
