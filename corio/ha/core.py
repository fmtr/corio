from typing import Any

import homeassistant_api

from corio import env as env
from corio.ha import constants


class Client(homeassistant_api.Client):
    """

    Client stub

    """

    def __init__(self, *args: Any, api_url: str = constants.URL_CORE_ADDON, token: str, **kwargs: Any) -> None:
        """

        Default to the add-on core URL and the supervisor token when unset

        """
        token = token or env.get(constants.SUPERVISOR_TOKEN_KEY)
        super().__init__(*args, api_url=api_url, token=token, **kwargs)
