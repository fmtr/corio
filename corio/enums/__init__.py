from enum import StrEnum
from typing import Self

from corio.function import ccp


class MapEnum(StrEnum):
    """

    A string enum whose members also carry descriptions.

    """

    @staticmethod
    def _generate_next_value_(
        name: str, start: int, count: int, last_values: list[str]
    ) -> str:
        """

        Use the member name as its implicit value.

        """
        return name

    def __new__(cls, value: str, description: str) -> Self:
        member = str.__new__(cls, value)
        member._value_ = value
        member.description = description
        return member

    @ccp
    def descriptions(cls) -> str:
        """

        Return the enum IDs and descriptions as a formatted list.

        """
        return "\n".join(
            f"{member.name}: {member.description}"
            for member in cls
        )
