# 版本变更记录

> 上半部分是「当前版本对照表」，每次版本变更同步更新；下半部分是变更记录，只追加、旧记录不删改。

## 当前版本对照表

| 文件         | 当前版本 | 最后更新       | 上一版快照 |
| ---------- | ---- | ---------- | ----- |
| （示例）PRD.md | v0.1 | 2026-11-28 | —     |
| 01-需求确认清单.md | v0.6 | 2026-12-01 23:58 | versions/01-需求确认清单_v0.5_1201.md |
| 02-产品形态说明书.md | v0.5 | 2026-12-01 23:58 | versions/02-产品形态说明书_v0.4_1201.md |
| 03-竞品分析报告.md | v0.3 | 2026-11-29 15:23 | versions/03-竞品分析报告_v0.2_1129.md |
| 04-PRD.md | v0.6 | 2026-12-01 23:58 | versions/04-PRD_v0.5_1201.md |
| 05-交互原型.html | v0.2 | 2026-11-29 15:23 | versions/05-交互原型_v0.1_1129.html |
| 06-原型试用脚本.md | v0.4 | 2026-12-01 23:58 | versions/06-原型试用脚本_v0.3_1201.md |
| 07-开发计划.md | v0.5 | 2026-12-01 23:58 | versions/07-开发计划_v0.4_1201.md |
| 08-学术红线合规对照.md | v0.2 | 2026-11-29 16:00 | versions/08-学术红线合规对照_v0.1_1129.md |
| mvp/ | v0.14 | 2026-12-02 00:10 | versions/mvp_v0.13_1202/（代码、静态资源、脚本、README、.gitignore） |

## 变更记录格式

## v<号> — YYYY-MM-DD HH:MM

- 变更文件：
- 变更原因：
- 对应 dialog.md 记录：
- 回滚方法：从 versions/ 复制 <文件名>*v<上一版本号>*<MMDD> 回项目根，去掉版本与日期后缀

## 记录区

（新记录追加在下方）  

## v0.1 — 2026-11-29 13:48

- 变更文件：01-需求确认清单.md（新建）
- 变更原因：完成 3 轮需求访谈与 1 次范围澄清，形成需求确认清单 v0.1（待用户确认）
- 对应 dialog.md 记录：2026-11-29 13:36–13:47 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## v0.2 — 2026-11-29 13:55

- 变更文件：01-需求确认清单.md
- 变更原因：用户变更 H-05（需要账号体系）与 H-02（CNKI、万方接入）；调研后确定 CNKI 手动上传、万方官方开放平台 OAuth2/APPKEY、账号体系最小范围
- 对应 dialog.md 记录：2026-11-29 13:53–13:55 各条
- 回滚方法：从 versions/ 复制 01-需求确认清单_v0.1_1129.md 回项目根，去掉版本与日期后缀

## v0.3 — 2026-11-29 13:57

- 变更文件：01-需求确认清单.md
- 变更原因：用户确认 v0.2（账号体系最小范围认可；其余内容确认）；万方订阅授权确认为「无」，本期不接入官方开放平台，万方文献改为手动上传，原 A-16 不纳入验收
- 对应 dialog.md 记录：2026-11-29 13:57 各条
- 回滚方法：从 versions/ 复制 01-需求确认清单_v0.2_1129.md 回项目根，去掉版本与日期后缀

## 02 v0.1 — 2026-11-29 14:02

- 变更文件：02-产品形态说明书.md（新建）
- 变更原因：用户选定产品形态 H「向导式选题工作台」，形成形态说明书 v0.1
- 对应 dialog.md 记录：2026-11-29 14:00–14:02 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 02 v0.2 — 2026-11-29 14:03

- 变更文件：02-产品形态说明书.md
- 变更原因：用户确认 v0.1；FD-01 至 FD-06 按默认建议确认；仅更新确认状态与确认记录，实质内容未变
- 对应 dialog.md 记录：2026-11-29 14:03 各条
- 回滚方法：从 versions/ 复制 02-产品形态说明书_v0.1_1129.md 回项目根，去掉版本与日期后缀

## 03 v0.1 — 2026-11-29 14:08

- 变更文件：03-竞品分析报告.md（新建）
- 变更原因：根据 01 v0.3、02 v0.2 与用户竞品分析要求，完成 31 个竞品 / 项目的公开资料调研、行业普遍能力、定位图、机会清单与来源 v0.1
- 对应 dialog.md 记录：2026-11-29 14:05–14:08 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 03 v0.2 — 2026-11-29 14:10

