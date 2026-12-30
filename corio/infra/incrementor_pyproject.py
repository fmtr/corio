from itertools import chain

from functools import cached_property
from packaging.requirements import Requirement, InvalidRequirement
from packaging.utils import canonicalize_name

from corio.constants import Constants
from corio.infra.releaser import Incrementor, Releaser
from corio.iterator import dedupe
from corio.logs import logger
from corio.path import Path, PackagePaths
from corio.path.path import Metadata
from corio.shell import arg, ex
from corio.toml import ensure_table


class IncrementorPyproject(Incrementor):
    """

    Increment the project's pyproject.toml metadata during a release.

    """
    AUTHOR_EMAIL = "innovative.fowler@mask.pro.fmtr.dev"
    ENTRYPOINT_COMMAND_SEP = "-"
    ENTRYPOINT_FUNCTION_SEP = "_"
    ENTRYPOINT_FUNC_NAME = "main"
    DEPENDENCIES_SECTION_PATH = ("tool", "corio", "dependencies")

    def __init__(self, parent: Releaser) -> None:
        """

        Initialize the incrementor and track the original file bytes

        """
        super().__init__(parent)
        self._original: bytes | None = None

    @cached_property
    def path(self) -> Path:
        return self.paths.pyproject_repo

    @cached_property
    def lock_path(self) -> Path | None:
        lock_path = self.path.parent / "uv.lock"
        if not lock_path.exists():
            return None
        return lock_path

    @cached_property
    def editables(self) -> dict[str, Metadata]:
        editables = {}
        for name in self.paths.metadata.editables:
            path_repo = (self.paths.repo / f"../{name}").resolve()
            paths = PackagePaths(path_repo)
            metadata = paths.metadata
            if metadata.version_obj.prerelease and not self.versions.pre_current:
                raise ValueError(
                    f'Editable dependency "{paths.name}" is pre-release '
                    f'({metadata.version_obj.prerelease}) while "{self.paths.name}" is release. Refusing to pin.'
                )

            editables[paths.name] = metadata
            editables[canonicalize_name(paths.name)] = metadata

        return editables

    def _pin_editable(self, dep: str) -> str:
        try:
            requirement = Requirement(dep)
        except InvalidRequirement:
            return dep

        if requirement.url:
            return dep

        metadata = self.editables.get(requirement.name)
        if metadata is None:
            metadata = self.editables.get(canonicalize_name(requirement.name))
        if metadata is None:
            return dep

        if requirement.specifier:
            operators = {specifier.operator for specifier in requirement.specifier}
            if operators != {"~="}:
                return dep

        extras = ""
        if requirement.extras:
            extras = f"[{','.join(sorted(requirement.extras))}]"

        marker = ""
        if requirement.marker:
            marker = f"; {requirement.marker}"

        pinned = f"{requirement.name}{extras}~={metadata.version}{marker}"
        logger.info(f'Pinning editable dependency "{dep}" -> "{pinned}".')
        return pinned

    def _process_deps(self, deps: str | list[str]) -> str | list[str]:

        if isinstance(deps, list):
            deps = [self._process_deps(dep) for dep in deps]
            deps = dedupe(deps)
            return deps

        dep = deps
        dep = self._pin_editable(dep)

        return dep

    def apply(self) -> Path | list[Path] | None:
        if not self.path.exists():
            logger.info(f'pyproject.toml not found: "{self.path}". Skipping.')
            return None

        self._original = self.path.read_bytes()
        data = self.path.read_toml()

        data = self._enrich_toml(data)
        if data is None:
            return None

        self.path.write_toml(data)
        if not self.lock_path:
            return self.path

        self._refresh_lock()
        return [self.path, self.lock_path]

    def rollback(self) -> None:
        if self._original is None:
            return

        self.path.write_bytes(self._original)
        if self.lock_path:
            self._refresh_lock()
        self._original = None

    def _refresh_lock(self) -> None:
        ex.uv.lock.run(cwd=self.path.parent)

    @property
    def _author(self) -> str:
        if self.paths.metadata.is_client:
            return f"{Constants.ORG_NAME_FRIENDLY} on behalf of {self.paths.metadata.org_friendly}"
        return Constants.ORG_NAME_FRIENDLY

    @property
    def _license_files(self) -> list[str]:
        files = []
        if self.paths.license.exists():
            files.append(self.paths.license.name)

        files += self.paths.metadata.license_files
        return files

    @property
    def _package_data(self) -> dict[str, list[str]]:
        return {
            self.paths.name: [
                Constants.FILENAME_PYPROJECT_PACKAGE,
                "**/assets/**",
            ]
        }

    @cached_property
    def _console_scripts(self) -> list[str]:
        if not self.paths.entrypoints.exists():
            paths_mods = []
        else:
            paths_mods = list(self.paths.entrypoints.iterdir())

        names_mods = [path.stem for path in paths_mods if path.is_file() and path.name != Constants.INIT_FILENAME]
        command_suffixes = [
            name_mod.replace(self.ENTRYPOINT_FUNCTION_SEP, self.ENTRYPOINT_COMMAND_SEP) for name_mod in names_mods
        ]
        commands = [f"{self.paths.name}-{command_suffix}" for command_suffix in command_suffixes]
        entrypoint_paths = [
            f"{self.paths.name}.{Constants.ENTRYPOINTS_DIR}.{name_mod}:{self.ENTRYPOINT_FUNC_NAME}"
            for name_mod in names_mods
        ]

        if self.paths.entrypoint.exists():
            commands.append(self.paths.name)
            path = f"{self.paths.name}.{self.paths.entrypoint.stem}:{self.ENTRYPOINT_FUNC_NAME}"
            entrypoint_paths.append(path)

        return [f"{command} = {entrypoint}" for command, entrypoint in zip(commands, entrypoint_paths)]

    @cached_property
    def _scripts(self) -> list[str]:
        paths = []
        if not self.paths.scripts.exists():
            return paths

        for path in self.paths.scripts.iterdir():
            if path.is_dir():
                continue
            path_rel = path.relative_to(self.paths.repo)
            paths.append(str(path_rel))
        return paths

    def _flatten_dependencies(self, dependencies: dict[str, list[str]]) -> tuple[list[str], dict[str, list[str]]]:
        def resolve_values(key: str) -> list[str]:
            values_resolved = []
            for value in dependencies[key]:
                if value == key or value not in dependencies:
                    values_resolved.append(str(value))
                else:
                    values_resolved += resolve_values(value)
            return values_resolved

        extras = {key: dedupe(resolve_values(key)) for key in dependencies}
        install = extras.pop("install", [])
        extras["all"] = dedupe(list(chain.from_iterable(extras.values())))
        return install, extras

    @cached_property
    def _prerelease_packages(self) -> dict[str, str]:
        return {name: "if-necessary" for name in sorted(self.paths.metadata.editables)}

    def _generate_editables(self, data: dict) -> None:
        """

        Rewrite editable dependency sources and pre-release pinning in the TOML data

        """
        editables = set(self.paths.metadata.editables)
        sources = data.get("tool", {}).get("uv", {}).get("sources", {})
        obsolete = [
            name
            for name, source in sources.items()
            if isinstance(source, dict) and source.get("editable") and name not in editables
        ]
        if self.versions.pre_current:
            uv = ensure_table(data, ("tool", "uv"))
            uv["prerelease"] = "if-necessary"
            uv["prerelease-package"] = self._prerelease_packages
        else:
            uv = data.get("tool", {}).get("uv", {})
            uv.pop("prerelease", None)
            uv.pop("prerelease-package", None)
        if not editables and not obsolete:
            return

        sources = ensure_table(data, ("tool", "uv", "sources"))
        config_settings = data.get("tool", {}).get("uv", {}).get("config-settings-package", {})
        for name in obsolete:
            del sources[name]
            settings = config_settings.get(name)
            if settings is None or settings.get("editable_mode") != "compat":
                continue
            del settings["editable_mode"]
            if not settings:
                del config_settings[name]

        for name in sorted(editables):
            sources[name] = {"path": f"../{name}", "editable": True}
            settings = ensure_table(data, ("tool", "uv", "config-settings-package", name))
            settings["editable_mode"] = "compat"

    def _enrich_toml(self, data: dict) -> None:
        """

        Apply release version, metadata, and dependency tables to the TOML data

        """
        version = str(self.version)
        logger.info(f'Applying release version "{version}" to "{self.path}"...')

        metadata = ensure_table(data, ("tool", "corio", "metadata"))
        metadata["version"] = version
        self._generate_editables(data)

        project = ensure_table(data, ("project",))
        project["name"] = self.paths.name
        project["version"] = version
        project["description"] = self.paths.metadata.description
        project["keywords"] = self.paths.metadata.keywords
        project["readme"] = self.paths.readme.name
        project["authors"] = [dict(name=self._author, email=self.AUTHOR_EMAIL)]
        project["license"] = self.paths.metadata.license
        license_files = self._license_files
        if license_files:
            project["license-files"] = license_files
        elif "license-files" in project:
            del project["license-files"]

        deps_corio = data.get("tool", {}).get("corio", {}).get("dependencies", None)
        if deps_corio is not None:
            install, extras = self._flatten_dependencies(deps_corio)
            project["dependencies"] = install
            project["optional-dependencies"] = extras
        else:
            logger.info(f'No dependencies section found in "{self.path}". Skipping dependency enrichment.')

        deps = project.get("dependencies")
        if deps is not None:
            project["dependencies"] = self._process_deps(deps)

        optionals = project.get("optional-dependencies")
        if optionals is not None:
            optionals = {
                key: self._process_deps(values)
                for key, values in optionals.items()
            }
            project["optional-dependencies"] = optionals

            if "dev" in optionals:
                dependency_groups = ensure_table(data, ("dependency-groups",))
                dependency_groups["dev"] = list(optionals["dev"])

        if self.project_urls is not None:
            project["urls"] = self.project_urls

        scripts = {}
        for entry in self._console_scripts:
            command, target = entry.split("=", maxsplit=1)
            scripts[command.strip()] = target.strip()
        project["scripts"] = scripts

        setuptools = ensure_table(data, ("tool", "setuptools"))
        setuptools["include-package-data"] = False
        package_find = ensure_table(data, ("tool", "setuptools", "packages", "find"))
        package_find["where"] = ["."]
        package_find["include"] = [f"{self.paths.name}*"]
        package_find["namespaces"] = False

        if "package-dir" in setuptools:
            del setuptools["package-dir"]

        package_data = ensure_table(setuptools, ("package-data",))
        package_data[self.paths.name] = self._package_data[self.paths.name]

        pytest = ensure_table(data, ("tool", "pytest", "ini_options"))
        pytest["asyncio_default_fixture_loop_scope"] = "function"

        if self._scripts:
            setuptools["script-files"] = self._scripts
        elif "script-files" in setuptools:
            del setuptools["script-files"]

        dependencies = project.get("optional-dependencies", {})
        project_dependencies = project.get("dependencies", [])
        gen_dev = GeneratorTestEnvsDev(
            paths=self.paths,
            optionals=dependencies,
            project_dependencies=project_dependencies,
        )
        gen_prod = GeneratorTestEnvsProd(
            paths=self.paths,
            optionals=dependencies,
            project_dependencies=project_dependencies,
        )

        tox = ensure_table(data, ("tool", "tox"))
        tox["requires"] = gen_prod.TOX_REQUIRES
        tox["env_list"] = list(gen_prod.envs)
        tox["env"] = gen_dev.envs | gen_prod.envs

        test_envs = ensure_table(data, ("tool", "corio", "test-envs"))
        test_envs["dev"] = list(gen_dev.envs)

        return data

