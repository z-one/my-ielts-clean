# 线上攻击排查：第一轮只读采集

以下在服务器执行，不重启、不改配置、不清日志。云安全组和IPv6规则需另行核对。

## 端口和资源

```bash
date -Is
uptime
docker ps
docker stats --no-stream
sudo ss -lntp
sudo ufw status verbose
```

UFW状态不能单独证明Docker端口是否对公网开放。确认外层HTTPS代理，不能仅凭容器HTTP监听推断真实登录链路。

## 最近24小时访问计数

```bash
docker logs --since 24h ielts-frontend 2>&1 | wc -l
docker logs --since 24h ielts-frontend 2>&1 | grep -c 'POST /api/auth/register'
docker logs --since 24h ielts-frontend 2>&1 | grep -c 'POST /api/auth/login'
docker logs --since 24h ielts-frontend 2>&1 | grep -c 'POST /api/admin/login'
docker logs --since 24h ielts-frontend 2>&1 | awk '$9 ~ /^[1-5][0-9][0-9]$/ {n[$9]++} END {for (s in n) print s,n[s]}' | sort
```

计数依赖Nginx默认格式；总行数不严格等于请求量。grep无匹配会返回退出码1，输出0不证明没有攻击，可能日志轮转或入口不同。上述结果只含计数，不包含令牌或原始查询字符串。

## 日志留存与重启记录

```bash
docker inspect --format '{{json .HostConfig.LogConfig}}' ielts-frontend
docker inspect --format '{{json .HostConfig.LogConfig}}' ielts-backend
docker inspect --format '{{.State.StartedAt}} | restarts={{.RestartCount}}' ielts-backend
```

不要分享完整docker inspect、.env或数据库导出。原始日志先保留在服务器受限目录；进一步分析只提供脱敏片段，移除密码、令牌、邀请码、邮箱等信息。

下一轮将关联注册201响应、每天新账号数量、登录失败、CPU高峰及部署时间。经CDN或反向代理时，来源IP需按可信代理链解释。没有这些证据不能认定攻击来自AI或系统已经入侵。
