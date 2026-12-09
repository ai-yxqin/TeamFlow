# TeamFlow — 面向研发团队的跨会议项目决策记忆与冲突管理系统

> 将分散在多次会议中的讨论沉淀为**可核实、可追溯、可持续演进**的结构化项目记忆，解决传统会议纪要“只记单场、跨会遗忘、决策变更无痕、AI 幻觉污染”的核心痛点。

📄 **[在线预览 10 页 AI 产品经理作品集 Deck (PDF)](docs/TeamFlow_AIPM_Portfolio.pdf)**

---

## 一、核心产品架构（2 次 LLM 调用 + 确定性 SQL 状态机）

```mermaid
flowchart LR
    A["会后导入转写稿<br/>(粘贴 / .txt / .md)"] --> B["转写解析器<br/>生成编号段落 [S1..Sn]"]
    B --> C["LLM Call 1: 单次 Structured Output<br/>提取摘要 / 决策冲突 / 任务更新 / 问题"]
    M[("SQLite 项目记忆<br/>active决策 / 未完成任务 / 问题")] --> C
    C --> D["确定性引用校验<br/>verify_segment_citations 防幻觉"]
    D --> E["Human-in-the-Loop 审核台<br/>冲突标红防呆 + 点击定位原文"]
    E -->|人工确认入库| F["原子 SQL 事务更新<br/>旧决策 active → superseded (v1→v2)"]
    F --> M
    M --> G["4 层确定性上下文组装"]
    G --> H["LLM Call 2: 生成会前简报<br/>6 大板块 + Context Snapshot"]
    H --> I["板块锁定保护 + 快照确认<br/>支持最新场次原子撤回回滚"]
```

### 核心设计原则
1. **不做过度拆分的 Multi-Agent**：用单次 Structured Output 替代多 Agent 串行，上下文更连贯、延迟与 Token 成本减半；记忆检索与状态流转交给确定性 SQL 事务，100% 稳定可控。
2. **代码级防幻觉与高危防呆**：大模型仅输出 `[S1..Sn]` 段落编号，后端 `verify_segment_citations` 校验编号真实性并标记 `已核实 / 待核实`；「一键采纳常规项」自动跳过 `supersede` 高危冲突卡片，强制人工拍板；`UPDATE_STATUS` 锁定原任务标题不被大模型覆盖。
3. **操作可逆（原子回滚）**：支持撤回最新一场已确认会议（`POST /api/meetings/{id}/reopen`），在同一事务内还原被替代的历史决策与任务状态，同时保留审核台历史勾选状态。

---

## 二、核心功能界面展示

### 1. 会后审核台：跨会议决策冲突拦截与原文溯源
第 2 场压测复盘推翻第 1 场方案时，左侧自动标红 `疑似冲突 · 替代旧决策`，点击卡片或 `[S编号]` 右侧平滑滚动并高亮对应发言段落。

![会后审核台冲突拦截](docs/portfolio_assets/01_conflict_review.png)

### 2. 项目记忆看板：决策版本演进（v1 → v2）与任务闭环
历史决策采用**版本化替代（`superseded`）**而非硬删除，完整保留 `v1 → v2` 演进链路；已完成任务与已解决未决问题自动归档。

![项目记忆看板](docs/portfolio_assets/02_memory_board.png)

### 3. 会前简报：4 层上下文组装与 Context Snapshot
开会前一键汇总 4 层项目记忆生成 6 大板块速览（默认仅加载结构化结论，按需勾选 Layer 4 原始转写），顶部固化 `Context Snapshot` 溯源 ID 清单；支持单板块**编辑与锁定保护**，重新生成时严格保留人工修改。

![会前简报](docs/portfolio_assets/03_briefing.png)

### 4. 第 3 场连续实测：0 冲突误报与全量引用核实
面对第 3 场包含口头玩笑干扰的会议转写稿，系统精准过滤噪音，输出 4 条全部通过 `✓ 原文已核实` 校验的候选项，冲突误报为 `0`。

