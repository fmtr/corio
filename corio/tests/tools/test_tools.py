from corio import tools


def test_identity():
    obj = {"a": 1}
    assert tools.identity(obj) is obj
