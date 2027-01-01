from functools import cached_property

from corio import env
from corio.constants import Constants
from corio.docker import DockerClient
from corio.infra.project import Project
from corio.inherit import Inherit
from corio.path import Path
from corio.logs import logger, sanitize


class Stack(Inherit[Project]):
    """

    Base for the single production container image of a project.

    """

    @cached_property
    def cls(self) -> type[Stack]:
        """

        Return the concrete stack class

        """
        return self.__class__

    @cached_property
    def client(self) -> DockerClient:
        """

        Return the container client configured for the project metadata

        """
        return DockerClient(
            client_call=[self.paths.metadata.container_cli],
            host=self.paths.metadata.container_host,
        )


class Production(Stack):
    """

    Build and optionally publish a production image from a wheel.

    """

    @cached_property
    def token(self) -> str:
        """

        Return the container index token

        """
        return env.get(Constants.CONTAINER_INDEX_PUBLIC_TOKEN_KEY)

    @cached_property
    def entrypoint(self) -> str:
        """

        Return the container entrypoint name

        """
        return self.name_dash

    @cached_property
    def path_containerfile(self) -> Path:
        """

        Return the shared production Containerfile path

        """
        from corio.paths import paths
        return paths.assets / "Containerfile"

    @cached_property
    def path_wheel(self) -> Path:
        """

        Return the single built wheel, failing if the count is not one

        """
        wheels = list(self.releaser.path.glob("*.whl"))
        if len(wheels) != 1:
            raise RuntimeError(
                f'Expected exactly one wheel in "{self.releaser.path}", found {len(wheels)}.'
            )
        return wheels[0]

    @cached_property
    def tags_public(self) -> list[str]:
        """

        Return the public index tags, including latest for stable releases

        """
        tags = [f"{Constants.ORG_NAME}/{self.name}:{self.tag}"]
        if not self.versions.pre_current:
            tags.append(f"{Constants.ORG_NAME}/{self.name}:latest")
        return tags

    @cached_property
    def tags_image(self) -> list[str]:
        """

        Return the local build tags, extending with public tags when configured

        """
        tags = [f"{self.name}:{self.tag}"]
        if self.paths.metadata.is_dockerhub:
            tags.extend(self.tags_public)
        return tags

    @cached_property
    def build_target(self) -> str:
        """

        Return the container build target host, or local

        """
        return self.paths.metadata.container_host or "local"

    @logger.instrument("Building production image for project {self.name} (container target: {self.build_target})...")
    def build(self) -> None:
        """

        Build the production image from the project wheel

        """
        build_args = {
            "WHEEL": self.path_wheel.name,
            "PACKAGE": self.paths.name,
            "ENTRYPOINT": self.entrypoint,
        }
        for line in self.client.build(
                file=str(self.path_containerfile),
                context_path=self.releaser.path,
                build_args=build_args,
                tags=self.tags_image,
                load=True,
                progress="plain",
                stream_logs=True,
        ):
            logger.info(sanitize(line))

    def push(self) -> None:
        """

        Push the public image tags to the container index

        """
        self.client.login(server="docker.io", username=Constants.ORG_NAME, password=self.token)
        for image_tag in self.tags_public:
            with logger.span(f'Pushing image "{image_tag}"'):
                for _, line_bytes in self.client.push(image_tag, stream_logs=True):
                    logger.info(sanitize(line_bytes.decode()))
