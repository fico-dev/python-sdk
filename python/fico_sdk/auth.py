"""
Auth: API keys and PKCE logins, the tokens of PKCE sessions, teams and the SSO lookup.

API keys need nothing here: a profile's client sends them as a fixed bearer token (`fico_sdk.config`).

- `Team`: a team that the user who logged in belongs to, one of which a PKCE profile acts for.
"""

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel

__all__ = ["Team"]

# TODO(auth): add the rest of `fico_sdk::auth`: `sessions`, `login`, `PendingLogin`, `login_profiles`, `logout`,
# `logout_profiles`, `ensure_token`, `list_teams`, `resolve_team`, `sso_provider`, their types and the constants.


class Team(FicoModel):
    """
    A team that the user who logged in belongs to.

    A PKCE profile acts for one team, whose ID it stores as its `team_id`.

    You can import `Team` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import Team
    ```

    Attributes
    ----------
    team_id : str
        The team's ID (API: `id`), which a PKCE profile stores as its `team_id` and sends in the
        `fico_sdk.config.ACCOUNT_HEADER` header.
    name : str
        The team's name, to show the user.
    role : str, optional
        The user's role in the team.
    pending_invite : bool, default=False
        Whether the user's invitation to the team is still pending.

    Examples
    --------
    >>> from fico_sdk.auth import Team
    >>> Team.from_dict({"id": "team-123", "name": "Routing"}).team_id
    'team-123'
    """

    model_config = ConfigDict(frozen=True)

    team_id: str = Field(validation_alias=AliasChoices("id", "team_id"), serialization_alias="id")
    """The team's ID (API: `id`), which a PKCE profile stores as its `team_id`."""
    name: str
    """The team's name, to show the user."""
    role: str | None = None
    """The user's role in the team."""
    pending_invite: bool = False
    """Whether the user's invitation to the team is still pending."""
