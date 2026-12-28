from __future__ import annotations

from inspect import stack
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from corio.path.path import Path


def get_call_path(offset: int = 1) -> Path:
    """

    Get the path of the calling module

    """
    from corio.path.path import Path

    frames = stack()
    frame_called = frames[offset]
    path = Path(frame_called.filename).absolute()
    return path
