//! The bindings of `fico_sdk::config`, and `Platform.from_profile`, which
//! composes `Config::load`, `Config::resolve` and `Resolved::client_builder`
//! (plan §5.2).
//!
//! `Config`, `Profile`, `EndpointOidc`, `NamedProfile` and `Team` cross as
//! their serde JSON. The other results have no serde form, so this file
//! writes them as JSON objects in the shape of their Python models, in
//! `fico_sdk.config`: a Rust enum without one, such as `Credential`, is an
//! object whose `kind` names the variant, `unknown` for one this bridge
//! doesn't know. An `Env` crosses as its three values.
//!
//! `Config`'s methods are named `config_config_<method>`, so that they never
//! clash with the module functions, `config_<function>`. A method that
//! changes the `Config` returns the changed one too, as JSON.

use std::path::PathBuf;

use fico_sdk::config::{
    self, Config, Credential, EndpointOidc, Env, EnvOverride, NamedProfile, PkceParams, Profile,
    ProfileCreated, ProfileDeleted, ProfileParams, ProfileRemoved, ProfileSet, Resolved,
    SessionUsed, UnusedSession,
};
use fico_sdk::decision::platform::Platform;
use pyo3::exceptions::PyBaseException;
use pyo3::prelude::*;
use serde_json::{Value, json};

use crate::convert::{self, Home, Json};
use crate::platform::PyPlatform;
use crate::{add_functions, auth, bind, errors, runtime};

/// A JSON result, and the exception of the tokens' deletion it reports, if
/// that failed.
type WithError<'py> = (Bound<'py, PyAny>, Option<Py<PyBaseException>>);

/// `config::home_dir`: the FICO home.
///
/// # Errors
///
/// Returns `InvalidError` if `FICO_HOME` is unset and the user's home
/// directory cannot be found.
#[pyfunction]
fn config_home_dir(py: Python<'_>) -> PyResult<PathBuf> {
    runtime::call_sync(config::home_dir)?.map_err(|error| errors::to_py(py, error))
}

/// `Env::from_process`: `FICO_PROFILE`, `FICO_ENDPOINT` and `FICO_API_KEY`.
///
/// # Errors
///
/// Returns a panic as `FicoError`.
#[pyfunction]
fn config_env_from_process() -> PyResult<(Option<String>, Option<String>, Option<String>)> {
    let env = runtime::call_sync(Env::from_process)?;
    Ok((env.profile, env.endpoint, env.api_key))
}

// Config's methods.

bind!(sync fn config_config_path = fico_sdk::config::Config::path(home: Home) -> PathBuf);
bind!(fn config_config_load = fico_sdk::config::Config::load(home: Home) -> Config);
bind!(fn config_config_save = fico_sdk::config::Config::save(config: Json<Config>, home: Home) -> ());
bind!(sync fn config_config_masked = fico_sdk::config::Config::masked(config: Json<Config>) -> Config);

/// `Config::set_profile`: the changed configuration and the `ProfileSet`, as
/// JSON.
///
/// # Errors
///
/// Returns the errors of `Config::set_profile`, and `ValueError` if
/// `config` or `profile` is not valid JSON for its type.
#[pyfunction]
fn config_config_set_profile<'py>(
    py: Python<'py>,
    config: &Bound<'py, PyAny>,
    name: &str,
    profile: &Bound<'py, PyAny>,
    make_default: bool,
) -> PyResult<(Bound<'py, PyAny>, Bound<'py, PyAny>)> {
    let mut config: Config = convert::arg(config, "config")?;
    let profile: Profile = convert::arg(profile, "profile")?;
    let set = runtime::call_sync(|| config.set_profile(name, profile, make_default))?
        .map_err(|error| errors::to_py(py, error))?;
    Ok((
        convert::json(py, &config)?,
        convert::json(py, &profile_set(&set))?,
    ))
}

