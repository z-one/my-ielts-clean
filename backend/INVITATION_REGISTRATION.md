# 一次性邀请码注册

注册必须提供 `invitation_code`。没有可用邀请码时无法创建新账号；现有账号登录不变。每个码只能成功注册一次，默认有效期 7 天。数据库仅存 SHA-256 摘要；明文由生成命令输出，请私下交给受邀人。

## 服务器更新

在服务器执行，先确认工作区没有需要保留的未提交修改：

```bash
cd /opt/my-ielts-clean
git pull --ff-only
cd docker
docker compose up -d --build
docker compose ps
```

后端启动时会创建新增的 `invitation_codes` 表，不修改已有用户表。首次部署后，如果没有生成邀请码，注册将全部被拒绝。

## 生成邀请码

```bash
docker exec -it ielts-backend python -m scripts.create_invitation --days 7
```

每次执行生成一个新码；有效期允许 1–365 天。邀请码无需写入 `.env` 或前端源码。过期或已使用的码不能再次注册；注册事务失败会回滚核销。

本地在 backend 目录运行：`python -m scripts.create_invitation --days 7`。

## 验证

在 backend 目录，安装 requirements 后执行：

```bash
python -m unittest discover -s tests -v
```

测试使用内存 SQLite，覆盖缺失、错误、过期、成功、重复使用与写入失败回滚，不连接部署数据库。并发核销通过带未使用及有效期条件的原子 UPDATE 实现；生产 PostgreSQL 并发行为仍应在预发布环境验证。

邀请码限制账户创建，不限制攻击者向接口发送请求。注册接口限流及其他服务器加固属于后续工作。
