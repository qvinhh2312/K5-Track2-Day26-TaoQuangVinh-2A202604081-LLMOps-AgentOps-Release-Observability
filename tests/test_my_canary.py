"""Test riêng cho canary sticky (B1)."""

from lab.canary import StickyRouter

SESSIONS = [f"ticket-{i}" for i in range(200)]


def test_cohort_khong_doi_khi_tang_ti_le():
    """Session mở ở 5% giữ nguyên bundle khi tăng lên 25% rồi 50% (fail nếu assign bốc thăm lại mỗi lượt)."""
    router = StickyRouter()
    router.set_percent(5)
    first = {s: router.assign(s) for s in SESSIONS}
    for percent in (25, 50):
        router.set_percent(percent)
        assert {s: router.assign(s) for s in SESSIONS} == first
    # Để test có ý nghĩa: phải tồn tại session mà nếu tính lại ở 50% thì sẽ đổi cohort.
    assert any(first[s] == "stable" and router.bucket(s) < 50 for s in SESSIONS)


def test_abort_drain_dung_session_canary():
    router = StickyRouter()
    router.set_percent(50)
    cohorts = {s: router.assign(s) for s in SESSIONS}
    expected = sorted(s for s, c in cohorts.items() if c == "canary")

    assert router.abort() == expected
    assert router.canary_percent == 0
    # Session mới đi stable, kể cả khi có người đặt lại tỉ lệ sau abort.
    router.set_percent(100)
    assert router.assign("ticket-moi") == "stable"
    # Session canary đang mở giữ cohort cũ để drain.
    assert router.assign(expected[0]) == "canary"


def test_dong_ticket_thi_duoc_gan_lai():
    router = StickyRouter()
    router.set_percent(100)
    assert router.assign("t1") == "canary"
    router.abort()
    router.end_session("t1")
    assert router.assign("t1") == "stable"
