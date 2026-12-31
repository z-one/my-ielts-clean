"""Data-only import adapters. Never evaluate uploaded JavaScript."""
import csv
import io
import json

MAX_ROWS = 10000
MAX_BYTES = 8 * 1024 * 1024


def decode_import(content, fmt, default_source, chapter_name, group_name, chunk_size=200):
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("文件超过8MB限制")
    content = content.lstrip('\ufeff')
    chapters, groups = [], []
    if fmt == "csv":
        rows = list(csv.DictReader(io.StringIO(content)))
    else:
        if fmt == "static-js":
            prefix, suffix = "const vocabulary = ", "export default vocabulary"
            if prefix not in content or suffix not in content:
                raise ValueError("仅支持项目原有 vocabulary.js 数据格式")
            content = content.split(prefix,1)[1].rsplit(suffix,1)[0].strip().rstrip(';')
        data = json.loads(content)
        if isinstance(data,list): rows=data
        elif not isinstance(data,dict): raise ValueError("JSON顶层必须为数组或对象")
        elif "pages" in data:
            from scripts.import_youdao_wordbook_raw import clean_words
            raw_count=sum(len((page.get("response") or {}).get("data",{}).get("itemList",[])) for page in data["pages"])
            if raw_count>MAX_ROWS: raise ValueError("有道原始条目超过10000条")
            rows=clean_words(data,chapter_name=chapter_name,group_name=group_name,source=default_source,chunk_size=chunk_size).words
        elif isinstance(data.get("words"),list):
            rows=data["words"]
            chapters=data.get("chapters",[])
            groups=data.get("groups",[])
            chapter_name=data.get("chapterName") or chapter_name
            group_name=data.get("groupName") or group_name
        else:
            rows=[]
            for name, chapter in data.items():
                if not isinstance(chapter,dict) or not isinstance(chapter.get("words"),list):
                    raise ValueError("无法识别词库格式")
                chapters.append({"source":default_source,"chapter_name":name,"label":chapter.get("label") or name,
                                 "audio":chapter.get("audio") or "","sort_order":len(chapters)})
                for i, group in enumerate(chapter["words"]):
                    for j, item in enumerate(group):
                        rows.append({**item,"chapter_name":name,"group_name":f"{name} 第{i+1:02d}组", "sort_order":j})
    if (not rows and not chapters and not groups) or len(rows)>MAX_ROWS:
        raise ValueError("导入必须包含1到10000个词条")
    normalized=[]
    for index,item in enumerate(rows,1):
        if not isinstance(item,dict): raise ValueError(f"第{index}条必须为对象")
        item=dict(item)
        word=item.get("word")
        if isinstance(word,str):
            word=word.strip()
            word=json.loads(word) if word.startswith('[') else [word]
        item["word"]=word
        variants=item.get("word_variants")
        if isinstance(variants,str):
            variants=json.loads(variants) if variants.strip().startswith('[') else [variants] if variants else None
        item["word_variants"]=variants
        item["source"]=item.get("source") or default_source
        item["chapter_name"]=item.get("chapter_name") or chapter_name
        item["group_name"]=item.get("group_name") or group_name
        item["user_id"]=item.get("user_id") or None
        if isinstance(item.get("metadata"),dict): item["metadata"]=json.dumps(item["metadata"],ensure_ascii=False)
        try:
            metadata=json.loads(item.get("metadata") or "{}")
            if isinstance(metadata,dict) and metadata.get("staticChapterAudio") and item["source"]!="custom":
                if not any(c.get("source")==item["source"] and c.get("chapter_name")==item["chapter_name"] for c in chapters):
                    chapters.append({"source":item["source"],"chapter_name":item["chapter_name"],"label":metadata.get("staticChapterLabel") or item["chapter_name"],"audio":metadata["staticChapterAudio"],"sort_order":len(chapters)})
        except (ValueError,TypeError): pass
        normalized.append(item)
    if len(chapters)>10000 or len(groups)>10000: raise ValueError("目录数量过多")
    return normalized,chapters,groups
