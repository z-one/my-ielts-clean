import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.core.admin import get_current_admin
from app.core.vocabulary_catalog import refresh_chapter, ensure_group, insert_ignore, delete_words, lock_catalog
from app.core.vocabulary_transfer import decode_import, MAX_BYTES
from app.api.admin import ok,audit
from app.api.admin_vocabulary import PublicWordInput,assign,validate_owner,save_order
from app.api.admin_catalog import ChapterInput,GroupInput,validate_group_scope
from app.api.vocabulary import serialize_word
from app.models.vocabulary import VocabularyWord,VocabularyChapter
from app.models.vocabulary_catalog import VocabularyGroup,VocabularyWordOrder

router=APIRouter(prefix="/api/admin/vocabulary",tags=["词库导入导出"])


class ImportInput(BaseModel):
    content: str = Field(max_length=MAX_BYTES)
    format: str = Field(default="json",pattern="^(json|csv|static-js)$")
    source: str = Field(default="system",pattern="^(system|youdao|custom)$")
    owner: int | None = Field(default=None,ge=1)
    chapter_name: str = Field(default="导入词库",min_length=1,max_length=100)
    group_name: str = Field(default="导入分组",max_length=100)
    overwrite: bool = False
    preview: bool = True
    chunk_size: int = Field(default=200,ge=0,le=10000)


