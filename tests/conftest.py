import pytest


@pytest.fixture(scope="session")
def dev1():
    from mapb.lab.run import run_world

    return run_world("dev", 1)
