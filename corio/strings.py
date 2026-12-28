from string import Formatter

import re
from dataclasses import dataclass
from textwrap import dedent
from collections.abc import Iterable
from typing import Any, Iterator, List, NamedTuple, Self

from corio.datatype import is_none

ELLIPSIS = '…'
formatter = Formatter()


class Segment(NamedTuple):
    literal_text: str
    field_name: str | None
    format_spec: str
    conversion: str | None


class Portion(NamedTuple):
    value: str
    captured: bool


def get_portions(match: re.Match) -> Iterator[Portion]:
    """

    Iterate over unmatched and captured portions of a regex match.

    """
    cursor = match.start()
    if not match.groups():
        yield Portion(match.group(0), captured=False)
        return

    for start, end in match.regs[1:]:
        if start < 0:
            continue
        yield Portion(match.string[cursor:start], captured=False)
        yield Portion(match.string[start:end], captured=True)
        cursor = end

    yield Portion(match.string[cursor:match.end()], captured=False)


def parse_string(string: str) -> List[Segment]:
    """

    Return structured version of a string with formatting slots.

    """
    parsed = [Segment(*args) for args in formatter.parse(string)]
    return parsed


def is_format_string(string: str) -> bool:
    """

    Does the string contains string formatting slots (i.e. {})?

    """
    try:
        parsed = parse_string(string)
    except ValueError:
        return False
    if all(datum.field_name is None for datum in parsed):
        return False
    else:
        return True


def get_var_name(string: str) -> str:
    """

    Get the name of a variable from a (resolved) f-string `{a=}`

    """
    name, value = string.split('=', maxsplit=1)
    return name


def format_data(value: Any, **kwargs: Any) -> Any:
    """

    Format a complex object

    """
    if isinstance(value, str):
        return value.format(**kwargs)
    elif isinstance(value, dict):
        return {format_data(k, **kwargs): format_data(v, **kwargs) for k, v in value.items()}
    elif isinstance(value, list):
        return [format_data(item, **kwargs) for item in value]
    else:
        return value


WHITESPACE = re.compile(r'[\s\-_]+')


def sanitize(*strings, sep: str = '-') -> str:
    """

    Replace spaces with URL- and ID-friendly characters, etc.

    """

    strings = [string for string in strings if string]
    string = ' '.join(strings)
    strings = [c.lower() for c in string if c.isalnum() or c in {' '}]
    string = ''.join(strings)
    string = WHITESPACE.sub(sep, string).strip()

    return string


@dataclass
class Truncation:
    """

    Result type for truncation functions

    """
    text: str
    text_without_sep: str | None
    original: str
    remainder: str | None
    sep: str
    was_truncated: bool = False


def truncate(
        text: str,
        length: int | None = None,
        sep: str = ELLIPSIS,
        return_type: type = str,
        flatten_text: bool = True,
) -> str | Truncation:
    """

    Truncate a string to length characters

    """
    if flatten_text:
        text = flatten(text)
    if not length or len(text) <= length:
        return text if return_type is str else Truncation(text, text, text, None, sep, False)

    sep = sep[:length]
    cutoff = length - len(sep)
    truncated = text[:cutoff] + sep

    if return_type is str:
        return truncated
    else:
        return Truncation(
            text=truncated,
            text_without_sep=text[:cutoff],
            original=text,
            remainder=text[cutoff:] or None,
            sep=sep,
            was_truncated=True,
        )


