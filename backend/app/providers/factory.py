"""Provider factory — returns mock or real cloud provider based on config.

Supports IBM Cloud (default), AWS, and Azure providers.  When
``cloud_provider`` is not specified the original single-cloud behaviour
is preserved (IBM Cloud or mock, depending on ``settings.use_mock_provider``).
"""

from app.config import settings
from app.providers.base import CloudProvider


def get_vpc_provider(
    api_key: str | None = None,
    cloud_provider: str | None = None,
    credentials: dict | None = None,
) -> CloudProvider:
    """Instantiate the correct cloud provider.

    Parameters
    ----------
    api_key:
        IBM Cloud API key (legacy single-cloud usage).
    cloud_provider:
        One of ``"ibm_cloud"`` (default), ``"aws"``, or ``"azure"``.
        When *None*, the original IBM Cloud / mock path is used.
    credentials:
        Provider-specific credentials dict.  Required for ``"aws"`` and
        ``"azure"``; optional for ``"ibm_cloud"`` (falls back to
        ``api_key`` or settings).

        * **aws** — ``{"aws_access_key_id": "...",
          "aws_secret_access_key": "...", "region": "..."}``
        * **azure** — ``{"subscription_id": "...",
          "tenant_id": "...", "client_id": "...",
          "client_secret": "..."}``

    Returns
    -------
    CloudProvider

    Raises
    ------
    ValueError
        If ``cloud_provider`` is not recognised.
    """
    # -- Legacy single-cloud path (IBM Cloud / mock) ---------------------------
    if cloud_provider is None or cloud_provider == "ibm_cloud":
        if settings.use_mock_provider:
            from app.providers.mock import MockVPCProvider

            return MockVPCProvider()

        from app.providers.ibm_cloud.client import IBMCloudClient
        from app.providers.ibm_cloud.vpc import VPCProvider

        client = IBMCloudClient()
        # Prefer explicit credentials, then legacy api_key arg, then settings default
        if credentials and "api_key" in credentials:
            client.api_key = credentials["api_key"]
        elif api_key:
            client.api_key = api_key
        return VPCProvider(client)

    # -- AWS -------------------------------------------------------------------
    if cloud_provider == "aws":
        from app.providers.aws.vpc import AWSVPCProvider

        if not credentials:
            raise ValueError("credentials dict is required for AWS provider")
        return AWSVPCProvider(**credentials)

    # -- Azure -----------------------------------------------------------------
    if cloud_provider == "azure":
        from app.providers.azure.vnet import AzureVNetProvider

        if not credentials:
            raise ValueError("credentials dict is required for Azure provider")
        return AzureVNetProvider(**credentials)

    raise ValueError(f"Unknown cloud provider: {cloud_provider}")
