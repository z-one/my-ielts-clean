from typing import Optional
from pathlib import PurePosixPath
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.admin import get_current_admin
from app.core.vocabulary_catalog import scope_words, refresh_chapter, delete_words, insert_ignore, lock_catalog
from app.api.admin import ok, audit
from app.models.vocabulary import VocabularyWord, VocabularyChapter
from app.models.vocabulary_catalog import VocabularyGroup
from app.models.word import WordProgress
from app.models.chapter import ChapterProgress

router = APIRouter(prefix="/api/admin/vocabulary", tags=["词库目录"])


class ChapterInput(BaseModel):
    source: str = Field(default="system", pattern="^(system|youdao)$")
    chapter_name: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=100)
    audio: str = Field(default="", max_length=255)
    sort_order: int = Field(default=0, ge=0, le=1000000)

    @field_validator("audio")
    @classmethod
    def audio_path(cls, value):
        if value and (PurePosixPath(value).is_absolute() or ".." in PurePosixPath(value).parts or any(c in value for c in "\\:?\x00")):
            raise ValueError("音频只能填写站内相对资源路径")
        return value

    @field_validator("chapter_name", "label")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("名称不能为空")
        return value.strip()


class GroupInput(BaseModel):
    source: str = Field(default="system", pattern="^(system|youdao|custom)$")
    owner_id: int = Field(default=0, ge=0)
    chapter_name: str = Field(min_length=1, max_length=100)
    group_name: str = Field(default="", max_length=100)
    sort_order: int = Field(default=0, ge=0, le=1000000)


class GroupEdit(GroupInput):
    old_group_name: str = Field(default="", max_length=100)


@router.get("/chapters")
def chapters(pageNum: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
             admin=Depends(get_current_admin), db: Session = Depends(get_db)):
    query = db.query(VocabularyChapter).filter(VocabularyChapter.source.in_(["system", "youdao"]))
    total = query.count()
    rows = query.order_by(VocabularyChapter.sort_order, VocabularyChapter.id).offset((pageNum-1)*pageSize).limit(pageSize).all()
    return ok(total=total, rows=[{k: getattr(r,k) for k in ("id","source","chapter_name","label","audio","sort_order","word_count","group_count")} for r in rows])


@router.post("/chapters")
def create_chapter(body: ChapterInput, admin=Depends(get_current_admin), db: Session=Depends(get_db)):
    lock_catalog(db)
    if db.query(VocabularyChapter).filter_by(source=body.source,chapter_name=body.chapter_name).first():
        raise HTTPException(409,"章节已存在")
    row = VocabularyChapter(**body.model_dump())
    db.add(row)
    db.flush()
    refresh_chapter(db,body.source,body.chapter_name)
    audit(db,admin,"chapter.create",row.id)
    db.commit()
    return ok()


@router.put("/chapters/{chapter_id}")
def edit_chapter(chapter_id:int, body:ChapterInput, admin=Depends(get_current_admin), db:Session=Depends(get_db)):
    lock_catalog(db)
    row=db.query(VocabularyChapter).filter_by(id=chapter_id).with_for_update().first()
    if not row or row.source not in ("system","youdao"):
        raise HTTPException(404,"公共章节不存在")
    if row.source != body.source:
        raise HTTPException(409,"章节来源不可修改；请逐词调整来源")
    old=row.chapter_name
    if old != body.chapter_name:
        # Legacy progress uses chapter_name without source. Refuse ambiguous moves.
        if db.query(VocabularyChapter).filter(VocabularyChapter.chapter_name==body.chapter_name).first() or db.query(VocabularyWord).filter(VocabularyWord.chapter_name==body.chapter_name).first():
            raise HTTPException(409,"目标章节名称已被使用")
        if db.query(VocabularyWord).filter(VocabularyWord.chapter_name==old,VocabularyWord.source!=row.source).first() or db.query(VocabularyChapter).filter(VocabularyChapter.chapter_name==old,VocabularyChapter.source!=row.source).first():
            raise HTTPException(409,"旧章节名被其他词库共用，请先消除同名冲突")
        ids=[w.id for w in scope_words(db,row.source,old).all()]
        if ids:
            db.query(WordProgress).filter(WordProgress.word_id.in_(ids)).update({"chapter_name":body.chapter_name},synchronize_session=False)
        db.query(ChapterProgress).filter_by(chapter_name=old).update({"chapter_name":body.chapter_name},synchronize_session=False)
        scope_words(db,row.source,old).update({"chapter_name":body.chapter_name},synchronize_session=False)
        db.query(VocabularyGroup).filter_by(source=row.source,owner_id=0,chapter_name=old).update({"chapter_name":body.chapter_name},synchronize_session=False)
    for k,v in body.model_dump().items(): setattr(row,k,v)
    audit(db,admin,"chapter.update",row.id)
    db.commit()
    return ok()


