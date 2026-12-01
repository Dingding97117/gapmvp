# MVP 版本记录

## v0.14 — 2026-12-02

- 研究计划写作脚手架扩展：每模块问题从 4 个增加到 6–8 个；新增 3–5 条段落级写作提示（只给结构与要写什么，不生成句子）；可引用证据从最多 2 条增加到 3 条。
- UI 新增「段落安排」区块；README / 测试报告同步。
- 红线边界不变：不生成研究计划正文；AI 短草稿仍 ≤200 字 / 栏、默认关闭；用户填写区不限字数。
- 验证：9 个模块均返回 `paragraphs`；脚手架接口与页面渲染通过；JS / Python 语法检查通过。

## v0.13 — 2026-12-01

- 分析最低文献数从 20 篇改为 **2 篇**（`MIN_PAPERS=2`，可用 `MIN_PAPERS` 环境变量覆盖）；健康检查与前端提示动态读取。
- 单篇结构化失败不再中断整次运行：跳过失败文献，继续分析其余文献；失败原因写入运行说明，只有全部失败时才报错。
- 完成消息改为「成功结构化 N 篇（有效文献 M 篇）」；运行进度显示失败篇数并继续。
- 验证：2 篇示例 PDF → Mock 全链路完成，4 缺口 / 4 选题；模拟 1 篇摘要失败 → 其余 2 篇完成，运行说明记录失败原因。
- 说明：研究计划 AI 短草稿上限未变（RED-05 条件功能，≤200 字/栏，默认关闭）。

## v0.12 — 2026-12-01

- 多选上传改为逐个文件发送：避免 Codespaces 端口转发层因单次请求体过大返回 HTTP 413；每个文件单独成功 / 失败，413 给出中文提示。
- 新增单篇文献删除：`DELETE /api/projects/{id}/documents/{document_id}`；删除数据库记录、页面 / 摘要 / 证据与上传文件；分析运行中返回 409。
- 文献列表每行新增「删除」按钮；已有分析结果不会自动重算，界面提示重新分析。
- 验证：临时项目上传后删除文献，文件从磁盘移除、项目文献数归零；删除项目清理正常；JS / Python 语法检查通过。

## v0.11 — 2026-12-01

- 修复中文证据误判：PDF 文本提取常在字符间插入空格（如「服务业 向」「适 应性」），原校验只做空白归一化，导致真实引文被判 `quote_not_found`、页码未定位。
- `locate_quote` 对含 CJK 字符的引文增加「忽略全部空白」的回退匹配；仍要求字符序列与原文完全一致，不做同义改写或模糊匹配。
- 验证：截图中 A7 的 3 条引文在忽略空白后均定位到第 1 页；英文伪造引文仍返回未找到；已有带空格引文仍通过。
- 说明：该修复只影响之后的运行；已完成的运行结果不会自动重算。

## v0.10 — 2026-12-01

- 修复自定义推理模型「模型返回空内容」：`deepseek-flash` 的 reasoning tokens 计入 `max_tokens`，原摘要 1400 / 缺口与选题 3200 会被 reasoning 占满，`message.content` 为空。
- 将摘要、研究缺口、候选选题的 `max_tokens` 统一提高到 12000；空内容错误信息增加 `finish_reason`，便于判断是否被截断。
- 验证：用真实 `deepseek-flash` 对 A3 文献跑通一次 `provider.summarize`，返回合法 JSON（completion 2930 tokens，total 7647）；此前 1400 上限实测 content 为空、finish_reason=length。
- 说明：推理模型成本随 reasoning tokens 增加；如仍空内容可改用 `deepseek-v4-pro` 或继续调大上限。

## v0.9 — 2026-11-29

