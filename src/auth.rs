//! The hand-written bindings of `fico_sdk::auth`: PKCE logins, their
//! sessions and tokens, the login callback, teams and the SSO lookup (plan
//! §5.3).
//!
//! `LoggedIn` and `Team` cross as their serde JSON. `Session` has no
//! `Deserialize`, and its `Serialize` skips `oidc`, which a login needs, so
//! it crosses as [`SessionJson`], with `oidc`. `SessionLogin` and
//! `SessionLogout` have no serde form, so this file writes each as a JSON
//! object whose `outcome` names its variant, in the shape of the Python
//! models of `fico_sdk.auth`, and the error of a `Failed` one as an
//! exception next to the JSON.
//!
//! A `PendingLogin` is a `_core.PendingLogin`. The Rust SDK hands `on_login`
//! a borrowed one that it completes itself, so the callback gets a snapshot
//! of it ([`Shown`]): a `_core.PendingLogin` that can't complete.

use std::future::Future;
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use fico_sdk::auth::{
    self, LoginOptions, PendingLogin, Session, SessionLogin, SessionLogout, Team,
};
use fico_sdk::config::{Config, EndpointOidc};
use pyo3::exceptions::{PyBaseException, PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

use crate::callback::{self, Sink};
use crate::convert::{self, Home, Json};
use crate::http::PyClient;
use crate::{add_functions, bind, errors, runtime};

/// JSON results, and the exception of each one's error, if it has one.
type WithErrors<'py> = (Bound<'py, PyAny>, Vec<Option<Py<PyBaseException>>>);

/// A `Session` as it crosses the bridge: its serde JSON, with `oidc`.
#[derive(Deserialize, Serialize)]
struct SessionJson {
    session: String,
    endpoint: String,
    profiles: Vec<String>,
    #[serde(default)]
    oidc: Option<EndpointOidc>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    sso_domain: Option<String>,
}

impl From<&Session> for SessionJson {
    fn from(session: &Session) -> Self {
        Self {
            session: session.session.clone(),
            endpoint: session.endpoint.clone(),
            profiles: session.profiles.clone(),
            oidc: session.oidc.clone(),
            sso_domain: session.sso_domain.clone(),
        }
    }
}

impl From<&SessionJson> for Session {
    fn from(session: &SessionJson) -> Self {
        Session {
            session: session.session.clone(),
            endpoint: session.endpoint.clone(),
            profiles: session.profiles.clone(),
            oidc: session.oidc.clone(),
            sso_domain: session.sso_domain.clone(),
        }
    }
}

/// `_core.PendingLogin`: a `fico_sdk::auth::PendingLogin`, or the snapshot
/// of one that `on_login` gets. Safe to share between threads.
#[pyclass(frozen, module = "fico_sdk._core", name = "PendingLogin")]
pub(crate) struct PyPendingLogin {
    shown: Shown,
    /// The login, until `complete` takes it. `None` in a snapshot that
    /// `on_login` got.
    login: Mutex<Option<PendingLogin>>,
}

impl PyPendingLogin {
    /// The `_core.PendingLogin` of `login`.
    fn pending(login: PendingLogin) -> Self {
        Self {
            shown: Shown::new(&login),
            login: Mutex::new(Some(login)),
        }
    }

    /// The login, even after a panic while it was locked.
    fn login(&self) -> MutexGuard<'_, Option<PendingLogin>> {
        self.login.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// The error of `with_timeout` and `complete` once the login is gone:
    /// `complete` took it, or this is a snapshot that `on_login` got.
    fn gone(&self) -> PyErr {
        PyRuntimeError::new_err(match self.shown.handed {
            true => "this login was handed to `on_login`: the call that started it completes it",
            false => "the login was completed already: start another one with `login`",
        })
    }
}

#[pymethods]
impl PyPendingLogin {
    /// `PendingLogin::authorization_url`.
    #[getter]
    fn authorization_url(&self) -> &str {
        &self.shown.authorization_url
    }

    /// `PendingLogin::redirect_uri`.
    #[getter]
    fn redirect_uri(&self) -> &str {
        &self.shown.redirect_uri
    }

    /// `PendingLogin::sso_lookup_failed`.
    #[getter]
    fn sso_lookup_failed(&self) -> bool {
        self.shown.sso_lookup_failed
    }

    /// `PendingLogin::session`, as the JSON of a [`SessionJson`].
    #[getter]
    fn session<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        convert::json(py, &self.shown.session)
    }

    /// `PendingLogin::with_timeout`, with `timeout` in seconds, which
    /// changes this login.
    ///
    /// # Errors
    ///
    /// Returns `ValueError` if `timeout` is negative or not finite, and
    /// `RuntimeError` as `complete` does.
    fn with_timeout(&self, timeout: f64) -> PyResult<()> {
        let timeout = Duration::try_from_secs_f64(timeout)
            .map_err(|error| PyValueError::new_err(format!("invalid `timeout`: {error}")))?;
        let mut login = self.login();
        let pending = login.take().ok_or_else(|| self.gone())?;
        *login = Some(pending.with_timeout(timeout));
        Ok(())
    }

    /// `PendingLogin::complete`: the `LoggedIn`, as JSON.
    ///
    /// # Errors
    ///
    /// Returns the errors of `PendingLogin::complete`, and `RuntimeError` if
    /// the login was completed already, or is a snapshot that `on_login`
    /// got.
    fn complete<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let login = self.login().take().ok_or_else(|| self.gone())?;
        let logged_in = runtime::block_on(py, login.complete())?;
        convert::json(py, &logged_in)
    }
}

