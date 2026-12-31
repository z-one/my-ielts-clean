# 项目理解与快速响应指南

本文基于当前仓库源码整理。用于后续开发时快速建立上下文；功能变化后应同步更新。源码优先于历史 README 和本文。

## 1. 项目定位

这是一个个人ielts学习 Web 应用，采用前后端分离结构。核心业务是按章节、分组进行词汇拼写训练，记录学习进度、关注等级，并进行词汇考试；同时提供听力、阅读、写作、语法和口语页面。

- 前端：Vue 3、Vite 4、Vue Router 4、Pinia、VueUse、UnoCSS，混用 TypeScript 和 JavaScript。
- 后端：Python、FastAPI、Pydantic 2、同步 SQLAlchemy 2、JWT 认证。
- 数据库：配置默认使用 PostgreSQL，代码兼容 SQLite 连接；Docker 使用 PostgreSQL 15。
- 部署：Nginx 托管前端构建产物，并代理 `/api/` 到 FastAPI。
- 当前仓库没有 `.codegraph/`，无需使用或自行创建 CodeGraph 索引。

## 2. 阅读顺序与目录地图

新增管理端位于 `admin/`，基于 RuoYi-FastAPI v2.1.0 Vue3 组件裁剪适配，入口为 `/admin/`。部署、初始化管理员及功能范围见 [admin/README.md](admin/README.md)，上游来源见 [admin/UPSTREAM.md](admin/UPSTREAM.md)。管理 API 位于 `backend/app/api/admin.py`，管理员独立存储与鉴权，不替换学习账号；菜单由 `/api/admin/getRouters` 提供，含词条管理、章节词量统计、章节与分组、词库导入导出、用户管理、邀请码管理、操作日志。管理端图表用无依赖的 `admin/src/components/BarChart.vue`（横向柱状图，支持指标切换、点击联动）。

首次进入建议依次阅读：`frontend/src/main.ts` → `frontend/src/api/index.js` → `frontend/src/services/vocabulary.js` → `frontend/src/services/sync.js` → 目标页面 → 对应后端 API、schema、model。

| 路径 | 用途 |
| --- | --- |
| `frontend/src/main.ts` | 创建 Vue、Pinia、Hash 路由和路由守卫 |
| `frontend/src/App.vue` | 页头、页面容器和页脚 |
| `frontend/src/pages/` | 页面与部分静态学习数据；文件系统自动生成路由 |
| `frontend/src/components/TheHeader.vue` | 主导航及账户交互入口 |
| `frontend/src/stores/auth.js` | 登录、注册、用户信息、退出及登录后同步 |
| `frontend/src/api/index.js` | fetch 封装、Bearer token、各业务 API 客户端 |
| `frontend/src/services/vocabulary.js` | 词库加载、格式转换、缓存、自定义词及静态兜底 |
| `frontend/src/services/sync.js` | 章节、单词、设置、考试记录同步 |
| `frontend/src/services/autoSync.js` | `sync-needed` 事件及节流同步 |
| `frontend/src/composables/useSync.js` | 登录状态、章节变化时加载数据的组合式函数 |
| `frontend/src/styles/main.css`、`frontend/uno.config.ts` | 全局样式、原子样式配置 |
| `backend/app/main.py` | FastAPI 入口、建表、CORS、注册路由、健康检查 |
| `backend/app/config.py`、`database.py` | 环境配置、数据库连接与请求级 Session |
| `backend/app/api/` | 业务路由，直接执行数据库查询与写入 |
| `backend/app/schemas/`、`models/` | Pydantic 请求响应结构、SQLAlchemy 表结构 |
| `backend/app/core/deps.py`、`security.py` | 当前用户依赖、密码与 token 处理 |
| `backend/scripts/` | 词库导入、章节同步、元数据和旧用户数据迁移 |
| `docker/` | Compose、Dockerfile、Nginx、PostgreSQL 初始化及运维文档 |

