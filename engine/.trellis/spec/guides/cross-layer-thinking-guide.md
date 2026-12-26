# 跨层一致性指南

1. 新增数据字段或状态枚举时，同步核对 ORM（`storage/orm.py`）、`sidecar` 结构、REST `/api/v1/*` schema、WebSocket 事件与客户端消费端。
2. `cloud_status`、`file_status`、机械过滤否决与偏好软删除墓碑属四类正交语义，严禁折叠进同一个字段。
3. 新增任何功能模块必须在同一提交内打通调用链、配置项（`defaults.toml`）、错误语义与自动化单测；禁止无消费方的占位模块进入主干。
4. 所有用户可见文本（UI/CLI/文档站）必须同步维护中英双语词典或 `docs/zh/` + `docs/en/` 镜像文件。
