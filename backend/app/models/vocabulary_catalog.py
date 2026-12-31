from sqlalchemy import Column, Integer, String, ForeignKey
from app.database import Base


class VocabularyGroup(Base):
    __tablename__ = "vocabulary_groups"
    source = Column(String(20), primary_key=True)
    owner_id = Column(Integer, primary_key=True, default=0)
    chapter_name = Column(String(100), primary_key=True)
    group_name = Column(String(100), primary_key=True)
    sort_order = Column(Integer, nullable=False, default=0)


class VocabularyWordOrder(Base):
    __tablename__ = "vocabulary_word_orders"
    word_id = Column(Integer, ForeignKey("vocabulary_words.id", ondelete="CASCADE"), primary_key=True)
    sort_order = Column(Integer, nullable=False, default=0)


class VocabularyCatalogLock(Base):
    __tablename__ = "vocabulary_catalog_locks"
    id = Column(Integer, primary_key=True)
