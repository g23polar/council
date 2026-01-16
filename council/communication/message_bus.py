"""Inter-agent message bus for communication."""

import uuid
import json
from enum import Enum
from datetime import datetime
from typing import Optional, Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel


class MessageType(str, Enum):
    """Types of inter-agent messages."""

    TASK = "task"  # Assigning a task to an agent
    QUESTION = "question"  # Asking another agent a question
    ANSWER = "answer"  # Response to a question
    INFO = "info"  # Informational message
    DECISION = "decision"  # A decision that was made
    HANDOFF = "handoff"  # Handing off work to another agent
    STATUS = "status"  # Status update
    BROADCAST = "broadcast"  # Message to all agents


class MessagePriority(int, Enum):
    """Message priority levels."""

    URGENT = 1
    HIGH = 3
    NORMAL = 5
    LOW = 7
    BACKGROUND = 9


@dataclass
class Message:
    """Represents a message between agents."""

    message_id: str
    from_agent: str
    to_agent: Optional[str]  # None for broadcasts
    message_type: MessageType
    content: str
    priority: MessagePriority = MessagePriority.NORMAL
    project_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    read_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "message_id": self.message_id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "message_type": self.message_type.value,
            "content": self.content,
            "priority": self.priority.value,
            "project_id": self.project_id,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "read_at": self.read_at.isoformat() if self.read_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        """Create from dictionary."""
        return cls(
            message_id=data["message_id"],
            from_agent=data["from_agent"],
            to_agent=data.get("to_agent"),
            message_type=MessageType(data["message_type"]),
            content=data["content"],
            priority=MessagePriority(data.get("priority", 5)),
            project_id=data.get("project_id"),
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]),
            read_at=datetime.fromisoformat(data["read_at"]) if data.get("read_at") else None,
        )


