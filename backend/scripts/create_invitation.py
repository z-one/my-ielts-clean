"""Run from backend: python -m scripts.create_invitation --days 7"""
import argparse
import secrets
from datetime import datetime, timedelta

from app.core.invitations import hash_invitation
from app.database import SessionLocal, engine
from app.models.invitation import InvitationCode


def main():
    parser = argparse.ArgumentParser(description="生成一次性注册邀请码（明文仅输出一次）")
    parser.add_argument("--days", type=int, default=7, help="有效天数，默认 7")
    args = parser.parse_args()
    if not 1 <= args.days <= 365:
        parser.error("--days 必须为 1 到 365")

    InvitationCode.__table__.create(bind=engine, checkfirst=True)
    code = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(days=args.days)
    with SessionLocal() as db:
        db.add(InvitationCode(code_hash=hash_invitation(code), expires_at=expires_at))
        db.commit()
    print(f"邀请码: {code}")
    print(f"过期时间 (UTC): {expires_at.isoformat()}")


if __name__ == "__main__":
    main()