/// `Config::delete_profile`: the changed configuration and the
/// `ProfileDeleted`, as JSON.
///
/// # Errors
///
/// Returns the errors of `Config::delete_profile`, and `ValueError` if
/// `config` is not valid JSON for a `Config`.
#[pyfunction]
fn config_config_delete_profile<'py>(
    py: Python<'py>,
    config: &Bound<'py, PyAny>,
    name: &str,
    new_default: Option<&str>,
) -> PyResult<(Bound<'py, PyAny>, Bound<'py, PyAny>)> {
    let mut config: Config = convert::arg(config, "config")?;
    let deleted = runtime::call_sync(|| config.delete_profile(name, new_default))?
        .map_err(|error| errors::to_py(py, error))?;
    Ok((
        convert::json(py, &config)?,
        convert::json(py, &profile_deleted(&deleted))?,
    ))
}

/// `Config::set_endpoint_oidc`: the changed configuration, as JSON, and
/// whether the settings replaced different ones.
///
/// # Errors
///
/// Returns the errors of `Config::set_endpoint_oidc`, and `ValueError` if
/// `config` or `oidc` is not valid JSON for its type.
#[pyfunction]
fn config_config_set_endpoint_oidc<'py>(
    py: Python<'py>,
    config: &Bound<'py, PyAny>,
    endpoint: &str,
    oidc: &Bound<'py, PyAny>,
) -> PyResult<(Bound<'py, PyAny>, bool)> {
    let mut config: Config = convert::arg(config, "config")?;
    let oidc: EndpointOidc = convert::arg(oidc, "oidc")?;
    let replaced = runtime::call_sync(|| config.set_endpoint_oidc(endpoint, oidc))?
        .map_err(|error| errors::to_py(py, error))?;
    Ok((convert::json(py, &config)?, replaced))
}

/// `Config::endpoint_oidc`: the endpoint's OIDC settings, as JSON, or
/// `None`.
///
/// # Errors
///
/// Returns a panic as `FicoError`.
#[pyfunction]
fn config_config_endpoint_oidc<'py>(
    py: Python<'py>,
    config: Json<Config>,
    endpoint: &str,
) -> PyResult<Option<Bound<'py, PyAny>>> {
    runtime::call_sync(|| config.endpoint_oidc(endpoint))?
        .map(|oidc| convert::json(py, &oidc))
        .transpose()
}

/// `Config::resolve`, with the environment `env_profile`, `env_endpoint`
/// and `env_api_key`: the `Resolved`, as JSON, or `None` when nothing is
/// configured.
///
/// # Errors
///
/// Returns the errors of `Config::resolve`.
#[pyfunction]
fn config_config_resolve<'py>(
    py: Python<'py>,
    config: Json<Config>,
    profile: Option<&str>,
    env_profile: Option<String>,
    env_endpoint: Option<String>,
    env_api_key: Option<String>,
) -> PyResult<Option<Bound<'py, PyAny>>> {
    let env = Env {
        profile: env_profile,
        endpoint: env_endpoint,
        api_key: env_api_key,
    };
    runtime::call_sync(|| config.resolve(profile, &env))?
        .map_err(|error| errors::to_py(py, error))?
        .map(|resolved| convert::json(py, &self::resolved(&resolved)))
        .transpose()
}

// The module functions.

bind!(sync fn config_mask_api_key = fico_sdk::config::mask_api_key(api_key: String) -> String);
bind!(sync fn config_email_domain = fico_sdk::config::email_domain(email: String) -> Option<String>);
bind!(fn config_get_profile = fico_sdk::config::get_profile(home: Home, name: String) -> NamedProfile);
bind!(fn config_list_profiles = fico_sdk::config::list_profiles(home: Home) -> Vec<NamedProfile>);

/// `config::create_profile`: an API-key profile with `api_key`, else a PKCE
/// profile, whose login, if it needs one, goes to `on_login`. Returns the
/// `ProfileCreated`, as JSON, and the exception of its stale session's
/// tokens, if deleting them failed.
///
/// # Errors
///
/// Returns the errors of `config::create_profile`, and the exception that
/// `on_login` raised.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn config_create_profile<'py>(
    py: Python<'py>,
    home: Home,
    name: String,
    api_key: Option<String>,
    endpoint: Option<String>,
    auth_session: Option<String>,
    sso_email: Option<String>,
    oidc_discovery_url: Option<String>,
    client_id: Option<String>,
    team: Option<String>,
    make_default: bool,
    on_login: Option<Py<PyAny>>,
) -> PyResult<WithError<'py>> {
    let params = match api_key {
        Some(api_key) => ProfileParams::ApiKey { endpoint, api_key },
        None => ProfileParams::Pkce(PkceParams {
            endpoint,
            auth_session,
            sso_email,
            oidc_discovery_url,
            client_id,
            team,
        }),
    };
    let created = auth::block_on_logins(py, on_login, move |sink| async move {
        config::create_profile(&home, &name, params, make_default, |login| {
            sink.send(auth::Shown::new(login));
        })
        .await
    })?;
    profile_created(py, created)
}

