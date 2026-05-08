"""知识图谱单元测试。"""

import pytest

from backend.core.knowledge_graph import KnowledgeGraph, Entity, EntityType, RelationType


class TestKnowledgeGraph:
    def test_create_entity(self) -> None:
        kg = KnowledgeGraph()
        e = kg.create_entity("张三", EntityType.CHARACTER, {"age": 16})
        assert kg.entity_count == 1
        assert e.name == "张三"

    def test_get_entity(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, entity_id="z3")
        assert kg.get_entity("z3") is not None
        assert kg.get_entity("nonexistent") is None

    def test_update_entity(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, entity_id="z3")
        kg.update_entity("z3", properties={"location": "青云门"})
        assert kg.get_entity("z3").properties["location"] == "青云门"

    def test_remove_entity_cascades_relations(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        kg.create_entity("B", EntityType.CHARACTER, entity_id="b")
        kg.create_relation("a", "b", RelationType.TRUSTS)
        assert kg.relation_count == 1
        kg.remove_entity("a")
        assert kg.entity_count == 1
        assert kg.relation_count == 0

    def test_create_relation(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        kg.create_entity("B", EntityType.CHARACTER, entity_id="b")
        r = kg.create_relation("a", "b", RelationType.TRUSTS)
        assert kg.relation_count == 1
        assert r.is_active

    def test_relation_validation(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        with pytest.raises(ValueError, match="不存在"):
            kg.create_relation("a", "nonexistent", RelationType.TRUSTS)

    def test_deactivate_relation(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        kg.create_entity("B", EntityType.CHARACTER, entity_id="b")
        kg.create_relation("a", "b", RelationType.TRUSTS, relation_id="r1")
        kg.deactivate_relation("r1")
        rel = kg.get_relation("r1")
        assert not rel.is_active

    def test_query_entities(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, entity_id="z3")
        kg.create_entity("青云门", EntityType.LOCATION, entity_id="qym")
        chars = kg.query_entities(entity_type=EntityType.CHARACTER)
        assert len(chars) == 1

    def test_search(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, entity_id="z3")
        kg.create_entity("青云门", EntityType.LOCATION, entity_id="qym")
        results = kg.search("青云")
        assert len(results) == 1
        assert results[0].name == "青云门"

    def test_dump_and_load(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, {"age": 16}, entity_id="z3")
        kg.create_entity("李四", EntityType.CHARACTER, entity_id="l4")
        kg.create_relation("z3", "l4", RelationType.TRUSTS)
        dump = kg.dump()
        kg2 = KnowledgeGraph.load(dump)
        assert kg2.entity_count == 2
        assert kg2.relation_count == 1
        assert kg2.get_entity("z3").name == "张三"
