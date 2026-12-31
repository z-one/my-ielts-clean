"""RuoYi Vue3 management API adapter over the existing IELTS database."""
import secrets
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.core.admin import get_current_admin, require_admin_secret
from app.core.invitations import hash_invitation
from app.core.security import create_access_token, get_password_hash, verify_password
from app.database import get_db
from app.models.admin import AdminAccount, AdminAuditLog, AdminLoginAttempt
from app.models.invitation import InvitationCode
from app.models.user import User

router = APIRouter(prefix="/api/admin", tags=["管理后台"])
# Keep unknown-account authentication on the same password hashing path.
DUMMY_PASSWORD_HASH = get_password_hash(secrets.token_urlsafe(24))


def ok(**data):
    return {"code": 200, "msg": "操作成功", **data}


def audit(db, admin, action, target, detail=""):
    db.add(AdminAuditLog(admin_id=admin.id, action=action, target=str(target), detail=detail))


class AdminLogin(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserStatus(BaseModel):
    userId: int
    status: str = Field(pattern="^[01]$")


class InvitationCreate(BaseModel):
    days: int = Field(default=7, ge=1, le=365)
    count: int = Field(default=1, ge=1, le=20)


@router.get("/captchaImage")
def captcha_config():
    return ok(captchaEnabled=False)


@router.post("/login")
def login(body: AdminLogin, db: Session = Depends(get_db)):
    require_admin_secret()
    username = body.username.strip()
    cutoff = datetime.utcnow() - timedelta(minutes=15)
    # Serialize attempts for a real administrator on PostgreSQL so concurrent
    # requests cannot all pass the failure threshold before it is incremented.
    admin = db.query(AdminAccount).filter(AdminAccount.username == username).with_for_update().first()
    # Persistent per-account throttling works across backend restarts/workers.
    db.query(AdminLoginAttempt).filter(AdminLoginAttempt.created_at < cutoff).delete(synchronize_session=False)
    attempts = db.query(AdminLoginAttempt).filter(AdminLoginAttempt.username == username).count()
    if attempts >= 5:
        db.commit()
        raise HTTPException(status_code=429, detail="登录失败次数过多，请15分钟后重试")
    valid_password = verify_password(body.password, admin.password_hash if admin else DUMMY_PASSWORD_HASH)
    if not admin or not valid_password or not admin.is_active:
        db.add(AdminLoginAttempt(username=username))
        db.commit()
        raise HTTPException(status_code=401, detail="账号或密码错误")
    db.query(AdminLoginAttempt).filter(AdminLoginAttempt.username == username).delete(synchronize_session=False)
    audit(db, admin, "login", admin.id)
    db.commit()
    token = create_access_token(
        {"sub": f"admin:{admin.id}", "scope": "admin", "version": admin.token_version},
        expires_delta=timedelta(hours=1),
    )
    return ok(token=token)


@router.get("/getInfo")
def get_info(admin: AdminAccount = Depends(get_current_admin)):
    return ok(user={"userId": admin.id, "userName": admin.username, "nickName": admin.username, "avatar": ""},
              roles=["admin"], permissions=["*:*:*"])


@router.get("/getRouters")
def get_routers(admin: AdminAccount = Depends(get_current_admin)):
    return ok(data=[{
        "name": "Ielts", "path": "/ielts", "component": "Layout", "redirect": "noRedirect",
        "alwaysShow": True, "meta": {"title": "学习站管理", "icon": "system"},
        "children": [
            {"name": "IeltsVocabulary", "path": "vocabulary", "component": "ielts/vocabulary/index", "meta": {"title": "词条管理", "icon": "edit"}},
            {"name": "IeltsVocabularyStats", "path": "vocabulary-stats", "component": "ielts/vocabulary/Stats", "meta": {"title": "章节词量统计", "icon": "chart"}},
            {"name": "IeltsCatalog", "path": "catalog", "component": "ielts/vocabulary/Catalog", "meta": {"title": "章节与分组", "icon": "edit"}},
            {"name": "IeltsTransfer", "path": "transfer", "component": "ielts/vocabulary/Transfer", "meta": {"title": "词库导入导出", "icon": "edit"}},
            {"name": "IeltsUsers", "path": "users", "component": "ielts/users/index", "meta": {"title": "用户管理", "icon": "user"}},
            {"name": "IeltsInvitations", "path": "invitations", "component": "ielts/invitations/index", "meta": {"title": "邀请码管理", "icon": "edit"}},
            {"name": "IeltsAudit", "path": "audit", "component": "ielts/audit/index", "meta": {"title": "操作日志", "icon": "log"}},
        ],
    }])


@router.post("/logout")
def logout(admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    db.execute(update(AdminAccount).where(AdminAccount.id == admin.id).values(token_version=AdminAccount.token_version + 1))
    audit(db, admin, "logout", admin.id)
    db.commit()
    return ok()


@router.get("/system/user/list")
def users(pageNum: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100),
          userName: str = Query("", max_length=100), status: Optional[str] = Query(None, pattern="^[01]?$"),
          admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    query = db.query(User)
    if userName.strip():
        term = f"%{userName.strip()}%"
        query = query.filter(or_(User.username.ilike(term), User.email.ilike(term)))
    if status:
        query = query.filter(User.is_active == (status == "0"))
    total = query.count()
    rows = query.order_by(User.id.desc()).offset((pageNum - 1) * pageSize).limit(pageSize).all()
    return ok(total=total, rows=[{"userId": u.id, "userName": u.username, "email": u.email,
                               "status": "0" if u.is_active else "1", "createTime": u.created_at,
                               "lastLogin": u.last_login} for u in rows])


@router.put("/system/user/changeStatus")
def change_user_status(body: UserStatus, admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == body.userId).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.is_active = body.status == "0"
    audit(db, admin, "user.status", user.id, "enabled" if user.is_active else "disabled")
    db.commit()
    return ok()


@router.get("/invitations/list")
def invitations(pageNum: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100),
                state: Optional[str] = Query(None, pattern="^(available|used|expired)?$"),
                admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    now = datetime.utcnow()
    query = db.query(InvitationCode)
    if state == "used":
        query = query.filter(InvitationCode.used_at.isnot(None))
    elif state == "available":
        query = query.filter(InvitationCode.used_at.is_(None), InvitationCode.expires_at > now)
    elif state == "expired":
        query = query.filter(InvitationCode.used_at.is_(None), InvitationCode.expires_at <= now)
    total = query.count()
    rows = query.order_by(InvitationCode.id.desc()).offset((pageNum - 1) * pageSize).limit(pageSize).all()
    return ok(total=total, rows=[{"id": i.id, "createdAt": i.created_at, "expiresAt": i.expires_at,
                               "usedAt": i.used_at, "state": "used" if i.used_at else "available" if i.expires_at > now else "expired"} for i in rows])


@router.post("/invitations")
def create_invitations(body: InvitationCreate, admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    expires_at = datetime.utcnow() + timedelta(days=body.days)
    codes = []
    for _ in range(body.count):
        code = secrets.token_urlsafe(32)
        db.add(InvitationCode(code_hash=hash_invitation(code), expires_at=expires_at))
        codes.append(code)
    audit(db, admin, "invitation.create", "batch", f"count={body.count},days={body.days}")
    db.commit()
    return ok(data={"codes": codes, "expiresAt": expires_at})


@router.delete("/invitations/{invitation_id}")
def revoke_invitation(invitation_id: int, admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    # Expiry update uses the same row lock as registration's conditional claim.
    result = db.execute(update(InvitationCode).where(
        InvitationCode.id == invitation_id, InvitationCode.used_at.is_(None),
        InvitationCode.expires_at > datetime.utcnow(),
    ).values(expires_at=datetime.utcnow()).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="邀请码不存在、已使用或已失效")
    audit(db, admin, "invitation.revoke", invitation_id)
    db.commit()
    return ok()


@router.get("/audit/list")
def audit_logs(pageNum: int = Query(1, ge=1), pageSize: int = Query(10, ge=1, le=100),
               admin: AdminAccount = Depends(get_current_admin), db: Session = Depends(get_db)):
    query = db.query(AdminAuditLog)
    total = query.count()
    rows = query.order_by(AdminAuditLog.id.desc()).offset((pageNum - 1) * pageSize).limit(pageSize).all()
    return ok(total=total, rows=[{"id": r.id, "adminId": r.admin_id, "action": r.action,
                               "target": r.target, "detail": r.detail, "createdAt": r.created_at} for r in rows])