- 保存自定义模型配置后，Provider 自动切到「自定义模型」，避免“配了 Key 但仍在跑 Mock”。
- 结果页新增「Mock 演示模式」提示：说明规则链结果只验证证据 → 缺口 → 选题流程，不判断文献与研究方向是否相关，不代表真实研究结论。
- 提示用户：要得到与方向相关的结果，需配置真实模型并切换 Provider，同时确保导入文献与方向相关。
- 验证：Mock 项目结果页显示提示；保存模型后 Provider 自动变为 custom 且提示文案正确；清除配置后回退 Mock；JS 语法检查通过；测试配置已清除。

## v0.8 — 2026-11-29

- 新增网页「模型设置」入口：用户可自行配置 OpenAI 兼容模型（显示名称、Base URL、模型名、API Key），支持保存、测试连接、清除。
- 配置写入 `mvp/.model_config.json`（权限 600，已加入 `.gitignore`）；Key 不返回浏览器、不写数据库 / 日志。
- Provider 下拉新增「自定义模型」；配置后与 Mock / DeepSeek 并列可选。`POST /run` 与 pipeline 支持 `custom`。
- LLM 层抽出 `OpenAICompatProvider`，DeepSeek 作为其子类；自定义模型复用同一客户端。
- 新增 `GET/PUT/DELETE /api/model-config`、`POST /api/model-config/test`；`/api/health` 增加 `custom_configured` 等字段。
- 验证：配置保存 / 清除、文件权限 600、健康状态切换、Provider 下拉启用 / 禁用、界面保存 / 清除通过；本地 mock `/chat/completions` 验证通用 Provider；JS / Python 语法通过。
- 说明：真实第三方模型未调用（无 Key）；`/models` 测试不消耗 token。

## v0.7 — 2026-11-29

- 研究计划「我的填写」取消字数上限：`PUT /plan` 不再按 5000 字 / 栏截断；前端 textarea 本无 maxlength。
- UI 明确标注「填写区不限字数，可自由展开」；脚手架的建议字数仍只是参考。
- 红线边界不变：AI 短草稿仍 ≤200 字 / 栏且默认关闭；不生成研究计划正文。
- 验证：保存超长文本（>5000 字）后 GET 原样返回；JS / Python 语法检查通过。

## v0.6 — 2026-11-29

- DeepSeek Key 支持本地文件：环境变量 `DEEPSEEK_API_KEY` 优先，未设置时读取 `mvp/.deepseek_key`（建议 `chmod 600`，已加入 `.gitignore`）；Key 仍不写数据库 / 浏览器 / 日志。
- 运行面板保留 Mock / DeepSeek 下拉；配置 Key 并重启后 DeepSeek 选项自动可用。
- 项目研究方向支持修改：项目标题右侧「修改方向」内联编辑并保存；新增 `PUT /api/projects/{id}`，可改 `name` / `direction`；新方向在下一次分析时生效。
- 验证：`/api/health` 未配置时 `provider_configured=false`；方向修改 PUT 通过并刷新保留；JS / Python 语法检查通过。
- 说明：真实 DeepSeek 调用需用户本机写入 Key 后重启验证；本次未在聊天中接收或保存任何 Key。

## v0.5 — 2026-11-29

- 研究计划新增「写作脚手架」：输入 / 修改选题后自动生成 9 个模块的要回答的问题、建议结构、可引用证据（文献 + 页码 + 原文）、建议字数区间、提交前自查项。
- 新增 `POST /api/projects/{id}/plan/scaffold`；选题随计划保存（`_topic`），刷新后保留。
- 红线边界：脚手架只给写作提示与证据线索，**不生成任何正文段落**；不替用户写研究思路、创新点、论证或结论；字数区间仅为参考。
- 脚手架为模板生成（不调用大模型），生成动作以 `provider=template` 记入 AI 使用记录。
- 验证：9 个模块、5 条已核验证据；1440 / 1100 宽度截图无横向溢出；题目保存 / 刷新读取通过。
- 说明：证据按关键词粗排，引用前必须核对原文；短草稿条件功能仍默认关闭。

