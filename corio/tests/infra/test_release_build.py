import pygit2 as vcs
import pytest
from python_on_whales.exceptions import DockerException as ContainerError

from corio import Path
from corio.infra.releaser import Builder, Releaser, ReleaseContainer
from corio.infra.stack import Production
from corio.tests.release_fixture import ReleaseRepoFixture


@pytest.mark.parametrize("failure", ["package", "container", "timeout"])
def test_build_failure_preserves_git_and_reuses_version(tmp_path, monkeypatch, failure):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False)
    project = case.project
    project.paths.metadata.is_dockerhub = True
    local = project.repo
    remote = vcs.Repository(str(case.path_remote))
    local.fetch()
    unrelated = case.path_repo / "notes"
    unrelated.write_text("keep")
    index = local.index
    index.add("notes")
    index.write()
    original_index = (case.path_repo / ".git/index").read_bytes()
    refs = [{r: repo.references[r].target for r in repo.references} for repo in (local, remote)]
    before = (case.path_repo / "pyproject.toml").read_bytes()
    draft = case.path_repo / "docs/changelog/changelog.md"
    original = draft.read_bytes()
    attempts = []

    def package(self):
        if failure == "package":
            raise RuntimeError("invalid distribution")

    def build(self):
        attempts.append(self.tag)
        if failure == "container":
            raise ContainerError(["build"], 1, stderr=b"invalid build context")
        if failure == "timeout":
            raise ContainerError(["build"], 1, stderr=b"No solution found when resolving `--with` dependencies")

    monkeypatch.setattr(Releaser, "package", package)
    monkeypatch.setattr(Production, "build", build)
    monkeypatch.setattr(Builder, "RESOLUTION_RETRY_TIMEOUT", 0 if failure == "timeout" else 60)
    monkeypatch.setattr("corio.infra.releaser.time.sleep", lambda delay: pytest.fail("unexpected retry"))
    with pytest.raises(RuntimeError if failure == "package" else ContainerError):
        project.releaser.run(release=False)
    assert before == (case.path_repo / "pyproject.toml").read_bytes()
    assert project.tag == "v8.3.1"
    assert draft.read_bytes() == original
    assert (case.path_repo / "ha/addon/config.yaml").read_yaml()["version"] == "8.3.1"
    assert refs == [{r: repo.references[r].target for r in repo.references} for repo in (local, remote)]
    assert original_index == (case.path_repo / ".git/index").read_bytes()
    assert unrelated.read_text() == "keep"
    assert len(attempts) == int(failure != "package")

    failure = "success"
    project.releaser.run(release=False)
    assert attempts[-1] == "v8.3.2"
    assert remote.revparse_single("v8.3.2^{commit}").id == remote.head.target


def test_container_retry_builds_distributions_once(tmp_path, monkeypatch):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False)
    project = case.project
    project.paths.metadata.is_dockerhub = True
    events = []

    def build(self):
        events.append("build")
        if events.count("build") == 1:
            raise ContainerError(["build"], 1, stderr=b"No solution found when resolving `--with` dependencies")

    monkeypatch.setattr(Releaser, "package", lambda self: events.append("package"))
    monkeypatch.setattr(Production, "build", build)
    monkeypatch.setattr(Production, "push", lambda self: pytest.fail("unexpected publication"))
    monkeypatch.setattr("corio.infra.releaser.time.sleep", events.append)
    project.releaser.run(release=False)
    assert events == ["package", "build", 10, "build"]
    assert isinstance(project.releaser.releases[0], ReleaseContainer)


def test_publish_container_after_git_push(tmp_path, monkeypatch):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False)
    project = case.project
    project.paths.metadata.is_dockerhub = True
    releaser = project.releaser
    remote = vcs.Repository(str(case.path_remote))
    events = []

    def build(self):
        assert str(remote.head.target) == case.main_head
        assert "refs/tags/v8.3.2" not in project.repo.references
        events.append("build")

    def push(self):
        assert remote.revparse_single("v8.3.2^{commit}").id == remote.head.target
        events.append("push")

    releaser.releases = [target for target in releaser.releases if isinstance(target, ReleaseContainer)]
    monkeypatch.setenv(ReleaseContainer.TOKEN_KEY, "synthetic")
    monkeypatch.setattr("corio.infra.release_link.ReleaseLinkProject.prepare", lambda self: None)
    monkeypatch.setattr(Releaser, "package", lambda self: events.append("package"))
    monkeypatch.setattr(Production, "build", build)
    monkeypatch.setattr(Production, "push", push)
    releaser.run()
    assert events == ["package", "build", "push"]
