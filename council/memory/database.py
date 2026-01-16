"""SQLite database operations for the council system."""

import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional
from contextlib import contextmanager

from pydantic import BaseModel


class AgentState(BaseModel):
    """Represents an agent's persistent state."""

    agent_id: str
    role: str
    status: str  # active, paused, idle
    current_task: Optional[str] = None
    project_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class TaskRecord(BaseModel):
    """Represents a task in the system."""

    task_id: str
    project_id: str
    title: str
    description: str
    status: str  # pending, in_progress, completed, blocked
    assigned_to: Optional[str] = None
    created_by: str
    priority: int = 5  # 1 = highest, 10 = lowest
    created_at: datetime
    updated_at: datetime


class DecisionLog(BaseModel):
    """Logs decisions made by agents or humans."""

    decision_id: str
    project_id: str
    agent_id: str
    decision_type: str  # architecture, feature, implementation, etc.
    description: str
    rationale: str
    created_at: datetime


class Database:
    """SQLite database manager for the council system."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self):
        """Initialize database schema."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Projects table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    path TEXT NOT NULL,
                    description TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Agents table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS agents (
                    agent_id TEXT PRIMARY KEY,
                    role TEXT NOT NULL,
                    status TEXT DEFAULT 'idle',
                    current_task TEXT,
                    project_id TEXT,
                    pane_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (project_id) REFERENCES projects(project_id)
                )
            """)

            # Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    status TEXT DEFAULT 'pending',
                    assigned_to TEXT,
                    created_by TEXT NOT NULL,
                    priority INTEGER DEFAULT 5,
                    parent_task_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (project_id) REFERENCES projects(project_id),
                    FOREIGN KEY (assigned_to) REFERENCES agents(agent_id),
                    FOREIGN KEY (parent_task_id) REFERENCES tasks(task_id)
                )
            """)

            # Messages table (for message bus)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    from_agent TEXT NOT NULL,
                    to_agent TEXT,
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    priority INTEGER DEFAULT 5,
                    status TEXT DEFAULT 'pending',
                    project_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    read_at TIMESTAMP,
                    FOREIGN KEY (project_id) REFERENCES projects(project_id)
                )
            """)

            # Notifications table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notifications (
                    notification_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    priority INTEGER DEFAULT 5,
                    status TEXT DEFAULT 'unread',
                    project_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    acknowledged_at TIMESTAMP,
                    FOREIGN KEY (agent_id) REFERENCES agents(agent_id),
                    FOREIGN KEY (project_id) REFERENCES projects(project_id)
                )
            """)

            # Decision log table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    decision_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    decision_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    rationale TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (project_id) REFERENCES projects(project_id),
                    FOREIGN KEY (agent_id) REFERENCES agents(agent_id)
                )
            """)

            # Pending questions table (for human interaction)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pending_questions (
                    question_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    project_id TEXT,
                    question TEXT NOT NULL,
                    context TEXT,
                    options TEXT,
                    priority INTEGER DEFAULT 5,
                    status TEXT DEFAULT 'pending',
                    answer TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    answered_at TIMESTAMP,
                    FOREIGN KEY (agent_id) REFERENCES agents(agent_id),
                    FOREIGN KEY (project_id) REFERENCES projects(project_id)
                )
            """)

    # Project operations
    def create_project(self, project_id: str, name: str, path: str, description: str = "") -> None:
        """Create a new project."""
        with self._get_connection() as conn:
            conn.execute(
                "INSERT INTO projects (project_id, name, path, description) VALUES (?, ?, ?, ?)",
                (project_id, name, path, description)
            )

    def get_project(self, project_id: str) -> Optional[dict]:
        """Get project by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_active_project(self) -> Optional[dict]:
        """Get the currently active project."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE status = 'active' ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def list_projects(self) -> list[dict]:
        """List all projects."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
            return [dict(row) for row in rows]

    def update_project_status(self, project_id: str, status: str) -> None:
        """Update project status."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE projects SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE project_id = ?",
                (status, project_id)
            )

    # Agent operations
    def register_agent(self, agent_id: str, role: str, pane_id: str = None) -> None:
        """Register a new agent."""
        with self._get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO agents (agent_id, role, pane_id, updated_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                (agent_id, role, pane_id)
            )

    def get_agent(self, agent_id: str) -> Optional[dict]:
        """Get agent by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_agents(self, project_id: str = None) -> list[dict]:
        """List all agents, optionally filtered by project."""
        with self._get_connection() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT * FROM agents WHERE project_id = ?", (project_id,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM agents").fetchall()
            return [dict(row) for row in rows]

    def update_agent_status(self, agent_id: str, status: str, current_task: str = None) -> None:
        """Update agent status."""
        with self._get_connection() as conn:
            conn.execute(
                """UPDATE agents
                   SET status = ?, current_task = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE agent_id = ?""",
                (status, current_task, agent_id)
            )

    def assign_agent_to_project(self, agent_id: str, project_id: str) -> None:
        """Assign an agent to a project."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE agents SET project_id = ?, updated_at = CURRENT_TIMESTAMP WHERE agent_id = ?",
                (project_id, agent_id)
            )

    # Task operations
    def create_task(
        self,
        task_id: str,
        project_id: str,
        title: str,
        created_by: str,
        description: str = "",
        priority: int = 5,
        parent_task_id: str = None
    ) -> None:
        """Create a new task."""
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO tasks
                   (task_id, project_id, title, description, created_by, priority, parent_task_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (task_id, project_id, title, description, created_by, priority, parent_task_id)
            )

    def get_task(self, task_id: str) -> Optional[dict]:
        """Get task by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_tasks(self, project_id: str = None, status: str = None, assigned_to: str = None) -> list[dict]:
        """List tasks with optional filters."""
        with self._get_connection() as conn:
            query = "SELECT * FROM tasks WHERE 1=1"
            params = []

            if project_id:
                query += " AND project_id = ?"
                params.append(project_id)
            if status:
                query += " AND status = ?"
                params.append(status)
            if assigned_to:
                query += " AND assigned_to = ?"
                params.append(assigned_to)

            query += " ORDER BY priority ASC, created_at DESC"
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def update_task(self, task_id: str, **kwargs) -> None:
        """Update task fields."""
        allowed_fields = {'status', 'assigned_to', 'priority', 'title', 'description'}
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}

        if not updates:
            return

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [task_id]

        with self._get_connection() as conn:
            conn.execute(
                f"UPDATE tasks SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE task_id = ?",
                values
            )

    # Message operations
    def save_message(
        self,
        message_id: str,
        from_agent: str,
        message_type: str,
        content: str,
        to_agent: str = None,
        priority: int = 5,
        project_id: str = None
    ) -> None:
        """Save a message to the database."""
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO messages
                   (message_id, from_agent, to_agent, message_type, content, priority, project_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (message_id, from_agent, to_agent, message_type, content, priority, project_id)
            )

    def get_pending_messages(self, agent_id: str) -> list[dict]:
        """Get pending messages for an agent."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """SELECT * FROM messages
                   WHERE (to_agent = ? OR to_agent IS NULL) AND status = 'pending'
                   ORDER BY priority ASC, created_at ASC""",
                (agent_id,)
            ).fetchall()
            return [dict(row) for row in rows]

    def mark_message_read(self, message_id: str) -> None:
        """Mark a message as read."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE messages SET status = 'read', read_at = CURRENT_TIMESTAMP WHERE message_id = ?",
                (message_id,)
            )

    # Notification operations
    def create_notification(
        self,
        notification_id: str,
        agent_id: str,
        title: str,
        message: str,
        priority: int = 5,
        project_id: str = None
    ) -> None:
        """Create a notification for human attention."""
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO notifications
                   (notification_id, agent_id, title, message, priority, project_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (notification_id, agent_id, title, message, priority, project_id)
            )

    def get_unread_notifications(self) -> list[dict]:
        """Get all unread notifications."""
        with self._get_connection() as conn:
            rows = conn.execute(
                """SELECT n.*, a.role as agent_role
                   FROM notifications n
                   JOIN agents a ON n.agent_id = a.agent_id
                   WHERE n.status = 'unread'
                   ORDER BY n.priority ASC, n.created_at ASC"""
            ).fetchall()
            return [dict(row) for row in rows]

    def acknowledge_notification(self, notification_id: str) -> None:
        """Acknowledge a notification."""
        with self._get_connection() as conn:
            conn.execute(
                """UPDATE notifications
                   SET status = 'acknowledged', acknowledged_at = CURRENT_TIMESTAMP
                   WHERE notification_id = ?""",
                (notification_id,)
            )

    # Question operations (for human interaction)
    def add_pending_question(
        self,
        question_id: str,
        agent_id: str,
        question: str,
        context: str = None,
        options: str = None,
        priority: int = 5,
        project_id: str = None
    ) -> None:
        """Add a pending question for human input."""
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO pending_questions
                   (question_id, agent_id, question, context, options, priority, project_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (question_id, agent_id, question, context, options, priority, project_id)
            )

    def get_pending_questions(self, agent_id: str = None) -> list[dict]:
        """Get pending questions, optionally for a specific agent."""
        with self._get_connection() as conn:
            if agent_id:
                rows = conn.execute(
                    """SELECT * FROM pending_questions
                       WHERE agent_id = ? AND status = 'pending'
                       ORDER BY priority ASC, created_at ASC""",
                    (agent_id,)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM pending_questions
                       WHERE status = 'pending'
                       ORDER BY priority ASC, created_at ASC"""
                ).fetchall()
            return [dict(row) for row in rows]

    def answer_question(self, question_id: str, answer: str) -> None:
        """Record an answer to a pending question."""
        with self._get_connection() as conn:
            conn.execute(
                """UPDATE pending_questions
                   SET answer = ?, status = 'answered', answered_at = CURRENT_TIMESTAMP
                   WHERE question_id = ?""",
                (answer, question_id)
            )

    # Decision log operations
    def log_decision(
        self,
        decision_id: str,
        project_id: str,
        agent_id: str,
        decision_type: str,
        description: str,
        rationale: str = None
    ) -> None:
        """Log a decision made by an agent."""
        with self._get_connection() as conn:
            conn.execute(
                """INSERT INTO decisions
                   (decision_id, project_id, agent_id, decision_type, description, rationale)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (decision_id, project_id, agent_id, decision_type, description, rationale)
            )

    def get_decisions(self, project_id: str, decision_type: str = None) -> list[dict]:
        """Get decisions for a project."""
        with self._get_connection() as conn:
            if decision_type:
                rows = conn.execute(
                    """SELECT * FROM decisions
                       WHERE project_id = ? AND decision_type = ?
                       ORDER BY created_at DESC""",
                    (project_id, decision_type)
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM decisions
                       WHERE project_id = ?
                       ORDER BY created_at DESC""",
                    (project_id,)
                ).fetchall()
            return [dict(row) for row in rows]
