"""The upload methods of `Platform`, from the Rust SDK's `decision/platform/upload.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.upload import UploadUrl

__all__ = ["UploadMixin"]


class UploadMixin(_PlatformBase):
    """The upload methods of `Platform`."""

    def create_upload(self, workspace_id: str) -> UploadUrl:
        """
        Create a presigned URL to upload a large input or a file to.

        Upload the data with `upload_data`, then pass the `upload_id` to a
        run or a managed input. The URL expires 10 minutes after the
        platform issues it.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        UploadUrl
            The upload's ID and its presigned URL.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        upload_data : Upload data or files to an upload URL.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> upload = platform.create_upload(workspace_id="routing")  # doctest: +SKIP
        >>> platform.upload_data(upload_url=upload.upload_url, data={"stops": []})  # doctest: +SKIP
        >>> created = platform.create_run(workspace_id="routing", upload_id=upload.upload_id)  # doctest: +SKIP
        """
        return _parse(UploadUrl, _core.platform_create_upload(self._inner, workspace_id))
