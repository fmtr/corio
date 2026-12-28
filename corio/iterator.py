from __future__ import annotations

from itertools import chain, batched

from collections.abc import AsyncIterable, Callable
from datetime import timedelta
from types import EllipsisType
from typing import AsyncIterator as TypingAsyncIterator
from typing import (
    List,
    Dict,
    Any,
    TYPE_CHECKING,
    TypeVar,
    Generic,
    Iterable,
    Mapping,
    NoReturn,
    Sequence,
    Iterator as TypingIterator,
)

from corio import dt, Constants
from corio.datatype import is_none
from corio.logs import logger
from corio.strings import join, suffix_plural

if TYPE_CHECKING:
    from corio import Path


def enlist(value: Any) -> List[Any]:
    """

    Make a non-list into a singleton list

    """
    enlisted = value if isinstance(value, list) else [value]
    return enlisted


def dict_records_to_lists(data: List[Dict[Any, Any]], missing: Any = None) -> Dict[Any, List[Any]]:
    """

    Convert a list of dictionaries to lists format

    """
    keys = set(chain.from_iterable([datum.keys() for datum in data]))
    as_lists = {key: [] for key in keys}
    for datum in data:
        for key in keys:
            as_lists[key].append(datum.get(key, missing))
    return as_lists


def get_batch_sizes(total: int, num_batches: int) -> list[int]:
    """

    Calculate the sizes of batches for a given total number of items and number of batches.

    """
    return [total // num_batches + (1 if x < total % num_batches else 0) for x in range(num_batches)]


def chunk_data(data: Sequence[ilistT], size: int) -> list[list[ilistT]]:
    """

    Chunk data into batches of a given size, plus any remainder

    """
    chunked = [data[offset:offset + size] for offset in range(0, len(data), size)]
    return chunked


def rebatch(batches: Iterable[Iterable[ilistT]], size: int) -> TypingIterator[tuple[ilistT, ...]]:
    """

    Rebatch arbitrary-sized input batches into fixed-size output batches.

    """
    return batched(chain.from_iterable(batches), size)


def strip_none(*items: Any) -> list[Any]:
    """

    Remove nones from a list of arguments

    """
    return [item for item in items if not is_none(item)]


def dedupe(items: Iterable[ilistT]) -> list[ilistT]:
    """

    Deduplicate a list of items, retaining order

    """
    return list(dict.fromkeys(items))


def get_class_lookup(*classes: type, name_function: Callable[[type], str] = lambda cls: cls.__name__) -> dict[str, type]:
    """

    Dictionary of class names to classes

    """
    return {name_function(cls): cls for cls in classes}


def flatten_tree(
        data: Any,
        node: Path | None = None,
        flat: dict[Path, Any] | None = None,
        sep: str | None = None,
) -> dict[Path, Any] | dict[str, Any]:
    """

    Flatten a nested dictionary or list into a single level dictionary, with Paths as keys

    """

    if sep is not None:
        data = flatten_tree(data)
        data = {
            sep.join(path.parts): value
            for path, value in data.items()
        }
        return data

    from corio import Path

    node = node or Path()
    if flat is None:
        flat = {}

    if isinstance(data, Mapping):
        for k, v in data.items():
            flatten_tree(v, node=node / str(k), flat=flat)
        return flat

    if isinstance(data, Sequence) and not isinstance(data, (str, bytes, bytearray)):
        for i, v in enumerate(data):
            flatten_tree(v, node=node / f'[{i}]', flat=flat)
        return flat

    flat[node] = data
    return flat


fdictK = TypeVar("fdictK")
ilistT = TypeVar("ilistT")


class ilist(list[ilistT], Generic[ilistT]):
    """

    List of objects selectable via attribute lookup, plus currently-selected item.

    """

    @classmethod
    def __get_pydantic_core_schema__(cls, source: Any, handler: Any) -> Any:
        """

        Allow pydantic serialisation as list

        """
        from pydantic_core import core_schema
        from typing import get_args

        item_type = get_args(source)[0] if get_args(source) else Any
        input_schema = core_schema.union_schema([
            core_schema.is_instance_schema(cls),
            handler.generate_schema(list[item_type]),
        ])
        return core_schema.no_info_after_validator_function(
            cls,
            input_schema,
            serialization=core_schema.plain_serializer_function_ser_schema(list),
        )

    def __init__(self, iterable: Iterable[ilistT] = ()) -> None:
        """

        Initialize with iterable

        """
        super().__init__(iterable)
        self.current: ilistT | None = self[0] if self else None

    def __getattr__(self, name: str) -> fdict:
        """

        Return a lookup dict keyed on the specified field of each item in the self/list.

        """
        items = []
        for obj in self:
            try:
                value = getattr(obj, name)
            except AttributeError:
                value = obj[name]
            items.append((value, obj))
        return fdict(tuple(items))

    @property
    def cls(self) -> fdict[type, ilistT]:
        """

        Return a lookup dict keyed on each item's class.

        """
        items = tuple((obj.__class__, obj) for obj in self)
        return fdict(items)


class fdict(dict[fdictK, ilist[ilistT]], Generic[fdictK, ilistT]):
    """

    Frozen dictionary whose keys index one or more values.

    """

    def __init__(self, items: tuple[tuple[fdictK, ilistT], ...] = ()):
        """

        Initialize an immutable multimap from key/item pairs.

        """
        super().__init__()
        for key, item in items:
            if key not in self:
                dict.__setitem__(self, key, ilist())
            dict.__getitem__(self, key).append(item)

    def __getitem__(self, key: fdictK | tuple[fdictK, EllipsisType]) -> ilistT | ilist[ilistT]:
        """

        Return the singleton value or all values requested with tuple syntax.

        """
        is_all = False
        if isinstance(key, tuple):
            is_all = True
            key, _ = key

        values = dict.__getitem__(self, key)
        if is_all:
            return values
        if len(values) != 1:
            msg = f"{type(self).__name__} lookup for {key!r} is ambiguous: it matches {len(values)} items; use [{key!r}, ...] to retrieve all"
            raise KeyError(msg)

        value = next(iter(values))
        return value

    def get(self, key: fdictK, default: Any = None) -> Any:
        """

        Return the singleton value for a key, or the default when absent.

        """
        if key not in self:
            return default
        return self[key]

    def raise_immutable(self) -> NoReturn:
        """

        Raise the error shared by all mutation attempts.

        """
        raise TypeError(f"{type(self).__name__} is immutable")

    def __setitem__(self, key: fdictK, item: ilistT) -> None:
        self.raise_immutable()

    def __delitem__(self, key: fdictK) -> None:
        self.raise_immutable()

    def clear(self) -> None:
        self.raise_immutable()

    def pop(self, key: fdictK, *args: Any) -> None:
        self.raise_immutable()

    def popitem(self) -> None:
        self.raise_immutable()

    def setdefault(self, key: fdictK, item: ilistT | None = None) -> None:
        self.raise_immutable()

    def update(self, other: Any = (), /, **kwargs: Any) -> None:
        self.raise_immutable()

    def __ior__(self, other: Any) -> None:
        self.raise_immutable()

IterDifferT = TypeVar("IterDifferT")
IteratorT = TypeVar("IteratorT")


class IterDiffer(Generic[IterDifferT]):
    """

    Compute added/removed differences between two iterables.

    """

    def __init__(self, before: Iterable[IterDifferT], after: Iterable[IterDifferT]) -> None:
        """

        Initialize with two iterables.

        """
        self.before: set[IterDifferT] = set(before)
        self.after: set[IterDifferT] = set(after)

    @property
    def added(self) -> set[IterDifferT]:
        """

        Items in `after` not in `before`.

        """
        return self.after - self.before

    @property
    def removed(self) -> set[IterDifferT]:
        """

        Items in `before` not in `after`.

        """
        return self.before - self.after

    @property
    def same(self) -> set[IterDifferT]:
        """

        Items present in both iterables.

        """
        return self.before & self.after

    @property
    def is_changed(self) -> bool:
        """

        True if any items added or removed.

        """
        return bool(self.added or self.removed)


class IteratorBase(Generic[IteratorT]):
    """

    Integrate an iterable with observability and progress/throughput stats.

    """

    def __init__(
            self,
            iterable: Iterable[IteratorT] | AsyncIterable[IteratorT],
            *,
            total: int | None = None,
    ) -> None:
        """

        Initialize with iterable and optional explicit total.

        """
        self.iterable = iterable
        self.total = total if total is not None else self._get_total(iterable)
        self.count = 0
        self.started_at = None
        self.item: IteratorT | None = None
        self._span_context = None

    @classmethod
    def span(cls) -> IteratorBase:
        """

        Return an iterator usable as a lightweight timing/logging context manager.

        """
        return cls([None], total=1)

    @staticmethod
    def _get_total(iterable: Iterable[IteratorT] | AsyncIterable[IteratorT]) -> int | None:
        """

        Return len(iterable) when available, else None.

        """
        try:
            return len(iterable)
        except TypeError:
            return None

    @property
    def elapsed(self) -> timedelta | None:
        """

        Time elapsed since iteration started, or None before it starts.

        """
        if self.started_at is None:
            return None
        elapsed = dt.now() - self.started_at
        return elapsed

    @property
    def rate(self) -> float | None:
        """

        Current processed items per second.

        """
        elapsed = self.elapsed
        if not elapsed or elapsed.total_seconds() <= 0:
            return None
        return self.count / elapsed.total_seconds()

    @property
    def percentage(self) -> float | None:
        """

        Completion percentage when total is known.

        """
        if not self.total:
            return None
        return (self.count / self.total) * 100.0

    @property
    def eta(self) -> timedelta | None:
        """

        Estimated remaining time when total and rate are known.

        """
        if not self.total:
            return None
        if not self.rate:
            return None
        seconds = max((self.total - self.count) / self.rate, 0.0)
        delta = timedelta(seconds=round(seconds))
        return delta

    @property
    def item_desc(self) -> str:
        """

        Current item class name for logging text.

        """
        if self.item is None:
            return "item"
        return self.item.__class__.__name__

    @property
    def span_iteration(self) -> Any:
        """

        Span context for overall iteration lifecycle.

        """
        return logger.span("Iterating count={total} items...", total=self.total or 'unknown')

    @property
    def span_item(self) -> Any:
        """

        Span context for per-item processing with stats.

        """
        texts = [self.percentage_text, self.rate_text, self.elapsed_text, self.eta_text, ]
        stats = join(texts, sep=" | ", )
        return logger.span(
            "Processing {kind} {count}/{total}: {stats}",
            kind=self.item_desc, count=self.count, total=self.total or '?', stats=stats,
        )

    @property
    def is_over_count(self)-> bool:
        """

        True if count exceeds configured total.

        """
        if self.total is None:
            return False
        return self.count > self.total

    def log_completion(self) -> None:
        """

        Log successful completion summary for iteration.

        """
        items = suffix_plural(count=self.count, name=self.item_desc)
        logger.info("Completed {items} in {elapsed} {rate}", items=items, elapsed=self.elapsed, rate=self.avg_rate_text)

    def log_over_total_warning(self) -> None:
        """

        Log a warning when processed count exceeds configured total.

        """
        logger.warning("Count exceeded total: {count}/{total}", count=self.count, total=self.total)

    def __enter__(self):
        """

        Enter timing/logging context without consuming the wrapped iterable.

        """
        self.count = 1
        self.started_at = dt.now()
        self.item = None
        self._span_context = self.span_iteration
        self._span_context.__enter__()
        return self

    def __exit__(self, exc_type, exc, traceback):
        """

        Exit timing/logging context and emit completion on success.

        """
        try:
            if exc_type is None:
                self.log_completion()
        finally:
            if self._span_context is not None:
                self._span_context.__exit__(exc_type, exc, traceback)
                self._span_context = None

    @property
    def count_text(self) -> str:
        """

        Formatted count text for span stats.

        """
        return f"count={self.count}"

    @property
    def percentage_text(self) -> str | None:
        """

        Formatted percentage text for span stats.

        """
        if self.percentage is None:
            return None
        return f"{self.percentage:.1f}%"

    @property
    def rate_text(self) -> str | None:
        """

        Formatted rate text for span stats.

        """
        rate=self.rate
        if rate is None:
            return None

        return f"{suffix_plural(count=rate, name=self.item_desc, mask_count='{:.2f}')}"

    @property
    def eta_text(self) -> str | None:
        """

        Formatted ETA text for span stats.

        """
        if self.eta is None:
            return None
        eta_dt = dt.now() + self.eta
        return f"eta={self.eta} wall={eta_dt.strftime(Constants.DATETIME_FILENAME_FORMAT)}"

    @property
    def elapsed_text(self) -> str | None:
        """

        Formatted elapsed-time text for span stats.

        """
        if (elapsed := self.elapsed) is None:
            return None
        return f"elapsed={elapsed}"

    @property
    def avg_rate_text(self) -> str | None:
        """

        Formatted average rate text for completion logs.

        """
        if self.rate is None:
            return None
        return f"avg={suffix_plural(count=self.rate, name=self.item_desc, mask_count='{:.2f}')}/s"


class Iterator(IteratorBase[IteratorT]):
    """

    Observe a synchronous iterable with progress and throughput stats.

    """

    def __iter__(self) -> TypingIterator[IteratorT]:
        self.count = 0
        self.started_at = dt.now()
        self.item = None
        iterator = iter(self.iterable)

        with self.span_iteration:
            try:
                for item in iterator:
                    self.count += 1
                    self.item = item
                    if self.is_over_count:
                        self.log_over_total_warning()
                    with self.span_item:
                        yield item
                self.log_completion()
            finally:
                close = getattr(iterator, "close", lambda: None)
                close()


class AsyncIterator(IteratorBase[IteratorT]):
    """

    Observe an asynchronous iterable with progress and throughput stats.

    """

    async def __aiter__(self) -> TypingAsyncIterator[IteratorT]:
        self.count = 0
        self.started_at = dt.now()
        self.item = None
        iterator = aiter(self.iterable)

        with self.span_iteration:
            try:
                async for item in iterator:
                    self.count += 1
                    self.item = item
                    if self.is_over_count:
                        self.log_over_total_warning()
                    with self.span_item:
                        yield item
                self.log_completion()
            finally:
                aclose = getattr(iterator, "aclose", None)
                if aclose is not None:
                    await aclose()