前端通过 `vite-plugin-pages` 生成路由，通过插件自动导入 Vue/VueUse API、composables 和组件。看到未显式 import 的 `ref`、`computed` 等，先检查 `vite.config.ts`，不要直接认定是遗漏。`~/` 指向 `frontend/src/`。

## 3. 功能与定位入口

公共词维护：`admin/src/views/ielts/vocabulary/index.vue` → `backend/app/api/admin_vocabulary.py`。词条管理筛选支持来源 + 章节联动下拉，章节选项由 `/api/admin/vocabulary/chapter-options` 按真实词条分组统计，选中即刷新列表。旧 `/api/vocabulary/words` 写入入口也要求管理员。个人词日额度：`core/vocabulary_quota.py`、`models/vocabulary_quota.py`，成功增删改合计每日10次，北京时间零点重置；额度与业务变更同事务。单用户学习情况与拼错榜：`admin/src/views/ielts/users/stats.vue`（入口在用户管理行内）→ `backend/app/api/admin_user_stats.py`，含概览、error_count 拼错榜及管理员「设为重点」接口（改 focus_level，配合学习端重点词练习页面巩固）。章节词量统计：`admin/src/views/ielts/vocabulary/Stats.vue`（词条管理页工具栏入口，路由 `/ielts/vocabulary-stats`），复用 `/api/admin/vocabulary/chapter-options` 的 word_count 画柱状图，支持按来源筛选、排序、点击柱条带 `source`/`chapter` query 跳回词条管理联动筛选；章节联动下拉用 `placement="bottom-start"` + 禁用 popper `flip`（`.chapter-select-popper` 限宽）固定在下方，避免空间不足翻到右上方。单用户章节汇总：`/api/admin/users/{user_id}/chapter-stats`（按 chapter_name 聚合 WordProgress 的学习词数、正误、正确率、错词数、重点词数），stats.vue 内用 BarChart 按指标切换展示，点击柱条以 `chapter` 参数联动过滤 `/error-words`；该接口支持 `chapter` 查询参数。

| 需求或问题 | 优先查看 |
| --- | --- |
| 首页和模块入口 | `frontend/src/pages/index.vue`、`components/TheHeader.vue` |
| 登录、注册、登录态丢失 | `pages/login/index.vue`、`pages/register/index.vue`、`stores/auth.js`、`api/index.js`、`backend/app/api/auth.py` |
| 词汇训练、分页、筛选、键盘交互、计数 | `pages/vocabulary/index.vue` |
| 关注/重点单词练习 | `pages/vocabulary/important.vue` |
| 词汇搜索 | `pages/vocabulary/search.vue`、`searchBackendVocabulary`、后端 `vocabulary.py` |
| 添加自定义词、重复检测、编辑删除 | `createBackendCustomWords`、后端 `vocabulary.py` 的 `find_existing_visible_word` 和 custom-words 路由 |
| 考试选词、校验、成绩保存 | `pages/exam/index.vue`、`services/sync.js`、后端 `api/exams.py` |
| 听力语料与关键词 | `pages/listening.vue`、`pages/listening/`；注意父页面与子页面的路由布局关系 |
| 另一组听力练习页面 | `pages/ielts/index.vue`、`practice.vue`、同目录 JSON |
| 阅读词汇 | `pages/reading/index.vue`、`reading538words.js` |
| 写作句子训练 | `pages/writing/index.vue`、`100sentences.js` |
| 语法、口语 | `pages/grammar/index.vue`、`pages/speaking/index.vue` |
| 音频、静态资源缺失 | 页面音频路径构造、`frontend/public/`、`scripts/restore-assets.mjs` |

`vocabulary/index.vue` 是体积较大的业务页面。常用定位符：`loadVocabularyData`、`loadChapter`、`loadChapterWordProgress`、`saveProgress`、`saveSingleWordProgress`、`validateInput`、`onInputKeydown`、`setWordFocusLevel`、`addNewWord`、`clearProgress`。

## 4. 核心数据流与约定

### 4.1 词库内容与进度是两套数据

