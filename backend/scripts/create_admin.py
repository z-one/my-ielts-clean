"""Bootstrap an administrator without public registration or default credentials."""
import argparse
import getpass
from app.core.security import get_password_hash
from app.database import SessionLocal, engine
from app.models.admin import AdminAccount
from app.config import get_settings


def main():
    parser = argparse.ArgumentParser(description="创建后台管理员（密码交互输入，不作为命令行参数）")
    parser.add_argument("--username", required=True)
    args = parser.parse_args()
    secret = get_settings().SECRET_KEY
    if len(secret) < 32 or secret.startswith("your-secret"):
        parser.error("请先将 SECRET_KEY 配置为至少32字符的随机值，不要使用示例值")
    username = args.username.strip()
    if not 3 <= len(username) <= 50:
        parser.error("用户名长度必须为 3–50")
    password = getpass.getpass("管理员密码（至少12位）: ")
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        parser.error("密码至少12位且最多72字节")
    if password != getpass.getpass("再次输入密码: "):
        parser.error("两次密码不一致")
    AdminAccount.__table__.create(bind=engine, checkfirst=True)
    with SessionLocal() as db:
        if db.query(AdminAccount).filter(AdminAccount.username == username).first():
            parser.error("管理员已存在")
        db.add(AdminAccount(username=username, password_hash=get_password_hash(password)))
        db.commit()
    print("管理员已创建，请到 /admin/ 登录。")


if __name__ == "__main__":
    main()
