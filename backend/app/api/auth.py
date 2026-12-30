from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import update

from app.database import get_db
from app.models.user import User
from app.models.invitation import InvitationCode
from app.core.invitations import hash_invitation
from app.schemas.user import UserCreate, UserResponse, Token
from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.deps import get_current_user
from app.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user: UserCreate, db: Session = Depends(get_db)):
    """用户注册；邀请码核销和用户创建在同一事务内完成。"""
    now = datetime.utcnow()
    invitation_hash = hash_invitation(user.invitation_code)
    invitation = db.query(InvitationCode).filter(
        InvitationCode.code_hash == invitation_hash,
        InvitationCode.used_at.is_(None),
        InvitationCode.expires_at > now,
    ).first()
    if invitation is None:
        raise HTTPException(status_code=400, detail="邀请码无效或已失效")
    # 检查用户名是否已存在
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="用户名已被使用")

    # 检查邮箱是否已存在
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="邮箱已被使用")

    # 创建新用户
    new_user = User(
        username=user.username,
        email=user.email,
        password_hash=get_password_hash(user.password),
    )
    try:
        # 条件更新保证并发请求只有一个可以核销；失败时一起回滚。
        claimed = db.execute(update(InvitationCode).where(
            InvitationCode.id == invitation.id,
            InvitationCode.used_at.is_(None),
            InvitationCode.expires_at > datetime.utcnow(),
        ).values(used_at=datetime.utcnow()).execution_options(synchronize_session=False))
        if claimed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=400, detail="邀请码无效或已失效")
        db.add(new_user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="用户名或邮箱已被使用")
    except Exception:
        db.rollback()
        raise
    db.refresh(new_user)
    return new_user


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """用户登录"""
    # 查找用户（支持用户名或邮箱登录）
    user = db.query(User).filter(
        (User.email == form_data.username) | (User.username == form_data.username)
    ).first()

    if not user:
        raise HTTPException(status_code=400, detail="邮箱或密码错误")

    if not verify_password(form_data.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=400, detail="邮箱或密码错误")

    # 更新最后登录时间
    from datetime import datetime
    user.last_login = datetime.utcnow()
    db.commit()

    # 生成 token
    access_token_expires = timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=access_token_expires,
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """获取当前用户信息"""
    return current_user