- 内容：`VocabularyChapter`、`VocabularyWord`，通过 `/api/vocabulary/*` 获取。
- 用户状态：`ChapterProgress`、`WordProgress`，分别通过 `/api/chapters/*`、`/api/words/*` 获取。
- 页面使用 `word.id` 与进度记录的 `word_id` 合并；不要把单词文本或数组下标替代为稳定 ID。
- 前端单词的 `word` 是字符串数组，包含可接受的变体。数据库保存主词与 JSON 文本形式的 `word_variants`；后端负责序列化。
- 前端常用 camelCase（`correctCount`、`focusLevel`），API 使用 snake_case（`correct_count`、`focus_level`）。调整字段时同时检查转换函数、schema 和 model。
- 页面数据形状为：`vocabulary[chapterName].words[groupIndex][wordIndex]`。分组本身是数组，并附加 `group.label` 属性；修改克隆、缓存和序列化逻辑时应核对该属性是否保留。

### 4.2 章节加载与缓存

主训练页先调用 `loadChapterDetailsWithCache()` 获取目录，再按选择的章节调用 `loadChapterWords()`，最后合并该章用户进度；并非启动即请求全量词汇。

`loadBackendVocabulary()` 是另一条加载路径：未传章节时会按目录请求所有章节，合并进度；失败时返回静态 `pages/vocabulary/vocabulary.js` 的克隆，并标记 `fromFallback: true`。考试页面使用此服务。重点词页面使用 `loadImportantVocabulary()`，通过 `/api/vocabulary/important-words` 一次获取当前用户可见的重点词及进度，不加载全量词库；练习修改调用单词 PUT 接口，仅提交当前词的变更字段，同一词的保存串行执行。主训练页直接使用分章加载函数，不能假设它也有同样的静态兜底。

| localStorage 键 | 用途 |
| --- | --- |
| `access_token` | Bearer token |
| `vocabulary_chapter` | 上次选择的章节 |
| `vocabulary_chapter_status` | 章节状态映射 |
| `vocabulary_progress` 相关章节键 | 游客/兼容路径的本地单词进度；具体后缀以调用处为准 |
| `vocabulary_words_per_page` | 每页分组数；名称虽然写 words，训练页实际按组分页 |
| `vocabulary_chapter_details_cache_v1` | 目录缓存，TTL 7 天 |
| `vocabulary_chapter_words_cache_v1` | 分章内容缓存，TTL 30 分钟 |
| `exam_records` | 本地考试记录 |

缓存目前没有按用户区分。章节内容缓存的 `savedAt` 是整个缓存对象共用；更新一章会刷新对象时间。排查自定义词可见性、换号残留或内容更新延迟时，检查缓存键、清除入口和当前用户。

### 4.3 保存与同步

- 登录：`authStore.login()` → 获取 token → `fetchUser()` → `initializeSync()` 加载章节状态和用户设置；单词进度在章节加载时获取。
- 主训练页：登录用户直接向后端保存单词进度；游客走本地进度路径。Enter/Tab 等交互涉及单词提交，先查 `saveSingleWordProgress` 和键盘处理函数。
- 自动同步服务监听 `sync-needed` 事件，处理章节状态和用户设置；`setCurrentChapter()` 是兼容空入口，不负责定时同步单词。
- 章节状态：`not_learned`、`learned`、`completed`、`mastered`。
- 关注等级：0 普通、1 关注、2 重点。训练页 `MASTERY_COUNT = 10` 用于掌握隐藏逻辑。
- 考试记录先写本地，登录时异步提交服务器；加载远端记录会写回本地。不能把本地写入成功等同于服务器持久化成功。
- 退出只清理认证数据，保留学习进度等本地数据。

### 4.4 数据表

| 表 | 关键含义 |
| --- | --- |
| `users` | 用户名、邮箱、密码哈希、激活状态 |
| `vocabulary_chapters` | 目录、音频名、数量、排序；`source + chapter_name` 唯一 |
| `vocabulary_words` | 章节、分组、单词变体、释义、例句、来源、归属用户 |
| `chapter_progress` | 用户 + 章节 + 状态 |
| `word_progress` | 用户 + 单词 ID + 章节 + 拼写、计数、关注状态 |
| `user_settings` | 每用户一条，分页、自动播放、显示释义 |
| `exam_records` | 用户、时间、成绩、JSON 文本形式的单词明细 |

