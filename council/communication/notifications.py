"""Notification system for human attention."""

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional, Callable
from dataclasses import dataclass, field


class NotificationPriority(int, Enum):
    """Notification priority levels."""

    CRITICAL = 1  # Requires immediate attention
    HIGH = 3  # Important, should check soon
    NORMAL = 5  # Standard notification
    LOW = 7  # Informational, no rush
    INFO = 9  # Just FYI


class NotificationStatus(str, Enum):
    """Notification status."""

    UNREAD = "unread"
    READ = "read"
    ACKNOWLEDGED = "acknowledged"
    DISMISSED = "dismissed"


@dataclass
class Notification:
    """A notification for human attention."""

    notification_id: str
    agent_id: str
    agent_role: str
    title: str
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
    status: NotificationStatus = NotificationStatus.UNREAD
    project_id: Optional[str] = None
    action_required: bool = False
    action_type: Optional[str] = None  # "question", "decision", "review", etc.
    created_at: datetime = field(default_factory=datetime.now)
    acknowledged_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "notification_id": self.notification_id,
            "agent_id": self.agent_id,
            "agent_role": self.agent_role,
            "title": self.title,
            "message": self.message,
            "priority": self.priority.value,
            "status": self.status.value,
            "project_id": self.project_id,
            "action_required": self.action_required,
            "action_type": self.action_type,
            "created_at": self.created_at.isoformat(),
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
        }

    def format_for_display(self) -> str:
        """Format notification for terminal display."""
        priority_icons = {
            NotificationPriority.CRITICAL: "🔴",
            NotificationPriority.HIGH: "🟠",
            NotificationPriority.NORMAL: "🟡",
            NotificationPriority.LOW: "🟢",
            NotificationPriority.INFO: "🔵",
        }

        icon = priority_icons.get(self.priority, "⚪")
        time_str = self.created_at.strftime("%H:%M:%S")
        action_marker = " [ACTION REQUIRED]" if self.action_required else ""

        return (
            f"{icon} [{time_str}] {self.agent_role}: {self.title}{action_marker}\n"
            f"   └─ {self.message[:100]}{'...' if len(self.message) > 100 else ''}\n"
            f"   └─ Go to agent: council agent {self.agent_id}"
        )


