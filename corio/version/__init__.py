import semver

semver = semver


class Version(semver.Version):
    """

    Semantic version with release-tag helpers.

    """

    @property
    def tag(self) -> str:
        """

        Return the version as a v-prefixed tag.

        """
        return f"v{self}"


parse = Version.parse
