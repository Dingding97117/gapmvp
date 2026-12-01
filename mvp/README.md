# 文献缺口与选题助手 — MVP-1

按 `07-开发计划.md` v0.2 实现的 MVP-1 核心链路：

**PDF 上传 → 解析 → 结构化摘要 + 证据 → 原文校验 → 研究缺口 → 候选选题 → 研究计划写作脚手架 / 证据包 / AI 使用记录 → 导出。**

研究计划页支持输入 / 修改选题后自动生成 9 个模块的**写作脚手架**：要回答的问题、建议结构、可引用证据、建议字数区间、提交前自查；只给提示，不生成正文。

## 学术红线

- 不生成论文正文、章节或开题报告全文。
- 不代写、不提供 AI 改写 / 降重 / 洗稿。
- 不生成实验数据、图表或结果。
- 选题 / 创新 / 结论标注为 AI 候选，需用户判断。
- 短草稿为 RED-05 条件功能，**默认关闭**；设置 `SHORT_DRAFT_ENABLED=true` 可打开。当前试用服务已打开；短草稿为模板生成（Mock）、每栏 ≤200 字，必须由用户改写，老师确认前不用于正式提交。
- 记录 AI 使用（模型 / 时间 / 用途 / 输入范围 / 输出摘要），可导出声明。
- 证据包包含引用、页码、核验状态、参数与 AI 记录，供质询核对。
- 中文 PDF 提取常在字符间插入空格；证据校验对中文字符串忽略空白后再匹配，但仍要求字符序列与原文一致，不放过改写或编造。

## 环境

- Python 3.9
- 依赖见 `requirements.txt`；测试 / 示例 PDF 生成见 `requirements-dev.txt`
- 默认只监听 `127.0.0.1`，本地单用户；账号 / 管理员 / 多租户不在 MVP-1
- 单项目至少 **2 篇**文本型 PDF 即可分析（建议 20–100 篇）；单篇结构化失败会跳过并继续其余文献

## 安装与运行

```bash
cd mvp
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/make_sample_pdfs.py
./scripts/build_ocr.sh          # 本地 macOS Vision OCR helper（需要 Swift/SDK）
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000 。

当前试用已打开短草稿（条件功能）：

```bash
SHORT_DRAFT_ENABLED=true .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> 如果 `reportlab` 在 Python 3.9 下安装失败，使用 `reportlab==3.6.13`（`requirements-dev.txt` 已固定）。

## 在网页配置模型（推荐）

右上角「模型设置」支持用户自行配置 OpenAI 兼容模型：

- 填写显示名称、Base URL、模型名、API Key；保存后写入 `mvp/.model_config.json`（权限 600，已加入 `.gitignore`）。
- Key 不返回浏览器、不写数据库、不写日志；页面只显示「已保存」。
- 「测试连接」调用 `GET {Base URL}/models`，不消耗 token；接口不提供 `/models` 时会提示，可保存后直接运行分析验证。
- 保存后，运行面板的 Provider 自动切到该模型，下拉显示「自定义模型（已配置）」；与 Mock / DeepSeek 并列可选。
- 清除配置会删除本地文件，自定义模型选项随即禁用。

## 配置 DeepSeek Key（可选）

网页不提供 Key 输入框，Key 只在服务端读取，不写数据库、不返回浏览器。优先级：

1. 环境变量 `DEEPSEEK_API_KEY`
2. 本地文件 `mvp/.deepseek_key`（建议权限 600，已在 `.gitignore` 中排除）

推荐在 `mvp` 目录用不回显方式写入：

```bash
read -s "?粘贴 DeepSeek Key（不回显）：" KEY
printf '%s' "$KEY" > .deepseek_key
chmod 600 .deepseek_key
unset KEY
```

写入后重启服务，右上角显示「DeepSeek 已配置」，运行面板的 Provider 下拉即可在 Mock / DeepSeek 之间选择。Key 改了也要重启。

## 上传与删除文献

