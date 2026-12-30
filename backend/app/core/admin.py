from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.security import decode_access_token
from app.database import get_db
from app.models.admin import AdminAccount
from app.config import get_settings

admin_bearer = OAuth2PasswordBearer(tokenUrl="/api/admin/login")


def require_admin_secret():
    secret = get_settings().SECRET_KEY
    if len(secret) < 32 or secret.startswith("your-secret"):
        raise HTTPException(status_code=503, detail="管理员登录尚未配置安全的 SECRET_KEY")


def get_current_admin(token: str = Depends(admin_bearer), db: Session = Depends(get_db)):
    require_admin_secret()
    payload = decode_access_token(token)
    if not payload or payload.get("scope") != "admin":
        raise HTTPException(status_code=401, detail="请登录管理后台")
    subject = payload.get("sub", "")
    if not isinstance(subject, str) or not subject.startswith("admin:") or not subject[6:].isdigit():
        raise HTTPException(status_code=401, detail="无效的管理员身份")
    admin = db.query(AdminAccount).filter(AdminAccount.id == int(subject[6:])).first()
    if not admin or not admin.is_active or payload.get("version") != admin.token_version:
        raise HTTPException(status_code=401, detail="管理员登录已失效")
    return admin