- 变更文件：03-竞品分析报告.md
- 变更原因：用户确认 v0.1；仅更新确认状态与确认记录，实质内容未变
- 对应 dialog.md 记录：2026-11-29 14:10 各条
- 回滚方法：从 versions/ 复制 03-竞品分析报告_v0.1_1129.md 回项目根，去掉版本与日期后缀

## 04 v0.1 — 2026-11-29 14:13

- 变更文件：04-PRD.md（新建）
- 变更原因：基于 01 v0.3、02 v0.2、03 v0.2 编写 PRD v0.1，含开发目标、用户故事、P0/P1/P2 待办、DoD、质量验收、主要流程、所需数据、风险与依赖、错误与边界、验收责任、追溯表
- 对应 dialog.md 记录：2026-11-29 14:11–14:13 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 04 v0.2 — 2026-11-29 14:23

- 变更文件：04-PRD.md
- 变更原因：独立评审 24 条问题（7 Critical / 15 Major / 2 Minor）全部处理；清除所有待定标记；新增成稿编辑、证据定位、角色、Key/成本、Consent、数据实体、错误恢复与验收用例
- 对应 dialog.md 记录：2026-11-29 14:11–14:23 各条
- 回滚方法：从 versions/ 复制 04-PRD_v0.1_1129.md 回项目根，去掉版本与日期后缀

## 04 v0.3 — 2026-11-29 14:25

- 变更文件：04-PRD.md
- 变更原因：用户确认 v0.2；仅更新确认状态与确认记录，实质内容未变
- 对应 dialog.md 记录：2026-11-29 14:25 各条
- 回滚方法：从 versions/ 复制 04-PRD_v0.2_1129.md 回项目根，去掉版本与日期后缀

## 05 v0.1 — 2026-11-29 14:33

- 变更文件：05-交互原型.html（新建）
- 变更原因：按 04-PRD.md v0.3 制作单文件交互原型；覆盖登录 / 项目、文献导入（自备文件清单 + 模拟检索）、授权、快速 / 深度、进度 / 暂停、结构化、缺口 / 证据定位 / 核验、选题 / 比较 / 选定、对话、开题 / 正文生成 / 编辑 / 保存 / 导出、审阅包、历史 / 删除、管理员、成本与异常；内置原型自检
- 验证：Chrome headless 自检 pass=true、issues=0、无 JS 错误；主流程脚本通过
- 对应 dialog.md 记录：2026-11-29 14:28–14:33 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 06 v0.1 — 2026-11-29 14:33

- 变更文件：06-原型试用脚本.md（新建）
- 变更原因：为 05 原型编写试用脚本：11 个任务、观察点、访谈问题、问题记录表、严重度与修改流程
- 对应 dialog.md 记录：2026-11-29 14:28–14:33 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 07 v0.1 — 2026-11-29 14:36

- 变更文件：07-开发计划.md（新建）
- 变更原因：按用户要求，基于 04 PRD v0.3 / 05 原型，编制 MVP-1 核心链路开发计划；定义范围、技术栈、目录、数据模型、流水线、API、UI、Mock/DeepSeek、测试、三权分立与验收标准
- 对应 dialog.md 记录：2026-11-29 14:35–14:36 各条
- 回滚方法：首版无上一版快照；如需废弃，从项目根移除本文件并在 dialog.md 登记原因（禁止 rm -rf）

## 学术红线修订 — 2026-11-29 15:10

- 变更文件：01 v0.4、02 v0.3、03 v0.3、04 v0.4、05 v0.2、06 v0.2、07 v0.2、08 v0.1（新建）
- 变更原因：教师补充学术红线 8 条；删除开题报告 / 论文正文 / 章节生成、AI 改写降重、数据图表与长文生成；改为研究计划提纲、证据包 / 质询材料、AI 使用记录 / 声明、红线守卫
- 验证：05 原型 Chrome headless 自检 pass=true、issues=0、无 JS 错误；主流程脚本通过
- 对应 dialog.md 记录：2026-11-29 15:02 各条
- 回滚方法：分别从 versions/ 复制 01 v0.3、02 v0.2、03 v0.2、04 v0.3、05 v0.1、06 v0.1、07 v0.1 回项目根，去掉版本与日期后缀；08 v0.1 为首版，废弃需在 dialog.md 登记原因

## 红线补充 — 2026-11-29 15:23

