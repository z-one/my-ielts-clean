from dotenv import load_dotenv
load_dotenv()  # 加载 .env 文件

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import engine
from app.models import user, chapter, word, vocabulary, settings, exam

# 创建表
user.Base.metadata.create_all(bind=engine)
chapter.Base.metadata.create_all(bind=engine)
word.Base.metadata.create_all(bind=engine)
vocabulary.Base.metadata.create_all(bind=engine)
settings.Base.metadata.create_all(bind=engine)
exam.Base.metadata.create_all(bind=engine)

# 导入路由
from app.api import auth_router, chapters_router, words_router, vocabulary_router, settings_router, exams_router
from app.api.admin import router as admin_router
from app.api.admin_vocabulary import router as admin_vocabulary_router
from app.api.admin_catalog import router as admin_catalog_router
from app.api.admin_transfer import router as admin_transfer_router
from app.api.admin_user_stats import router as admin_user_stats_router

# 创建应用
app = FastAPI(title="IELTS Vocabulary API", version="1.0.0")
settings = get_settings()

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(admin_catalog_router)
app.include_router(admin_transfer_router)
app.include_router(admin_vocabulary_router)
app.include_router(admin_user_stats_router)
app.include_router(chapters_router)
app.include_router(words_router)
app.include_router(vocabulary_router)
app.include_router(settings_router)
app.include_router(exams_router)


@app.get("/")
def root():
    return {
        "message": "IELTS Vocabulary API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        reload=True,
        host="0.0.0.0",
        port=8000
    )