- 支持一次多选 PDF；前端会**逐个文件上传**，避免 Codespaces 转发层因单次请求体过大返回 HTTP 413。
- 每个文件单独显示成功 / 失败原因；单个文件超过 50MB 会在前端直接提示。
- 文献列表每行有「删除」按钮；项目分析运行中不能删除。删除后会移除上传文件及其页面 / 摘要 / 证据，但**已有缺口与选题不会自动重算**，建议重新分析。

## 修改研究方向

项目标题右侧「修改方向」可随时编辑并保存；研究方向作为下一次分析的项目背景传入提示词，不会自动重跑已有结果。需要按新方向重算时，重新点「开始分析」。

## 配置

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `LLM_PROVIDER` | `mock` | `mock` 或 `deepseek` |
| `DEEPSEEK_API_KEY` | 空 | 真实模型 Key；环境变量优先，未设置时读取 `mvp/.deepseek_key`；不写入日志 / 数据库 / 浏览器 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `MAX_PAPERS` | `100` | 单项目上限 |
| `MAX_FILE_MB` | `50` | 单文件上限 |
| `MAX_CONCURRENCY` | `3` | LLM 并发 |
| `MAX_CHARS_PER_PAPER` | `12000` | 单篇输入上限 |
| `RUN_TIMEOUT_SEC` | `1800` | 单次运行上限 |
| `OCR_ENABLED` | `true` | 扫描件 / 无文本页本地 OCR |
| `OCR_MAX_PAGES` | `300` | 单文档 OCR 页数上限 |
| `OCR_TIMEOUT_SEC` | `300` | 单文档 OCR 超时 |
| `OCR_MIN_TEXT_CHARS` | `200` | 低于该文本量时触发 OCR |
| `PRICE_PER_1M_TOKENS` | `1.0` | 用于额度估算的单价（CNY / 1M tokens） |
| `SHORT_DRAFT_ENABLED` | `false` | RED-05 条件功能；设为 `true` 打开短草稿；当前试用服务以 true 启动 |

额度：`GET /api/quota`、`PUT /api/quota`；管理员按用户周期配置（`monthly` / `total`），`amount_cny=0` 表示不限。80% 提示、100% 暂停在流水线中预留；MVP-1 以 Mock 为主，tokens 为 0 时用量为 0。

Mock 只验证「原文证据 → 缺口 → 选题」链路，不判断文献与研究方向是否相关；结果页会显示「Mock 演示模式」提示。要按研究方向分析，请配置并选择真实模型，同时确保导入文献与方向相关。

## 研究计划写作脚手架

- 在「研究计划」页输入或修改选题，失焦 / 回车 / 点击按钮后生成 9 个模块的脚手架。
- 每个模块包含：6–8 个要回答的问题、建议结构、3–5 条段落级写作提示、最多 3 条可引用证据（已通过原文校验，附文献与页码）、建议字数区间、提交前自查项。
- 只生成写作提示与证据线索，**不生成正文**；研究思路、创新点、论证与结论由用户本人完成。
- 每个模块的「我的填写」不限字数，服务端不再按 5000 字 / 栏截断；AI 短草稿仍受 ≤200 字 / 栏的条件限制。
- 脚手架为模板生成，不调用大模型；生成动作记录在 AI 使用记录中（provider=template），便于声明。
- 建议字数区间按一般研究计划给出（如背景 400–600 字、综述 600–900 字），仅作排版参考，不是自动生成的字数。

## OCR