@router.post("/import")
def import_data(body:ImportInput,admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    try:
        raw,chapter_data,group_data=decode_import(body.content,body.format,body.source,body.chapter_name,body.group_name,body.chunk_size)
        words=[]
        for index,item in enumerate(raw,1):
            if item.get("source")=="custom" and not item.get("user_id"): item["user_id"]=body.owner
            try:
                word=PublicWordInput.model_validate(item)
                validate_owner(db,word)
                words.append(word)
            except (ValidationError,HTTPException):
                raise ValueError(f"第{index}条字段无效或归属用户不存在")
        chapters=[ChapterInput.model_validate(c) for c in chapter_data]
        groups=[GroupInput.model_validate(g) for g in group_data]
    except (ValueError,TypeError,AttributeError,KeyError,RecursionError) as error:
        raise HTTPException(422, str(error)[:300] if not isinstance(error,ValidationError) else "章节或分组字段无效")
    if not body.preview:
        lock_catalog(db)
    created,updated,skipped=0,0,0
    seen=set()
    plan=[]
    for word in words:
        key=(word.source,word.user_id,word.chapter_name,word.word[0].strip().lower())
        if key in seen:
            skipped+=1; continue
        seen.add(key)
        existing=db.query(VocabularyWord).filter(VocabularyWord.source==word.source,VocabularyWord.user_id==word.user_id,
            VocabularyWord.chapter_name==word.chapter_name,func.lower(VocabularyWord.word)==key[3]).order_by(VocabularyWord.id).first()
        if existing and not body.overwrite: skipped+=1; continue
        plan.append((word,existing))
        if existing: updated+=1
        else: created+=1
    summary={"total":len(words),"created":created,"updated":updated,"skipped":skipped,"chapters":len(chapters),"groups":len(groups)}
    if body.preview:
        return ok(data={**summary,"preview":True})
    # One transaction: no shell commands, arbitrary files, or uploaded code execution.
    for chapter in chapters:
        insert_ignore(db,VocabularyChapter,**chapter.model_dump(),word_count=0,group_count=0)
        row=db.query(VocabularyChapter).filter_by(source=chapter.source,chapter_name=chapter.chapter_name).one()
        if body.overwrite:
            for key,value in chapter.model_dump().items(): setattr(row,key,value)
    touched=set()
    for body_word,existing in plan:
        word=existing or VocabularyWord(user_id=body_word.user_id)
        assign(word,body_word)
        db.add(word); db.flush()
        ensure_group(db,word); save_order(db,word.id,body_word.sort_order)
        touched.add((word.source,word.chapter_name))
    for source,name in sorted(touched): refresh_chapter(db,source,name)
    for group in groups:
        validate_group_scope(db,group)
        insert_ignore(db,VocabularyGroup,**group.model_dump())
        if body.overwrite:
            db.query(VocabularyGroup).filter_by(source=group.source,owner_id=group.owner_id,
                chapter_name=group.chapter_name,group_name=group.group_name).update({"sort_order":group.sort_order})
    audit(db,admin,"vocabulary.import","batch",json.dumps(summary))
    db.commit()
    return ok(data={**summary,"preview":False})


@router.get("/export")
def export_data(format:str=Query("json",pattern="^(json|csv)$"),source:str=Query("",pattern="^(system|youdao|custom)?$"),
                chapter:str=Query("",max_length=100),owner:int|None=Query(None,ge=1),
                admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    query=db.query(VocabularyWord)
    if source: query=query.filter_by(source=source)
    if chapter: query=query.filter_by(chapter_name=chapter)
    if owner: query=query.filter_by(user_id=owner)
    if query.count()>10000: raise HTTPException(400,"导出超过10000条，请按来源、章节或用户筛选")
    words=query.order_by(VocabularyWord.id).all()
    rows=[]
    for word in words:
        order=db.get(VocabularyWordOrder,word.id)
        rows.append({**serialize_word(word).model_dump(mode="json"),"sort_order":order.sort_order if order else 0})
    if format=="csv":
        output=io.StringIO(); names=["source","user_id","chapter_name","group_name","word","word_variants","pos","meaning","example","extra","metadata","sort_order"]
        writer=csv.DictWriter(output,fieldnames=names);writer.writeheader()
        for row in rows:
            record={key:row.get(key) for key in names}
            for key,value in record.items():
                if isinstance(value,list): value=json.dumps(value,ensure_ascii=False)
                if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@','\t','\r','\n')): value="'"+value
                record[key]=value
            writer.writerow(record)
        content='\ufeff'+output.getvalue();media="text/csv";filename="vocabulary.csv"
    else:
        chapter_query=db.query(VocabularyChapter).filter(VocabularyChapter.source.in_(["system","youdao"]))
        if source: chapter_query=chapter_query.filter_by(source=source)
        if chapter: chapter_query=chapter_query.filter_by(chapter_name=chapter)
        group_query=db.query(VocabularyGroup)
        if source: group_query=group_query.filter_by(source=source)
        if chapter: group_query=group_query.filter_by(chapter_name=chapter)
        if owner: group_query=group_query.filter_by(owner_id=owner)
        content=json.dumps({"version":1,"words":rows,"chapters":[{k:getattr(c,k) for k in ("source","chapter_name","label","audio","sort_order")} for c in chapter_query.all()],
            "groups":[{k:getattr(g,k) for k in ("source","owner_id","chapter_name","group_name","sort_order")} for g in group_query.all()]},ensure_ascii=False)
        media="application/json";filename="vocabulary.json"
    audit(db,admin,"vocabulary.export",source or "all",f"words={len(rows)}")
    db.commit()
    return Response(content,media_type=media,headers={"Content-Disposition":f'attachment; filename="{filename}"',"Cache-Control":"no-store"})


class BatchDelete(BaseModel):
    ids:list[int]=Field(min_length=1,max_length=100)


@router.post("/batch-delete")
def batch_delete(body:BatchDelete,admin=Depends(get_current_admin),db:Session=Depends(get_db)):
    lock_catalog(db)
    ids=set(body.ids)
    words=db.query(VocabularyWord).filter(VocabularyWord.id.in_(ids)).with_for_update().all()
    if len(words)!=len(ids): raise HTTPException(409,"部分词条已不存在，请刷新列表")
    touched={(w.source,w.chapter_name) for w in words}
    delete_words(db,words)
    for source,name in sorted(touched): refresh_chapter(db,source,name)
    audit(db,admin,"vocabulary.batch-delete","batch",f"count={len(words)}")
    db.commit()
    return ok()
