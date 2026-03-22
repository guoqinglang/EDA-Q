"""
Unit tests for Q-EDA domain models.
"""

import pytest
from qeda.models.common import Point2D, BoundingBox
from qeda.models.component import ComponentDefinition, ComponentCategory, ComponentParameter, ParameterType
from qeda.models.topology import Topology, TopologyType, Node, NodeType, Edge
from qeda.models.design import Design, DesignState


class TestPoint2D:
    def test_creation(self):
        p = Point2D(x=1.0, y=2.0)
        assert p.x == 1.0
        assert p.y == 2.0

    def test_addition(self):
        a = Point2D(x=1.0, y=2.0)
        b = Point2D(x=3.0, y=4.0)
        c = a + b
        assert c.x == 4.0
        assert c.y == 6.0

    def test_distance(self):
        a = Point2D(x=0.0, y=0.0)
        b = Point2D(x=3.0, y=4.0)
        assert a.distance_to(b) == pytest.approx(5.0)


class TestBoundingBox:
    def test_contains(self):
        bb = BoundingBox(
            min_point=Point2D(x=0.0, y=0.0),
            max_point=Point2D(x=10.0, y=10.0),
        )
        assert bb.contains(Point2D(x=5.0, y=5.0))
        assert not bb.contains(Point2D(x=15.0, y=5.0))

    def test_intersects(self):
        a = BoundingBox(min_point=Point2D(x=0, y=0), max_point=Point2D(x=10, y=10))
        b = BoundingBox(min_point=Point2D(x=5, y=5), max_point=Point2D(x=15, y=15))
        c = BoundingBox(min_point=Point2D(x=20, y=20), max_point=Point2D(x=30, y=30))
        assert a.intersects(b)
        assert not a.intersects(c)


class TestTopology:
    def test_create_grid(self):
        topo = Topology.create_grid(3, 4, spacing_um=500.0)
        assert topo.topology_type == TopologyType.GRID
        assert len(topo.nodes) == 12
        assert topo.num_qubits == 12
        assert topo.grid_rows == 3
        assert topo.grid_cols == 4
        assert len(topo.edges) > 0

    def test_create_linear(self):
        topo = Topology.create_linear(5)
        assert topo.topology_type == TopologyType.LINEAR
        assert len(topo.nodes) == 5
        assert len(topo.edges) == 4

    def test_neighbors(self):
        topo = Topology.create_linear(3)
        mid_node = topo.nodes[1]
        neighbors = topo.neighbors(mid_node.node_id)
        assert len(neighbors) == 2

    def test_adjacency(self):
        topo = Topology.create_grid(2, 2)
        adj = topo.to_adjacency_dict()
        assert len(adj) == 4
        for node_id, neighbor_ids in adj.items():
            assert len(neighbor_ids) >= 1


class TestComponentDefinition:
    def test_parameter_validation(self):
        param = ComponentParameter(
            name="width",
            param_type=ParameterType.FLOAT,
            default=0.02,
            min_value=0.005,
            max_value=0.1,
        )
        assert param.validate_value(0.05)
        assert not param.validate_value(0.001)
        assert not param.validate_value(0.2)

    def test_default_values(self):
        comp = ComponentDefinition(
            name="Test",
            category=ComponentCategory.QUBIT,
            parameters=[
                ComponentParameter(name="a", default=1.0),
                ComponentParameter(name="b", default=2.0),
            ],
        )
        defaults = comp.default_values()
        assert defaults == {"a": 1.0, "b": 2.0}


class TestDesign:
    def test_create_empty(self):
        d = Design(name="test")
        assert d.name == "test"
        assert d.state == DesignState.DRAFT
        assert d.num_components == 0

    def test_add_remove_component(self):
        from qeda.models.component import ComponentInstance
        d = Design(name="test")
        comp = ComponentInstance(definition_id="abc", name="Q0")
        d.add_component(comp)
        assert d.num_components == 1
        assert d.get_component_by_name("Q0") is not None
        assert d.remove_component(comp.instance_id)
        assert d.num_components == 0

    def test_serialization_roundtrip(self):
        d = Design(name="roundtrip_test")
        json_str = d.model_dump_json()
        d2 = Design.model_validate_json(json_str)
        assert d2.name == "roundtrip_test"
        assert d2.design_id == d.design_id
