from collections.abc import Iterator
from contextlib import contextmanager, ExitStack, AbstractContextManager as ContextManager


@contextmanager
def null() -> Iterator[None]:
    """

    Null context manager.

    """
    yield


@contextmanager
def contexts(*contexts: ContextManager) -> Iterator[list]:
    """

    Tee context managers.

    """
    with ExitStack() as stack:
        resources = [stack.enter_context(context) for context in contexts]
        yield resources
