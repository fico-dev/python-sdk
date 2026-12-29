"""The data upload methods of `Platform`, from the Rust SDK's `decision/platform/data.rs`."""

import os
from typing import Any

from fico_sdk import _core
from fico_sdk._convert import _json
from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["DataMixin"]


class DataMixin(_PlatformBase):
    """The data upload methods of `Platform`."""

    def upload_data(
        self,
        upload_url: str,
        data: Any = None,  # noqa: ANN401
        data_file: str | os.PathLike[str] | None = None,
        data_dir: str | os.PathLike[str] | None = None,
        bytes: bytes | None = None,
    ) -> None:
        """
        Upload data or files to an upload URL.

        Set exactly one of `data`, `data_file`, `data_dir` and `bytes`. A
        directory is sent as a tar.gz. The URL is presigned and on another
        origin, so the platform's bearer token is not sent to it.

        The upload uses a read limit of 10 minutes, whatever the client's,
        or longer for a body that takes more than that to send at 128 KiB/s:
        one more minute per 7.5 MiB. With the transport's limit on the
        response head, which also covers sending the body, an attempt can
        take about twice that, and attempts are retried as the client's
        `RetryPolicy` says. A whole-attempt limit set on the client
        (`Client`'s `timeout`) still applies. The upload URL expires 10
        minutes after the platform issues it. Storage checks that when an
        upload starts, so an upload that started in time completes, but a
        retry after it fails with a `StatusError` (403).

        Parameters
        ----------
        upload_url : str
            Presigned URL to upload to: the `upload_url` of `create_upload`.
        data : Any, optional
            Data to upload, as JSON, sent as compact JSON.
        data_file : str or os.PathLike, optional
            File to upload, such as a JSON file or a tar.gz of input files.
            Its bytes are sent as they are.
        data_dir : str or os.PathLike, optional
            Directory whose files to upload, sent as a tar.gz, for
            multi-file input.
        bytes : bytes, optional
            Bytes to upload as they are.

        Raises
        ------
        InvalidError
            If `upload_url` is not an absolute `http` or `https` URL, if not
            exactly one of `data`, `data_file`, `data_dir` and `bytes` is
            set, or if `data_dir` is not a directory.
        IoError
            If `data_file` or `data_dir` can't be read.
        StatusError
            If the storage answers with an error status, e.g. 403 once the
            URL has expired. See `Platform` for the errors that every
            method raises.

        See Also
        --------
        create_upload : Create a presigned URL to upload to.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> upload = platform.create_upload(workspace_id="routing")  # doctest: +SKIP
        >>> platform.upload_data(upload_url=upload.upload_url, data_dir="inputs")  # doctest: +SKIP
        """
        _core.platform_upload_data(
            self._inner,
            upload_url,
            _json(data),
            data_file,
            data_dir,
            None if bytes is None else bytearray(bytes),
        )
