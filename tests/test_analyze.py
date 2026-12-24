import json
from pathlib import Path
from unittest.mock import patch

from analyzer import analyze


def test_digest_retry_does_not_repeat_analysis_or_report_negative_counts(tmp_path, monkeypatch):
    day = "2026-01-01"
    mails = tmp_path / "feed" / day / "mails"
    mails.mkdir(parents=True)
    (mails / "0001.txt").write_text("No: 0001\nSubject: Example\n", encoding="utf8")
    monkeypatch.setattr(analyze, "FEED", str(tmp_path / "feed"))
    monkeypatch.setattr(analyze, "REPORTS", str(tmp_path / "reports"))
    result = {"0001": {"summary": "Example"}}
    with patch.object(analyze, "analyse_batch", return_value=result) as batch, patch.object(
        analyze, "digest", side_effect=[RuntimeError(), "", "Recovered"]
    ):
        assert analyze.process_day(day, False) == (1, 1)
        assert analyze.process_day(day, False) == (0, 1)
        assert analyze.process_day(day, False) == (0, 0)
        assert analyze.process_day(day, False) == (0, 0)
        assert batch.call_count == 1
    report = Path(analyze.REPORTS) / (day + ".json")
    before = report.read_bytes()
    assert json.loads(before)["digest"] == "Recovered"
    with patch.object(analyze, "analyse_batch", side_effect=RuntimeError()), patch.object(
        analyze, "digest"
    ) as digest:
        assert analyze.process_day(day, True) == (0, 1)
        digest.assert_not_called()
    assert report.read_bytes() == before


def test_no_backoff_after_last_attempt(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fixture")
    with patch.object(analyze.urllib.request, "urlopen", side_effect=TimeoutError()), patch.object(
        analyze.time, "sleep"
    ) as sleep:
        try:
            analyze.llm("system", "fixture", False)
        except RuntimeError:
            pass
        assert [call.args[0] for call in sleep.call_args_list] == [5, 10, 20]