@router.delete("/chapters/{chapter_id}")
def remove_chapter(chapter_id:int, cascade:bool=False, admin=Depends(get_current_admin), db:Session=Depends(get_db)):
    lock_catalog(db)
    row=db.query(VocabularyChapter).filter_by(id=chapter_id).with_for_update().first()
    if not row or row.source not in ("system","youdao"): raise HTTPException(404,"公共章节不存在")
    words=scope_words(db,row.source,row.chapter_name).all()
    if words and not cascade: raise HTTPException(409,"章节非空，请确认同时删除所有词条")
    delete_words(db,words)
    db.query(VocabularyGroup).filter_by(source=row.source,owner_id=0,chapter_name=row.chapter_name).delete(synchronize_session=False)
    # Remove chapter progress only when no other vocabulary uses this name.
    if not db.query(VocabularyWord).filter_by(chapter_name=row.chapter_name).first():
        db.query(ChapterProgress).filter_by(chapter_name=row.chapter_name).delete(synchronize_session=False)
    db.delete(row)
    audit(db,admin,"chapter.delete",chapter_id,f"words={len(words)}")
    db.commit()
    return ok()


def validate_group_scope(db, body):
    if body.source=="custom":
        from app.models.user import User
        if not body.owner_id or not db.get(User,body.owner_id): raise HTTPException(422,"个人分组需指定有效用户ID")
    elif body.owner_id: raise HTTPException(422,"公共分组归属用户必须为0")
    elif not db.query(VocabularyChapter).filter_by(source=body.source,chapter_name=body.chapter_name).first():
        raise HTTPException(422,"请先创建章节")


@router.get("/groups")
def groups(source:str=Query("system",pattern="^(system|youdao|custom)$"), chapter:str=Query(...,min_length=1,max_length=100),
           owner:int=Query(0,ge=0), pageNum:int=Query(1,ge=1),pageSize:int=Query(20,ge=1,le=100),
           admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    live=scope_words(db,source,chapter,owner).with_entities(func.coalesce(VocabularyWord.group_name,"").label("name")).distinct().all()
    # Include legacy groups without changing the database during a read.
    saved=db.query(VocabularyGroup).filter_by(source=source,owner_id=owner,chapter_name=chapter).all()
    items={r.group_name:{"group_name":r.group_name,"sort_order":r.sort_order} for r in saved}
    for r in live: items.setdefault(r.name,{"group_name":r.name,"sort_order":0})
    rows=sorted(items.values(),key=lambda r:(r["sort_order"],r["group_name"]))
    for r in rows:
        r.update(source=source,owner_id=owner,chapter_name=chapter)
        r["word_count"]=scope_words(db,source,chapter,owner).filter(func.coalesce(VocabularyWord.group_name,"")==r["group_name"]).count()
    return ok(total=len(rows),rows=rows[(pageNum-1)*pageSize:pageNum*pageSize])


@router.post("/groups")
def create_group(body:GroupInput,admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    lock_catalog(db)
    validate_group_scope(db,body)
    key=(body.source,body.owner_id,body.chapter_name,body.group_name)
    if db.get(VocabularyGroup,key) or scope_words(db,body.source,body.chapter_name,body.owner_id).filter(func.coalesce(VocabularyWord.group_name,"")==body.group_name).first():
        raise HTTPException(409,"分组已存在")
    db.add(VocabularyGroup(**body.model_dump()))
    audit(db,admin,"group.create",body.chapter_name)
    db.commit()
    return ok()


@router.put("/groups")
def edit_group(body:GroupEdit,admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    lock_catalog(db)
    validate_group_scope(db,body)
    oldkey=(body.source,body.owner_id,body.chapter_name,body.old_group_name)
    row=db.get(VocabularyGroup,oldkey)
    words=scope_words(db,body.source,body.chapter_name,body.owner_id)
    oldwords=words.filter(func.coalesce(VocabularyWord.group_name,"")==body.old_group_name)
    if not row and not oldwords.first(): raise HTTPException(404,"分组不存在")
    if body.group_name!=body.old_group_name and (db.get(VocabularyGroup,(body.source,body.owner_id,body.chapter_name,body.group_name)) or words.filter(func.coalesce(VocabularyWord.group_name,"")==body.group_name).first()):
        raise HTTPException(409,"目标分组已存在")
    oldwords.update({"group_name":body.group_name},synchronize_session=False)
    if row: db.delete(row); db.flush()
    db.add(VocabularyGroup(**body.model_dump(exclude={"old_group_name"})))
    db.flush()
    refresh_chapter(db,body.source,body.chapter_name)
    audit(db,admin,"group.update",body.chapter_name)
    db.commit()
    return ok()


@router.delete("/groups")
def remove_group(source:str=Query(...,pattern="^(system|youdao|custom)$"),chapter:str=Query(...,max_length=100),
                 group:str=Query("",max_length=100),owner:int=Query(0,ge=0),cascade:bool=False,
                 admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    lock_catalog(db)
    body=GroupInput(source=source,chapter_name=chapter,owner_id=owner,group_name=group)
    validate_group_scope(db,body)
    words=scope_words(db,source,chapter,owner).filter(func.coalesce(VocabularyWord.group_name,"")==group).all()
    row=db.get(VocabularyGroup,(source,owner,chapter,group))
    if not row and not words: raise HTTPException(404,"分组不存在")
    if words and not cascade: raise HTTPException(409,"分组非空，请确认同时删除词条")
    delete_words(db,words)
    if row: db.delete(row)
    refresh_chapter(db,source,chapter)
    audit(db,admin,"group.delete",chapter,f"words={len(words)}")
    db.commit()
    return ok()
