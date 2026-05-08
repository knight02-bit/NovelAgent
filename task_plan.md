# 任务计划：NovelAgent 框架开发

## 目标
基于设计文档，分 6 个阶段实现 NovelAgent AI 小说生成框架，每阶段末尾有可运行的验收脚本。

## 当前阶段
阶段 2

## 设计文档
`docs/2026-04-30-novelagent-design.md`

## 各阶段

### 阶段 1：核心基础 (Core Foundation)
**目标：** 搭建项目骨架，实现配置系统和事件总线
- [x] 项目脚手架：目录结构、pyproject.toml、requirements*.txt、conda environment.yml、.gitignore
- [x] 配置系统：`config/llm.json` 加载、三层引用校验（providers → models → scene_routing）、参数合并链
- [x] 事件类型定义：`SystemEvent`、`NarrativeEvent` dataclass，含所有标准事件类型枚举
- [x] 事件总线：async pub/sub、按分支/类型/时间过滤、因果链支持
- [x] 验收脚本：`python -m tests.acceptance.phase1_demo`
- **状态：** complete ✅
- **验收结果：** 19 测试通过，覆盖率 96%，验收脚本全部 [OK]
- **验收标准：**
  - `python -m tests.acceptance.phase1_demo` 输出：
    1. 配置加载成功，打印解析后的 provider/model/scene 路由信息
    2. 事件总线发布 5 个事件，2 个订阅者分别按类型过滤接收
    3. 分支隔离验证：branch_A 的事件不会被 branch_B 的订阅者收到
    4. 参数合并验证：brainstorm 场景最终参数 = {temperature: 1.2, max_tokens: 1024}
  - `pytest tests/` 全部通过，覆盖率 ≥ 75%

### 阶段 2：LLM 接入与 Agent 核心 (LLM + Agent Core)
**目标：** 实现 LLM 多厂商接入和 Agent 事件驱动循环
- [x] LLM Provider：多厂商适配器（Anthropic/OpenAI/Ollama/DeepSeek）、配置驱动场景路由、参数合并
- [x] LLMResponse 结构化输出：actions 列表，支持解析为事件
- [x] Prompt Builder：四层 prompt 组装（系统身份 → L0 世界观 → L1 章节 → 当前事件）、cache_control 标记
- [x] Agent Core：事件驱动主循环（监听 → 拼装上下文 → LLM 推理 → 发出事件）
- [x] MemPalace 集成桩（MockMemoryStack，阶段 3 替换为真实实现）
- [x] 验收脚本：`python -m tests.acceptance.phase2_demo`
- **状态：** complete ✅
- **验收标准：**
  - `python -m tests.acceptance.phase2_demo` 输出：
    1. LLM Provider 加载配置，打印各场景的路由信息（provider + model + 最终参数）
    2. Agent Core 收到 NarrativeAdvance 事件 → 调用真实 LLM → 输出 NarrativeOutput 事件
    3. 打印 prompt 分层结构（各 part 的 token 占比）
    4. 打印本次调用的 token 消耗和成本估算
  - 需要至少一个真实 API key（在 config/llm.json 中配置）
  - `pytest tests/` 全部通过，覆盖率 ≥ 75%

### 阶段 3：事件存储与知识图谱 (Event Store + KG)
**目标：** 实现事件 DAG 存储和知识图谱 CRUD
- [x] 事件存储 DAG：EventNode 链式存储、分支创建/切换、按分支/时间查询
- [x] 快照机制：BranchSnapshot、定期打快照、增量重放恢复状态
- [x] 知识图谱：6 种实体类型 CRUD（character/location/item/faction/event_marker/concept）
- [x] 关系管理：带时间窗口的关系（valid_from/valid_to）、关系类型枚举
- [x] L0-L3 记忆栈：与 MemPalace 集成（或自实现简化版）、升降级策略
- [x] 世界观版本管理：WorldState 快照、变更集存储、版本回溯
- [x] 验收脚本：`python -m tests.acceptance.phase3_demo`
- **状态：** complete ✅
- **验收标准：**
  - `python -m tests.acceptance.phase3_demo` 输出：
    1. 创建 main 分支，写入 10 个事件，打印事件链
    2. 从第 5 个事件创建 branch_A，写入 3 个事件，打印分支 DAG 结构
    3. KG 操作：创建角色"张三"、地点"京城"、关系"位于"，查询并打印实体和关系
    4. 快照：在第 5 个事件打快照，从快照恢复状态，验证 KG 一致性
    5. 世界观：创建 v1 → 修改 → v2，回溯到 v1 验证
    6. L0-L3：验证角色升降级（连续 N 章未出现 → 降级到 L2）
  - `pytest tests/` 全部通过，覆盖率 ≥ 75%

