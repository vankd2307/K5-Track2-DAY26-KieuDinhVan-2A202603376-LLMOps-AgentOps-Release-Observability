"""Test riêng cho B1 — StickyRouter giữ nguyên cohort trong cả session."""

from lab.canary import StickyRouter

SESSIONS = [f"TCK-{i:04d}" for i in range(500)]


def test_cohort_is_sticky_when_percent_changes():
    """Tăng 5% -> 25% -> 50% không được đổi cohort của session đang mở.

    Nếu assign bốc thăm lại theo tỉ lệ hiện tại, các session stable có bucket trong [5, 50) sẽ nhảy sang
    canary khi tăng tỉ lệ -> test fail.
    """
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in SESSIONS}
    assert "canary" in first.values() and "stable" in first.values()
    for pct in (25, 50):
        r.set_percent(pct)
        assert {s: r.assign(s) for s in SESSIONS} == first


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(50)
    for s in SESSIONS:
        assert r.assign(s) == ("canary" if r.bucket(s) < 50 else "stable")


def test_abort_drains_canary_and_routes_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(25)
    old = SESSIONS[:200]
    cohorts = {s: r.assign(s) for s in old}
    expected_canary = sorted(s for s, c in cohorts.items() if c == "canary")
    assert expected_canary

    drained = r.abort()
    assert drained == expected_canary
    assert r.aborted and r.canary_percent == 0
    # Session cũ giữ cohort cũ (drain có kiểm soát), session mới luôn stable.
    assert all(r.assign(s) == cohorts[s] for s in old)
    assert all(r.assign(s) == "stable" for s in SESSIONS[200:])
    # Sau abort, set_percent lại cũng không mở canary cho session mới.
    r.set_percent(100)
    assert r.assign("TCK-new") == "stable"


def test_end_session_releases_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("S1") == "canary"
    r.end_session("S1")
    r.set_percent(0)
    assert r.assign("S1") == "stable"
