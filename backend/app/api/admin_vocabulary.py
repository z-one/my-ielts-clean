from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.admin import get_current_admin
from app.api.admin import ok, audit
from app.api.vocabulary import serialize_word
from app.schemas.vocabulary import VocabularyWordBase, encode_word_list
from app.models.vocabulary import VocabularyWord, VocabularyChapter
from app.models.vocabulary_catalog import VocabularyWordOrder
from app.models.user import User
from app.models.word import WordProgress
from app.core.vocabulary_catalog import refresh_chapter, ensure_group, delete_words, get_word, insert_ignore, lock_catalog

router = APIRouter(prefix="/api/admin/vocabulary", tags=["词库管理"])


class PublicWordInput(VocabularyWordBase):
    source: str = Field(default="system", pattern="^(system|youdao|custom)$")
    user_id: int | None = Field(default=None, ge=1)
    sort_order: int = Field(default=0, ge=0, le=1000000)


def validate_owner(db, body):
    if body.source == "custom":
        if not body.user_id or not db.get(User, body.user_id):
            raise HTTPException(status_code=422, detail="个人词必须指定有效的用户ID")
    elif body.user_id is not None:
        raise HTTPException(status_code=422, detail="公共词不能指定归属用户")


def save_order(db, word_id, order):
    insert_ignore(db, VocabularyWordOrder, word_id=word_id, sort_order=order)
    db.query(VocabularyWordOrder).filter_by(word_id=word_id).update({"sort_order": order})


@router.get("/list")
def listing(pageNum: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100),
            keyword: str = Query("", max_length=100), chapter: str = Query("", max_length=100),
            source: str = Query("", pattern="^(system|youdao|custom)?$"),
            owner: int | None = Query(None, ge=1), group: str = Query("", max_length=100),
            admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    query = db.query(VocabularyWord)
    if keyword:
        query = query.filter(or_(VocabularyWord.word.ilike(f"%{keyword}%"), VocabularyWord.meaning.ilike(f"%{keyword}%")))
    if chapter:
        query = query.filter(VocabularyWord.chapter_name == chapter)
    if source:
        query = query.filter(VocabularyWord.source == source)
    if owner:
        query = query.filter(VocabularyWord.user_id == owner)
    if group:
        query = query.filter(VocabularyWord.group_name == group)
    total = query.count()
    rows = query.outerjoin(VocabularyWordOrder, VocabularyWordOrder.word_id == VocabularyWord.id).order_by(
        func.coalesce(VocabularyWordOrder.sort_order, 0), VocabularyWord.id).offset((pageNum-1)*pageSize).limit(pageSize).all()
    return ok(total=total, rows=[{**serialize_word(w).model_dump(), "sort_order": (db.get(VocabularyWordOrder, w.id).sort_order if db.get(VocabularyWordOrder, w.id) else 0)} for w in rows])


@router.get("/chapter-options")
def chapter_options(admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    """词条筛选用的章节选项，按来源分组，仅列出实际存在词条的章节。"""
    groups = db.query(
        VocabularyWord.source,
        VocabularyWord.chapter_name,
        func.count(VocabularyWord.id).label("word_count"),
    ).group_by(VocabularyWord.source, VocabularyWord.chapter_name).all()
    catalog = {(c.source, c.chapter_name): c for c in db.query(VocabularyChapter).all()}
    source_order = {"system": 0, "youdao": 1, "custom": 2}
    items = [{
        "source": s,
        "chapter_name": name,
        "label": catalog[(s, name)].label if (s, name) in catalog and catalog[(s, name)].label else name,
        "sort_order": catalog[(s, name)].sort_order if (s, name) in catalog else 0,
        "word_count": count,
    } for s, name, count in groups]
    items.sort(key=lambda r: (source_order.get(r["source"], 9), r["sort_order"], r["chapter_name"]))
    return ok(rows=items)


@router.post("")
def create(body: PublicWordInput, admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    lock_catalog(db)
    validate_owner(db, body)
    word = VocabularyWord(user_id=body.user_id)
    assign(word, body)
    db.add(word)
    db.flush()
    ensure_group(db, word)
    save_order(db, word.id, body.sort_order)
    refresh_chapter(db, word.source, word.chapter_name)
    audit(db, admin, "vocabulary.create", word.id)
    db.commit()
    return ok(data=serialize_word(word).model_dump())


def assign(word, body):
    for key in ("chapter_name", "group_name", "pos", "meaning", "example", "extra", "source"):
        setattr(word, key, getattr(body, key))
    word.word = body.word[0]
    word.word_variants = encode_word_list(body.word_variants or body.word)
    word.metadata_json = body.metadata


def public_word(db, word_id):
    return get_word(db, word_id)


@router.put("/{word_id}")
def edit(word_id: int, body: PublicWordInput, admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    lock_catalog(db)
    word = public_word(db, word_id)
    validate_owner(db, body)
    if word.user_id != body.user_id:
        raise HTTPException(status_code=409, detail="不能将词条转给其他用户或在公私词库间转移")
    old = (word.source, word.chapter_name)
    assign(word, body)
    db.flush()
    ensure_group(db, word)
    save_order(db, word.id, body.sort_order)
    if old[1] != word.chapter_name:
        db.query(WordProgress).filter_by(word_id=word.id).update({"chapter_name": word.chapter_name})
    for source, name in sorted(set([old, (word.source, word.chapter_name)])):
        refresh_chapter(db, source, name)
    audit(db, admin, "vocabulary.update", word_id)
    db.commit()
    return ok()


@router.delete("/{word_id}")
def delete(word_id: int, admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    lock_catalog(db)
    word = public_word(db, word_id)
    source, name = word.source, word.chapter_name
    delete_words(db, [word])
    refresh_chapter(db, source, name)
    audit(db, admin, "vocabulary.delete", word_id)
    db.commit()
    return ok()
