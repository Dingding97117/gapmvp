# 文献缺口与选题助手（Gap）

面向硕士 / 博士研究生的内部研究工具：从一批中英文 PDF 文献中提取可核验证据，识别研究缺口，生成候选选题，并输出研究计划写作脚手架、证据包与 AI 使用记录。

> 学术红线：不生成论文正文 / 章节，不代写，不提供 AI 改写 / 降重，不生成实验数据 / 图表；研究思路、创新点、论证与结论必须由用户本人完成。

## 当前状态

- 形态：MVP-1，本地单用户，无账号体系（账号 / 管理员 / 多租户在 MVP-2）。
- 已验证：Mock 全链路、真实 `deepseek-flash` 全链路（58 篇 → 4 缺口 / 4 选题）、本地 OCR（macOS）、证据原文校验、研究计划写作脚手架、模型设置、证据包 / AI 使用记录 / 额度。
- 未完成：独立 Test / Accept 验收；公网账号与数据隔离；Linux 服务器 OCR。

## 快速开始（本地）

```bash
cd mvp
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/make_sample_pdfs.py
SHORT_DRAFT_ENABLED=false OCR_ENABLED=true \
  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000 。

模型配置：

- 右上角「模型设置」可配置 OpenAI 兼容模型（Base URL / 模型名 / Key），Key 只写入本机 `mvp/.model_config.json`（0600）。
- 也可用环境变量 `DEEPSEEK_API_KEY` / `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL`。
- 不要提交 `.deepseek_key`、`.model_config.json` 或 `mvp/data/`。

详细说明见 [`mvp/README.md`](mvp/README.md)。

## 推到 GitHub

先在 GitHub 网页新建仓库（建议 Private），不要勾选自动生成 README。然后在本目录执行：

```bash
cd /Users/dingjie/Desktop/gap
git init
git add .
git status              # 确认没有 .model_config.json / .deepseek_key / mvp/data
git commit -m "MVP-1: evidence-chain workbench"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

如果 `git status` 里出现 `mvp/.model_config.json`、`mvp/.deepseek_key` 或 `mvp/data/`，先不要 commit，检查 `.gitignore` 是否生效。

## 临时公网演示（GitHub Codespaces）

> 适用于老师 / 同学短期查看真实网站；Codespace 停止后链接失效。当前无登录，**任何拿到链接的人都能看到并删除项目、消耗模型额度**，只用于短期演示。

1. 把本仓库推到 GitHub（建议先 Private）。
2. 在仓库页面点 **Code → Codespaces → Create codespace on main**。
3. Codespace 会自动安装依赖（`.devcontainer/devcontainer.json`）。
4. 终端运行：

```bash
cd mvp
OCR_ENABLED=false SHORT_DRAFT_ENABLED=false \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

5. 打开 Codespace 的 **Ports** 面板，找到 8000，右键 → **Port Visibility → Public**。
6. 复制 `https://<codespace>-8000.app.github.dev` 链接，填到本 README 的“演示链接”处，发给老师。
7. 演示结束：停止 / 删除 Codespace，链接失效。

说明：

- Codespaces 是 Linux，**不能运行 macOS Vision OCR**；请上传文本型 PDF，或使用内置示例文献。
- SQLite 与上传文件在 Codespace 内是临时的，重建 / 删除即丢失。
- 如需真实模型：在 GitHub **Settings → Codespaces → Secrets** 添加 `DEEPSEEK_API_KEY`（以及 `DEEPSEEK_BASE_URL=https://api.deepseek.com`、`DEEPSEEK_MODEL=deepseek-flash`），不要把 Key 写进仓库。
- 建议把额度设为较小值（如 ¥5）并只做短期演示。

**演示链接：(https://psychic-invention-p7qg94j4pqwrfr9g9-8000.app.github.dev/)。

## 测试报告

- 开发自测报告：[`TEST_REPORT.md`](TEST_REPORT.md)
- 独立 Test 报告位：`tests/report.md`（尚未由独立 Test 填写，不能视为验收通过）

## 文档

| 文件 | 内容 |
| --- | --- |
| [`01-需求确认清单.md`](01-需求确认清单.md) | 需求与范围 |
| [`02-产品形态说明书.md`](02-产品形态说明书.md) | 产品形态与流程 |
| [`03-竞品分析报告.md`](03-竞品分析报告.md) | 竞品与机会 |
| [`04-PRD.md`](04-PRD.md) | 产品需求文档 |
| [`05-交互原型.html`](05-交互原型.html) | 交互原型（可本地打开） |
| [`06-原型试用脚本.md`](06-原型试用脚本.md) | 试用脚本 |
| [`07-开发计划.md`](07-开发计划.md) | MVP-1 开发计划 |
| [`08-学术红线合规对照.md`](08-学术红线合规对照.md) | 红线合规对照 |

## 已知限制

- MVP-1 为本地单用户，无登录、无多用户数据隔离；公网演示链接等于把全部项目管理权限交给访问者。
- OCR 仅支持 macOS；Linux / Codespaces 需关闭 OCR。
- SQLite 与上传文件为本地 / 临时存储，不适合正式多用户部署。
- Mock 只验证证据链，不判断文献与研究方向是否相关；真实结果需配置真实模型并确保语料与方向匹配。
- 短草稿为 RED-05 条件功能，默认关闭；老师确认前不得用于正式提交。