/// A snapshot of a `PendingLogin`: what Python reads of it.
pub(crate) struct Shown {
    authorization_url: String,
    redirect_uri: String,
    sso_lookup_failed: bool,
    session: SessionJson,
    /// Whether the login was handed to `on_login`, so that the call that
    /// started it completes it.
    handed: bool,
}

impl Shown {
    /// The snapshot of `login`. The Rust callback of `on_login` sends one to
    /// the thread that waits for the call.
    pub(crate) fn new(login: &PendingLogin) -> Self {
        Self {
            authorization_url: login.authorization_url().to_owned(),
            redirect_uri: login.redirect_uri().to_owned(),
            sso_lookup_failed: login.sso_lookup_failed(),
            session: SessionJson::from(login.session()),
            handed: false,
        }
    }
}

/// Runs the call that `start` makes, as [`runtime::block_on_events`] does,
/// handing each login that the call sends to its [`Sink`] to the Python
/// `on_login`, if there is one, as a `_core.PendingLogin` that can't
/// complete.
///
/// # Errors
///
/// As [`runtime::block_on_events`], and returns the exception that
/// `on_login` raised, after cancelling the call.
pub(crate) fn block_on_logins<S, F, T>(
    py: Python<'_>,
    on_login: Option<Py<PyAny>>,
    start: S,
) -> PyResult<T>
where
    S: FnOnce(Sink<Shown>) -> F,
    F: Future<Output = fico_sdk::Result<T>> + Send + 'static,
    T: Send + 'static,
{
    runtime::block_on_events(py, start, move |py, shown: Shown| match &on_login {
        Some(on_login) => {
            let login = PyPendingLogin {
                shown: Shown {
                    handed: true,
                    ..shown
                },
                login: Mutex::new(None),
            };
            callback::call(py, on_login, login)
        }
        None => Ok(()),
    })
}

/// `auth::sessions`: the sessions, as JSON.
///
/// # Errors
///
/// Returns the errors of `auth::sessions`, and `ValueError` if `config` is
/// not valid JSON for a `Config`.
#[pyfunction]
fn auth_sessions<'py>(
    py: Python<'py>,
    config: Json<Config>,
    profile: Option<String>,
) -> PyResult<Bound<'py, PyAny>> {
    let sessions = runtime::call_sync(|| auth::sessions(&config, profile.as_deref()))?
        .map_err(|error| errors::to_py(py, error))?;
    let sessions: Vec<SessionJson> = sessions.iter().map(SessionJson::from).collect();
    convert::json(py, &sessions)
}

/// `auth::login`, with `force` as `LoginOptions::force`.
///
/// # Errors
///
/// Returns the errors of `auth::login`, and `ValueError` if `session` is
/// not valid JSON for a session.
#[pyfunction]
fn auth_login(
    py: Python<'_>,
    home: Home,
    session: Json<SessionJson>,
    force: bool,
) -> PyResult<PyPendingLogin> {
    let session = Session::from(&*session);
    let options = LoginOptions::new().force(force);
    let login = runtime::block_on(
        py,
        async move { auth::login(&home, &session, options).await },
    )?;
    Ok(PyPendingLogin::pending(login))
}

/// `auth::ensure_token`: the session's bearer token.
///
/// # Errors
///
/// Returns the errors of `auth::ensure_token`, and `ValueError` if
/// `session` is not valid JSON for a session.
#[pyfunction]
fn auth_ensure_token(py: Python<'_>, home: Home, session: Json<SessionJson>) -> PyResult<String> {
    let session = Session::from(&*session);
    runtime::block_on(py, async move { auth::ensure_token(&home, &session).await })
}

bind!(fn auth_logout = fico_sdk::auth::logout(home: Home, session: String) -> bool);
bind!(fn auth_sso_provider = fico_sdk::auth::sso_provider(
    endpoint: String, domain: String,
) -> Option<String>);

/// `auth::list_teams` with the client `client`: the teams, as JSON.
///
/// # Errors
///
/// Returns the errors of `auth::list_teams`.
#[pyfunction]
fn auth_list_teams<'py>(
    py: Python<'py>,
    client: &Bound<'py, PyClient>,
) -> PyResult<Bound<'py, PyAny>> {
    let client = client.get().0.clone();
    let teams = runtime::block_on(py, async move { auth::list_teams(&client).await })?;
    convert::json(py, &teams)
}