/// `config::delete_profile`: the `ProfileRemoved`, as JSON, and the
/// exception of its unused session's tokens, if deleting them failed.
///
/// # Errors
///
/// Returns the errors of `config::delete_profile`.
#[pyfunction]
fn config_delete_profile<'py>(
    py: Python<'py>,
    home: Home,
    name: String,
    new_default: Option<String>,
) -> PyResult<WithError<'py>> {
    let removed = runtime::block_on(py, async move {
        config::delete_profile(&home, &name, new_default.as_deref()).await
    })?;
    profile_removed(py, removed)
}

/// `Platform.from_profile`: `Config::load`, `Config::resolve` with the
/// environment `env_profile`, `env_endpoint` and `env_api_key`, then
/// `Resolved::client_builder(home)` with the SDK's user agent, and
/// `Platform::new(client).with_home(home)`, as the Rust SDK's crate example
/// does. Makes no request.
///
/// # Errors
///
/// Returns the errors of `Config::load`, `Config::resolve` and
/// `ClientBuilder::build`, and `InvalidError` if nothing is configured.
#[pyfunction]
fn platform_from_profile(
    py: Python<'_>,
    profile: Option<String>,
    home: Home,
    env_profile: Option<String>,
    env_endpoint: Option<String>,
    env_api_key: Option<String>,
) -> PyResult<PyPlatform> {
    let env = Env {
        profile: env_profile,
        endpoint: env_endpoint,
        api_key: env_api_key,
    };
    let platform = runtime::block_on(py, async move {
        let config = Config::load(&home).await?;
        let Some(resolved) = config.resolve(profile.as_deref(), &env)? else {
            return Ok(None);
        };
        let client = resolved
            .client_builder(&home)
            .user_agent(user_agent())
            .build()?;
        Ok(Some(Platform::new(client).with_home(home.to_path_buf())))
    })?;
    platform.map(PyPlatform).ok_or_else(|| not_configured(py))
}

/// The user agent of `Platform.from_profile`'s client:
/// `fico-sdk-python/<version> fico-sdk/<Rust SDK version>`.
fn user_agent() -> String {
    format!(
        "fico-sdk-python/{} fico-sdk/{}",
        env!("CARGO_PKG_VERSION"),
        fico_sdk::VERSION
    )
}

/// The `InvalidError` of `Platform.from_profile` when no profile resolves
/// and `FICO_API_KEY` is unset, as the Rust SDK's
/// `ProfileProvider::from_profile` fails then.
fn not_configured(py: Python<'_>) -> PyErr {
    let reason = "no profile is configured: create one with `fico configuration create`, \
                  or set `FICO_API_KEY`";
    let message = format!("invalid argument: {reason}");
    let error = py
        .import("fico_sdk.errors")
        .and_then(|errors| errors.getattr("InvalidError"))
        .and_then(|class| class.call1((message, reason)));
    match error {
        Ok(error) => PyErr::from_value(error),
        Err(error) => error,
    }
}

/// A `ProfileSet` as the JSON of its Python model.
fn profile_set(set: &ProfileSet) -> Value {
    json!({
        "name": set.name,
        "stale_session": set.stale_session,
    })
}

/// A `ProfileDeleted` as the JSON of its Python model.
fn profile_deleted(deleted: &ProfileDeleted) -> Value {
    json!({
        "new_default": deleted.new_default,
        "unused_session": deleted.unused_session,
    })
}

/// A `Resolved` as the JSON of its Python model. The API key of its
/// credential is the real one, which `fico_sdk.config.Credential` hides.
fn resolved(resolved: &Resolved) -> Value {
    json!({
        "profile": resolved.profile,
        "endpoint": resolved.endpoint,
        "credential": credential(&resolved.credential),
        "team_id": resolved.team_id,
        "oidc": resolved.oidc,
        "overrides": resolved.overrides.iter().map(env_override).collect::<Vec<_>>(),
    })
}

