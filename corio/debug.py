import dataclasses
from typing import Any, Self

from corio import env as env
from corio.constants import Constants

MASK = 'Starting debugger at tcp://{host}:{port}...'


@dataclasses.dataclass
class ShellDebug:
    """

    Debugging information for shell commands

    """
    command: str
    out: str
    err: str
    status: int

    # timestamp: datetime=dataclasses.field(default_factory=datetime.now)

    @classmethod
    def from_path(cls, path_str: str) -> Self:
        """

        Get debug info from path

        """
        from corio import Path
        path = Path(path_str).absolute()
        data = {field.name: (path / f'{field.name}.log').read_text().strip() for field in dataclasses.fields(cls)}
        self = cls(**data)
        return self

    @property
    def env(self) -> dict[str, str]:
        return env.get_dict()


def trace(
        is_debug: bool | None = None,
        host=env.get(Constants.FMTR_REMOTE_DEBUG_HOST_KEY, Constants.FMTR_REMOTE_DEBUG_HOST_DEFAULT),
        port=Constants.FMTR_REMOTE_DEBUG_PORT_DEFAULT,
        stdout_to_server: bool = True,
        stderr_to_server: bool = True,
        **kwargs: Any,
) -> None:
    """

    Connect to PyCharm debugger if enabled

    """
    if not is_debug:
        is_debug = env.get_bool(Constants.FMTR_REMOTE_DEBUG_ENABLED_KEY, False)

    if not is_debug:
        return

    from corio import logger

    msg = MASK.format(host=host, port=port)
    logger.info(msg)

    import pydevd_pycharm
    pydevd_pycharm.settrace(host, port=port, stdout_to_server=stdout_to_server, stderr_to_server=stderr_to_server, **kwargs)


def debug_shell() -> None:
    """

    Starts a debug shell by initializing a `ShellDebug` object from a given path
    and enabling tracing with debug mode turned on.

    """
    import sys
    path_str = sys.argv[1]
    data = ShellDebug.from_path(path_str)
    trace(is_debug=True)
    data
