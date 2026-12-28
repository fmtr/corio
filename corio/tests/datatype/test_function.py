import random

import pytest

from corio import context as context_
from corio.function import MethodDecorator, ccm, combine_args_kwargs, split_args_kwargs


def test_combine_args_kwargs_returns_list_for_positional_only():
    assert combine_args_kwargs(['a', 'b']) == ['a', 'b']


def test_combine_args_kwargs_returns_dict_for_keyword_only():
    assert combine_args_kwargs(kwargs={'a': 1}) == {'a': 1}


def test_combine_args_kwargs_mixes_positional_indices_with_keywords():
    assert combine_args_kwargs(['a'], {'b': 2}) == {0: 'a', 'b': 2}


def test_combine_args_kwargs_without_arguments_is_an_empty_list():
    assert combine_args_kwargs() == []


def test_split_args_kwargs_passes_lists_through():
    assert split_args_kwargs(['a', 'b']) == (['a', 'b'], {})


def test_split_args_kwargs_splits_mixed_containers():
    assert split_args_kwargs({0: 'a', 1: 'b', 'c': 2}) == (['a', 'b'], {'c': 2})


def test_split_args_kwargs_of_empty_dict_is_empty():
    assert split_args_kwargs({}) == ([], {})


@pytest.mark.parametrize(
    'args',
    [
        [],
        ['a'],
        ['a', 'b', 'c'],
        [0, None, True],
    ],
)
@pytest.mark.parametrize(
    'kwargs',
    [
        {},
        {'a': 1},
        {'a': 1, 'b': None},
    ],
)
def test_combine_and_split_round_trip(args, kwargs):
    combined = combine_args_kwargs(list(args), dict(kwargs))
    assert split_args_kwargs(combined) == (args, kwargs)


def test_combine_and_split_round_trip_is_stable_for_generated_arguments():
    for seed in range(24):
        rng = random.Random(seed)
        args = [rng.choice([None, True, seed, f'a{seed}']) for _ in range(rng.randint(0, 5))]
        kwargs = {
            f'key_{index}': rng.choice([None, False, index, f'v{index}'])
            for index in range(rng.randint(0, 4))
        }
        combined = combine_args_kwargs(list(args), dict(kwargs))
        assert split_args_kwargs(combined) == (args, kwargs)


class Target:
    def __init__(self):
        self.calls = []

    @MethodDecorator()
    def run(self, value):
        self.calls.append(value)
        return value * 2

    @MethodDecorator()
    async def run_async(self, value):
        self.calls.append(value)
        return value + 1


def test_method_decorator_wraps_synchronous_methods():
    instance = Target()

    assert instance.run(3) == 6
    assert instance.run(4) == 8
    assert instance.calls == [3, 4]


def test_method_decorator_preserves_function_metadata():
    decorator = Target.__dict__['run']

    assert decorator.__name__ == 'run'
    assert decorator.__wrapped__.__name__ == 'run'
    assert Target.run.__name__ == 'run'


@pytest.mark.asyncio
async def test_method_decorator_wraps_declared_async_methods():
    instance = Target()

    assert await instance.run_async(2) == 3
    assert await instance.run_async(5) == 6
    assert instance.calls == [2, 5]


def test_method_decorator_class_access_returns_the_unbound_function():
    def raw(self):
        return 'raw'

    class Holder:
        method = MethodDecorator()(raw)

    assert Holder().method() == 'raw'
    assert Holder.method.__name__ == 'raw'


def test_method_decorator_runs_start_and_stop_around_the_method():
    class Decorator(MethodDecorator):
        def __init__(self, tracker):
            super().__init__()
            self.tracker = tracker

        def start(self, instance, *args, **kwargs):
            self.tracker.append(('start', args, kwargs))

        def stop(self, instance, *args, **kwargs):
            self.tracker.append(('stop', args, kwargs))

    tracker = []

    class Target:
        @Decorator(tracker)
        def run(self, value, *, flag=False):
            tracker.append(('run', value, flag))
            return value

    Target().run(1, flag=True)

    assert tracker == [
        ('start', (1,), {'flag': True}),
        ('run', 1, True),
        ('stop', (1,), {'flag': True}),
    ]


@pytest.mark.asyncio
async def test_method_decorator_wraps_asynchronous_methods():
    tracker = []

    class Decorator(MethodDecorator):
        def start(self, instance, *args, **kwargs):
            tracker.append('start')

        def stop(self, instance, *args, **kwargs):
            tracker.append('stop')

    class Target:
        @Decorator()
        async def run(self, value):
            tracker.append(('run', value))
            return value * 3

    assert await Target().run(2) == 6
    assert tracker == ['start', ('run', 2), 'stop']


def test_method_decorator_uses_the_instance_context_when_present():
    events = []

    class Context:
        def __enter__(self):
            events.append('enter')
            return self

        def __exit__(self, *exception):
            events.append('exit')
            return False

    class Decorator(MethodDecorator):
        def start(self, instance, *args, **kwargs):
            events.append('start')

    class Target:
        def __init__(self):
            self.context = Context()

        @Decorator()
        def run(self):
            events.append('run')

    Target().run()

    assert events == ['enter', 'start', 'run', 'exit']


def test_method_decorator_falls_back_to_a_null_context():
    events = []

    class Decorator(MethodDecorator):
        def start(self, instance, *args, **kwargs):
            events.append('start')

    class Target:
        @Decorator()
        def run(self):
            events.append('run')

    Target().run()

    assert events == ['start', 'run']


def test_method_decorator_default_start_and_stop_are_noops():
    decorator = MethodDecorator()

    class Target:
        @decorator
        def run(self):
            return 'value'

    assert Target().run() == 'value'
    assert decorator.start(None) is None
    assert decorator.stop(None) is None


def test_ccm_caches_per_class():
    calls = []

    class Base:
        @ccm
        def build(cls):
            calls.append(cls.__name__)
            return object()

    class Child(Base):
        pass

    first = Base.build()
    second = Base.build()

    assert first is second
    assert calls == ['Base']

    child_value = Child.build()
    assert child_value is not first
    assert calls == ['Base', 'Child']


def test_null_context_yields_once():
    with context_.null() as value:
        assert value is None


def test_contexts_tees_multiple_context_managers():
    class Resource:
        def __init__(self, name, log):
            self.name = name
            self.log = log

        def __enter__(self):
            self.log.append(f'enter:{self.name}')
            return self.name

        def __exit__(self, *exception):
            self.log.append(f'exit:{self.name}')
            return False

    log = []

    with context_.contexts(Resource('a', log), Resource('b', log)) as resources:
        assert resources == ['a', 'b']
        assert log == ['enter:a', 'enter:b']

    assert log == ['enter:a', 'enter:b', 'exit:b', 'exit:a']


def test_contexts_without_arguments_yields_an_empty_list():
    with context_.contexts() as resources:
        assert resources == []