/// A `Credential` as the JSON of its Python model.
fn credential(credential: &Credential) -> Value {
    match credential {
        Credential::ApiKey(api_key) => json!({ "kind": "api_key", "api_key": api_key }),
        Credential::Session(session) => json!({ "kind": "session", "session": session }),
        _ => json!({ "kind": "unknown" }),
    }
}

/// An `EnvOverride` as the JSON of its Python model.
fn env_override(env_override: &EnvOverride) -> Value {
    match env_override {
        EnvOverride::Profile { profile, given } => {
            json!({ "kind": "profile", "profile": profile, "given": given })
        }
        EnvOverride::Endpoint { profile } => json!({ "kind": "endpoint", "profile": profile }),
        EnvOverride::ApiKey { profile } => json!({ "kind": "api_key", "profile": profile }),
        _ => json!({ "kind": "unknown" }),
    }
}

/// A `SessionUsed` as the JSON of its Python model.
fn session_used(session: &SessionUsed) -> Value {
    json!({
        "session": session.session,
        "endpoint": session.endpoint,
        "logged_in": session.logged_in,
    })
}

/// An `UnusedSession` as the JSON of its Python model, without its error,
/// and the exception of that error, if deleting the tokens failed.
fn unused_session(py: Python<'_>, session: UnusedSession) -> (Value, Option<Py<PyBaseException>>) {
    let (deleted, error) = match session.deleted {
        Ok(deleted) => (deleted, None),
        Err(error) => (false, Some(errors::to_py(py, error).into_value(py))),
    };
    let json = json!({ "session": session.session, "deleted": deleted });
    (json, error)
}

/// A `ProfileCreated` as the JSON of its Python model, and the exception of
/// its stale session's tokens, if deleting them failed.
fn profile_created(py: Python<'_>, created: ProfileCreated) -> PyResult<WithError<'_>> {
    let (stale_session, error) = match created.stale_session {
        Some(session) => {
            let (json, error) = unused_session(py, session);
            (Some(json), error)
        }
        None => (None, None),
    };
    let json = json!({
        "profile": created.profile,
        "oidc_overridden": created.oidc_overridden,
        "session": created.session.as_ref().map(session_used),
        "team": created.team,
        "stale_session": stale_session,
    });
    Ok((convert::json(py, &json)?, error))
}

/// A `ProfileRemoved` as the JSON of its Python model, and the exception of
/// its unused session's tokens, if deleting them failed.
fn profile_removed(py: Python<'_>, removed: ProfileRemoved) -> PyResult<WithError<'_>> {
    let (unused_session, error) = match removed.unused_session {
        Some(session) => {
            let (json, error) = unused_session(py, session);
            (Some(json), error)
        }
        None => (None, None),
    };
    let json = json!({
        "name": removed.name,
        "new_default": removed.new_default,
        "unused_session": unused_session,
    });
    Ok((convert::json(py, &json)?, error))
}

/// Registers the constants of `fico_sdk::config` and every binding of this
/// file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("DEFAULT_ENDPOINT", config::DEFAULT_ENDPOINT)?;
    module.add("ACCOUNT_HEADER", config::ACCOUNT_HEADER)?;
    module.add("DEFAULT_SESSION", config::DEFAULT_SESSION)?;
    module.add("HOME_ENV", config::HOME_ENV)?;
    module.add("PROFILE_ENV", config::PROFILE_ENV)?;
    module.add("ENDPOINT_ENV", config::ENDPOINT_ENV)?;
    module.add("API_KEY_ENV", config::API_KEY_ENV)?;
    add_functions!(
        module,
        config_home_dir,
        config_env_from_process,
        config_config_path,
        config_config_load,
        config_config_save,
        config_config_masked,
        config_config_set_profile,
        config_config_delete_profile,
        config_config_set_endpoint_oidc,
        config_config_endpoint_oidc,
        config_config_resolve,
        config_mask_api_key,
        config_email_domain,
        config_get_profile,
        config_list_profiles,
        config_create_profile,
        config_delete_profile,
        platform_from_profile,
    )
}
