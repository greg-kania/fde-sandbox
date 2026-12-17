import pytest

from validator import validate_row


def test_validate_row_accepts_valid_email_and_positive_amount():
    assert validate_row({"email": "person@example.com", "amount": "12.5"}) == (
        True,
        None,
    )


def test_validate_row_rejects_email_without_at_sign():
    is_valid, reason = validate_row({"email": "invalid-email", "amount": "12.5"})

    assert not is_valid
    assert reason == "email must contain '@'"


@pytest.mark.parametrize("amount", ["-1", "not-a-number"])
def test_validate_row_rejects_non_positive_or_non_numeric_amount(amount):
    is_valid, reason = validate_row(
        {"email": "person@example.com", "amount": amount}
    )

    assert not is_valid
    assert reason == "amount must be a number greater than 0"
