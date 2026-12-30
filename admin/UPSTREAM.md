# 上游来源与适配范围

上游：[insistence/RuoYi-FastAPI](https://github.com/insistence/RuoYi-FastAPI)，MIT 许可。

- 版本：v2.1.0
- 固定提交：`4352ed8657bb5600879c5301f391c903a763cbce`
- 来源目录：`ruoyi-fastapi-frontend/vue3/web`
- 原始许可保存在 `LICENSE.ruoyi`。

本目录是基于上游 Vue3 管理端的裁剪适配工程，直接引入并调整：

- `src/layout/index.vue`
- `src/layout/components/Sidebar/` 下四个组件
- `src/components/Pagination/index.vue`
- `src/components/Hamburger/index.vue`
- `src/assets/styles/mixin.scss`、`_palette.scss`

改动：显式导入 Vue API；保留侧栏、折叠、移动布局和分页；移除当前未接入的主题设置、标签页等入口。新增学习站管理页面、请求封装和权限加载。图标替换为 Element Plus 图标，品牌图标使用本项目 favicon。

后端沿用本项目 FastAPI、同步 SQLAlchemy 和现有 PostgreSQL，新增兼容若依响应结构的 `/api/admin` 适配层；未整体搬入上游 Python 后端，也未接入其 Redis、SSO、插件、代码生成、任务调度等系统。这样可以直接管理已有学习用户与邀请码，无需迁移业务用户表或运行第二套认证服务。

当前只实现独立管理员权限，所有管理员拥有相同的三项管理能力；不是完整的角色/菜单配置系统。后续升级上游时以本文件记录的固定提交比较差异。
