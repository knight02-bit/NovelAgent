"""事件类型定义：SystemEvent、NarrativeEvent、标准事件类型枚举。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class EventType(str, Enum):
    """标准系统事件类型。"""

    # 情节引擎
    SCENE_STARTED = "SceneStarted"
    SCENE_ENDED = "SceneEnded"
    CHAPTER_PLANNING = "ChapterPlanning"

    # Agent Core
    NARRATIVE_ADVANCE = "NarrativeAdvance"
    NARRATIVE_OUTPUT = "NarrativeOutput"
    CHARACTER_STATE_CHANGED = "CharacterStateChanged"
    RELATION_CHANGED = "RelationChanged"
    PLAN_STEP_EXECUTED = "PlanStepExecuted"

    # 头脑风暴
    BRAINSTORM_REQUESTED = "BrainstormRequested"
    BRAINSTORM_CANDIDATES = "BrainstormCandidates"
    CONSISTENCY_RESULT = "ConsistencyResult"

    # 用户交互
    USER_SELECTION = "UserSelection"

    # 分支管理
    BRANCH_CREATED = "BranchCreated"
    BRANCH_MERGED = "BranchMerged"
    MERGE_CONFLICT_DETECTED = "MergeConflictDetected"
    MERGE_CONFLICT_RESOLVED = "MergeConflictResolved"

    # 知识图谱
    KG_QUERY_REQUESTED = "KGQueryRequested"
    KG_QUERY_RESULT = "KGQueryResult"
    MEMORY_TIER_CHANGED = "MemoryTierChanged"

    # Planner
    NARRATIVE_INTENT = "NarrativeIntent"


@dataclass
class EventMetadata:
    """事件元数据。"""

    timestamp: datetime = field(default_factory=datetime.now)
    randomness_seed: float = 0.0
    importance: float = 0.5
    model_used: str = ""
    cost: float = 0.0


@dataclass
class SystemEvent:
    """系统事件，所有组件通信的基础单元。"""

    type: EventType
    source: str
    payload: dict[str, Any]
    branch_id: str = "main"
    parent_event_id: uuid.UUID | None = None
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    metadata: EventMetadata = field(default_factory=EventMetadata)


@dataclass
class NarrativeEvent:
    """叙事事件，表示故事中的具体发生。"""

    chapter: int
    scene: int
    content: str
    involved_entities: list[str]
    branch_id: str = "main"
    causal_events: list[uuid.UUID] = field(default_factory=list)
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    timestamp: datetime = field(default_factory=datetime.now)
