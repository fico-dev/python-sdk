# FICO® Python SDK

Official Python SDK for the FICO® platform: `fico-sdk`, imported as
`fico_sdk`. It is a thin, typed layer over the
[FICO® Rust SDK](https://github.com/fico-dev/rust-sdk), built with
[PyO3](https://pyo3.rs) and [maturin](https://www.maturin.rs), for CPython
3.11 and later.

The SDK is in development, and not on PyPI yet. Its design is
[`plans/01-python-sdk-design.md`](plans/01-python-sdk-design.md).

## Install from source

Building needs a Rust toolchain and a C compiler. See the
[prerequisites](CONTRIBUTING.md#prerequisites).

```bash
git clone https://github.com/fico-dev/python-sdk.git && cd python-sdk
just setup
just build
pip install target/wheels/fico_sdk-*.whl
python -c "import fico_sdk; print(fico_sdk.VERSION)"
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache License, Version 2.0](LICENSE).
