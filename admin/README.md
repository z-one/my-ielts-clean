# ielts学习站管理后台

基于 RuoYi-FastAPI v2.1.0 的 Vue3 管理端裁剪适配，接现有 FastAPI。来源、许可和裁剪范围见 [UPSTREAM.md](UPSTREAM.md)。

## 当前能力

- 公共词库管理：查询、分页、添加、编辑和删除system/youdao词条；操作写入审计。个人custom词条保留在学习端维护。
- 个人词条新增/修改/删除每成功一次计1次，每人每天共10次，北京时间零点重置；重复添加已有词不计数。额度存数据库，与修改同事务，失败回滚。管理公共词不占学习用户额度。
- 多词添加、整组删除和清空会逐条处理：额度不足时停止，之前成功的操作保留并计数。

更新后重新构建前后端，后端自动新增 `vocabulary_daily_quotas` 表，无需额外迁移脚本。学习端刷新后重新请求词库目录与内容以显示管理端修改；已打开页面需刷新。

- 独立管理员登录；默认没有管理员账号，没有公开管理员注册。
- 学习用户查询、分页、启用/禁用；不删除学习数据。
- 批量生成一次性邀请码、设置有效期、查询状态、作废未用码。
- 管理员操作日志，邀请码明文只在生成响应中返回。

管理员与学习账号分别存储、分别验证令牌。管理令牌存 sessionStorage，不复用学习端 localStorage 的 access_token。管理员退出将使其当前所有管理令牌失效。账号连续失败5次后锁定15分钟；这是基础账号级限制，不替代网关的流量防护。

## 本地运行

要求 Node 22.22.2+（22.x）或 24.15.0+。在 admin 目录执行：

```bash
npm ci
npm run dev
```

打开 `http://127.0.0.1:3334/admin/`，开发代理将 `/api` 转到 `http://127.0.0.1:8000`。后端仍按原有方式启动。

在 backend 目录创建首个管理员：

先确认后端 `.env` 的 `SECRET_KEY` 为至少32字符的随机值，示例值不能启用管理登录。若已有强密钥则继续使用；变更密钥会让现有用户令牌失效，需要重新登录。

```bash
python -m scripts.create_admin --username zone
```

密码交互输入两次，至少12位且不超过72字节；没有默认密码，不在命令行传密码。

## Docker 更新

先备份数据库，确认服务器工作区没有需要保留的修改，再执行：

```bash
cd /opt/my-ielts-clean
git pull --ff-only
cd docker
docker compose up -d --build
docker compose ps
docker exec -it ielts-backend python -m scripts.create_admin --username zone
```

访问 `http://服务器地址:8080/admin/`，端口以实际 FRONTEND_PORT 为准；若已有 HTTPS 域名，使用其 `/admin/`。不要在不可信网络通过明文 HTTP 登录。

管理端一起构建进现有 Nginx 前端容器，无需增加对外端口或 Redis。后端启动会新增 `admin_accounts`、`admin_audit_logs`、`admin_login_attempts` 表；已有用户表不增加字段。注册邀请码表仍为 `invitation_codes`，原命令生成的码与后台生成的码互通。

## 验证

```bash
# admin 目录
npm run build
# backend 目录，安装 requirements-test.txt 后
python -m unittest discover -s tests -v
```

上线后检查管理员登录、学习用户无法进入后台、邀请码注册/复用/作废、用户禁用后旧登录失效、学习端原有登录与训练。SQLite 测试不替代生产 PostgreSQL 并发验证。

本次接入已验证：管理端类型检查与生产构建、固定后端依赖下13项测试、浏览器实际登录/用户列表/生成邀请码/作废/操作日志/退出流程，以及 Compose 配置解析。浏览器验证使用单独临时 SQLite 数据库。本机 Docker 引擎未启动，未在本机验证完整镜像构建。用户随后确认服务器已部署管理后台并能成功登录。日常更新、重启、配置生效和备份命令统一见 [运维指南](../docker/OPERATIONS.md)。

## 回退

部署前记录旧提交并保留数据库备份。若需回退，恢复旧代码版本后重建前后端；新增管理表可保留，勿删数据库卷。回退用户禁用相关逻辑会改变禁用的实际效果，应同时核对用户状态；回退到邀请码功能之前会重新开放公开注册。
