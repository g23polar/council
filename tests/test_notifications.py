"""Tests for the notification system."""

import pytest

from council.communication.notifications import (
    NotificationManager,
    NotificationPriority,
    NotificationStatus,
)


@pytest.fixture
def notifications():
    """Create a notification manager for testing."""
    return NotificationManager()


class TestNotificationManager:
    """Tests for NotificationManager class."""

    def test_create_notification(self, notifications):
        """Test creating a notification."""
        notif = notifications.create(
            agent_id="pm",
            agent_role="Product Manager",
            title="Test",
            message="Test notification",
            priority=NotificationPriority.NORMAL
        )

        assert notif.agent_id == "pm"
        assert notif.title == "Test"
        assert notif.status == NotificationStatus.UNREAD

    def test_notify_question(self, notifications):
        """Test creating a question notification."""
        notif = notifications.notify_question(
            agent_id="ui",
            agent_role="UI Engineer",
            question="Should we use React or Vue?"
        )

        assert notif.action_required is True
        assert notif.action_type == "question"
        assert notif.priority == NotificationPriority.HIGH

    def test_notify_decision(self, notifications):
        """Test creating a decision notification."""
        notif = notifications.notify_decision(
            agent_id="pm",
            agent_role="Product Manager",
            decision_description="Choosing database technology"
        )

        assert notif.action_required is True
        assert notif.action_type == "decision"

    def test_notify_error(self, notifications):
        """Test creating an error notification."""
        notif = notifications.notify_error(
            agent_id="backend",
            agent_role="Backend Engineer",
            error_description="Database connection failed"
        )

        assert notif.priority == NotificationPriority.CRITICAL
        assert notif.action_required is True

    def test_get_unread(self, notifications):
        """Test getting unread notifications."""
        notifications.create("a1", "Role1", "Low", "msg", NotificationPriority.LOW)
        notifications.create("a2", "Role2", "High", "msg", NotificationPriority.HIGH)
        notifications.create("a3", "Role3", "Normal", "msg", NotificationPriority.NORMAL)

        unread = notifications.get_unread()

        # Should be sorted by priority
        assert len(unread) == 3
        assert unread[0].title == "High"
        assert unread[1].title == "Normal"
        assert unread[2].title == "Low"

    def test_get_for_agent(self, notifications):
        """Test getting notifications for specific agent."""
        notifications.create("agent1", "Role", "N1", "msg")
        notifications.create("agent1", "Role", "N2", "msg")
        notifications.create("agent2", "Role", "N3", "msg")

        agent1_notifs = notifications.get_for_agent("agent1")

        assert len(agent1_notifs) == 2
        assert all(n.agent_id == "agent1" for n in agent1_notifs)

    def test_get_action_required(self, notifications):
        """Test getting notifications requiring action."""
        notifications.create("a1", "R", "No action", "msg", action_required=False)
        notifications.create("a2", "R", "Action needed", "msg", action_required=True)

        action_required = notifications.get_action_required()

        assert len(action_required) == 1
        assert action_required[0].title == "Action needed"

    def test_acknowledge(self, notifications):
        """Test acknowledging a notification."""
        notif = notifications.create("a1", "R", "Test", "msg")

        result = notifications.acknowledge(notif.notification_id)

        assert result is True
        assert notif.status == NotificationStatus.ACKNOWLEDGED
        assert notif.acknowledged_at is not None

        # Should no longer appear in unread
        unread = notifications.get_unread()
        assert len(unread) == 0

    def test_dismiss(self, notifications):
        """Test dismissing a notification."""
        notif = notifications.create("a1", "R", "Test", "msg")

        result = notifications.dismiss(notif.notification_id)

        assert result is True
        assert notif.status == NotificationStatus.DISMISSED

    def test_mark_read(self, notifications):
        """Test marking as read."""
        notif = notifications.create("a1", "R", "Test", "msg")

        assert notif.status == NotificationStatus.UNREAD

        result = notifications.mark_read(notif.notification_id)

        assert result is True
        assert notif.status == NotificationStatus.READ

    def test_get_summary(self, notifications):
        """Test getting notification summary."""
        notifications.create("a1", "R", "Critical", "msg", NotificationPriority.CRITICAL)
        notifications.create("a2", "R", "High", "msg", NotificationPriority.HIGH, action_required=True)
        notifications.create("a3", "R", "Normal", "msg", NotificationPriority.NORMAL)

        summary = notifications.get_summary()

        assert summary["total"] == 3
        assert summary["unread"] == 3
        assert summary["action_required"] == 1
        assert summary["by_priority"]["CRITICAL"] == 1
        assert summary["by_priority"]["HIGH"] == 1

    def test_format_for_display(self, notifications):
        """Test notification formatting."""
        notif = notifications.create(
            agent_id="pm",
            agent_role="Product Manager",
            title="Question",
            message="What should we do?",
            action_required=True
        )

        formatted = notif.format_for_display()

        assert "Product Manager" in formatted
        assert "Question" in formatted
        assert "ACTION REQUIRED" in formatted
        assert "council agent pm" in formatted

    def test_clear_all(self, notifications):
        """Test clearing all notifications."""
        notifications.create("a1", "R", "N1", "msg")
        notifications.create("a2", "R", "N2", "msg")

        count = notifications.clear_all()

        assert count == 2
        assert len(notifications.get_unread()) == 0