class GeneratorTestEnvs:
    """

    Generates tox test environments for a project's test modules.

    """
    TEST_FILENAME_PREFIX = "test_"
    TEST_FILENAME_SUFFIX = ".py"
    TOX_REQUIRES = ["tox>=4.22", "tox-uv>=1"]

    def __init__(
        self,
        *,
        paths: PackagePaths,
        optionals: dict[str, list[str]],
        project_dependencies: list[str],
    ) -> None:
        """

        Bind the generator to project paths and dependency data

        """
        self.paths = paths
        self.optionals = optionals
        self.project_dependencies = project_dependencies

    @cached_property
    def _tests_modules(self) -> list[str]:
        modules = []
        for path in self.paths.path.iterdir():
            if path.is_dir():
                if path.name in {"tests", "__pycache__"}:
                    continue
                module = path.name
            else:
                if path.suffix != self.TEST_FILENAME_SUFFIX:
                    continue
                if path.stem.startswith("_"):
                    continue
                module = path.stem

            path_test = self.get_path_test(module)
            if not path_test.exists():
                continue
            modules.append(module)

        return dedupe(sorted(modules))

    @property
    def environment_type(self) -> str | None:
        return None

    @property
    def skip_install(self) -> bool:
        return False

    @property
    def deps_test(self) -> list[str]:
        """

        Return the sorted test dependencies

        """
        return sorted(self.optionals['test'])

    def get_deps(self, name: str) -> list[str]:
        """

        Return the dependencies for a test module, including test dependencies

        """
        deps = []
        keys = [key for key in self.optionals.keys() if key == name or key.startswith(f"{name}.")]
        for key in keys:
            deps += self.optionals[key]

        deps += self.deps_test

        deps = sorted(dedupe(deps))

        return deps

    def get_path_test(self, module: str) -> Path:
        return self.paths.tests / module

    def get_env_deps(self, deps: list[str]) -> list[str]:
        return deps

    def get_env(self, name: str, deps: list[str], path: Path, *, singleton: bool = False) -> dict[str, dict]:
        """

        Build a tox-style test environment definition for one module

        """
        path = path.relative_to(self.paths.repo)
        environment_type = self.environment_type
        if not environment_type:
            env_name = name
        elif singleton:
            env_name = environment_type
        else:
            env_name = f"{name}.{environment_type}"
        command = ex.python(
            -arg.m + "pytest",
            -arg.q,
        )
        test_paths = dict(replace="posargs", default=[path.as_posix()], extend=True)
        env = dict(
            description=f"Run {name} tests.",
            deps=self.get_env_deps(deps),
            commands=[[*command.tokens(), test_paths]],
        )
        if self.paths.metadata.editables:
            install_command = ex.uv.pip.install(
                *(--arg.refresh_package + name for name in sorted(self.paths.metadata.editables)),
                "{opts}",
                "{packages}",
            )
            env["install_command"] = install_command.tokens()
        if self.paths.metadata.test_pass_env:
            env["pass_env"] = self.paths.metadata.test_pass_env
        if self.skip_install:
            env["skip_install"] = True

        return {env_name: env}

    @cached_property
    def env(self) -> dict[str, dict]:
        """

        Return the singleton test environment for the project itself

        """
        name = self.paths.name
        path_tests = self.paths.tests
        return self.get_env(name, self.deps_test, path_tests, singleton=True)

    @cached_property
    def envs(self) -> dict[str, dict]:

        if not self.paths.tests.exists():
            return {}

        if not self.paths.metadata.test_envs:
            return self.env

        if not self._tests_modules:
            return {}

        envs = {}
        for module in self._tests_modules:
            path_test = self.get_path_test(module)
            envs |= self.get_env(module, self.get_deps(module), path_test)
        return envs


class GeneratorTestEnvsDev(GeneratorTestEnvs):
    """

    Test environments that install the project from local sources.

    """

    @property
    def environment_type(self) -> str:
        return "dev"

    @property
    def skip_install(self) -> bool:
        return True

    def get_env_deps(self, deps: list[str]) -> list[str]:
        deps = [*self.project_dependencies, *deps]
        editable_names = {
            canonicalize_name(name): name
            for name in self.paths.metadata.editables
        }
        extras: dict[str, set[str]] = {name: set() for name in editable_names.values()}
        index_deps = []
        for dep in deps:
            requirement = Requirement(dep)
            name = editable_names.get(canonicalize_name(requirement.name))
            if name is None or requirement.url:
                index_deps.append(dep)
                continue
            extras[name].update(requirement.extras)

        local_deps = []
        for name, package_extras in extras.items():
            extras_text = f"[{','.join(sorted(package_extras))}]" if package_extras else ""
            local_deps.append(f"-e ../{name}{extras_text}")

        return sorted(dedupe([*index_deps, *local_deps]))


class GeneratorTestEnvsProd(GeneratorTestEnvs):
    """

    Test environments that install the project from package indexes.

    """

    @property
    def environment_type(self) -> str:
        return "prod"
