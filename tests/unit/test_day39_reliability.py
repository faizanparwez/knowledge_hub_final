"""Run with: python -m pytest tests/unit/test_day39_reliability.py -v"""
import pytest
from knowledgehub.reliability import retry_transient, is_transient


def test_timeout_then_success():
    calls = []
    def operation():
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError('temporary')
        return 'ok'
    assert retry_transient(operation, sleep=lambda _: None) == 'ok'
    assert len(calls) == 2


def test_timeout_exhausted():
    calls = []
    def operation():
        calls.append(1)
        raise TimeoutError('temporary')
    with pytest.raises(TimeoutError):
        retry_transient(operation, sleep=lambda _: None)
    assert len(calls) == 3


def test_invalid_input_not_retried():
    calls = []
    def operation():
        calls.append(1)
        raise ValueError('invalid claim ID')
    with pytest.raises(ValueError):
        retry_transient(operation, sleep=lambda _: None)
    assert len(calls) == 1


def test_permission_not_retried():
    assert not is_transient(PermissionError('denied'))
