# Local-Dehydrator (本地脱水机)

🇺🇸 [English](README.md) | **🇨🇳 中文说明**

![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)
![Privacy](https://img.shields.io/badge/Privacy-100%25_Local-success)
![Python](https://img.shields.io/badge/Python-3.9+-blue)

> **别让大数据白嫖你的经验，用本地算力"脱水"你的智慧。**
>
> 把成百上千份杂乱 PDF 批量榨干为 2 页精华 Markdown —— 数据一个字节都不出网。

![demo](docs/demo.gif)

---

## 它解决什么问题？

在法律、文旅、咨询行业，我们手里有海量案例 PDF。直接传给 ChatGPT/Claude 存在三个致命问题：**太贵（Token 浪费）、太慢（无法批量）、不安全（数据泄露）**。

**Local-Dehydrator** 采用"本地预处理"架构，三步让你的文档变成 AI 的高浓度燃料：

```
1. 脱水 (Dehydrate)  →  100 页 PDF 提纯为 2 页核心骨架 Markdown
2. 脱敏 (Sanitize)   →  正则替换人名/金额/案号，隐私不出门
3. 供料 (Feed)       →  为 Claude Code、Cursor 或你的私有 RAG 提供极简"狗粮"
```

---

## 降维打击：方案对比

| 维度 | 直接传 ChatGPT / Claude | Local-Dehydrator |
|------|------------------------|------------------|
| **处理量** | 每次 1-5 份，手动操作 | **1000 份 PDF 扔进去，挂机过夜** |
| **数据去向** | 上传到美国服务器 | **数据永远在你的硬盘上** |
| **Token 成本** | 100%（含大量废话） | **降低 95%（仅保留核心逻辑）** |
| **输出结构** | 每次格式不同 | **Schema 驱动，格式绝对对齐** |
| **安全导出** | 无 | **内置 PII 脱敏，分级出网** |

**核心价值：数据主权 + 工业级吞吐 + 三级数据隔离。**

---

## 三大核心能力

### 1. 工业级批处理 + 终局战果简报

```
Extracting: 100%|████████████████████████████| 247/247 [12:36, 00:03/file]

  ┌──────────────────────────────────────────────────────────────┐
  │DEHYDRATION COMPLETE                                          │
  ├──────────────────────────────────────────────────────────────┤
  │  Total files................. 300  (input queue)             │
  │  Extracted................... 247  (-> vault_local/)         │
  │  Skipped (cached)............ 50  (saved ~$0.40 in tokens)  │
  │  Failed...................... 3  (check dehydrator.log)      │
  │  Elapsed..................... 12m 36s  (avg 0.15s/file)      │
  │  Engine: 🔒 Local mode (Ollama: qwen2.5)                    │
  ├──────────────────────────────────────────────────────────────┤
  │  Field Coverage                                              │
  ├──────────────────────────────────────────────────────────────┤
  │  核心目标  ██████████ 247/247 (100%)                         │
  │  本底资源  █████████░ 221/247 (89%)                          │
  │  客观约束  ████████░░ 198/247 (80%)                          │
  └──────────────────────────────────────────────────────────────┘
```

SHA-256 指纹断点续传（改名也能识别重复文件），`--concurrency 4` 并行加速，万件处理也能精准定位损坏文件。

### 2. 纯文本 Schema — 像做笔记一样定义提取结构

```markdown
# 提取结构要求 — 法律诉讼分析

请严格按照以下维度提取信息，并必须将其作为输出结果的 Markdown 二级标题（##）：

- 案件事实：案件基本事实经过与关键时间线...
- 争议焦点：双方核心分歧与法律争议点...
- 证据链条：关键证据及其证明力层级分析...
```

内置 **5 套行业模板**：法律诉讼 · 文旅规划 · 商业咨询 · 自媒体爆款 · 投资尽调。
复制一个 `.md` 文件，用人话改几行，立刻适配你的垂直领域。

### 3. 数据双轨制：金库 + 净室

```
文档 → extract → vault_local/（🔒 金库：高保真原浆，含真实金额/案号）
                       ↓
              sanitize-md（安全导出）
                       ↓
              vault_sanitized/（☁️ 净室：PII 脱敏，可安全出网喂公共模型）
```

**金库永远不被污染。** 脱敏是独立的"安全导出"工序。

---

## 快速开始

```bash
git clone https://github.com/wanger127/local-dehydrator.git
cd local-dehydrator
pip install -r requirements.txt
```

### 30 秒体验（无需任何 LLM）

```bash
# Demo 模式：mock 引擎 + 8 并发，进度条几秒拉满
python cli.py extract input/ --demo
```

### 正式使用（本地 LLM，数据不出网）

```bash
# 1. 安装 Ollama: https://ollama.ai
# 2. 拉取模型
ollama pull qwen2.5

# 3. 提取（自动检测 Ollama，不可用时降级为 mock 并提示）
python cli.py extract input/

# 使用行业 Schema
python cli.py extract input/ --schema schemas/tourism_planning.md

# 预览不执行（打印 Schema 逻辑树 + 文件列表）
python cli.py extract input/ --dry-run

# 提取 + 同步 PII 脱敏（金库和净室一步到位）
python cli.py extract input/ --sanitize

# 强制重新提取（忽略 SHA-256 断点记录）
python cli.py extract input/ --force

# 并行提取（适合云 API 模式）
python cli.py --engine api extract input/ --concurrency 4
```

### 云端 API（需要顶级推理质量时）

```bash
# ⚠️ 此模式下文档内容会发送到第三方服务器
cp .env.example .env   # 编辑 .env 填入 API_KEY 和 API_BASE_URL
python cli.py --engine api extract input/
```

### 安全导出 & RAG 索引

```bash
# 金库 → PII 脱敏净室（可出网）
python cli.py sanitize-md

# [可选] Markdown → JSON（供 API/RAG Pipeline 消费）
python cli.py encode vault_local/

# [可选] 构建本地 FAISS 向量索引（需 pip install numpy faiss-cpu）
python cli.py build-index
```

### 行业 Schema 模板

| Schema | 适用场景 | 提取维度 |
|--------|----------|----------|
| `schemas/legal_litigation.md` | 法律诉讼 | 案件事实 / 争议焦点 / 证据链条 / 裁判逻辑 / 胜诉策略 |
| `schemas/tourism_planning.md` | 文旅规划 | 核心目标 / 本底资源 / 客观约束 / 空间策略 / 落地路径 |
| `schemas/consulting_report.md` | 商业咨询 | 行业痛点 / 竞争格局 / 商业模式 / 战略建议 / 风险矩阵 |
| `schemas/media_content.md` | 自媒体爆款 | 爆款标题 / 情绪痛点 / 核心论据 / 金句提取 / 变现钩子 |
| `schemas/due_diligence.md` | 投资尽调 | 标的概况 / 财务健康 / 增长引擎 / 合规红线 / 投资结论 |

> 复制任意 `.md` 文件，用人话改几行，即可适配你的垂直领域。

---

## PII 脱敏能力（正则引擎）

| 模式 | 命中目标 | 替换标记 |
|------|----------|----------|
| 手机号 | 1xx-xxxx-xxxx | `[PHONE_REDACTED]` |
| 身份证 | 18位公民身份号码 | `[ID_REDACTED]` |
| 银行卡 | 16-19位卡号 | `[BANK_CARD_REDACTED]` |
| 邮箱 | email@domain.com | `[EMAIL_REDACTED]` |
| 金额 | ￥/万/亿/元 | `[AMOUNT_REDACTED]` |
| 案号 | (2023)京0105民初xxx号 | `[CASE_NO_REDACTED]` |

> **注意：** 开源版采用纯正则匹配，无法识别人名、公司名等需要上下文理解的实体。
> 需要法务级上下文 NER 智能脱敏？ → 见下方 Pro 版。

---

## 项目结构

```
local-dehydrator/
├── cli.py                  # CLI 入口（含终局战果简报）
├── extractor_engine.py     # 核心提取引擎（纯文本 Schema 注入）
├── llm_router.py           # 端云双引擎 LLM 路由（隐私感知）
├── doc_parser.py           # 多格式文档解析器（PDF/Word/TXT）
├── md_sanitizer.py         # Markdown PII 正则脱敏引擎
├── embedder.py             # 本地向量化引擎（FAISS，build-index 子命令调用）
├── extraction_schema.md    # 默认提取 Schema（纯文本）
├── schemas/                # 行业 Schema 模板库（.md 纯文本）
│   ├── legal_litigation.md
│   ├── tourism_planning.md
│   ├── consulting_report.md
│   ├── media_content.md
│   └── due_diligence.md
├── prompts/                # LLM Prompt 模板
├── tests/                  # 测试套件（22 项全绿）
├── input/             # ← 把要处理的文档扔这里
├── vault_local/            # 🔒 金库（高保真提取结果）
├── vault_sanitized/        # ☁️ 净室（PII 脱敏安全导出）
└── dehydrator.log          # 错误日志（仅记录失败文件，精准排错）
```

---

## 🎁 不想折腾命令行？试试 Local-Dehydrator Pro

专为律师、咨询顾问和非技术专家打造。

| 能力 | OSS (本项目) | Pro 版 |
|------|-------------|--------|
| 批量脱水 | ✅ 命令行 | ✅ **可视化拖拽界面，无需 Python** |
| PII 脱敏 | 正则匹配 | **企业级 NER 智能脱敏**（精准抹除人名/公司名/隐蔽机构） |
| 行业 Schema | 5 套 | **20+ 套深度模板**（法律/金融/策略咨询） |
| 部署方式 | 本地 Python | **一键安装，开箱即用** |

> **Zero-Code GUI** — 拖拽即用。无需配置 Python 环境，无需记忆命令，只有纯粹的效率。
>
> **申请 Pro 版内测 / 行业合作：**
> 👉 [请填写内测申请登记表 (Waitlist)](https://jsj.top/f/EBtfLs)
> *我们将优先联络业务契合度高且有明确项目背景的伙伴。*

---

## 🏨 处理百万标的方案？了解文旅大师 AI

如果你正在进行大规模文旅规划，"脱水"仅仅是基石。我们的旗舰级行业解决方案：

- **彻底终结财务幻觉** — 内置投行级动态精算引擎。IRR、NPV 等核心指标基于严密数学逻辑，绝非 AI 随口编造。别再求着 AI 做数学题了——我们的引擎使用专业精算师验证的标准 DCF 模型。
- **智库级交付物** — 自动生成 4 个维度、麦肯锡风格的横版专业 PDF 报告，精准击中政府与投资方的决策点。
- **行业逻辑库** — 基于 5000+ 顶尖文旅案例脱水后的逻辑骨架，辅助你的空间叙事与产品策划。

> 👉 [预约 1 对 1 演示 / 获取行业解决方案](https://jsj.top/f/EBtfLs)

---

## Contact

| 渠道 | 联系方式 |
|------|----------|
| Email | dmxm393@gmail.com |
| WhatsApp | +8613717953935 |
| WeChat | hooo_fox |
| Waitlist | [Pro 版内测申请](https://jsj.top/f/EBtfLs) |
| GitHub | [Issue #1](https://github.com/wanger127/local-dehydrator/issues/1) |

## Contributing

欢迎贡献！特别欢迎：
- 新的行业 Schema 模板（PR 直接提交到 `schemas/` 目录）
- 新的文档格式支持
- Bug 修复和性能优化

## License

**AGPL-3.0** — 如果您使用本引擎对外提供 SaaS 服务，必须开源您的全部后端代码。如需商业闭源授权，请联系我们。

---

**如果这个项目帮到了你，请点个 Star ⭐ — 这是我们持续更新的最大动力！**