def truncate_mid(
        text: str,
        length: int | None = None,
        sep: str = ELLIPSIS,
        return_type: type = str,
        flatten_text: bool = True,
) -> str | Truncation:
    """

    Truncate a string to `length` characters in the middle.

    """
    if flatten_text:
        text = flatten(text)
    if not length or len(text) <= length:
        return text if return_type is str else Truncation(text, text, text, '', sep, False)

    sep = sep[:length]
    budget = length - len(sep)
    left = text[:(budget + 1) // 2]
    right = text[len(text) - budget // 2:]
    truncated = left + sep + right

    if return_type is str:
        return truncated
    else:
        return Truncation(
            text=truncated,
            text_without_sep=None,
            original=text,
            remainder=None,
            sep=sep,
            was_truncated=True,
        )


def flatten(raw: str, sep: str = ' ') -> str:
    """

    Flatten a multiline string to a single line

    """
    lines = raw.splitlines()
    text = sep.join(lines)
    text = text.strip()
    return text


def join(strings: Iterable[Any], sep: str = ' ') -> str:
    """

    Join a list of strings while removing Nones

    """

    lines = [string for string in strings if not is_none(string) and string != '']
    text = sep.join(str(line) for line in lines)
    return text


MASK_IDENTITY = '{}'
MASK_QUOTE = '"{}"'


def join_natural(
        items: Iterable[Any],
        sep: str = ', ',
        conj: str = 'and',
        mask: str = MASK_IDENTITY,
        if_empty: str = f'({None})',
) -> str:
    """

    Natural language list

    """

    items = list(items)
    if not items:
        return if_empty
    if len(items) == 1:
        return mask.format(items[0])
    firsts, last = items[:-1], items[-1]
    firsts = [mask.format(item) for item in firsts]
    last = mask.format(last)
    firsts_str = join(firsts, sep=sep)
    text = f"{firsts_str} {conj} {last}"
    return text


class Mask:
    """

    Allows partial-like f-strings

    """

    def __init__(self, mask: str) -> None:
        self.mask = trim(mask)
        self.mask_data = parse_string(self.mask)
        self.kwargs = {}
        self.args = []

    def format(self, *args: Any, **kwargs: Any) -> str | Self:
        """

        If the string is complete, return it, else store field values

        """
        self.args += list(args)
        self.kwargs.update(kwargs)
        try:
            text = self.mask.format(*self.args, **self.kwargs)
            return text
        except (KeyError, IndexError):
            return self

    def __str__(self) -> str:
        """

        Force string output, leaving any unfilled slots as-is.

        """

        parts = []
        automatic = 0
        for literal, name, spec, conversion in self.mask_data:
            parts.append(literal)
            if name is None:
                continue

            field = name
            if name == '':
                field = str(automatic)
                automatic += 1

            suffix = f'!{conversion}' if conversion else ''
            if spec:
                suffix += f':{spec}'
            root = field.split('.', 1)[0].split('[', 1)[0]
            available = int(root) < len(self.args) if root.isdecimal() else root in self.kwargs
            if not available:
                parts.append('{' + name + suffix + '}')
                continue

            template = '{' + field + suffix + '}'
            parts.append(template.format(*self.args, **self.kwargs))

        return ''.join(parts)

def trim(*texts: str) -> str:
    """

    Trim strings both horizontally and vertically. Useful when multiline strings are defined in an indented context.

    """
    if len(texts) == 1:
        text=next(iter(texts))
        return dedent(text).strip()
    return join((trim(text) for text in texts), sep='\n\n')


def get_docstring(obj: Any) -> str | None:
    """

    Get a trimmed docstring from an object.

    """
    docstring = getattr(obj, '__doc__', None)
    if docstring is None:
        return None

    return trim(docstring) or None


ACRONYM_BOUNDARY = re.compile(r'([A-Z]+)([A-Z][a-z])')
CAMEL_BOUNDARY = re.compile(r'([a-z0-9])([A-Z])')


def camel_to_snake(name: str) -> str:
    """

    Camel case to snake case

    """
    name = ACRONYM_BOUNDARY.sub(r'\1_\2', name)
    name = CAMEL_BOUNDARY.sub(r'\1_\2', name)
    return name.lower()


def suffix_plural(
    count: int | float,
    name: str,
    singular: str = '',
    plural: str = 's',
    full: bool = True,
    mask_count: str = MASK_IDENTITY,
) -> str:
    """

    Get natural language singular/plural form from a count/name.

    """
    suffix = singular if count == 1 else plural
    text = f'{name}{suffix}'
    if not full:
        return text

    return f'{mask_count.format(count)} {text}'


def chunk_sliding(text: str, window: int, stride: int) -> list[str]:
    """

    Split the given text into chunks of size 'window' sliding over the text by 'stride' words each time.

    """
    words = text.split()
    chunks = []
    for i in range(0, len(words) - window + 1, stride):
        chunk = " ".join(words[i:i + window])
        chunks.append(chunk)
    return chunks