/// `auth::resolve_team`: the team, as JSON.
///
/// # Errors
///
/// Returns the errors of `auth::resolve_team`, and `ValueError` if `teams`
/// is not valid JSON for a list of teams.
#[pyfunction]
fn auth_resolve_team<'py>(
    py: Python<'py>,
    teams: Json<Vec<Team>>,
    name: String,
) -> PyResult<Bound<'py, PyAny>> {
    let team = runtime::call_sync(|| auth::resolve_team(&teams, &name).cloned())?
        .map_err(|error| errors::to_py(py, error))?;
    convert::json(py, &team)
}

/// `auth::login_profiles`, with `force` as `LoginOptions::force`, handing
/// each login to `on_login`: the `SessionLogin`s, as JSON, and the
/// exception of each failed one.
///
/// # Errors
///
/// Returns the errors of `auth::login_profiles`, and the exception that
/// `on_login` raised.
#[pyfunction]
fn auth_login_profiles<'py>(
    py: Python<'py>,
    home: Home,
    profile: Option<String>,
    force: bool,
    on_login: Option<Py<PyAny>>,
) -> PyResult<WithErrors<'py>> {
    let options = LoginOptions::new().force(force);
    let results = block_on_logins(py, on_login, move |sink| async move {
        auth::login_profiles(&home, profile.as_deref(), options, |login| {
            sink.send(Shown::new(login));
        })
        .await
    })?;
    let mut items = Vec::with_capacity(results.len());
    let mut errors = Vec::with_capacity(results.len());
    for result in results {
        let (item, error) = session_login(py, result)?;
        items.push(item);
        errors.push(error);
    }
    Ok((convert::json(py, &items)?, errors))
}

/// `auth::logout_profiles`: the `SessionLogout`s, as JSON, and the
/// exception of each failed one.
///
/// # Errors
///
/// Returns the errors of `auth::logout_profiles`.
#[pyfunction]
fn auth_logout_profiles<'py>(
    py: Python<'py>,
    home: Home,
    profile: Option<String>,
) -> PyResult<WithErrors<'py>> {
    let results = runtime::block_on(py, async move {
        auth::logout_profiles(&home, profile.as_deref()).await
    })?;
    let mut items = Vec::with_capacity(results.len());
    let mut errors = Vec::with_capacity(results.len());
    for result in results {
        let (item, error) = session_logout(py, result)?;
        items.push(item);
        errors.push(error);
    }
    Ok((convert::json(py, &items)?, errors))
}

/// A `SessionLogin` as the JSON of its Python model, without its error, and
/// the exception of that error, if it failed.
///
/// # Errors
///
/// Returns `FicoError` for a variant that this bridge doesn't know.
fn session_login(
    py: Python<'_>,
    result: SessionLogin,
) -> PyResult<(Value, Option<Py<PyBaseException>>)> {
    Ok(match result {
        SessionLogin::LoggedIn(logged_in) => (
            json!({ "outcome": "logged_in", "logged_in": logged_in }),
            None,
        ),
        SessionLogin::Failed { session, error, .. } => (
            json!({ "outcome": "failed", "session": SessionJson::from(&session) }),
            Some(errors::to_py(py, error).into_value(py)),
        ),
        SessionLogin::Skipped { session, .. } => (
            json!({ "outcome": "skipped", "session": SessionJson::from(&session) }),
            None,
        ),
        _ => return Err(unknown("login")),
    })
}

/// A `SessionLogout` as the JSON of its Python model, without its error,
/// and the exception of that error, if it failed.
///
/// # Errors
///
/// Returns `FicoError` for a variant that this bridge doesn't know.
fn session_logout(
    py: Python<'_>,
    result: SessionLogout,
) -> PyResult<(Value, Option<Py<PyBaseException>>)> {
    Ok(match result {
        SessionLogout::LoggedOut {
            session,
            had_tokens,
            ..
        } => (
            json!({
                "outcome": "logged_out",
                "session": SessionJson::from(&session),
                "had_tokens": had_tokens,
            }),
            None,
        ),
        SessionLogout::Failed { session, error, .. } => (
            json!({ "outcome": "failed", "session": SessionJson::from(&session) }),
            Some(errors::to_py(py, error).into_value(py)),
        ),
        _ => return Err(unknown("logout")),
    })
}

/// The error of a session's `what` result of a kind that this bridge
/// doesn't know, which only a newer Rust SDK can return.
fn unknown(what: &str) -> PyErr {
    errors::fico_error(format!(
        "internal error in the FICO SDK: a session's {what} result is of a kind that this \
         version does not know"
    ))
}

/// Registers the constants of `fico_sdk::auth`, `_core.PendingLogin` and
/// every binding of this file.
pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add("BROWSER_TIMEOUT", auth::BROWSER_TIMEOUT.as_secs_f64())?;
    module.add("DEFAULT_CALLBACK_PORT", auth::DEFAULT_CALLBACK_PORT)?;
    module.add("SCOPES", auth::SCOPES)?;
    module.add_class::<PyPendingLogin>()?;
    add_functions!(
        module,
        auth_sessions,
        auth_login,
        auth_ensure_token,
        auth_logout,
        auth_sso_provider,
        auth_list_teams,
        auth_resolve_team,
        auth_login_profiles,
        auth_logout_profiles,
    )
}