### 阶段 4：情节引擎与叙事规划 (Plot Engine + Planner)
**目标：** 实现叙事结构管理和目标驱动规划
- [ ] 结构管理器：Volume → Chapter → Scene 层级 CRUD、自动章节检测
- [ ] 伏笔追踪：ForeshadowingEntry CRUD、埋设/检测/回收状态机、到期未回收告警
- [ ] 节拍检测：分析事件流，识别激励事件/转折点/高潮
- [ ] 节奏分析：动作/对话/描写比例统计
- [ ] Planner：NarrativeGoal 数据结构、章节开始时生成 3~5 个目标、优先级排序
- [ ] 目标驱动执行：Agent Core 在 Goal 约束下执行，Goal 达成/超时状态管理
- [ ] 验收脚本：`python -m tests.acceptance.phase4_demo`
- **状态：** pending
- **验收标准：**
  - `python -m tests.acceptance.phase4_demo` 输出：
    1. 创建 Volume 1 → Chapter 1 → Scene 1~3，打印结构树
    2. 埋设 2 个伏笔，1 个在后续场景回收，1 个标记到期未回收
    3. Planner 为 Chapter 2 生成 4 个 NarrativeGoal，按 priority 排序打印
    4. Agent Core 执行 Goal 驱动的叙事生成（3 步），每步打印当前 Goal 进度
    5. 节拍检测：对已生成的事件流分析，输出"激励事件"、"转折点"位置
    6. 节奏分析：打印动作/对话/描写比例饼图数据
  - `pytest tests/` 全部通过，覆盖率 ≥ 75%

### 阶段 5：创意工具 (Brainstorming + Merge)
**目标：** 实现多模型头脑风暴和分支合并
- [ ] 头脑风暴服务：多 LLM 并行生成候选事件、不同 temperature/prompt 配置
- [ ] 一致性过滤：KG 校验（实体存在性、状态一致性）、世界观一致性、因果矛盾检测
- [ ] 过滤结果三级：通过/轻微冲突（标记）/严重冲突（过滤）
- [ ] 冲突合并：分支重复度计算、冲突点清单、自动合并无冲突部分、冲突解决记录
- [ ] Goal 合并：分支合并时 Goal 冲突检测
- [ ] 验收脚本：`python -m tests.acceptance.phase5_demo`
- **状态：** pending
- **验收标准：**
  - `python -m tests.acceptance.phase5_demo` 输出：
    1. 触发头脑风暴，3 个模型并行生成 5 个候选事件，打印原始候选池
    2. 一致性过滤：标记 2 个通过、1 个轻微冲突、2 个严重冲突（含原因）
    3. 用户选择（模拟）：选中 1 个候选，发布到事件总线
    4. 分支合并：branch_A + branch_B → branch_C，打印自动合并数、冲突列表、解决记录
    5. Goal 合并：两边各有不同 Goal，合并后打印 Goal 列表
  - `pytest tests/` 全部通过，覆盖率 ≥ 75%

### 阶段 6：GUI
**目标：** 实现全功能 Web 界面
- [ ] FastAPI 后端：REST API（CRUD 操作）+ WebSocket（实时事件推送）
- [ ] React 前端脚手架：Vite + TypeScript + 路由
- [ ] 分支 DAG 可视化：react-flow 实现，支持创建/切换/合并分支
- [ ] 正文编辑器：实时编辑 + 事件流 timeline
- [ ] 脑暴界面：触发脑暴 → 候选展示 → 一致性标记 → 选择/拖拽
- [ ] 知识图谱可视化：vis-network/cytoscape，实体高亮、关系展示
- [ ] 实体详情面板：属性编辑、关系查看、时间线回溯
- [ ] 伏笔追踪面板：伏笔列表、状态标记
- [ ] 冲突解决弹窗：合并冲突逐条展示、用户选择
- [ ] 设置页面：LLM 配置编辑（GUI 编辑 config/llm.json）
- [ ] 验收：浏览器端到端演示
- **状态：** pending
- **验收标准：**
  - 浏览器打开 `http://localhost:8080`，完成以下流程：
    1. 创建新小说，设置世界观 L0
    2. 添加 3 个角色、2 个地点到 KG
    3. 点击"推进故事"，Agent 生成叙事文本，正文区实时更新
    4. 点击"脑暴"，查看多模型候选列表，选择一个应用
    5. 创建分支，切换分支查看不同时间线
    6. 合并分支，解决冲突
    7. 查看 KG 图谱，点击实体查看详情
    8. 查看伏笔追踪面板
  - 所有 API 端点有对应测试

## 关键问题
1. MemPalace 集成深度：是直接使用 MemPalace 库，还是自实现简化版？（阶段 3 决定）
2. 前端可视化库选型：react-flow vs cytoscape.js vs vis-network（阶段 6 前决定）

## 已做决策
| 决策 | 理由 |
|------|------|
| 配置文件采用三层引用结构（providers → models → scene_routing） | 消除冗余，职责清晰 |
| JSON 格式保留 | 用户偏好，GUI 读写方便 |
| 6 阶段开发，每阶段有验收脚本 | 用户要求每阶段可直观验收 |
| Python 3.11 + conda 环境 | 设计文档指定 |
| Conventional Commits 中文描述 | 设计文档指定 |

## 遇到的错误
| 错误 | 尝试次数 | 解决方案 |
|------|---------|---------|
| （暂无） | | |

## 备注
- 随着进度更新阶段状态：pending → in_progress → complete
- 做重大决策前重新读取此计划
- 记录所有错误，避免重复
- 每个阶段完成后更新 README.md 进度表
