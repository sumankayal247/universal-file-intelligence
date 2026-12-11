import dataclasses
from pathlib import Path

import pytest

from ufi.domain.errors import UfiError
from ufi.domain.models import FileRecord, ScanJob, ScanStatus


def subclasses(cls):
    for child in cls.__subclasses__():
        yield child
        yield from subclasses(child)


def test_every_error_has_a_distinct_code():
    errors = list(subclasses(UfiError))
    codes = [error.code for error in errors]
    assert errors and all(codes) and len(set(codes)) == len(codes)
    assert str(errors[0]("broken")) == "broken"


@pytest.mark.parametrize(
    "value",
    [FileRecord(Path("a"), 1, 2), ScanJob(1, Path("a"), ScanStatus.PENDING)],
)
def test_models_are_frozen(value):
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(value, dataclasses.fields(value)[0].name, None)
