import time
from collections.abc import Callable
from multiprocessing import Queue, Process
from typing import Any, Self


from corio.logs import logger


class ContextProcess:
    """

    Start/stop a function in a process using a context manager

    """

    def __init__(self, func: Callable, restart_delay: float = 5, **kwargs: Any) -> None:
        """

        Set up queue etc.

        """
        self.func = func
        self.func_args = kwargs
        self.queue = Queue()
        self.restart_delay = restart_delay
        self.process = None

    def start(self) -> None:
        """

        Start processes.

        """

        msg = f'Starting process {self.func.__name__}...'
        logger.warning(msg)

        self.process = Process(target=self.func, kwargs=self.func_args)
        self.process.start()

    def stop(self) -> None:
        """

        Stop all processes.

        """

        msg = f'Stopping training processes...'
        logger.warning(msg)
        self.process.terminate()
        self.process = None

    def restart(self) -> None:
        """

        Restart the process.

        """
        self.stop()
        time.sleep(self.restart_delay)
        self.start()

    def __enter__(self) -> Self:
        """

        Start processes in context manager.

        """
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """

        Stop processes when the context manager exits.

        """
        if self.process:
            self.stop()
