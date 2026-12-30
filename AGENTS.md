# 项目上下文入口

开始处理本仓库任务前，先阅读 [PROJECT_GUIDE.md](PROJECT_GUIDE.md)。其中记录架构、业务数据流、代码定位、启动部署和已确认的注意点。以当前源码为准；相关实现变化后同步更新指南。

## CodeGraph

如果仓库根目录存在 `.codegraph/`，理解或定位代码时先使用 CodeGraph，再使用文本搜索或读取源码。优先使用可用的 `codegraph_explore`、`codegraph_node` MCP 工具；也可执行 `codegraph explore "<问题或符号>"`、`codegraph node <符号或文件>`。

若没有 `.codegraph/`，跳过 CodeGraph；是否建立索引由用户决定。
