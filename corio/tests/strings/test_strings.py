import random
import re

import pytest

from corio import strings


def test_get_portions_iterates_captured_and_uncaptured_portions():
    match = re.fullmatch(
        r"https?://user:(.*)@.*&token=(.*)",
        "https://user:alice@example.test&token=secret",
    )

    assert list(strings.get_portions(match)) == [
        ("https://user:", False),
        ("alice", True),
        ("@example.test&token=", False),
        ("secret", True),
        ("", False),
    ]


@pytest.mark.parametrize('mask, expected', [
    ('{item:>6}', True), ('{}', True), ('{{item}}', False), ('plain', False), ('{', False),
])
def test_is_format_string_distinguishes_slots_from_literals(mask, expected):
    assert strings.is_format_string(mask) is expected


@pytest.mark.parametrize('truncate', [strings.truncate, strings.truncate_mid])
def test_unspecified_length_preserves_text(truncate):
    assert truncate('quartz') == 'quartz'


@pytest.mark.parametrize('sep', ['…', '::'])
@pytest.mark.parametrize('truncate', [strings.truncate, strings.truncate_mid])
def test_truncation_fits_budget_even_at_separator_width(truncate, sep):
    text = 'apricot plum'
    for length in range(len(sep), len(text)):
        result = truncate(text, length=length, sep=sep)
        assert len(result) <= length, (length, result)
        assert sep in result


def test_format_data_formats_nested_collections():
    raw = {
        "{k}": "{v}",
        "items": ["{v}", "plain"],
    }
    actual = strings.format_data(raw, k="key", v="value")

    assert actual["key"] == "value"
    assert actual["items"] == ["value", "plain"]


def test_truncate_return_type_structured():
    actual = strings.truncate("abcdef", length=5, return_type=strings.Truncation)

    assert actual.text == "abcd…"
    assert actual.text_without_sep == "abcd"
    assert actual.remainder == "ef"
    assert actual.was_truncated is True


def test_truncate_mid_return_type_structured():
    actual = strings.truncate_mid("abcdefghij", length=7, return_type=strings.Truncation)

    assert actual.text == "abc…hij"
    assert actual.original == "abcdefghij"
    assert actual.text_without_sep is None
    assert actual.was_truncated is True


def test_truncate_mid_can_preserve_whitespace():
    actual = strings.truncate_mid(
        "  abc  ",
        length=20,
        flatten_text=False,
        return_type=strings.Truncation,
    )

    assert actual.text == "  abc  "
    assert actual.original == "  abc  "
    assert actual.was_truncated is False


def test_join_natural_masks_and_empty():
    assert strings.join_natural([]) == "(None)"
    assert strings.join_natural(["a"]) == "a"
    assert strings.join_natural(["a", "b", "c"], mask='"{}"') == '"a", "b" and "c"'


def test_mask_supports_incremental_filling():
    mask = strings.Mask("Hello {name} from {place}")
    partial = mask.format(name="Ada")

    assert partial is mask
    assert str(mask) == "Hello Ada from {place}"
    assert mask.format(place="London") == "Hello Ada from London"


def test_get_docstring_trims_multiline_docstring():
    class Demo:
        """

        Demo docs.

        """

    assert strings.get_docstring(Demo) == "Demo docs."


def test_get_docstring_returns_none_without_a_docstring():
    class Undocumented:
        pass

    class Blank:
        __doc__ = ''

    assert strings.get_docstring(Undocumented) is None
    assert strings.get_docstring(Blank) is None


def test_trim_handles_varargs_input():
    actual = strings.trim(
        """
            first
        """,
        """
            second
        """,
    )

    assert actual == "first\n\nsecond"


def test_sanitize_and_camel_to_snake():
    assert strings.sanitize("Hello,", "World!", sep="-") == "hello-world"
    assert strings.camel_to_snake("HTTPRequestJSON") == "http_request_json"

def test_get_portions_yields_the_whole_match_without_groups():
    match = re.search(r"\d+", "a12b")
    assert list(strings.get_portions(match)) == [("12", False)]


