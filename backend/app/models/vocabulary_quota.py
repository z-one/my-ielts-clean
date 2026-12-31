from sqlalchemy import Column, Date, ForeignKey, Integer
from app.database import Base


class VocabularyDailyQuota(Base):
    __tablename__ = "vocabulary_daily_quotas"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    day = Column(Date, primary_key=True)
    used = Column(Integer, nullable=False, default=0)
