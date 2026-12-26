# 安全与隐私规范

1. **凭据保险库（Fail-Closed）**：
   - 目标规范：桌面端优先使用系统钥匙环（`keyring`）；服务端/容器采用 AEAD 加密（AES-GCM 或 Fernet，密钥来自环境变量或权限 600 密钥文件）。
   - 缺失密钥时必须直接报错退出启动，严禁静默退回 `plain:` 明文存储。
2. **脱敏红线**：`refresh_token`、`access_token`、`FANBOXSESSID`、代理密码、API Token 一律禁止出现在日志、异常文本、API 响应与测试快照中；回显仅限尾部脱敏掩码。
3. **公开仓防泄漏**：严禁提交真实抓图、真实用户配置（`pixall.toml`）、数据库文件（`*.db`）、个人画师清单、个人本机绝对路径与 Figma/MCP 私密 `fileKey`。由 `.gitignore` 与 `scripts/check_docs_i18n.py` 双重拦截。
