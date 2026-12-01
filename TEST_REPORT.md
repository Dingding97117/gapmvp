# 测试报告（开发自测）

> 本报告由 Dev 侧执行并记录，用于课程演示与问题追踪。它不是独立 Test 的验收报告，也不能替代 `tests/report.md` 的正式验收结论。

- 对应版本：`mvp/ v0.14`
- 测试日期：2026-12-01
- 执行人：Claude Code（Dev 角色）
- 环境：macOS，Python 3.9.6，FastAPI 0.103.2，Uvicorn 0.23.2，SQLite；Mock Provider + 真实 `deepseek-flash`
- 测试方式：接口调用、数据库核对、真实模型运行、浏览器（headless Chrome）截图与 DOM 检查

## 用例与结果

| # | 用例 | 操作 / 命令 | 实际结果 | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 服务启动与健康检查 | `GET /api/health` | `status=ok`；返回 DeepSeek / 自定义模型配置状态 | 通过 |
| 2 | Mock 全链路 | 上传 20 篇内置示例 PDF → `POST /run`（mock） | 20 篇解析、20 篇摘要、5 条缺口、5 个选题；证据经原文校验 | 通过 |
| 3 | 本地 OCR | 上传 20 篇 image-only PDF → `POST /run`（mock） | 本地 Vision OCR 后 20 篇解析、5 条缺口、5 个选题；文档标记 `ocr_used` | 通过 |
| 4 | 真实模型全链路 | 项目 6，58 篇 PDF，Provider=`custom`，模型 `deepseek-flash` | 58 篇摘要、4 条缺口、4 个选题；173 条 claim 中 134 条核验通过；402,968 tokens；319.5s | 通过 |
| 5 | 证据原文校验（中文空格） | 对 A7 文献截图中的 3 条引文调用 `locate_quote` | 3 条均定位到第 1 页；英文伪造引文仍返回未找到 | 通过 |
| 6 | 模型设置保存 / 清除 | `PUT /api/model-config`、`DELETE /api/model-config` | 保存后 `custom_configured=true`；配置权限 600；清除后恢复 false | 通过 |
| 7 | Provider 自动切换 | 在「模型设置」保存后观察运行面板 | Provider 自动切到自定义模型；清除后回退 Mock | 通过 |
| 8 | Mock 结果提示 | 打开 Mock 运行的项目结果页 | 显示「Mock 演示模式」提示，说明结果不代表真实研究判断 | 通过 |
| 9 | 研究计划写作脚手架 | `POST /plan/scaffold` | 9 个模块；每模块含问题 / 结构 / 证据 / 建议字数 / 自查；5 条已核验证据 | 通过 |
| 10 | 研究方向修改 | `PUT /api/projects/{id}`，界面「修改方向」 | 保存成功，刷新后保留；下一次分析生效 | 通过 |
| 11 | 计划填写不限字数 | `PUT /plan` 写入 6000 字文本后 `GET /plan` | 6000 字原样返回；测试后清空 | 通过 |
| 12 | 导出与证据包 | `GET /export?format=json/md`、`GET /evidence-pack` | JSON / Markdown / HTML 均返回；证据包包含页码与核验状态 | 通过 |
| 13 | UI 布局 | 1440px / 1100px 截图 | 无横向溢出；研究计划、模型设置、Mock 提示显示正常 | 通过 |
| 14 | 失败恢复 | 模型名错误 / 空内容 / 中文空格三类故障 | 分别通过改模型名、提高 `max_tokens`、CJK 忽略空白匹配修复 | 通过 |
| 15 | 多选逐个上传 | 选择多个 PDF 上传 | 前端逐个发送请求；单个失败不影响其他文件；413 提示压缩或减少数量 | 通过 |
| 16 | 单篇文献删除 | `DELETE /api/projects/{id}/documents/{document_id}` | 数据库记录、页面 / 摘要 / 证据及磁盘文件移除；运行中返回 409 | 通过 |
| 17 | 2 篇最低门槛 | 2 篇示例 PDF → Mock 运行 | 完成，4 缺口 / 4 选题 | 通过 |
| 18 | 单篇失败续跑 | 模拟第 2 篇摘要失败，3 篇项目继续 | 2 篇成功结构化，运行说明记录失败原因，未中断 | 通过 |
| 19 | 研究计划脚手架扩展 | `POST /plan/scaffold` | 9 模块均返回 6–8 个问题、3–5 条段落提示、最多 3 条证据；页面显示「段落安排」 | 通过 |

## 修复记录

| 问题 | 根因 | 处理 |
| --- | --- | --- |
| 模型名 `deepseek` 被拒绝 | 接口只支持 `deepseek-flash` / `deepseek-v4-pro` | 模型设置改为 `deepseek-flash` |
| 「模型返回空内容」 | reasoning tokens 计入 `max_tokens`，1400 上限被占满 | 摘要 / 缺口 / 选题上限提高到 12000 |
| 中文引文 `quote_not_found` | PDF 提取在中文词间插入空格 | CJK 引文忽略全部空白后匹配，字符序列仍须一致 |

## 已知限制

- 无登录、无多用户数据隔离；公网临时链接会暴露全部项目与操作权限。
- OCR 仅支持 macOS；Linux / Codespaces 需关闭 OCR。
- SQLite 与上传文件为本地 / 临时存储。
- Mock 只验证证据链，不判断文献与研究方向是否相关。
- 独立 Test / Accept 尚未执行，本报告不等于验收通过。

## 结论

上述开发自测用例通过；真实 `deepseek-flash` 已完成一次 58 篇全链路。正式验收仍需独立 Test 按 `07-开发计划.md` 的 AC-01–AC-18 执行，并由用户终裁。
