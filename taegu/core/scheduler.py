"""단일 브리핑 예약을 Asia/Seoul 기준으로 반복 실행한다."""

import logging
from calendar import monthrange
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from threading import Lock
from zoneinfo import ZoneInfo

from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.background import BackgroundScheduler

from taegu.core.config import NewsCategory
from taegu.core.storage import BriefingStore
from taegu.recommendation.collector import _as_utc
from taegu.recommendation.embedding import NewsEmbeddingError
from taegu.schemas.news import News, _parse_category

_SEOUL = ZoneInfo("Asia/Seoul")
_PERIOD_DAYS = {"daily": 1, "weekly": 7, "biweekly": 14}
logger = logging.getLogger(__name__)

BriefingRunner = Callable[
    [list[str | NewsCategory], datetime, datetime], list[News]
]


def _now() -> datetime:
    return datetime.now(_SEOUL)


def _shift_period(
    at: datetime, frequency: str, anchor_day: int, direction: int
) -> datetime:
    if frequency != "monthly":
        return at + timedelta(days=_PERIOD_DAYS[frequency] * direction)

    month_index = at.year * 12 + at.month - 1 + direction
    year, month_offset = divmod(month_index, 12)
    month = month_offset + 1
    day = min(anchor_day, monthrange(year, month)[1])
    return at.replace(year=year, month=month, day=day)


class BriefingScheduler:
    """예약마다 KST 경계를 계산해 UTC 구간으로 추천 함수를 호출한다."""

    def __init__(self, store: BriefingStore, runner: BriefingRunner) -> None:
        self._store = store
        self._runner = runner
        self._scheduler = BackgroundScheduler(timezone=_SEOUL)
        self._lock = Lock()
        self._settings: tuple[
            tuple[str | NewsCategory, ...], int, str
        ] | None = None
        self._next_at: datetime | None = None
        self._job_id: str | None = None
        self._revision = 0
        self._running = False
        self._closed = False

    def start(self) -> None:
        """백그라운드 스케줄러를 시작한다."""
        with self._lock:
            if self._closed:
                raise RuntimeError("종료된 브리핑 스케줄러입니다.")
            if not self._scheduler.running:
                self._scheduler.start()
                self._register_next()

    def schedule(
        self,
        categories: list[str | NewsCategory],
        first_at: datetime,
        frequency: str,
    ) -> None:
        """미래 시각에 반복 예약을 등록하거나 기존 예약을 교체한다."""
        if not isinstance(categories, list) or not categories:
            raise ValueError("뉴스 카테고리를 하나 이상 선택해야 합니다.")
        selected = tuple(_parse_category(value) for value in categories)
        if not isinstance(frequency, str) or (
            frequency != "monthly" and frequency not in _PERIOD_DAYS
        ):
            raise ValueError("지원하지 않는 브리핑 반복 주기입니다.")
        if not isinstance(first_at, datetime):
            raise ValueError("first_at은 datetime 객체여야 합니다.")
        if first_at.tzinfo is None:
            first_at = first_at.replace(tzinfo=_SEOUL)
        else:
            first_at = _as_utc(first_at, "first_at").astimezone(_SEOUL)

        with self._lock:
            if self._closed:
                raise RuntimeError("종료된 브리핑 스케줄러입니다.")
            if first_at <= _now():
                raise ValueError("최초 브리핑 시각은 미래여야 합니다.")
            self._clear_schedule()
            self._settings = (selected, first_at.day, frequency)
            self._next_at = first_at
            self._register_next()

    def get_next_run_time(self) -> datetime | None:
        """다음 브리핑 예약 시각을 KST로 반환한다."""
        with self._lock:
            return self._next_at

    def cancel(self) -> None:
        """앞으로 실행될 브리핑 예약을 취소한다."""
        with self._lock:
            self._clear_schedule()

    def shutdown(self) -> None:
        """예약을 정리하고 실행 중인 브리핑이 끝난 뒤 종료한다."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._clear_schedule()
            started = self._scheduler.running

        # 실행 중인 작업도 상태 잠금을 사용하므로 잠금 밖에서 기다린다.
        if started:
            self._scheduler.shutdown(wait=True)

    def _clear_schedule(self) -> None:
        self._revision += 1
        self._settings = None
        self._next_at = None
        if self._job_id is not None:
            try:
                self._scheduler.remove_job(self._job_id)
            except JobLookupError:
                # DateTrigger 작업은 이미 실행 대기열로 넘어갔을 수 있다.
                pass
            self._job_id = None

    def _register_next(self) -> None:
        if (
            self._settings is None or self._next_at is None or self._running
            or not self._scheduler.running
        ):
            return

        _, anchor_day, frequency = self._settings
        now = _now()
        scheduled_at = self._next_at
        while scheduled_at <= now:
            scheduled_at = _shift_period(
                scheduled_at, frequency, anchor_day, 1
            )
        self._next_at = scheduled_at
        job = self._scheduler.add_job(
            self._run,
            trigger="date",
            run_date=scheduled_at,
            args=(self._revision, scheduled_at),
            misfire_grace_time=None,
        )
        self._job_id = job.id

    def _run(self, revision: int, scheduled_at: datetime) -> None:
        with self._lock:
            if (
                self._settings is None or revision != self._revision
                or scheduled_at != self._next_at or self._running
            ):
                return
            categories, anchor_day, frequency = self._settings
            previous_at = _shift_period(
                scheduled_at, frequency, anchor_day, -1
            )
            self._next_at = _shift_period(
                scheduled_at, frequency, anchor_day, 1
            )
            self._job_id = None
            self._running = True

        try:
            articles = self._runner(
                list(categories),
                previous_at.astimezone(timezone.utc),
                scheduled_at.astimezone(timezone.utc),
            )
            self._store.save(scheduled_at, articles)
        except NewsEmbeddingError as error:
            # 임베딩 모듈이 원본 요청과 응답을 제외해 만든 메시지만 기록한다.
            logger.error(
                "브리핑 실행 실패 (%s, %s): %s",
                scheduled_at.isoformat(), type(error).__name__, error,
            )
        except Exception as error:
            logger.error(
                "브리핑 실행 실패 (%s, %s)",
                scheduled_at.isoformat(), type(error).__name__,
            )
        finally:
            with self._lock:
                self._running = False
                self._register_next()
