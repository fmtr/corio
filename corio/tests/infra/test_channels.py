from random import Random

import pygit2 as vcs
import pytest

from corio import Path
from corio.infra.project import Project
from corio.tests.release_fixture import ReleaseRepoFixture


@pytest.mark.parametrize("seed", range(16))
def test_channel_sequence(tmp_path, seed):
    rng = Random(seed)
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False, with_addon=False)
    remote = vcs.Repository(str(case.path_remote))
    local = case.project.repo
    stable = local.revparse_single("v8.3.1^{commit}").id
    local.create_branch("scratch", local.head.peel(vcs.Commit))
    for step in range(32):
        pre = bool(rng.getrandbits(1))
        for checkout in (local, remote):
            for branch in ("stable", "release", "pre"):
                ref = f"refs/heads/{branch}"
                if rng.randrange(4) == 0 and ref in checkout.references:
                    checkout.references.delete(ref)
        parent = local.head.target
        project = Project(path=case.path_repo, pre=pre)
        project.releaser.run(release=False)
        current = local.head.peel(vcs.Commit)
        assert current.parent_ids == [parent], (seed, step)
        if not pre:
            stable = current.id
        for checkout in (local, remote):
            assert checkout.revparse_single(project.tag).peel(vcs.Commit).id == current.id
            for branch in ("main", "pre", "stable", "release"):
                expected = current.id if branch in ("main", "pre") else stable
                assert checkout.references[f"refs/heads/{branch}"].target == expected, (seed, step, branch)
        assert "refs/heads/scratch" not in remote.references
        assert not local.status()


@pytest.mark.parametrize("branch", ["pre", "stable", "release", "main"])
@pytest.mark.parametrize("remote_only", [True, False])
def test_divergence_does_not_move_any_refs(tmp_path, branch, remote_only):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False, tag_current=False)
    local = case.project.repo
    remote = vcs.Repository(str(case.path_remote))
    checkout = remote if remote_only else local
    signature = local.default_signature
    tree = local.head.peel(vcs.Commit).tree_id
    ref = f"refs/heads/{branch}"
    other = checkout.create_commit(None, signature, signature, "Independent root", tree, [])
    checkout.create_reference(ref, other, force=True)
    local.fetch()
    before = [{r: repo.references[r].target for r in repo.references} for repo in (local, remote)]
    with pytest.raises(RuntimeError):
        case.project.releaser.commit()
    assert before == [{r: repo.references[r].target for r in repo.references} for repo in (local, remote)]


@pytest.mark.parametrize("pre", [False, True])
def test_first_release_after_root(tmp_path, pre):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False, with_addon=False, pre=pre,
                                     current_version="1.0.0-alpha.0" if pre else "1.0.0")
    local = case.project.repo
    remote = vcs.Repository(str(case.path_remote))
    parent = local.head.peel(vcs.Commit)
    signature = local.default_signature
    root = local.create_commit(None, signature, signature, "Initial", parent.tree_id, [])
    for checkout in (local, remote):
        for ref in list(checkout.references):
            if ref.startswith(("refs/tags/", "refs/remotes/")) or ref == "refs/heads/release":
                checkout.references.delete(ref)
    remote.references.delete("refs/heads/main")
    local.references["refs/heads/main"].set_target(root)
    case.project.releaser.run(release=False)
    tip = remote.references["refs/heads/main"].peel(vcs.Commit)
    assert tip.parent_ids == [root]
    assert remote.references["refs/heads/pre"].target == tip.id
    for name in ("stable", "release"):
        ref = f"refs/heads/{name}"
        if pre:
            assert ref not in remote.references
        else:
            assert remote.references[ref].target == tip.id


def test_unrelated_stable_tag_is_rejected(tmp_path):
    case = ReleaseRepoFixture.create(Path(tmp_path), with_tests=False, current_version="9.0.0-alpha.1", tag_current=False)
    local = case.project.repo
    parent = local.head.peel(vcs.Commit)
    signature = local.default_signature
    other = local.create_commit(None, signature, signature, "Independent root", parent.tree_id, [])
    local.create_reference("refs/tags/v8.9.0", other)
    with pytest.raises(RuntimeError):
        case.project.releaser.commit()
    assert local.head.target == parent.id
    assert "refs/heads/pre" not in local.references
    assert "refs/tags/v9.0.0-alpha.1" not in local.references