- 本地 macOS Vision OCR；中英文；只对无文本 / 扫描页触发；不上传第三方。
- 需先运行 `./scripts/build_ocr.sh` 生成 `bin/ocr_pdf`（Swift / macOS SDK）。
- OCR 文本写入页面文本，参与后续证据原文校验；文档标记 `ocr_used`。
- 失败 / 超时保留原文件并提示；`OCR_MAX_PAGES`、`OCR_TIMEOUT_SEC` 可调。
- OCR 质量受扫描清晰度影响，引用需人工核验。

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康状态 / DeepSeek 与自定义模型配置状态 |
| GET / PUT / DELETE | `/api/model-config` | 读取（不含 Key）/ 保存 / 清除自定义模型配置 |
| POST | `/api/model-config/test` | 测试 Base URL + Key（`GET /models`，不消耗 token） |
| GET / POST | `/api/projects` | 项目列表 / 新建 |
| GET / PUT / DELETE | `/api/projects/{id}` | 项目详情 / 修改名称或研究方向 / 删除 |
| POST | `/api/projects/{id}/papers` | 多 PDF 上传（前端逐个发送） |
| DELETE | `/api/projects/{id}/documents/{document_id}` | 删除单篇文献及其页面 / 摘要 / 证据 |
| POST | `/api/projects/{id}/sample` | 复制 20 篇示例 PDF |
| POST | `/api/projects/{id}/run` | 启动 Mock / DeepSeek / 自定义模型分析 |
| GET | `/api/projects/{id}/run` | 运行状态 |
| GET | `/api/projects/{id}/results` | 文献 / 摘要 / 证据 / 缺口 / 选题 |
| GET | `/api/projects/{id}/export?format=json\|md` | 导出结果 |
| GET / PUT | `/api/projects/{id}/plan` | 研究计划提纲 / 保存用户填写与选题 |
| POST | `/api/projects/{id}/plan/scaffold` | 按输入选题生成 9 个模块写作脚手架（问题 / 结构 / 证据 / 字数区间 / 自查，不生成正文） |
| POST | `/api/projects/{id}/plan/short-drafts` | 生成条件短草稿（≤200 字/栏，默认关闭） |
| GET | `/api/projects/{id}/ai-usage` | AI 使用记录 + 声明模板 |
| GET | `/api/projects/{id}/ai-declaration` | 下载 AI 使用声明 |
| GET | `/api/projects/{id}/evidence-pack` | 下载只读证据包 HTML |
| GET / PUT | `/api/quota` | 后台按用户周期额度 |

## 测试

Test 角色独立执行：

```bash
cd mvp
.venv/bin/pytest -q
```

测试需覆盖 07 计划 §9.1：20 篇示例、Mock 运行、证据原文校验、缺口 / 选题、导出、研究计划、AI 使用记录、证据包、额度、红线拒绝。

## 数据与隐私

- SQLite：`data/app.db`
- 上传文件：`data/uploads/`
- 示例 PDF：`data/samples/`（由脚本生成）
- 只监听本机；上传全文会发送至所选模型 Provider（Mock 不发送）；Key 只从环境变量或本地 0600 文件读取，不返回浏览器。

## 已知限制

- 扫描件 OCR 使用本地 macOS Vision；质量受扫描清晰度影响；不做云端 OCR；需先构建 `bin/ocr_pdf`。
- 中文数据库（CNKI / 万方）自动接入不支持；仅手动上传。
- 写作脚手架为模板生成，只含问题 / 结构 / 证据线索 / 字数区间，不含正文；证据匹配按关键词粗排，引用前必须核对原文。
- 自定义模型需兼容 OpenAI `/chat/completions`，并支持 `response_format={"type":"json_object"}`；不支持时该阶段会报错。`/models` 仅用于连接测试，部分厂商不提供。
- 推理型模型（如 `deepseek-flash`）的 reasoning tokens 也计入 `max_tokens`；上限过低时可能只返回 reasoning、`content` 为空。当前摘要 / 缺口 / 选题上限均设为 12000；若仍报「模型返回空内容（finish_reason=length）」，可换 `deepseek-v4-pro` 或继续调大上限。
- 短草稿为模板生成（Mock），当前试用已打开；老师未确认 RED-05 前不得用于正式提交；真实 DeepSeek 短草稿未接入。
- 真实 DeepSeek 路径需要 Key；无 Key 时 Mock 可跑通全链路。
- MVP-1 为本地单用户；账号 / 管理员 / 多租户在 MVP-2。