class NotificationManager:
    """Manages notifications for human attention.

    Tracks notifications from all agents and provides methods
    for displaying and managing them.
    """

    def __init__(self, db=None, tmux_manager=None):
        """Initialize the notification manager.

        Args:
            db: Database instance for persistence
            tmux_manager: Tmux manager for sending to notification pane
        """
        self._db = db
        self._tmux = tmux_manager
        self._notifications: list[Notification] = []
        self._on_new_notification: Optional[Callable[[Notification], None]] = None

    def set_callback(self, callback: Callable[[Notification], None]) -> None:
        """Set callback for new notifications."""
        self._on_new_notification = callback

    def create(
        self,
        agent_id: str,
        agent_role: str,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        project_id: str = None,
        action_required: bool = False,
        action_type: str = None,
    ) -> Notification:
        """Create a new notification.

        Args:
            agent_id: ID of the agent creating the notification
            agent_role: Role/display name of the agent
            title: Short title for the notification
            message: Full notification message
            priority: Priority level
            project_id: Associated project ID
            action_required: Whether human action is needed
            action_type: Type of action required

        Returns:
            The created Notification object
        """
        notification = Notification(
            notification_id=str(uuid.uuid4()),
            agent_id=agent_id,
            agent_role=agent_role,
            title=title,
            message=message,
            priority=priority,
            project_id=project_id,
            action_required=action_required,
            action_type=action_type,
        )

        # Store in memory
        self._notifications.append(notification)

        # Persist to database
        if self._db:
            self._db.create_notification(
                notification_id=notification.notification_id,
                agent_id=notification.agent_id,
                title=notification.title,
                message=notification.message,
                priority=notification.priority.value,
                project_id=notification.project_id,
            )

        # Send to tmux notification pane
        if self._tmux:
            self._tmux.send_notification(notification.format_for_display())

        # Call callback
        if self._on_new_notification:
            self._on_new_notification(notification)

        return notification

    def notify_question(
        self,
        agent_id: str,
        agent_role: str,
        question: str,
        project_id: str = None,
    ) -> Notification:
        """Create a notification for a question needing human input."""
        return self.create(
            agent_id=agent_id,
            agent_role=agent_role,
            title="Question needs answer",
            message=question,
            priority=NotificationPriority.HIGH,
            project_id=project_id,
            action_required=True,
            action_type="question",
        )

    def notify_decision(
        self,
        agent_id: str,
        agent_role: str,
        decision_description: str,
        project_id: str = None,
    ) -> Notification:
        """Create a notification for a decision needing approval."""
        return self.create(
            agent_id=agent_id,
            agent_role=agent_role,
            title="Decision needs approval",
            message=decision_description,
            priority=NotificationPriority.HIGH,
            project_id=project_id,
            action_required=True,
            action_type="decision",
        )

    def notify_completion(
        self,
        agent_id: str,
        agent_role: str,
        task_summary: str,
        project_id: str = None,
    ) -> Notification:
        """Create a notification for task completion."""
        return self.create(
            agent_id=agent_id,
            agent_role=agent_role,
            title="Task completed",
            message=task_summary,
            priority=NotificationPriority.NORMAL,
            project_id=project_id,
            action_required=False,
        )

    def notify_error(
        self,
        agent_id: str,
        agent_role: str,
        error_description: str,
        project_id: str = None,
    ) -> Notification:
        """Create a notification for an error."""
        return self.create(
            agent_id=agent_id,
            agent_role=agent_role,
            title="Error occurred",
            message=error_description,
            priority=NotificationPriority.CRITICAL,
            project_id=project_id,
            action_required=True,
            action_type="error",
        )

    def notify_blocked(
        self,
        agent_id: str,
        agent_role: str,
        blocked_reason: str,
        project_id: str = None,
    ) -> Notification:
        """Create a notification for a blocked agent."""
        return self.create(
            agent_id=agent_id,
            agent_role=agent_role,
            title="Agent blocked",
            message=blocked_reason,
            priority=NotificationPriority.HIGH,
            project_id=project_id,
            action_required=True,
            action_type="blocked",
        )

    def get_unread(self) -> list[Notification]:
        """Get all unread notifications sorted by priority."""
        if self._db:
            rows = self._db.get_unread_notifications()
            notifications = []
            for row in rows:
                notifications.append(Notification(
                    notification_id=row["notification_id"],
                    agent_id=row["agent_id"],
                    agent_role=row.get("agent_role", "Unknown"),
                    title=row["title"],
                    message=row["message"],
                    priority=NotificationPriority(row["priority"]),
                    status=NotificationStatus.UNREAD,
                    project_id=row.get("project_id"),
                    created_at=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else row["created_at"],
                ))
            return sorted(notifications, key=lambda n: (n.priority.value, n.created_at))

        unread = [n for n in self._notifications if n.status == NotificationStatus.UNREAD]
        return sorted(unread, key=lambda n: (n.priority.value, n.created_at))

    def get_for_agent(self, agent_id: str) -> list[Notification]:
        """Get all notifications for a specific agent."""
        return [n for n in self._notifications if n.agent_id == agent_id]

    def get_action_required(self) -> list[Notification]:
        """Get all notifications requiring action."""
        return [
            n for n in self._notifications
            if n.action_required and n.status in (NotificationStatus.UNREAD, NotificationStatus.READ)
        ]

    def acknowledge(self, notification_id: str) -> bool:
        """Acknowledge a notification."""
        for notification in self._notifications:
            if notification.notification_id == notification_id:
                notification.status = NotificationStatus.ACKNOWLEDGED
                notification.acknowledged_at = datetime.now()

                if self._db:
                    self._db.acknowledge_notification(notification_id)

                return True
        return False

    def dismiss(self, notification_id: str) -> bool:
        """Dismiss a notification."""
        for notification in self._notifications:
            if notification.notification_id == notification_id:
                notification.status = NotificationStatus.DISMISSED
                return True
        return False

    def mark_read(self, notification_id: str) -> bool:
        """Mark a notification as read."""
        for notification in self._notifications:
            if notification.notification_id == notification_id:
                if notification.status == NotificationStatus.UNREAD:
                    notification.status = NotificationStatus.READ
                return True
        return False

    def clear_all(self) -> int:
        """Clear all notifications. Returns count of cleared notifications."""
        count = len(self._notifications)
        self._notifications = []
        return count

    def get_summary(self) -> dict:
        """Get a summary of notification status."""
        by_priority = {}
        for priority in NotificationPriority:
            by_priority[priority.name] = len([
                n for n in self._notifications
                if n.priority == priority and n.status == NotificationStatus.UNREAD
            ])

        return {
            "total": len(self._notifications),
            "unread": len([n for n in self._notifications if n.status == NotificationStatus.UNREAD]),
            "action_required": len(self.get_action_required()),
            "by_priority": by_priority,
        }

    def format_all_unread(self) -> str:
        """Format all unread notifications for display."""
        unread = self.get_unread()
        if not unread:
            return "No unread notifications."

        lines = ["=== Council Notifications ===", ""]
        for notification in unread:
            lines.append(notification.format_for_display())
            lines.append("")

        summary = self.get_summary()
        lines.append(f"Total unread: {summary['unread']} | Action required: {summary['action_required']}")

        return "\n".join(lines)
