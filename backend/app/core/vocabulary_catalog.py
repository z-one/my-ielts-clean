from fastapi import HTTPException
from sqlalchemy import func
from app.models.vocabulary import VocabularyWord, VocabularyChapter
from app.models.vocabulary_catalog import VocabularyGroup, VocabularyWordOrder, VocabularyCatalogLock
from app.models.word import WordProgress


def insert_ignore(db, model, **values):
    if db.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    db.execute(insert(model).values(**values).on_conflict_do_nothing())


def scope_words(db, source, chapter, owner=0):
    return db.query(VocabularyWord).filter(
        VocabularyWord.source == source, VocabularyWord.chapter_name == chapter,
        VocabularyWord.user_id == (owner or None))


def lock_catalog(db):
    insert_ignore(db, VocabularyCatalogLock, id=1)
    db.query(VocabularyCatalogLock).filter_by(id=1).with_for_update().one()


def ensure_group(db, word):
    insert_ignore(db, VocabularyGroup, source=word.source, owner_id=word.user_id or 0,
                  chapter_name=word.chapter_name, group_name=word.group_name or "", sort_order=0)


def refresh_chapter(db, source, name):
    if source == "custom":
        return
    insert_ignore(db, VocabularyChapter, source=source, chapter_name=name, label=name,
                  audio="", group_count=0, word_count=0, sort_order=0)
    chapter = db.query(VocabularyChapter).filter_by(source=source, chapter_name=name).with_for_update().one()
    words = scope_words(db, source, name)
    chapter.word_count = words.count()
    chapter.group_count = words.with_entities(func.coalesce(VocabularyWord.group_name, "")).distinct().count()


def delete_words(db, words):
    ids = [word.id for word in words]
    if not ids:
        return
    db.query(WordProgress).filter(WordProgress.word_id.in_(ids)).delete(synchronize_session=False)
    db.query(VocabularyWordOrder).filter(VocabularyWordOrder.word_id.in_(ids)).delete(synchronize_session=False)
    for word in words:
        db.delete(word)
    db.flush()


def get_word(db, word_id):
    word = db.query(VocabularyWord).filter_by(id=word_id).with_for_update().first()
    if not word:
        raise HTTPException(status_code=404, detail="词条不存在")
    return word
