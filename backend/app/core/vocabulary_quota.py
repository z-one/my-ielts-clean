from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import update
from app.models.vocabulary_quota import VocabularyDailyQuota

LIMIT = 10


def quota_day():
    return datetime.now(timezone(timedelta(hours=8))).date()


def consume_quota(db, user_id):
    day = quota_day()
    # Conflict-safe initialization and atomic conditional increment on both DBs.
    if db.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    db.execute(insert(VocabularyDailyQuota).values(user_id=user_id, day=day, used=0).on_conflict_do_nothing())
    changed = db.execute(update(VocabularyDailyQuota).where(
        VocabularyDailyQuota.user_id == user_id,
        VocabularyDailyQuota.day == day,
        VocabularyDailyQuota.used < LIMIT,
    ).values(used=VocabularyDailyQuota.used + 1).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=429, detail="今日词条维护已达10次，请北京时间明日零点后再试")
