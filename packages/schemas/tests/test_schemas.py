from schemas import GasBreakdown, ReadinessPackage, SessionReport


def test_readiness_roundtrip_with_proof():
    pkg = ReadinessPackage(student_id=7, ready=1, proof={"pi_a": ["1", "2"], "public": ["1"]})
    assert ReadinessPackage.from_json(pkg.to_json()) == pkg


def test_readiness_without_proof():
    pkg = ReadinessPackage(student_id=3, ready=0)
    d = pkg.to_dict()
    assert d["proof"] is None
    assert ReadinessPackage.from_dict(d) == pkg


def test_gas_total():
    g = GasBreakdown(start_session=252411, submit_responses=339342, close_session=99064)
    assert g.total == 252411 + 339342 + 99064
    assert g.to_dict()["total"] == g.total


def test_session_report_roundtrip():
    report = SessionReport(
        session_id="0xabc",
        selected=[1, 2, 3],
        present=[1, 3],
        selection_precision=2 / 3,
        mean_prediction_error=0.12,
        fl_accuracy=0.81,
        zkp_success_rate=0.95,
        zkp_avg_verify_ms=4.2,
        wall_clock_ms=1300.0,
        gas=GasBreakdown(1, 2, 3),
        model_cid="QmModel",
        log_cid="QmLog",
    )
    back = SessionReport.from_json(report.to_json())
    assert back == report
    assert back.gas.total == 6


def test_report_dict_nests_gas():
    report = SessionReport(
        session_id="s", selected=[], present=[], selection_precision=0.0,
        mean_prediction_error=0.0, fl_accuracy=0.0, zkp_success_rate=0.0,
        zkp_avg_verify_ms=0.0, wall_clock_ms=0.0, gas=GasBreakdown(5, 0, 0),
        model_cid="", log_cid="",
    )
    d = report.to_dict()
    assert d["gas"]["start_session"] == 5 and d["gas"]["total"] == 5
