# 开源复用与反造轮子指南

1. 涉及协议解析、文件格式编解码、压缩归档、加密鉴权、电子书生成或媒体转码时，优先复用成熟开源依赖（如 `ebooklib`、`cryptography`、`keyring`、`gallery-dl`、`gppt`、`ffmpeg`/`mkvmerge`、`onnxruntime`）。
2. 自研代码聚焦业务编排、账号池健康分、串行刷新纪律、双层隔离规则与标准化契约；适配器层按需混合复用成熟库与受控 `httpx` 实现。
3. 严禁手写无维护的 EPUB XML 模板、自制 XOR 加密或自定义通用解析器替代成熟库。
