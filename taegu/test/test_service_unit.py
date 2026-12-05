"""가상 기사로 브리핑 저장소, 반복 예약과 완료 알림을 검증한다."""

import unittest
from datetime import datetime, timedelta, timezone
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from taegu.core.config import NewsCategory
from taegu.core.scheduler import BriefingScheduler
from taegu.core.storage import BriefingStore
from taegu.schemas.news import News
from taegu.test.test_filter import sample_news

KST = ZoneInfo("Asia/Seoul")
LOGGER = "taegu.core.scheduler"
SLOT = datetime(2027, 1, 31, 9, 30, tzinfo=KST)


class BriefingStoreTests(unittest.TestCase):
    def test_saves_and_lists_records_by_schedule(self) -> None:
        store = BriefingStore()
        article = sample_news("briefing")
        later = SLOT + timedelta(days=1)
        store.save(SLOT, [article])
        store.save(later, [])
        self.assertEqual(store.list_briefings(), [
            {"scheduled_at": later, "articles": [], "is_read": False},
            {"scheduled_at": SLOT, "articles": [article], "is_read": False},
        ])

    def test_reads_one_notification_using_equivalent_utc_slot(self) -> None:
        store = BriefingStore()
        later = SLOT + timedelta(days=1)
        store.save(SLOT, [])
        store.save(later, [])
        self.assertEqual(store.unread_count(), 2)
        self.assertTrue(store.mark_read(SLOT.astimezone(timezone.utc)))
        self.assertTrue(store.mark_read(SLOT))
        self.assertFalse(store.mark_read(SLOT - timedelta(days=1)))
        store.save(SLOT.astimezone(timezone.utc), [])
        self.assertEqual(store.unread_count(), 1)
        self.assertEqual(
            [record["scheduled_at"] for record in store.list_unread()], [later]
        )
        self.assertTrue(store.list_briefings()[1]["is_read"])

    def test_returns_copies_of_saved_articles_and_read_state(self) -> None:
        store = BriefingStore()
        article = sample_news("briefing", title="가상 브리핑")
        batch = [article]
        store.save(SLOT, batch)
        article.title = "입력에서 수정"
        batch.clear()

        record = store.list_unread()[0]
        record["articles"][0].title = "조회 결과에서 수정"
        record["is_read"] = True
        record["articles"].clear()

        saved = store.list_unread()[0]
        self.assertEqual(saved["articles"][0].title, "가상 브리핑")
        self.assertIs(saved["is_read"], False)


class BriefingSchedulerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = SLOT - timedelta(days=1)
        clock = patch(f"{LOGGER}._now", side_effect=lambda: self.now)
        self.enterContext(clock)
        scheduler = self.enterContext(patch(f"{LOGGER}.BackgroundScheduler"))
        self.engine = scheduler.return_value
        self.engine.running = False
        self.engine.start.side_effect = self.start_engine
        self.engine.add_job.return_value.id = "briefing-job"
        self.store = BriefingStore()
        self.runner = Mock(return_value=[sample_news("briefing")])
        self.service = BriefingScheduler(self.store, self.runner)
        self.addCleanup(self.service.shutdown)

    def start_engine(self) -> None:
        self.engine.running = True

    def fire_next(self) -> None:
        job = self.engine.add_job.call_args
        self.now = job.kwargs["run_date"]
        job.args[0](*job.kwargs["args"])

    def assert_window(self, start_at: datetime, end_at: datetime) -> None:
        self.runner.assert_called_once_with(
            [NewsCategory.TECHNOLOGY],
            start_at.astimezone(timezone.utc),
            end_at.astimezone(timezone.utc),
        )
        _, actual_start, actual_end = self.runner.call_args.args
        self.assertIs(actual_start.tzinfo, timezone.utc)
        self.assertIs(actual_end.tzinfo, timezone.utc)

    def test_first_and_next_boundaries_for_fixed_periods(self) -> None:
        self.service.start()
        for frequency, days in (("daily", 1), ("weekly", 7), ("biweekly", 14)):
            with self.subTest(frequency=frequency):
                self.now = SLOT - timedelta(days=1)
                self.runner.reset_mock()
                self.service.schedule(
                    ["technology"], SLOT.replace(tzinfo=None), frequency
                )
                self.assertEqual(self.service.get_next_run_time(), SLOT)
                self.fire_next()
                self.assert_window(SLOT - timedelta(days=days), SLOT)
                next_slot = SLOT + timedelta(days=days)
                self.assertEqual(self.service.get_next_run_time(), next_slot)

    def test_monthly_anchor_survives_february_and_leap_years(self) -> None:
        self.service.start()
        for year, last_feb_day in ((2027, 28), (2028, 29)):
            with self.subTest(year=year):
                jan = SLOT.replace(year=year)
                feb = jan.replace(month=2, day=last_feb_day)
                mar = jan.replace(month=3)
                dec = jan.replace(year=year - 1, month=12)
                apr = jan.replace(month=4, day=30)
                self.now = jan - timedelta(days=1)
                self.service.schedule(["technology"], jan, "monthly")
                for previous, current, following in (
                    (dec, jan, feb), (jan, feb, mar), (feb, mar, apr),
                ):
                    self.runner.reset_mock()
                    self.assertEqual(self.service.get_next_run_time(), current)
                    self.fire_next()
                    self.assert_window(previous, current)
                    next_slot = self.service.get_next_run_time()
                    self.assertEqual(next_slot, following)

    def test_starts_replaces_and_cancels_the_scheduled_job(self) -> None:
        self.service.schedule(["technology"], SLOT, "daily")
        self.engine.start.assert_not_called()
        self.engine.add_job.assert_not_called()
        self.service.start()
        self.service.start()
        self.engine.start.assert_called_once()
        job = self.engine.add_job.call_args
        self.assertEqual(job.kwargs["trigger"], "date")
        self.assertEqual(job.kwargs["run_date"], SLOT)

        new_slot = SLOT + timedelta(hours=2)
        self.service.schedule(
            [NewsCategory.SPORTS], new_slot.astimezone(timezone.utc), "weekly"
        )
        self.engine.remove_job.assert_called_once_with("briefing-job")
        self.assertEqual(self.service.get_next_run_time(), new_slot)
        job.args[0](*job.kwargs["args"])
        self.runner.assert_not_called()

        self.service.cancel()
        self.assertIsNone(self.service.get_next_run_time())
        self.assertEqual(self.engine.remove_job.call_count, 2)
        self.service.shutdown()
        self.service.shutdown()
        self.engine.shutdown.assert_called_once_with(wait=True)

    def test_invalid_settings_leave_current_schedule_untouched(self) -> None:
        self.service.start()
        self.service.schedule(["technology"], SLOT, "daily")
        for categories, first_at, frequency in (
            ([], SLOT, "daily"), (["health"], SLOT, "weekly"),
            (["world"], self.now, "daily"), (["world"], SLOT, "yearly"),
        ):
            with (
                self.subTest(frequency=frequency),
                self.assertRaises(ValueError),
            ):
                self.service.schedule(categories, first_at, frequency)
        self.assertEqual(self.service.get_next_run_time(), SLOT)
        self.engine.remove_job.assert_not_called()

    def test_serializes_execution_and_defers_replacement(self) -> None:
        entered, release = Event(), Event()

        def long_briefing(*args: object) -> list[News]:
            entered.set()
            if not release.wait(5):
                raise RuntimeError("테스트 스레드 대기 초과")
            return []

        self.runner.side_effect = long_briefing
        self.service.start()
        self.service.schedule(["technology"], SLOT, "daily")
        old_job = self.engine.add_job.call_args
        worker = Thread(target=self.fire_next)
        worker.start()
        try:
            self.assertTrue(entered.wait(3))
            old_job.args[0](*old_job.kwargs["args"])
            replacement = SLOT + timedelta(seconds=2)
            self.service.schedule(["sports"], replacement, "weekly")
            self.assertEqual(self.service.get_next_run_time(), replacement)
            self.engine.add_job.assert_called_once()
            self.runner.assert_called_once()
            self.now = replacement + timedelta(seconds=1)
        finally:
            release.set()
            worker.join(5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(self.engine.add_job.call_count, 2)
        self.assertEqual(
            self.service.get_next_run_time(), replacement + timedelta(days=7)
        )
        self.assertEqual(self.store.unread_count(), 1)
        self.assertEqual(self.store.list_unread()[0]["articles"], [])

    def test_cancel_during_execution_does_not_restore_schedule(self) -> None:
        def cancel_after_start(*args: object) -> list[News]:
            self.service.cancel()
            return []

        self.runner.side_effect = cancel_after_start
        self.service.start()
        self.service.schedule(["technology"], SLOT, "daily")
        self.fire_next()

        self.assertIsNone(self.service.get_next_run_time())
        self.engine.add_job.assert_called_once()
        self.assertEqual(self.store.unread_count(), 1)

    def test_failure_skips_notification_and_keeps_next_run(self) -> None:
        self.runner.side_effect = RuntimeError("가상 원본 오류")
        self.service.start()
        self.service.schedule(["technology"], SLOT, "daily")
        with self.assertLogs(LOGGER, "ERROR") as captured:
            self.fire_next()
        self.assertIn("브리핑 실행 실패", captured.output[0])
        self.assertNotIn("가상 원본 오류", captured.output[0])
        self.assertEqual(self.store.list_briefings(), [])
        self.assertEqual(self.store.unread_count(), 0)
        next_slot = SLOT + timedelta(days=1)
        self.assertEqual(self.service.get_next_run_time(), next_slot)
        self.assertEqual(self.engine.add_job.call_count, 2)


class RealSchedulerTests(unittest.TestCase):
    def test_runs_one_mock_briefing_with_real_scheduler(self) -> None:
        store = BriefingStore()
        articles = [sample_news("scheduled", title="가상 자동 브리핑")]
        runner = Mock(return_value=articles)
        service = BriefingScheduler(store, runner)
        self.addCleanup(service.shutdown)
        service.start()
        started = monotonic()
        slot = datetime.now(KST) + timedelta(seconds=2)
        service.schedule(["technology"], slot, "daily")

        deadline = started + 8
        while not store.unread_count() and monotonic() < deadline:
            sleep(0.02)

        elapsed = monotonic() - started
        self.assertEqual(store.list_unread(), [
            {"scheduled_at": slot, "articles": articles, "is_read": False}
        ])
        runner.assert_called_once_with(
            [NewsCategory.TECHNOLOGY],
            (slot - timedelta(days=1)).astimezone(timezone.utc),
            slot.astimezone(timezone.utc),
        )
        self.assertEqual(service.get_next_run_time(), slot + timedelta(days=1))
        self.assertEqual(store.unread_count(), 1)
        self.assertTrue(store.mark_read(slot))
        self.assertEqual(store.unread_count(), 0)
        service.shutdown()
        self.assertIsNone(service.get_next_run_time())
        print(f"자동 브리핑 {elapsed:.3f}초, 기사 1건, 읽지 않은 알림 1 → 0")


if __name__ == "__main__":
    unittest.main()