def test_get_portions_skips_optional_groups_that_did_not_match():
    match = re.fullmatch(r"(a)?(b)", "b")
    assert list(strings.get_portions(match)) == [("", False), ("b", True), ("", False)]


def test_get_var_name_splits_on_the_first_equals_only():
    assert strings.get_var_name("count=3") == "count"
    assert strings.get_var_name("expr=a=b") == "expr"


def test_format_data_passes_scalars_and_other_containers_through():
    assert strings.format_data(42, v="x") == 42
    assert strings.format_data(None, v="x") is None

    pair = ("{v}", "plain")
    assert strings.format_data(pair, v="x") is pair


@pytest.mark.parametrize("count, expected", [(0, "0 items"), (1, "1 item"), (2, "2 items"), (2.5, "2.5 items")])
def test_suffix_plural_includes_the_count(count, expected):
    assert strings.suffix_plural(count, "item") == expected


def test_suffix_plural_can_omit_the_count_and_customise_the_suffix():
    assert strings.suffix_plural(1, "box", plural="es", full=False) == "box"
    assert strings.suffix_plural(3, "box", plural="es", full=False) == "boxes"


def test_suffix_plural_masks_the_count():
    assert strings.suffix_plural(2.5, "item", mask_count="{:.1f}") == "2.5 items"


@pytest.mark.parametrize(
    "text, window, stride, expected",
    [
        ("a b c d", 2, 2, ["a b", "c d"]),
        ("a b c d", 3, 1, ["a b c", "b c d"]),
        ("a b c d e f", 2, 4, ["a b", "e f"]),
        ("a", 1, 1, ["a"]),
        ("a b", 5, 1, []),
        ("", 2, 1, []),
    ],
)
def test_chunk_sliding(text, window, stride, expected):
    assert strings.chunk_sliding(text, window, stride) == expected


def test_mask_leaves_unfilled_positional_slots_as_is():
    mask = strings.Mask("{} and {name}")

    assert mask.format(name="y") is mask
    assert str(mask) == "{} and y"
    assert mask.format("first") == "first and y"


def test_mask_fills_positional_and_named_slots_across_calls():
    mask = strings.Mask('{{label}} {}: {} {unit}')
    assert mask.format('size', unit='cm') is mask
    assert str(mask) == '{label} size: {} cm'
    assert mask.format(0) == '{label} size: 0 cm'


def test_mask_preserves_numbered_slots_and_reuses_values():
    mask = strings.Mask('{1:03d} {0} {name!r} {0}')
    assert mask.format('a') is mask
    assert str(mask) == '{1:03d} a {name!r} a'
    assert mask.format(7, name='b') == "007 a 'b' a"


def make_words(rng: random.Random, count: int) -> list[str]:
    return ["".join(rng.choice("abcdefgh") for _ in range(rng.randint(1, 5))) for _ in range(count)]


def test_string_helpers_hold_invariants_for_generated_text():
    rng = random.Random(20261228)

    for _ in range(60):
        words = make_words(rng, rng.randint(0, 12))
        text = " ".join(words)

        sanitized = strings.sanitize(text)
        assert all(character.isalnum() or character == "-" for character in sanitized)
        assert sanitized == strings.sanitize(*words)

        camel = "x".join(word.title() for word in words) if words else "x"
        snake = strings.camel_to_snake(camel)
        assert snake == snake.lower()
        assert strings.camel_to_snake(snake) == snake

        window = rng.randint(1, 4)
        stride = rng.randint(1, 4)
        chunks = strings.chunk_sliding(text, window=window, stride=stride)
        expected_chunks = 0 if len(words) < window else -(-(len(words) - window + 1) // stride)
        assert len(chunks) == expected_chunks

        for chunk in chunks:
            assert len(chunk.split()) <= window

        length = rng.randint(1, len(text) + 3)
        assert len(strings.truncate(text, length=length)) == min(len(text), length)

        if len(text) > length:
            assert len(strings.truncate_mid(text, length=length)) == length
