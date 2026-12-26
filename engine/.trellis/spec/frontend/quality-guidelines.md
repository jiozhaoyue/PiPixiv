# 前端质量门禁

1. **单入口中英双语 i18n 一等公民**：所有 UI 界面、设置页与提示文案必须通过语言词典渲染（严禁拆出硬编码双份静态 HTML），并配套自动化词典键对等性与无缺译测试。
2. **唯一深色主题**：所有新增界面与视觉产物默认深色高对比度配色，禁止重新引入浅色分支。
3. **无头浏览器验收**：UI 改动后须用后台无头浏览器/CDP 脚本覆盖桌面与移动端视口并检查 DOM/计算样式与 console 错误（注意部分无头 Chromium 存在约 535px 最小视口限制，窄屏断言优先使用 CDP `Emulation.setDeviceMetricsOverride`）。
4. 界面与构建均遵循 `darriousliu/PiPixiv` 原生 Compose Multiplatform 工程规范，零外部 CDN 散落手写页面。
