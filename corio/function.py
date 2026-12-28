import cached_classproperty
import functools
import inspect
from typing import Any, Callable, Self

from corio import context as context_


def combine_args_kwargs(args: list | None = None, kwargs: dict | None = None) -> dict | list:
    """

    Combines arguments and keyword arguments into a single dictionary.

    """
    args = args or []
    kwargs = kwargs or {}
    args = {i: arg for i, arg in enumerate(args)}
    args.update(kwargs)
    if all(isinstance(key, int) for key in args.keys()):
        args = list(args.values())
    return args


def split_args_kwargs(args_kwargs: list | dict) -> tuple[list, dict]:
    """

    Splits arguments and keyword arguments into a list and a dictionary.

    """
    if isinstance(args_kwargs, list):
        args, kwargs = args_kwargs, {}
    else:
        args = [arg for key, arg in args_kwargs.items() if isinstance(key, int)]
        kwargs = {key: arg for key, arg in args_kwargs.items() if not isinstance(key, int)}

    return args, kwargs


class MethodDecorator:
    """

    Bound method decorator with overridable start/stop and context manager

    """

    CONTEXT_KEY = 'context'

    def __init__(self) -> None:
        """

        Initialise the decorator itself with any arguments

        """
        self.func = None

    def __call__(self, func: Callable) -> Self:
        """

        Add the (unbound) method.

        """
        self.func = func
        functools.update_wrapper(self, func)
        return self

    def __get__(self, instance: Any, owner: type) -> Callable:
        """

        Wrap bound method at runtime, call start/stop within context.

        """
        if instance is None:  # Class method called.
            return self.func

        if inspect.iscoroutinefunction(self.func):
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                with self.get_context(instance):
                    self.start(instance, *args, **kwargs)
                    result = await self.func(instance, *args, **kwargs)
                    self.stop(instance, *args, **kwargs)
                    return result

            return async_wrapper

        else:
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                with self.get_context(instance):
                    self.start(instance, *args, **kwargs)
                    result = self.func(instance, *args, **kwargs)
                    self.stop(instance, *args, **kwargs)
                    return result

            return sync_wrapper

    def get_context(self, instance: Any):
        """

        If the instance has a context attribute, use that - otherwise use a null context.

        """
        context = getattr(instance, self.CONTEXT_KEY, None)
        if context:
            return context
        return context_.null()

    def start(self, instance: Any, *args: Any, **kwargs: Any) -> None:
        pass

    def stop(self, instance: Any, *args: Any, **kwargs: Any) -> None:
        pass


def ccm(method: Callable) -> classmethod:
    """Decorate a method as a cached class method.

    ``classmethod`` wraps the cached method so the class supplied by the
    descriptor is included in the cache key.
    """

    return classmethod(functools.lru_cache(method))

ccp = cached_classproperty.cached_classproperty
csp = cached_classproperty.cached_staticproperty
cp = functools.cached_property