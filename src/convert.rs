//! Conversions of the values that cross the bridge (plan D4).
//!
//! Arguments cross as Python gives them, and serde reads each into the Rust
//! type of its parameter or field:
//!
//! - `None`, `bool`, `int`, `float`, `str` and `os.PathLike` objects become
//!   the matching JSON value (a path becomes its string).
//! - `bytes` are JSON, which the Python side writes with Pydantic.
//! - `bytearray` is raw binary data, for a `Vec<u8>` field.
//!
//! Results cross as JSON bytes, which Pydantic parses in its Rust core, or
//! natively for `()`, `bool`, strings and paths (see `bind!` in `lib.rs`).

use std::ops::Deref;
use std::path::{Path, PathBuf};

use pyo3::Borrowed;
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBool, PyByteArray, PyBytes, PyFloat, PyInt, PyString};
use serde::de::value::{Error as ValueError, SeqDeserializer};
use serde::de::{DeserializeOwned, Visitor};
use serde::{Deserializer, Serialize, forward_to_deserialize_any};
use serde_json::{Number, Value};

use crate::errors;

/// Reads the argument `value`, named `name`, into `T`.
///
/// # Errors
///
/// Returns `TypeError` if `value` is not one of the types above, and
/// `ValueError` if serde can't read it as a `T`.
pub(crate) fn arg<T: DeserializeOwned>(value: &Bound<'_, PyAny>, name: &str) -> PyResult<T> {
    let invalid =
        |error: &dyn std::fmt::Display| PyValueError::new_err(format!("invalid `{name}`: {error}"));
    if let Ok(bytes) = value.cast::<PyBytes>() {
        return serde_json::from_slice(bytes.as_bytes()).map_err(|error| invalid(&error));
    }
    if let Ok(raw) = value.cast::<PyByteArray>() {
        return T::deserialize(RawBytes(&raw.to_vec())).map_err(|error| invalid(&error));
    }
    let json = if value.is_none() {
        Value::Null
    } else if let Ok(boolean) = value.cast::<PyBool>() {
        Value::Bool(boolean.is_true())
    } else if let Ok(int) = value.cast::<PyInt>() {
        match int.extract::<u64>() {
            Ok(unsigned) => Value::from(unsigned),
            Err(_) => Value::from(int.extract::<i64>().map_err(|error| invalid(&error))?),
        }
    } else if let Ok(float) = value.cast::<PyFloat>() {
        Number::from_f64(float.value())
            .map(Value::Number)
            .ok_or_else(|| invalid(&"not a finite number"))?
    } else if let Ok(string) = value.cast::<PyString>() {
        Value::String(string.to_str()?.to_owned())
    } else if value.hasattr("__fspath__")? {
        let path: PathBuf = value.extract()?;
        match path.into_os_string().into_string() {
            Ok(path) => Value::String(path),
            Err(_) => return Err(invalid(&"the path is not valid UTF-8")),
        }
    } else {
        return Err(PyTypeError::new_err(format!(
            "`{name}` must be None, a bool, an int, a float, a str, a path, JSON bytes or a bytearray, not {}",
            value.get_type().name()?
        )));
    };
    serde_json::from_value(json).map_err(|error| invalid(&error))
}

/// Serializes `value` into JSON bytes.
///
/// # Errors
///
/// Returns `FicoError` if `value` can't be serialized, which a Rust SDK type
/// never fails.
pub(crate) fn json<'py, T: Serialize>(py: Python<'py>, value: &T) -> PyResult<Bound<'py, PyAny>> {
    let bytes = serde_json::to_vec(value)
        .map_err(|error| errors::fico_error(format!("internal error in the FICO SDK: {error}")))?;
    Ok(PyBytes::new(py, &bytes).into_any())
}

/// A positional argument that crosses as JSON bytes, read into `T`. It
/// dereferences to `T`, so a binding passes `&Json<T>` where Rust takes a
/// `&T`.
pub(crate) struct Json<T>(T);

impl<T> Deref for Json<T> {
    type Target = T;

    fn deref(&self) -> &T {
        &self.0
    }
}

impl<T: DeserializeOwned> FromPyObject<'_, '_> for Json<T> {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, '_, PyAny>) -> PyResult<Self> {
        arg(&value, "argument").map(Json)
    }
}

/// A FICO home: a path, or `None` for the default one, `FICO_HOME` or
/// `$HOME/.fico` ([`fico_sdk::config::home_dir`]). It dereferences to the
/// path.
pub(crate) struct Home(PathBuf);

impl Deref for Home {
    type Target = Path;

    fn deref(&self) -> &Path {
        &self.0
    }
}

impl FromPyObject<'_, '_> for Home {
    type Error = PyErr;

    fn extract(value: Borrowed<'_, '_, PyAny>) -> PyResult<Self> {
        match value.extract::<Option<PathBuf>>()? {
            Some(home) => Ok(Home(home)),
            None => fico_sdk::config::home_dir()
                .map(Home)
                .map_err(|error| errors::to_py(value.py(), error)),
        }
    }
}

/// Raw bytes, which serde reads as a sequence of `u8`, so a `Vec<u8>` field
/// takes them with no JSON in between.
struct RawBytes<'a>(&'a [u8]);

impl<'de> Deserializer<'de> for RawBytes<'_> {
    type Error = ValueError;

    fn deserialize_any<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, ValueError> {
        visitor.visit_seq(SeqDeserializer::new(self.0.iter().copied()))
    }

    fn deserialize_option<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, ValueError> {
        visitor.visit_some(self)
    }

    fn deserialize_bytes<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, ValueError> {
        visitor.visit_bytes(self.0)
    }

    fn deserialize_byte_buf<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, ValueError> {
        visitor.visit_bytes(self.0)
    }

    forward_to_deserialize_any! {
        bool i8 i16 i32 i64 i128 u8 u16 u32 u64 u128 f32 f64 char str string unit unit_struct
        newtype_struct seq tuple tuple_struct map struct enum identifier ignored_any
    }
}
