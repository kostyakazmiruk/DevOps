from load import stats


def test_percentiles_include_http_errors_but_exclude_timeouts():
    rows = [dict(ms=i, status=201 if i <= 90 else 503) for i in range(1, 101)]
    rows.append(dict(ms=3000, status=None))
    result = stats(rows)
    assert (result["p95"], result["p99"]) == (95, 99)
    assert result["error_pct"] == 1100 / 101
    assert result["sli"] == 9000 / 101


def test_no_responses():
    result = stats([dict(ms=3000, status=None)])
    assert result["p95"] is None and result["p99"] is None
    assert result["error_pct"] == 100 and result["sli"] == 0
