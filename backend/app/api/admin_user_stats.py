"""Per-user learning statistics and error-word ranking for the admin console."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, func
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.admin import get_current_admin
from app.api.admin import ok, audit
from app.api.vocabulary import serialize_word
from app.models.user import User
from app.models.word import WordProgress
from app.models.chapter import ChapterProgress, ChapterStatus
from app.models.exam import ExamRecord
from app.models.vocabulary import VocabularyWord

router = APIRouter(prefix="/api/admin/users", tags=["用户学习统计"])


def require_user(db, user_id):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user


@router.get("/{user_id}/summary")
def learning_summary(user_id: int, admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    """单个用户的学习概览：词量、正误累计、章节状态、考试情况、最近活跃。"""
    user = require_user(db, user_id)
    progress = db.query(WordProgress).filter(WordProgress.user_id == user_id)
    learned = progress.with_entities(func.count(func.distinct(WordProgress.word_id))).scalar() or 0
    correct, errors, last_active = progress.with_entities(
        func.coalesce(func.sum(WordProgress.correct_count), 0),
        func.coalesce(func.sum(WordProgress.error_count), 0),
        func.max(WordProgress.updated_at),
    ).one()
    chapters = dict(db.query(ChapterProgress.status, func.count(ChapterProgress.id))
                    .filter(ChapterProgress.user_id == user_id)
                    .group_by(ChapterProgress.status).all())
    exams = db.query(func.count(ExamRecord.id), func.coalesce(func.avg(ExamRecord.accuracy), 0),
                     func.max(ExamRecord.timestamp)).filter(ExamRecord.user_id == user_id).one()
    error_words = progress.with_entities(func.count(func.distinct(WordProgress.word_id))) \
        .filter(WordProgress.error_count > 0).scalar() or 0
    return ok(data={
        "user_id": user.id,
        "username": user.username,
        "email": user.email,
        "created_at": user.created_at,
        "last_login": user.last_login,
        "learned_words": learned,
        "error_word_count": error_words,
        "correct_count": int(correct),
        "error_count": int(errors),
        "accuracy": round(int(correct) / (int(correct) + int(errors)) * 100, 1) if (int(correct) + int(errors)) else None,
        "last_active": last_active,
        "chapter_status": {status.value if hasattr(status, "value") else str(status): count for status, count in chapters.items()},
        "exam_count": int(exams[0]),
        "exam_avg_accuracy": round(float(exams[1]), 1),
        "exam_last_at": exams[2],
    })


@router.get("/{user_id}/chapter-stats")
def chapter_stats(user_id: int, admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    """按章节汇总该用户的学习情况，用于学习情况页的章节切分汇总图。"""
    require_user(db, user_id)
    groups = db.query(
        WordProgress.chapter_name,
        func.count(func.distinct(WordProgress.word_id)).label("learned_words"),
        func.coalesce(func.sum(WordProgress.correct_count), 0).label("correct_count"),
        func.coalesce(func.sum(WordProgress.error_count), 0).label("error_count"),
        func.count(func.distinct(case((WordProgress.error_count > 0, WordProgress.word_id)))).label("error_word_count"),
        func.count(func.distinct(case((WordProgress.focus_level == 2, WordProgress.word_id)))).label("focus_count"),
        func.max(WordProgress.updated_at).label("last_active"),
    ).filter(WordProgress.user_id == user_id).group_by(WordProgress.chapter_name).order_by(WordProgress.chapter_name).all()
    rows = []
    for name, learned, correct, errors, error_words, focus, last_active in groups:
        correct, errors = int(correct), int(errors)
        rows.append({
            "chapter_name": name,
            "learned_words": int(learned),
            "correct_count": correct,
            "error_count": errors,
            "accuracy": round(correct / (correct + errors) * 100, 1) if (correct + errors) else None,
            "error_word_count": int(error_words),
            "focus_count": int(focus),
            "last_active": last_active,
        })
    return ok(rows=rows)


@router.get("/{user_id}/error-words")
def error_words(user_id: int, pageNum: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
                chapter: str = Query("", max_length=100),
                focus_only: bool = Query(False),
                admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    """默认显示错词；focus_only 显示全部重点词（含未拼错词），均按累计错误次数排序。"""
    require_user(db, user_id)
    base = db.query(WordProgress, VocabularyWord).outerjoin(
        VocabularyWord, VocabularyWord.id == WordProgress.word_id
    ).filter(WordProgress.user_id == user_id)
    if focus_only:
        base = base.filter(WordProgress.focus_level == 2)
    else:
        base = base.filter(WordProgress.error_count > 0)
    if chapter:
        base = base.filter(WordProgress.chapter_name == chapter)
    total = base.count()
    pairs = base.order_by(WordProgress.error_count.desc(), WordProgress.correct_count.asc(),
                          WordProgress.word_id).offset((pageNum - 1) * pageSize).limit(pageSize).all()
    rows = []
    for progress, word in pairs:
        item = {
            "word_id": progress.word_id,
            "chapter_name": progress.chapter_name,
            "error_count": progress.error_count,
            "correct_count": progress.correct_count,
            "focus_level": progress.focus_level,
            "spell_value": progress.spell_value,
            "updated_at": progress.updated_at,
        }
        if word:
            item.update(serialize_word(word).model_dump())
        else:
            item.update({"word": ["(词条已删除)"], "meaning": "", "pos": "", "example": "", "extra": "",
                         "source": "", "chapter_name": progress.chapter_name, "id": progress.word_id})
        rows.append(item)
    return ok(total=total, rows=rows)


class FocusInput(BaseModel):
    focus_level: int = Field(ge=0, le=2)


@router.put("/{user_id}/words/{word_id}/focus")
def set_focus(user_id: int, word_id: int, body: FocusInput,
              admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    """管理员将该用户的单词标记为重点(2)/关注(1)/普通(0)，用于推送巩固练习。"""
    require_user(db, user_id)
    row = db.query(WordProgress).filter_by(user_id=user_id, word_id=word_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="该用户没有此单词的学习记录")
    old = row.focus_level
    row.focus_level = body.focus_level
    audit(db, admin, "user.word.focus", f"{user_id}:{word_id}", f"focus_level {old} -> {body.focus_level}")
    db.commit()
    return ok(data={"word_id": word_id, "focus_level": body.focus_level})
