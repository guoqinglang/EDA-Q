"""
Unit tests for the event bus system.
"""

import pytest
from qeda.core.events import (
    EventBus,
    EventPriority,
    DesignCreatedEvent,
    ComponentAddedEvent,
    SimulationCompleted,
)


class TestEventBus:
    def test_subscribe_and_publish(self):
        bus = EventBus()
        received = []

        def handler(event: DesignCreatedEvent):
            received.append(event)

        bus.subscribe(DesignCreatedEvent, handler)
        bus.publish(DesignCreatedEvent(design_name="test"))

        assert len(received) == 1
        assert received[0].design_name == "test"

    def test_unsubscribe(self):
        bus = EventBus()
        received = []

        def handler(event: DesignCreatedEvent):
            received.append(event)

        unsub = bus.subscribe(DesignCreatedEvent, handler)
        bus.publish(DesignCreatedEvent(design_name="a"))
        unsub()
        bus.publish(DesignCreatedEvent(design_name="b"))

        assert len(received) == 1

    def test_priority_ordering(self):
        bus = EventBus()
        order = []

        bus.subscribe(DesignCreatedEvent, lambda e: order.append("low"), EventPriority.LOW)
        bus.subscribe(DesignCreatedEvent, lambda e: order.append("high"), EventPriority.HIGH)
        bus.subscribe(DesignCreatedEvent, lambda e: order.append("normal"), EventPriority.NORMAL)

        bus.publish(DesignCreatedEvent(design_name="test"))

        assert order == ["high", "normal", "low"]

    def test_different_event_types(self):
        bus = EventBus()
        design_events = []
        sim_events = []

        bus.subscribe(DesignCreatedEvent, lambda e: design_events.append(e))
        bus.subscribe(SimulationCompleted, lambda e: sim_events.append(e))

        bus.publish(DesignCreatedEvent(design_name="d1"))
        bus.publish(SimulationCompleted(job_id="j1"))
        bus.publish(DesignCreatedEvent(design_name="d2"))

        assert len(design_events) == 2
        assert len(sim_events) == 1

    def test_global_handler(self):
        bus = EventBus()
        all_events = []

        bus.subscribe_all(lambda e: all_events.append(type(e).__name__))
        bus.publish(DesignCreatedEvent(design_name="x"))
        bus.publish(ComponentAddedEvent(component_id="c1"))

        assert len(all_events) == 2

    def test_clear(self):
        bus = EventBus()
        received = []
        bus.subscribe(DesignCreatedEvent, lambda e: received.append(e))
        bus.clear()
        bus.publish(DesignCreatedEvent(design_name="after_clear"))
        assert len(received) == 0
