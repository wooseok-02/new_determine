"""브리핑 결과와 읽음 상태를 프로세스 메모리에 보관한다."""

from datetime import datetime
from threading import Lock

from taegu.recommendation.collector import _as_utc
from taegu.schemas.news import News

BriefingRecord = dict[str, datetime | list[News] | bool]


class BriefingStore:
    """예약 시각으로 브리핑을 식별하는 스레드 안전 저장소."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._records: dict[datetime, tuple[datetime, list[News], bool]] = {}

    def save(self, scheduled_at: datetime, articles: list[News]) -> None:
        """새 브리핑을 읽지 않은 상태로 저장한다."""
        key = _as_utc(scheduled_at, "scheduled_at")
        with self._lock:
            if key not in self._records:
                saved = [news.model_copy() for news in articles]
                self._records[key] = (scheduled_at, saved, False)

    def list_briefings(self) -> list[BriefingRecord]:
        """전체 브리핑을 최신 예약 시각부터 반환한다."""
        return self._list_records(unread_only=False)

    def list_unread(self) -> list[BriefingRecord]:
        """아직 읽지 않은 브리핑을 최신 예약 시각부터 반환한다."""
        return self._list_records(unread_only=True)

    def _list_records(self, unread_only: bool) -> list[BriefingRecord]:
        with self._lock:
            records = []
            for key in sorted(self._records, reverse=True):
                scheduled_at, articles, is_read = self._records[key]
                if not unread_only or not is_read:
                    records.append({
                        "scheduled_at": scheduled_at,
                        "articles": [news.model_copy() for news in articles],
                        "is_read": is_read,
                    })
            return records

    def unread_count(self) -> int:
        """읽지 않은 브리핑 개수를 반환한다."""
        with self._lock:
            return sum(not is_read for _, _, is_read in self._records.values())

    def mark_read(self, scheduled_at: datetime) -> bool:
        """해당 예약의 읽음 상태를 갱신하고 기록 존재 여부를 반환한다."""
        key = _as_utc(scheduled_at, "scheduled_at")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return False
            reserved_at, articles, _ = record
            self._records[key] = (reserved_at, articles, True)
            return True