## v0.4 — 2026-11-29

- UI 美化：加入清华紫元素（`#660874` 主色、浅紫背景、紫色 logo / 主按钮 / 选中态 / 面板标题条 / 进度条）。
- 响应式：≤1280px 侧栏折叠为顶部双列，≤1100px 单列；结果卡片字段改为 `auto-fit minmax(220px,1fr)`；增加行高、内边距与 `overflow-wrap`，放大时右侧文字不再拥挤。
- 验证：1440px / 1100px 截图检查；布局正常，无横向溢出；功能未变。
- 额度展示：当前已设置为「不限」，可在「设置后台额度」调整。

## v0.3 — 2026-11-29

- 新增本地 macOS Vision OCR：`scripts/ocr_pdf.swift` + `scripts/build_ocr.sh` + `bin/ocr_pdf`。
- 解析流程：pypdf 无文本 / 扫描页时自动 OCR；合并页面文本；文档记录 `ocr_used`；UI 显示 OCR 标记。
- 配置：`OCR_ENABLED`、`OCR_MAX_PAGES=300`、`OCR_TIMEOUT_SEC=300`、`OCR_MIN_TEXT_CHARS=200`。
- 验证：20 篇 image-only PDF 上传 → 本地 OCR → 20 篇 parsed、5 缺口 / 5 选题；UI OCR 标记存在。
- 限制：仅 macOS；OCR 质量受扫描清晰度影响；不做云端 OCR；OCR 文本仍需人工核验。

## v0.2 — 2026-11-29

- 按用户要求打开短草稿（RED-05 条件功能）：通过 `SHORT_DRAFT_ENABLED=true` 启动；默认仍为 `false`。
- 新增 `POST /api/projects/{id}/plan/short-drafts`：模板生成 9 条 ≤200 字短草稿（当前不调用 DeepSeek），UI 支持生成 / 采用并改写。
- AI 使用记录新增 `provider=template` 的短草稿记录；不生成正文 / 章节，不改写降重。
- 验证：`short_draft_enabled=true`；9 条草稿，最长 171 字；UI JS 语法通过；服务健康。
- 说明：老师尚未确认 RED-05；短草稿仅试用，不得直接提交。

## v0.1 — 2026-11-29

- 完成 MVP-1 核心链路：PDF 上传 → 解析 → 结构化摘要 + 证据 → 原文校验 → 缺口 → 候选选题 → 导出。
- 新增研究计划提纲（仅栏目 / 问题，用户填写）；短草稿默认关闭（RED-05 待老师确认，当前不生成）。
- 新增 AI 使用记录 / 声明：模型、时间、用途、输入范围、输出摘要；可导出 Markdown。
- 新增只读证据包 HTML：选题、缺口、证据、页码、核验状态、参数、AI 记录。
- 新增后台按用户周期额度：`GET/PUT /api/quota`，`amount_cny=0` 表示不限；80% / 100% 预留。
- 修复 Mock 证据抽取误取示例 PDF 免责声明的问题（`parsing.sentence_list` 过滤 synthetic 句）。
- 示例语料：20 篇合成 PDF（`scripts/make_sample_pdfs.py`，reportlab 3.6.13，Python 3.9）。
- 验证：
  - 20 篇示例 + Mock → 5 条缺口 / 5 个选题；证据原文校验通过；无 synthetic 污染。
  - `/plan`、`/ai-usage`、`/ai-declaration`、`/evidence-pack`、`/quota` 端点通过。
  - UI 在 headless Chrome 加载；研究计划 / AI 使用 / 证据包 / 额度入口存在。
- 未完成 / 待独立 Test + Accept：
  - `mvp/tests/` 与 `tests/report.md` 由独立 Test 角色编写；本目录不包含验收测试。
  - 真实 DeepSeek 未验证（无 Key）；仅验证 Mock 全链路。
  - 短草稿未实现（老师未确认 RED-05）；默认关闭。
