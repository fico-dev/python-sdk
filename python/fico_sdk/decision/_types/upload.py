"""The upload models of `fico_sdk.decision`, from the Rust SDK's `decision/types/upload.rs`."""

from pydantic import ConfigDict

from fico_sdk._models import FicoModel

__all__ = ["UploadUrl"]


class UploadUrl(FicoModel):
    """
    A presigned URL to upload a large input or a file to, and the upload's ID.

    `Platform.create_upload` returns it. Upload the data with
    `Platform.upload_data`, then pass `upload_id` to a run or a managed
    input.

    You can import `UploadUrl` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import UploadUrl
    ```

    Attributes
    ----------
    upload_id : str
        ID of the upload, which a run or a managed input takes once the data
        is uploaded.
    upload_url : str
        Presigned URL to upload the data to. It needs no authorization and
        expires 10 minutes after the platform issues it.

    Examples
    --------
    >>> from fico_sdk.decision import UploadUrl
    >>> upload = UploadUrl.from_dict(
    ...     {"upload_id": "upload-1", "upload_url": "https://storage.example.com/upload-1"},
    ... )
    >>> upload.upload_id
    'upload-1'
    """

    model_config = ConfigDict(frozen=True)

    upload_id: str
    """ID of the upload, which a run or a managed input takes once the data is uploaded."""
    upload_url: str
    """Presigned URL to upload the data to. It needs no authorization and expires 10 minutes after the platform
    issues it."""