- 变更文件：01 v0.4、02 v0.3、03 v0.3、04 v0.4、05 v0.2、06 v0.2、07 v0.2、08 v0.1
- 变更原因：用户选择 ≤200 字短草稿（条件，待老师确认 RED-05）与后台按用户周期额度（不固定 ¥50）；同步文档、原型、试用脚本、开发计划与合规对照
- 验证：05 原型 Chrome headless 自检 pass=true、issues=0、无 JS 错误
- 对应 dialog.md 记录：2026-11-29 15:17–15:23 各条
- 回滚方法：同「学术红线修订」记录的快照；短草稿条件与额度改动未改变 01–08 版本号，仍为待确认稿

## 用户确认 — 2026-11-29 15:26

- 确认文件：01 v0.4、02 v0.3、03 v0.3、04 v0.4、05 v0.2、06 v0.2、07 v0.2、08 v0.1
- 确认范围：用户确认当前文档修改；短草稿 RED-05 仍待老师确认，默认关闭；额度按用户周期后台配置
- 对应 dialog.md：2026-11-29 15:26 各条
- 回滚方法：无内容变更；如需修改走版本流程

## MVP v0.1 — 2026-11-29 15:33

- 变更文件：`mvp/`（FastAPI 应用、SQLite、pypdf、Mock/DeepSeek、单页 UI、示例 PDF 脚本、README、requirements-dev、mvp/CHANGELOG）
- 变更原因：按 `07-开发计划.md` v0.2 完成 MVP-1 核心链路；补齐研究计划提纲、证据包 / AI 使用记录、后台按用户周期额度；修复 Mock 误取示例 PDF 免责声明
- 验证：20 篇示例 + Mock → 5 条缺口 / 5 个选题；证据原文校验通过；`/plan`、`/ai-usage`、`/ai-declaration`、`/evidence-pack`、`/quota` 通过；UI 在 headless Chrome 加载
- 对应 dialog.md：2026-11-29 15:26–15:33 各条
- 回滚方法：首版无快照；后续按 `mvp/CHANGELOG.md` 的版本记录回滚；代码修改前复制 `mvp/` 到 `versions/mvp_<版本>_<MMDD>/`（按 07 §11 目录版本规则）

## MVP v0.2 — 2026-11-29 15:39

- 变更文件：`mvp/`（短草稿条件功能、UI、README、CHANGELOG）
- 变更原因：用户要求打开短草稿；新增 `POST /api/projects/{id}/plan/short-drafts`，模板生成 9 条 ≤200 字短草稿；当前服务以 `SHORT_DRAFT_ENABLED=true` 启动
- 验证：`short_draft_enabled=true`；9 条草稿，最长 171 字；UI JS 语法通过；服务健康
- 说明：老师尚未确认 RED-05；短草稿仅试用，必须用户改写，不得直接提交；默认配置仍为 false
- 对应 dialog.md：2026-11-29 15:39 各条
- 回滚方法：将 `SHORT_DRAFT_ENABLED` 设为 false 并以关闭状态重启；`mvp/CHANGELOG.md` 保留 v0.1/v0.2 记录

## OCR 新增 — 2026-11-29 16:00

- 变更文件：01 v0.5、02 v0.4、04 v0.5、06 v0.3、07 v0.3、08 v0.2、`mvp/` v0.3
- 变更原因：用户试用发现部分 PDF 为扫描 / OCR 内容，未能识别；新增本地 macOS Vision OCR（中英文、离线、不上传第三方）
- 实现：`mvp/scripts/ocr_pdf.swift` + `scripts/build_ocr.sh` + `bin/ocr_pdf`；pypdf 无文本时 OCR；文档标记 `ocr_used`；UI 显示 OCR 标记
- 验证：20 篇 image-only PDF 上传 → 本地 OCR → 20 篇 parsed、5 缺口 / 5 选题；UI OCR 标记存在；无第三方上传
- 对应 dialog.md：2026-11-29 15:54–16:00 各条
- 回滚方法：设置 `OCR_ENABLED=false` 并重启；文档回滚到上一版快照

## UI 美化 — 2026-11-29 16:09

- 变更文件：`mvp/` v0.4（仅 `static/index.html` 样式）
- 变更原因：用户反馈放大页面时右侧文字拥挤，并要求增加清华紫元素；加入清华紫主色（`#660874`）、浅紫背景与紫色交互态；≤1280px 侧栏折为顶部双列、≤1100px 单列，结果字段 `auto-fit minmax(220px,1fr)`，增大行高与内边距
- 验证：1440px / 1100px 截图检查，无横向溢出；`node --check` JS 通过；功能未变；额度已置为「不限」
- 对应 dialog.md：2026-11-29 16:02–16:09 各条
- 回滚方法：从 `versions/` 复制 UI 快照回 `mvp/static/index.html`；本次仅样式改动，亦可直接还原 CSS 变量与媒体查询块

