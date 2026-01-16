"""Tests for the message bus."""

import pytest
from council.communication.message_bus import MessageBus, MessageType, MessagePriority


class TestMessageBus:
    """Tests for MessageBus class."""

    def test_publish_and_receive(self):
        """Test publishing and receiving messages."""
        bus = MessageBus()
        received = []

        def handler(msg):
            received.append(msg)

        bus.subscribe("agent2", handler)

        bus.publish(
            from_agent="agent1",
            to_agent="agent2",
            message_type=MessageType.TASK,
            content="Build the feature"
        )

        assert len(received) == 1
        assert received[0].content == "Build the feature"

    def test_broadcast(self):
        """Test broadcast messages."""
        bus = MessageBus()
        received_1 = []
        received_2 = []

        bus.subscribe("agent1", lambda m: received_1.append(m))
        bus.subscribe("agent2", lambda m: received_2.append(m))

        bus.broadcast(
            from_agent="agent1",
            content="Important announcement"
        )

        # Agent1 shouldn't receive their own broadcast
        assert len(received_1) == 0
        # Agent2 should receive it
        assert len(received_2) == 1

    def test_message_priority(self):
        """Test message priority ordering."""
        bus = MessageBus()

        # Publish messages with different priorities
        bus.publish("a1", "a2", MessageType.INFO, "Low priority", MessagePriority.LOW)
        bus.publish("a1", "a2", MessageType.INFO, "High priority", MessagePriority.HIGH)
        bus.publish("a1", "a2", MessageType.INFO, "Normal priority", MessagePriority.NORMAL)

        messages = bus.get_pending_messages("a2")

        # Should be sorted by priority (high first)
        assert messages[0].content == "High priority"
        assert messages[1].content == "Normal priority"
        assert messages[2].content == "Low priority"

    def test_send_task(self):
        """Test sending a task message."""
        bus = MessageBus()

        message = bus.send_task(
            from_agent="pm",
            to_agent="ui",
            task_description="Build login form",
            priority=MessagePriority.HIGH
        )

        assert message.message_type == MessageType.TASK
        assert message.content == "Build login form"
        assert message.priority == MessagePriority.HIGH

    def test_ask_question(self):
        """Test asking a question."""
        bus = MessageBus()

        message = bus.ask_question(
            from_agent="ui",
            to_agent="backend",
            question="What's the API endpoint for login?"
        )

        assert message.message_type == MessageType.QUESTION
        assert "API endpoint" in message.content

    def test_handoff(self):
        """Test work handoff."""
        bus = MessageBus()

        message = bus.handoff(
            from_agent="backend",
            to_agent="ui",
            work_description="API is ready",
            context="Endpoint: POST /api/login"
        )

        assert message.message_type == MessageType.HANDOFF
        assert "API is ready" in message.content
        assert "POST /api/login" in message.content

    def test_mark_read(self):
        """Test marking messages as read."""
        bus = MessageBus()

        message = bus.publish("a1", "a2", MessageType.INFO, "Test")

        # Initially unread
        pending = bus.get_pending_messages("a2")
        assert len(pending) == 1

        # Mark as read
        bus.mark_read(message.message_id)

        pending = bus.get_pending_messages("a2")
        assert len(pending) == 0

    def test_conversation(self):
        """Test getting conversation between two agents."""
        bus = MessageBus()

        bus.publish("a1", "a2", MessageType.QUESTION, "Question 1")
        bus.publish("a2", "a1", MessageType.ANSWER, "Answer 1")
        bus.publish("a1", "a2", MessageType.QUESTION, "Question 2")
        bus.publish("a3", "a1", MessageType.INFO, "Unrelated")

        convo = bus.get_conversation("a1", "a2")

        assert len(convo) == 3
        assert convo[0].content == "Question 1"
        assert convo[1].content == "Answer 1"
        assert convo[2].content == "Question 2"

    def test_stats(self):
        """Test message bus statistics."""
        bus = MessageBus()

        bus.publish("a1", "a2", MessageType.TASK, "Task 1")
        bus.publish("a1", "a2", MessageType.QUESTION, "Question 1")

        stats = bus.get_stats()

        assert stats["total_messages"] == 2
        assert stats["messages_by_type"]["task"] == 1
        assert stats["messages_by_type"]["question"] == 1
