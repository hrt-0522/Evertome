import pytest
from support import FakeClock, book_registry

from textbook_creator.workflow.model import Registry


@pytest.fixture
def registry() -> Registry:
    return book_registry()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()
