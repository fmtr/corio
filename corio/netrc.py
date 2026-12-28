from functools import lru_cache

from tinynetrc import Netrc

LOGIN = 'login'
PASSWORD = 'password'


class Netrc(Netrc):
    """

    Netrc file that creates the default file if it does not exist.

    """

    def __init__(self, file: str | None = None) -> None:
        if not file:
            from pathlib import Path

            path = Path.home() / ".netrc"
            path.touch(exist_ok=True)

        super().__init__(file=file)

@lru_cache
def get() -> Netrc:
    """

    Get a cached Netrc instance.

    """
    return Netrc()