## 研究计划写作脚手架 — 2026-11-29 16:16

- 变更文件：`mvp/` v0.5（`app/plan_scaffold.py` 新建、`app/main.py`、`app/schemas.py`、`static/index.html`、README、CHANGELOG）
- 变更原因：用户希望输入研究选题后自动生成研究计划各模块草稿、字数按一般研究计划。因该要求与 RED-05 / RED-02 冲突（等于代写研究计划全文），改为合规的「写作脚手架」：每模块给要回答的问题、建议结构、已核验证据、建议字数区间与自查项，不生成正文。
- 实现：`POST /api/projects/{id}/plan/scaffold`；选题保存到 `research_plans.sections_json._topic`；前端选题输入 + 自动生成 + 9 模块脚手架；模板生成，不调用大模型。
- 验证：9 个模块、5 条已核验证据；1440 / 1100 截图无横向溢出；选题保存与刷新读取通过；JS/Python 语法检查通过。
- 对应 dialog.md：2026-11-29 16:14–16:16 各条
- 回滚方法：从 `versions/mvp_v0.4_1129/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG 回 `mvp/`；文档 01–08 未改

## DeepSeek Key 本地配置与研究方向可修改 — 2026-11-29 16:24

- 变更文件：`mvp/` v0.6（`app/config.py`、`app/db.py`、`app/main.py`、`app/schemas.py`、`static/index.html`、README、`.gitignore`、CHANGELOG）
- 变更原因：用户要求配置 DeepSeek Key 并保留 Mock / DeepSeek 可选；项目研究方向创建后不可修改。
- 实现：Key 读取优先级为环境变量 `DEEPSEEK_API_KEY` > 本地 `mvp/.deepseek_key`（建议 600，已加入 `.gitignore`）；不写库 / 浏览器 / 日志。新增 `PUT /api/projects/{id}` 可修改 `name` / `direction`；项目标题右侧新增「修改方向」内联编辑。Provider 下拉保留 Mock / DeepSeek，配置 Key 并重启后 DeepSeek 可选。
- 验证：Key 文件占位测试 `configured=True` 后已删除，当前 `provider_configured=false`；方向修改 PUT、界面保存、刷新保留均通过；JS / Python 语法检查通过。
- 说明：未在聊天中接收或保存真实 Key；真实 DeepSeek 调用待用户本机写入 Key 后重启验证。
- 对应 dialog.md：2026-11-29 16:22–16:24 各条
- 回滚方法：从 `versions/mvp_v0.5_1129/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`；文档 01–08 未改

## 07 开发计划同步 Key 配置 — 2026-11-29 16:25

- 变更文件：07-开发计划.md v0.4
- 变更原因：v0.6 新增 `mvp/.deepseek_key` 本地 Key 回退，07 原文「API Key 只从环境变量读取」已不准确；同步约束、DeepSeek Provider 配置与变量表。
- 变更内容：Key 读取改为「环境变量优先，未设置时读取 `mvp/.deepseek_key`（600，已加入 `.gitignore`），不写代码 / 日志 / 数据库 / 浏览器」。
- 对应 dialog.md：2026-11-29 16:25 条
- 回滚方法：从 `versions/07-开发计划_v0.3_1129.md` 复制回 `07-开发计划.md` 并去掉版本后缀

## 研究计划填写区不限字数 — 2026-11-29 16:31

- 变更文件：`mvp/` v0.7（`app/main.py`、`static/index.html`、README、CHANGELOG）
- 变更原因：用户要求研究计划草稿不限制字数。AI 无上限生成属于 RED-05 / RED-02，不能放开；经用户选择，改为去掉「我的填写」的服务端 5000 字 / 栏截断，用户本人可自由展开。
- 变更内容：`PUT /plan` 保存 notes 不再截断；UI 标注「填写区不限字数」；AI 短草稿仍 ≤200 字 / 栏且默认关闭。
- 验证：6000 字测试文本保存后 GET 原样返回，测试后已清空；JS / Python 语法检查通过。
- 对应 dialog.md：2026-11-29 16:29–16:31 各条
- 回滚方法：从 `versions/mvp_v0.6_1129/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`

## 用户自行配置模型入口 — 2026-11-29 16:43

- 变更文件：`mvp/` v0.8（`app/model_config.py` 新建、`app/llm.py`、`app/main.py`、`app/pipeline.py`、`app/schemas.py`、`static/index.html`、README、`.gitignore`、CHANGELOG）
- 变更原因：用户要求增加用户自行配置模型的入口，支持 Mock / DeepSeek 之外的自定义 OpenAI 兼容模型。
- 实现：右上角「模型设置」弹窗，可填显示名称 / Base URL / 模型名 / API Key，支持保存、测试连接、清除；配置写入 `mvp/.model_config.json`（600，已 gitignore），Key 不返回浏览器 / 不写数据库 / 日志。Provider 下拉新增「自定义模型」。LLM 层抽出 `OpenAICompatProvider`，DeepSeek 作为子类。
- 验证：配置保存 / 清除、文件权限 600、健康状态切换、Provider 启用 / 禁用、界面保存 / 清除通过；本地 mock `/chat/completions` 验证通用 Provider；JS / Python 语法通过。测试配置已清除，当前 `custom_configured=false`。
- 对应 dialog.md：2026-11-29 16:38–16:43 各条
- 回滚方法：从 `versions/mvp_v0.7_1129/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`；删除 `app/model_config.py`

## Mock 提示与 Provider 自动切换 — 2026-11-29 16:55

- 变更文件：`mvp/` v0.9（`static/index.html`、README、CHANGELOG）
- 变更原因：用户试用发现缺口 / 选题与研究方向无关。排查确认本次 run 使用 Mock，且 58 篇语料以 AI 与劳动力 / 就业为主，与「企业数字化」方向不匹配；Mock 不判断方向相关性。
- 变更内容：保存自定义模型后自动把 Provider 切到该模型；结果页新增「Mock 演示模式」提示，说明结果不代表真实研究判断，并引导配置真实模型、切换 Provider、确保语料相关。
- 验证：Mock 项目结果页提示显示；保存模型后 Provider=custom、提示文案正确；清除配置后回退 Mock；JS 语法检查通过；测试配置已清除。
- 对应 dialog.md：2026-11-29 16:52–16:55 各条
- 回滚方法：从 `versions/mvp_v0.8_1129/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`

## 修复推理模型空内容 — 2026-12-01 14:40

- 变更文件：`mvp/` v0.10（`app/llm.py`、README、CHANGELOG）
- 变更原因：用户使用 `deepseek-flash` 分析，完成 28 篇后失败「模型返回空内容」。复现确认：reasoning tokens 计入 `max_tokens`，摘要上限 1400 被 reasoning 占满，`message.content` 为空、`finish_reason=length`。
- 变更内容：摘要 1400 → 12000；研究缺口 3200 → 12000；候选选题 3200 → 12000；空内容错误信息增加 `finish_reason`。
- 验证：真实 `deepseek-flash` 对 A3 文献跑通 `provider.summarize`，返回合法 JSON，completion 2930 tokens / total 7647；1400 上限复现空内容。
- 说明：推理 token 会增加成本；若仍空内容可换 `deepseek-v4-pro` 或继续调大上限。
- 对应 dialog.md：2026-12-01 14:36–14:40 各条
- 回滚方法：从 `versions/mvp_v0.9_1201/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`

## 修复中文引文空格误判 — 2026-12-01 15:08

- 变更文件：`mvp/` v0.11（`app/parsing.py`、README、CHANGELOG）
- 变更原因：用户截图显示 A7 文献多条证据 `unverified / 页码未定位 / quote_not_found`，但引文内容真实存在于原文。复现确认 PDF 提取在中文词间插入空格（「服务业 向」「适 应性」），原 `locate_quote` 只做空白归一化，无法匹配无空格引文。
- 变更内容：对含 CJK 的引文增加「去掉全部空白」的回退匹配；仍要求字符序列完全一致，不做改写 / 模糊匹配。
- 验证：截图 3 条 A7 引文均定位到第 1 页；英文伪造引文仍不通过；已有带空格引文仍通过。完整真实模型 run #14 完成 58 篇、4 缺口 / 4 选题，total 402,968 tokens、319.5s。
- 说明：修复只影响后续运行；已有结果不自动重算。
- 对应 dialog.md：2026-12-01 15:04–15:08 各条
- 回滚方法：从 `versions/mvp_v0.10_1201/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`

## GitHub 公网演示准备 — 2026-12-01 15:23

- 新增文件：根 `README.md`、`TEST_REPORT.md`、根 `.gitignore`、`.devcontainer/devcontainer.json`
- 变更原因：老师要求 GitHub 仓库 + 临时公网链接 + README + 测试报告；选择 GitHub Codespaces 运行真实 FastAPI，端口临时设为 Public。
- 说明：README 含本地运行、GitHub 推送、Codespaces 演示、模型 Key 与安全限制；TEST_REPORT 为开发自测报告，明确不等于独立 Test / Accept；根 .gitignore 排除 `mvp/data/`、`mvp/.model_config.json`、`mvp/.deepseek_key`、`.venv`、编译 OCR；devcontainer 安装依赖并生成示例 PDF。
- 验证：devcontainer JSON 语法通过；本地 README / 报告内容与 run #14、A7 证据校验结果一致；未提交任何 Key 或数据。
- 回滚方法：删除新增文件需用户确认并在 dialog.md 登记；不影响既有 01–08 与 mvp 代码。

## 多选逐个上传与文献删除 — 2026-12-01 23:54

- 变更文件：`mvp/` v0.12（`app/main.py`、`app/db.py`、`static/index.html`、README、CHANGELOG）
- 变更原因：Codespaces 公网演示时一次上传多个 PDF 触发代理层 HTTP 413；文献列表无法删除选错的文件。
- 变更内容：前端多选后逐个文件 POST，单文件失败不影响其他文件，413 给出中文提示；新增 `DELETE /api/projects/{id}/documents/{document_id}` 与列表「删除」按钮，删除数据库记录、页面 / 摘要 / 证据及磁盘文件；运行中禁止删除。
- 验证：临时项目上传 1 篇后删除，文件中磁盘移除、文献数归零；删除项目清理正常；JS / Python 语法检查通过。
- 说明：已有缺口 / 选题不会因删除文献自动重算，界面提示重新分析；单个超大文件仍可能被 Codespaces 代理拒绝。
- 对应 dialog.md：2026-12-01 23:50–23:54 各条
- 回滚方法：从 `versions/mvp_v0.11_1201/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`

## 最低文献数与失败续跑 — 2026-12-02 00:02

- 变更文件：`mvp/` v0.13（`app/config.py`、`app/main.py`、`app/pipeline.py`、`app/schemas.py`、`static/index.html`、README、CHANGELOG）；01 v0.6、02 v0.5、04 v0.6、06 v0.4、07 v0.5
- 变更原因：用户要求至少 2 篇即可分析；单个文件分析失败不应中断整次运行。
- 变更内容：`MIN_PAPERS=2`（可用 `MIN_PAPERS` 环境变量覆盖）；健康检查返回 `min_papers`；前端提示动态读取；单篇结构化失败跳过并继续，失败原因写入运行说明，全部失败才报错；完成消息显示成功结构化篇数。
- 文档同步：01 F-02 / 02 形态 / 04 PRD / 06 试用脚本 / 07 开发计划中的最低文献数改为 2，测试验收语料仍建议 20 篇以上。
- 验证：2 篇示例 PDF → Mock 全链路完成，4 缺口 / 4 选题；模拟 1 篇摘要失败 → 其余 2 篇完成，运行说明记录失败原因。
- 说明：v0.12 未单独快照，回滚到 `versions/mvp_v0.11_1201/` 后需重做 v0.12 的多选逐个上传与文献删除；研究计划 AI 短草稿上限未变。
- 对应 dialog.md：2026-12-02 00:00–00:02 各条

## 研究计划脚手架扩展 — 2026-12-02 00:10

- 变更文件：`mvp/` v0.14（`app/plan_scaffold.py`、`static/index.html`、README、CHANGELOG、TEST_REPORT）
- 变更原因：用户希望减少研究计划编辑工作量；在不生成正文的前提下，把脚手架做细。
- 变更内容：每模块问题 4 → 6–8 个；新增 3–5 条段落级写作提示；可引用证据上限 2 → 3；前端新增「段落安排」区块。
- 红线边界：仍不生成研究计划正文；AI 短草稿 ≤200 字 / 栏、默认关闭；用户填写区不限字数。
- 验证：9 个模块均返回 `paragraphs`；脚手架接口与页面渲染通过；JS / Python 语法检查通过。
- 对应 dialog.md：2026-12-02 00:05–00:10 各条
- 回滚方法：从 `versions/mvp_v0.13_1202/` 复制 `app/`、`static/`、`scripts/`、README、CHANGELOG、`.gitignore` 回 `mvp/`
