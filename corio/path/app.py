import appdirs

from corio.path import Path


class AppPaths:
    """

    Wrap appdirs to return Path objects

    """
    PathType = Path

    def user_data_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None, roaming: bool = False) -> Path:
        """

        Return the appdirs user data directory as a path.

        """
        path_str = appdirs.user_data_dir(appname=appname, appauthor=appauthor, version=version, roaming=roaming)
        return self.PathType(path_str)

    def user_config_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None, roaming: bool = False) -> Path:
        """

        Return the appdirs user config directory as a path.

        """
        path_str = appdirs.user_config_dir(appname=appname, appauthor=appauthor, version=version, roaming=roaming)
        return self.PathType(path_str)

    def site_config_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None) -> Path:
        """

        Return the appdirs site config directory as a path.

        """
        path_str = appdirs.site_config_dir(appname=appname, appauthor=appauthor, version=version, multipath=False)
        return self.PathType(path_str)

    def site_data_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None) -> Path:
        """

        Return the appdirs site data directory as a path.

        """
        path_str = appdirs.site_data_dir(appname=appname, appauthor=appauthor, version=version, multipath=False)
        return self.PathType(path_str)

    def user_cache_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None) -> Path:
        """

        Return the appdirs user cache directory as a path.

        """
        path_str = appdirs.user_cache_dir(appname=appname, appauthor=appauthor, version=version)
        return self.PathType(path_str)

    def user_state_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None) -> Path:
        """

        Return the appdirs user state directory as a path.

        """
        path_str = appdirs.user_state_dir(appname=appname, appauthor=appauthor, version=version)
        return self.PathType(path_str)

    def user_log_dir(self, appname: str | None = None, appauthor: str | None = None, version: str | None = None) -> Path:
        """

        Return the appdirs user log directory as a path.

        """
        path_str = appdirs.user_log_dir(appname=appname, appauthor=appauthor, version=version)
        return self.PathType(path_str)
