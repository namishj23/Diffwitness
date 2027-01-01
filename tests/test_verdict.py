import pytest

from sandbox.results import Status
from verdict import Verdict, decide

LETTERS = {
    "P": Status.PASS,
    "F": Status.FAIL,
    "E": Status.ERROR,
    "T": Status.TIMEOUT,
}


def runs(text: str) -> list[Status]:
    return [LETTERS[letter] for letter in text]


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        pytest.param("PPP", "FFF", Verdict.CHANGED, id="passes-then-fails"),
        pytest.param("PPP", "PPP", Verdict.SAME, id="passes-on-both"),
        pytest.param("PFP", "FFF", Verdict.FLAKY, id="old-runs-disagree"),
        pytest.param("PPP", "PFP", Verdict.FLAKY, id="new-runs-disagree"),
        pytest.param("PPE", "FFF", Verdict.INVALID, id="error-on-old"),
        pytest.param("PPP", "EEE", Verdict.INVALID, id="errors-on-new"),
        pytest.param("TPP", "FFF", Verdict.INVALID, id="timeout-on-old"),
        pytest.param("PPP", "PPT", Verdict.INVALID, id="timeout-on-new"),
        pytest.param("PFE", "FFF", Verdict.INVALID, id="error-beats-flaky"),
        pytest.param("PP", "FFF", Verdict.INVALID, id="too-few-old-runs"),
        pytest.param("PPP", "FFFF", Verdict.INVALID, id="too-many-new-runs"),
        pytest.param("", "", Verdict.INVALID, id="no-runs"),
        pytest.param("FFF", "PPP", Verdict.INVALID, id="fails-then-passes"),
        pytest.param("FFF", "FFF", Verdict.INVALID, id="fails-on-both"),
    ],
)
def test_decide(old: str, new: str, expected: Verdict) -> None:
    assert decide(runs(old), runs(new)) is expected