![第3场实测](docs/portfolio_assets/04_meeting3_live.png)

---

## 三、V1 → V2 离线评测与工程兜底迭代

围绕自建《支付网关 V2.0 架构重构》3 场连续高仿真 ASR 测试场景（埋入跨会议推翻、当场否决提议、口头玩笑与语音同音错字 4 类边界陷阱），针对 V1 基线暴露的问题完成以下迭代：

| V1 基线暴露问题 | V2 Prompt 约束 + 工程确定性兜底 | 实测验收结果 |
| :--- | :--- | :--- |
| 引用摘录加省略号导致前端定位失败 | 改为引用 `[S1..Sn]` 段落编号 + `verify_segment_citations` 后端校验 | 3 场会议候选项**引用核实率 100%** |
| 口头重申旧方案误报 `AMEND`；问题解决漏建新决策 | V2 Prompt 增补防重申噪音与 `Q→D` 解决强制联动规则 | 噪音清零，灰度拍板同步沉淀为新决策 |
| 同负责人任务 ID 串台覆盖原任务标题；Owner 含角色括号 | Prompt 禁用负责人关联 + `_sanitize_owner` 清洗 + `UPDATE_STATUS` 锁定原 `title` | 历史任务标题零篡改，Owner 仅保留人名 |
| 常规项与冲突项混在一起批量通过 | 前端升级为「一键采纳常规项」，自动跳过 `supersede` 高危冲突卡片 | 冲突卡片强制人工逐条审核 |

---

## 四、快速启动（零 Key 开箱体验）

项目采用**零构建（Zero-Build）前端** + FastAPI 单服务架构，无需 Node.js / npm 编译环境。

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

```bash
python run.py
```

启动后在浏览器访问 `http://127.0.0.1:8000`：
- 默认以 **Smart Mock 模式** 启动（无需任何 API Key，预置空项目外壳，可直接导入转写稿体验完整闭环）。
- 如需接入真实大模型（支持任意兼容 OpenAI `chat/completions` 协议的服务），将 `.env.example` 复制为 `.env` 并填写配置，然后在页面右上角一键切换至 **Live 模式**：

```ini
LLM_MODE=mock
LLM_BASE_URL=https://api.example.com/v1
LLM_API_KEY=your_api_key_here
LLM_MODEL=your-model-name
LLM_TEMPERATURE=0.2
DATABASE_URL=sqlite:///./teamflow.db
```

---

## 五、自动化测试与评测

```bash
# 运行 8 项端到端自动化测试（含连续 3 场闭环、防幻觉校验、简报锁定、跨项目隔离、撤回回滚）
python -m pytest tests/ -v

# 运行轻量连续性指标评测脚本
python evaluation/run_eval.py
```

---

## 六、项目目录结构

```text
TeamFlow/
├── backend/
│   ├── main.py                  # FastAPI 应用入口与静态资源托管
│   ├── config.py                # 环境变量与 Mock/Live 模式管理
│   ├── database.py              # SQLAlchemy 引擎与初始项目外壳预置
│   ├── models.py                # 8 张核心 ORM 数据表
│   ├── schemas.py               # API 与 2 次 LLM Structured Output Schema
│   ├── routers/                 # system / projects / meetings / briefings 路由
│   └── services/                # 转写解析、双模式 LLM、引用核实、记忆检索、简报服务
├── frontend/                    # 零构建 ES6 模块化 SaaS 前端（审核台 / 记忆看板 / 简报）
├── docs/
│   ├── TeamFlow_AIPM_Portfolio.pdf   # 10 页 AI 产品经理作品集 Deck
│   └── portfolio_assets/             # 4 张实测页面高清截图
├── scripts/                     # 作品集 PPTX 生成脚本
├── evaluation/                  # 连续性评测脚本与说明
├── tests/                       # E2E 自动化测试集（8 passed）
├── .env.example
├── .gitignore
├── LICENSE
├── requirements.txt
└── run.py
```

## License

MIT License
