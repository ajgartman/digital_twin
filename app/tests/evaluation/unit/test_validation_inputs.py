import pytest
from app.models.validation.exceptions import InvalidRunIdError
from app.services.validation_service import validate_run_func


@pytest.mark.parametrize("run_id", ["", "M2_abc", "M2", "M2_50_healthy_1_0_extra"])
def test_invalid_or_unexpected_run_ids(run_id):
    with pytest.raises(InvalidRunIdError):
        validate_run_func(run_id)