class MessageBus:
    """Central message bus for inter-agent communication.

    Provides pub/sub style messaging between agents with persistence
    through SQLite database.
    """

    def __init__(self, db=None):
        """Initialize the message bus.

        Args:
            db: Database instance for persistence. If None, messages
                are stored in memory only.
        """
        self._db = db
        self._subscribers: dict[str, list[Callable[[Message], None]]] = {}
        self._message_queue: list[Message] = []
        self._handlers: dict[str, Callable[[Message], None]] = {}

    def subscribe(self, agent_id: str, handler: Callable[[Message], None]) -> None:
        """Subscribe an agent to receive messages.

        Args:
            agent_id: The agent's ID
            handler: Callback function to handle received messages
        """
        if agent_id not in self._subscribers:
            self._subscribers[agent_id] = []
        self._subscribers[agent_id].append(handler)
        self._handlers[agent_id] = handler

    def unsubscribe(self, agent_id: str) -> None:
        """Unsubscribe an agent from the message bus."""
        if agent_id in self._subscribers:
            del self._subscribers[agent_id]
        if agent_id in self._handlers:
            del self._handlers[agent_id]

    def publish(
        self,
        from_agent: str,
        to_agent: Optional[str],
        message_type: MessageType,
        content: str,
        priority: MessagePriority = MessagePriority.NORMAL,
        project_id: str = None,
        metadata: dict = None,
    ) -> Message:
        """Publish a message to the bus.

        Args:
            from_agent: Sender agent ID
            to_agent: Recipient agent ID (None for broadcast)
            message_type: Type of message
            content: Message content
            priority: Message priority
            project_id: Associated project ID
            metadata: Additional metadata

        Returns:
            The created Message object
        """
        message = Message(
            message_id=str(uuid.uuid4()),
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=message_type,
            content=content,
            priority=priority,
            project_id=project_id,
            metadata=metadata or {},
        )

        # Persist to database if available
        if self._db:
            self._db.save_message(
                message_id=message.message_id,
                from_agent=message.from_agent,
                to_agent=message.to_agent,
                message_type=message.message_type.value,
                content=message.content,
                priority=message.priority.value,
                project_id=message.project_id,
            )

        # Queue the message
        self._message_queue.append(message)

        # Deliver immediately if possible
        self._deliver_message(message)

        return message

    def _deliver_message(self, message: Message) -> bool:
        """Attempt to deliver a message to its recipient(s)."""
        delivered = False

        if message.to_agent is None:
            # Broadcast to all subscribers
            for agent_id, handlers in self._subscribers.items():
                if agent_id != message.from_agent:  # Don't send to self
                    for handler in handlers:
                        try:
                            handler(message)
                            delivered = True
                        except Exception as e:
                            print(f"Error delivering message to {agent_id}: {e}")

        elif message.to_agent in self._subscribers:
            # Send to specific agent
            for handler in self._subscribers[message.to_agent]:
                try:
                    handler(message)
                    delivered = True
                except Exception as e:
                    print(f"Error delivering message to {message.to_agent}: {e}")

        return delivered

    def get_pending_messages(self, agent_id: str) -> list[Message]:
        """Get all pending messages for an agent.

        Args:
            agent_id: The agent's ID

        Returns:
            List of pending messages sorted by priority
        """
        if self._db:
            # Get from database
            rows = self._db.get_pending_messages(agent_id)
            messages = []
            for row in rows:
                messages.append(Message(
                    message_id=row["message_id"],
                    from_agent=row["from_agent"],
                    to_agent=row["to_agent"],
                    message_type=MessageType(row["message_type"]),
                    content=row["content"],
                    priority=MessagePriority(row["priority"]),
                    project_id=row["project_id"],
                    created_at=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else row["created_at"],
                ))
            return sorted(messages, key=lambda m: (m.priority.value, m.created_at))

        # Get from memory queue
        pending = [
            m for m in self._message_queue
            if (m.to_agent == agent_id or m.to_agent is None)
            and m.read_at is None
            and m.from_agent != agent_id
        ]
        return sorted(pending, key=lambda m: (m.priority.value, m.created_at))

    def mark_read(self, message_id: str) -> None:
        """Mark a message as read."""
        if self._db:
            self._db.mark_message_read(message_id)

        for message in self._message_queue:
            if message.message_id == message_id:
                message.read_at = datetime.now()
                break

    def get_conversation(self, agent1: str, agent2: str, limit: int = 50) -> list[Message]:
        """Get conversation history between two agents."""
        messages = [
            m for m in self._message_queue
            if (m.from_agent == agent1 and m.to_agent == agent2)
            or (m.from_agent == agent2 and m.to_agent == agent1)
        ]
        return sorted(messages, key=lambda m: m.created_at)[-limit:]

    def broadcast(
        self,
        from_agent: str,
        content: str,
        priority: MessagePriority = MessagePriority.NORMAL,
        project_id: str = None,
    ) -> Message:
        """Send a broadcast message to all agents."""
        return self.publish(
            from_agent=from_agent,
            to_agent=None,
            message_type=MessageType.BROADCAST,
            content=content,
            priority=priority,
            project_id=project_id,
        )

    def send_task(
        self,
        from_agent: str,
        to_agent: str,
        task_description: str,
        priority: MessagePriority = MessagePriority.NORMAL,
        project_id: str = None,
        metadata: dict = None,
    ) -> Message:
        """Send a task assignment to an agent."""
        return self.publish(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=MessageType.TASK,
            content=task_description,
            priority=priority,
            project_id=project_id,
            metadata=metadata,
        )

    def ask_question(
        self,
        from_agent: str,
        to_agent: str,
        question: str,
        priority: MessagePriority = MessagePriority.NORMAL,
        project_id: str = None,
    ) -> Message:
        """Ask another agent a question."""
        return self.publish(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=MessageType.QUESTION,
            content=question,
            priority=priority,
            project_id=project_id,
        )

    def send_answer(
        self,
        from_agent: str,
        to_agent: str,
        answer: str,
        question_id: str = None,
        project_id: str = None,
    ) -> Message:
        """Send an answer to a question."""
        return self.publish(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=MessageType.ANSWER,
            content=answer,
            priority=MessagePriority.HIGH,
            project_id=project_id,
            metadata={"question_id": question_id} if question_id else None,
        )

    def handoff(
        self,
        from_agent: str,
        to_agent: str,
        work_description: str,
        context: str = "",
        project_id: str = None,
    ) -> Message:
        """Hand off work to another agent."""
        content = f"{work_description}\n\n## Context\n{context}" if context else work_description
        return self.publish(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=MessageType.HANDOFF,
            content=content,
            priority=MessagePriority.HIGH,
            project_id=project_id,
        )

    def log_decision(
        self,
        from_agent: str,
        decision: str,
        rationale: str = "",
        project_id: str = None,
    ) -> Message:
        """Log a decision (broadcast to all agents)."""
        content = f"{decision}\n\n## Rationale\n{rationale}" if rationale else decision
        return self.publish(
            from_agent=from_agent,
            to_agent=None,
            message_type=MessageType.DECISION,
            content=content,
            priority=MessagePriority.NORMAL,
            project_id=project_id,
        )

    def get_stats(self) -> dict:
        """Get message bus statistics."""
        return {
            "total_messages": len(self._message_queue),
            "pending_messages": len([m for m in self._message_queue if m.read_at is None]),
            "subscribers": list(self._subscribers.keys()),
            "messages_by_type": {
                t.value: len([m for m in self._message_queue if m.message_type == t])
                for t in MessageType
            },
        }