后端可见词查询按 `source` 区分：`system`、`youdao` 对外可见；登录用户还可见归属于自己的词。自定义词固定章节名由前端常量 `CUSTOM_CHAPTER_NAME` 定义为 `23 - 自添加生词`。目录详情默认只查询 system/youdao，与 `/chapters` 的自定义章节追加逻辑不同。

## 5. API 速查

注册现要求一次性 `invitation_code`，通过 `invitation_codes` 表原子核销，与用户创建一起提交。生成及部署方法见 [backend/INVITATION_REGISTRATION.md](backend/INVITATION_REGISTRATION.md)。实现入口：`core/invitations.py`、`models/invitation.py`、`scripts/create_invitation.py`。缺省没有可用码时不能注册，已有账号登录保持原流程。

以下路径相对于 `VITE_API_BASE_URL`。后端 `/docs` 可查看实际 schema。

| 前缀 | 主要操作 |
| --- | --- |
| `/api/auth` | POST `/register`、POST `/login`（表单）、GET `/me` |
| `/api/vocabulary` | GET `/chapters`、`/chapter-details`、`/words?chapter_name=...`、`/search?q=...`；POST `/words`、`/words/batch`；POST/PUT/DELETE `/custom-words` 相关路径 |
| `/api/chapters` | GET `/progress`、GET `/{chapter_name}/progress`、PUT `/{chapter_name}/status`、POST `/batch-update` |
| `/api/words` | GET `/progress?chapter=...`、GET `/{chapter_name}/progress`、PUT `/{word_id}/progress`、POST `/sync`、POST `/batch-update` |
| `/api/settings` | GET、PUT |
| `/api/exams` | POST、GET，GET `/{exam_id}` |
| `/health` | 进程健康响应；没有检查数据库连通性 |

HTTP 客户端默认把响应解析为 JSON；涉及 204 空响应时应检查 `request()` 的解析行为。认证、字段校验、状态码的真实约束以对应后端依赖和 schema 为准。

## 6. 本地运行与验证

前端声明 `pnpm@8.6.0`，Docker 也使用 pnpm 和 `pnpm-lock.yaml`。仓库同时存在 npm lock，修改依赖前应明确维护策略，避免无意更新两套锁文件。

前端在 `frontend/` 执行：

```powershell
pnpm install --frozen-lockfile
pnpm dev
```

开发服务端口 3333。API 地址由 `VITE_API_BASE_URL` 决定；Vite 没有配置 `/api` 开发代理，前后端分开运行时需正确设置 API 地址。Vite 环境变量属于构建配置，改生产值需要重建前端。

后端在 `backend/` 执行，建议先创建并激活虚拟环境：

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

先检查 `backend/.env.example` 和配置字段，使用本机数据库配置 `.env`。已有 `.env` 时保留现有内容，不覆盖、不在文档记录凭据。主要变量：`DATABASE_URL`、`SECRET_KEY`、`ACCESS_TOKEN_EXPIRE_MINUTES`、`CORS_ORIGINS`、`ENVIRONMENT`。导入 `app.main` 就会连接数据库并执行 `create_all`，所以导入它不是纯静态检查。

可用前端检查命令：

```powershell
pnpm exec vitest run
pnpm typecheck
pnpm lint
pnpm build
```

现有测试主要是模板基础断言和 `TheCounter` 组件测试，不能代表词汇、同步、考试业务覆盖。未发现后端自动化测试套件。本文整理期间未安装依赖、启动服务或执行上述检查，运行可用性仍需实际验证。

## 7. Docker、资源与导入

从仓库根目录启动：

```powershell
docker compose -f docker/docker-compose.yml --env-file docker/.env up -d --build
```

