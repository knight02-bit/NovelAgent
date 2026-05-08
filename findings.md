# 发现与决策

## 需求
- 构建 AI Agent 框架，用于辅助乃至主导小说生成
- 输出形式为事件（系统事件 + 叙事事件）
- 核心基础设施是知识图谱
- 支持多分支时间线（类 Git 分支管理）
- 全 GUI 交互
- 每个开发阶段可直观验收

## 研究发现
- 设计文档：`docs/2026-04-30-novelagent-design.md`（870 行完整设计）
- 项目当前状态：仅有设计文档，无代码
- MemPalace 库（GitHub）提供 KG、L0-L3 栈、语义搜索开箱即用

## 技术决策
| 决策 | 理由 |
|------|------|
| Python 3.11 + conda | LLM 生态最成熟，设计文档指定 |
| FastAPI | 异步原生，类型安全 |
| React + react-flow | 分支 DAG 可视化需求 |
| 配置文件 JSON 三层结构 | 消除冗余，providers → models → scene_routing |
| 6 阶段开发 | 用户要求每阶段可验收 |
| 每阶段末尾提供验收脚本 | 终端运行即可验证，无需 GUI |

## 组件依赖关系
```
Config (无依赖)
  ↓
Event Types (无依赖)
  ↓
Event Bus (依赖 Config + Event Types)
  ↓
LLM Provider (依赖 Config)
  ↓
Agent Core (依赖 Event Bus + LLM Provider + MemPalace)
  ↓
Event Store (依赖 Event Bus + Event Types)
  ↓
KG + L0-L3 (依赖 MemPalace)
  ↓
Plot Engine (依赖 Event Bus + Event Store + KG)
  ↓
Planner (依赖 Plot Engine + Agent Core + KG)
  ↓
Brainstorming (依赖 Agent Core + LLM Provider)
  ↓
Consistency Filter (依赖 Brainstorming + KG)
  ↓
Conflict Resolver (依赖 Event Store + KG)
  ↓
GUI (依赖所有后端组件)
```

## 遇到的问题
| 问题 | 解决方案 |
|------|---------|
| （暂无） | |

## 资源
- 设计文档：`docs/2026-04-30-novelagent-design.md`
- MemPalace：https://github.com/MemPalace/mempalace
- Anthropic Prompt Caching：https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching
- FastAPI：https://fastapi.tiangolo.com/
- react-flow：https://reactflow.dev/

---
*每执行2次查看/浏览器/搜索操作后更新此文件*
