# 部署与日常运维

## 已确认的线上环境

用户已确认管理后台完成部署且可以登录。项目目录 `/opt/my-ielts-clean`，Compose 工作目录 `/opt/my-ielts-clean/docker`，配置文件为该目录的 `docker-compose.yml` 和 `.env`。学习站端口为 8080，管理后台入口为 `/admin/`；后端 8000 仅供容器内部访问。

## 更新前备份数据库

```bash
umask 077
mkdir -p "$HOME/ielts-backups"
docker exec ielts-postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$HOME/ielts-backups/ielts-$(date +%Y%m%d-%H%M%S).sql"
```

备份失败时停止后续更新。普通更新不要删除数据库卷。

## 拉取代码并完整更新

```bash
cd /opt/my-ielts-clean
git status --short
git pull --ff-only
cd docker
docker compose up -d --build
docker compose ps
```

有本地修改或拉取冲突时先处理，不要强制覆盖。管理端随 frontend 镜像一起构建，无需另外启动 admin 容器。

## 只更新学习端或管理端页面

```bash
cd /opt/my-ielts-clean
git pull --ff-only
cd docker
docker compose up -d --build --no-deps frontend
```

仅改文案、样式等前端内容时使用。后端接口也有改动时使用完整更新。

## 重启已有服务

```bash
cd /opt/my-ielts-clean/docker
docker compose restart backend
# 或重启所有服务
docker compose restart
```

重启不重新打包前端，也不重新安装后端依赖。后端源码已挂载，修改后重启可加载；依赖变化需重新构建。

## 修改环境变量后生效

编辑 `/opt/my-ielts-clean/docker/.env` 后：

```bash
cd /opt/my-ielts-clean/docker
docker compose up -d --no-deps --force-recreate backend
```

单纯 restart 不加载新的容器环境变量。SECRET_KEY 必须为至少32字符的随机值且不能使用示例值；已有强密钥继续保留。需要生成时运行 `openssl rand -hex 32` 并手动填入原 SECRET_KEY 行，不要重复添加配置项。密钥变化使旧登录令牌失效，但不删除数据。数据库密码变化不能仅靠编辑 .env 完成，必须同时修改数据库内账号密码。

## 初始化管理员：只需创建一次

```bash
docker exec -it ielts-backend python -m scripts.create_admin --username zone
```

交互输入两次密码，至少12位、最多72字节。密码输入不回显。已有管理员且能登录时无需再次执行。新表随后端启动自动创建，本次无需手动执行数据库迁移或重新导入词库。

## 邀请码

登录管理后台的“邀请码管理”生成、查询和作废邀请码。也可使用命令：

```bash
docker exec -it ielts-backend python -m scripts.create_invitation --days 7
```

## 检查与排错

```bash
cd /opt/my-ielts-clean/docker
docker compose ps
docker compose logs --tail=100 backend frontend
curl -I http://localhost:8080/admin/
curl -fsS http://localhost:8080/health
```

后台访问 `http://服务器IP:8080/admin/`；如已有 HTTPS 域名，使用该域名的 `/admin/`。HTTP 200 后继续验证浏览器登录。health 仅证明应用进程响应，不验证数据库全部业务。

## 停止和重新启动

```bash
cd /opt/my-ielts-clean/docker
docker compose down
docker compose up -d
```

不要加 `-v`，否则会删除数据库命名卷。回退前保留旧提交号和数据库备份，参见 [管理端部署与回退说明](../admin/README.md)。