执行前需准备 `docker/.env`；数据库连接主机在 Compose 网络中是 `postgres`。前端宿主端口由 `FRONTEND_PORT` 决定，Compose 默认 80，不能仅凭 README 的 8080 示例判断。后端仅 expose 8000，由 Nginx 转发；PostgreSQL 端口默认发布为 5432。

PostgreSQL 数据保存在命名卷；后端另有源码、data、日志挂载。后端源码挂载会覆盖镜像相应目录。运维细节看 `docker/OPERATIONS.md`。不要为了普通重启删除数据卷。

资源恢复脚本 `frontend/scripts/restore-assets.mjs` 要求 `frontend/asset-packages/parts/public-assets.zip.*` 存在，合并后解压到 public。当前检出的前端目录未见 `asset-packages`，不能假设 `pnpm assets:restore` 可运行。Docker 构建也未调用恢复脚本。

导入工具只作为定位入口；先阅读参数与写入行为，再对目标数据库执行：

- `import_static_vocabulary.py`：静态词库导入。
- `import_youdao_wordbook_raw.py`、`import_youdao_wordbook_cleaned.py`：有道数据导入；raw 脚本包含删除已有数据的路径。
- `sync_vocabulary_chapters.py`：章节目录同步。
- `migrate_vocabulary_metadata.py`：词库元数据迁移。
- `import_sqlite_user_data.py`：旧 SQLite 用户数据迁移。

依赖中虽含 Alembic，但当前文件清单未见标准 Alembic 迁移目录。`create_all` 不能替已有表自动补齐字段；改 model 后应制定兼容迁移方案。

## 8. 已确认的注意点

这些是源码观察，本次未修改业务实现：

1. `main.ts` 的公开页面数组包含 `/`，并用 `to.path.startsWith(page)` 判断，因此所有普通路径都会匹配公开页面；路由守卫实际无法限制访问。后端认证依赖仍是独立的校验层。
2. `config.py` 有 `CORS_ORIGINS`，但 `main.py` 实际硬编码 `allow_origins=["*"]`，配置值未用于构建中间件。
3. API 的 `authAPI.logout()` 使用 `/login` 直接跳转，Pinia 的 `logout()` 则清状态；项目使用 Hash 路由，排查退出跳转时需区分调用路径。
4. 历史 `backend/START.md` 有 SQLite、定时同步和集成待办描述，部分已与当前实现不一致；不要直接按勾选框判断功能是否完成。
5. 缓存与学习进度键未按用户命名，退出仍保留数据；跨账户问题需要同时看本地状态与后端用户过滤。

## 9. 后续响应工作法

1. 先看 `git status --short` 和本文，再根据需求表定位页面与服务。
2. 若以后出现 `.codegraph/`，先用 CodeGraph 查询；否则使用 `rg` 定位符号。
3. 先辨别问题属于内容数据、用户进度、页面状态还是缓存，避免只改一处导致覆盖。
4. 改字段时沿“页面 → service → API client → backend API → schema → model”检查；确认是否需要数据迁移。
5. 对训练交互重点验证：切章、Enter/Tab、错误与正确计数、关注筛选、刷新恢复、游客/登录行为。
6. 涉及词库数据刷新，检查目录缓存和章节内容缓存是否都需要失效。
7. 按改动范围运行检查，报告实际运行结果；不要以模板测试通过推断业务完整。
8. 新增入口、改变同步策略、配置或部署方式后，更新本文相关段落。

管理端图表约定：章节词量柱条跳转始终携带该条目的 source 与 chapter，避免全部来源下同名章节混合；正确率使用固定 100% 刻度，无答题记录显示破折号；柱条支持 Tab 聚焦及 Enter/空格操作。管理员调整重点等级后重新加载章节汇总。

学习情况页词汇列表支持「全部错词 / 重点词汇」切换，与章节筛选组合并重置分页。`/api/admin/users/{user_id}/error-words?focus_only=true` 返回该用户全部 focus_level=2 的重点词（包括 error_count=0 的词），默认仍返回错词；取消重点后刷新筛选结果及章节汇总。
