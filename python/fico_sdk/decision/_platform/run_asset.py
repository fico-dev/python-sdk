"""The run asset methods of `Platform`, from the Rust SDK's `decision/platform/run_asset.rs`."""

import os

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.run import RunAsset, RunAssetContent

__all__ = ["RunAssetMixin"]


class RunAssetMixin(_PlatformBase):
    """The run asset methods of `Platform`."""

    def list_run_assets(self, workspace_id: str, run_id: str) -> list[RunAsset]:
        """
        List the assets of a run: their metadata, not their content.

        The platform lists them all at once, visuals first, by their tab.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.

        Returns
        -------
        list of RunAsset
            The run's assets, without their content.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> assets = platform.list_run_assets(workspace_id="routing", run_id="run-123")  # doctest: +SKIP
        >>> [asset.name for asset in assets]  # doctest: +SKIP
        ['map', 'chart']
        """
        return _parse(list[RunAsset], _core.platform_list_run_assets(self._inner, workspace_id, run_id))

    def get_run_asset(
        self,
        workspace_id: str,
        run_id: str,
        asset_id: str,
        output_file: str | os.PathLike[str] | None = None,
    ) -> RunAssetContent:
        """
        Get an asset of a run, with its content.

        The content comes from the asset's presigned `download_url`, with no
        token. A JSON asset is returned as `content`; with `output_file`,
        the content is written to that file instead, and `content` is
        `None`. An asset of another content type needs `output_file`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        asset_id : str
            ID of the asset.
        output_file : str or os.PathLike, optional
            File to write the asset's content to, instead of returning it.
            Its directory is created if needed, and a file already there is
            overwritten.

        Returns
        -------
        RunAssetContent
            The asset's metadata, and its content unless `output_file` is
            set.

        Raises
        ------
        InvalidError
            If the asset has no `download_url`, or if it is not JSON and
            `output_file` is not set.
        DecodeError
            If a JSON asset's content is not JSON.
        IoError
            If `output_file` can't be written.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> asset = platform.get_run_asset(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     asset_id="6f1c2d3e-0000-4000-8000-000000000001",
        ... )  # doctest: +SKIP
        >>> asset.content["type"]  # doctest: +SKIP
        'FeatureCollection'
        """
        return _parse(
            RunAssetContent,
            _core.platform_get_run_asset(self._inner, workspace_id, run_id, asset_id, output_file),
        )

    def delete_run_asset(self, workspace_id: str, run_id: str, asset_id: str) -> None:
        """
        Delete an asset of a run.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        asset_id : str
            ID of the asset.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_run_asset(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     asset_id="6f1c2d3e-0000-4000-8000-000000000001",
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_run_asset(self._inner, workspace_id, run_id, asset_id)
