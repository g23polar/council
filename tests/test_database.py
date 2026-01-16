"""Tests for the database module."""

import pytest
import tempfile
from pathlib import Path

from council.memory.database import Database


@pytest.fixture
def db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield Database(db_path)


class TestDatabase:
    """Tests for Database class."""

    def test_create_project(self, db):
        """Test creating a project."""
        db.create_project(
            project_id="test123",
            name="Test Project",
            path="/tmp/test",
            description="A test project"
        )

        project = db.get_project("test123")
        assert project is not None
        assert project["name"] == "Test Project"
        assert project["path"] == "/tmp/test"

    def test_register_agent(self, db):
        """Test registering an agent."""
        db.register_agent("agent1", "product_manager", "pane1")

        agent = db.get_agent("agent1")
        assert agent is not None
        assert agent["role"] == "product_manager"

    def test_create_task(self, db):
        """Test creating a task."""
        db.create_project("proj1", "Project", "/tmp/proj")
        db.create_task(
            task_id="task1",
            project_id="proj1",
            title="Test Task",
            created_by="human",
            description="A test task",
            priority=3
        )

        task = db.get_task("task1")
        assert task is not None
        assert task["title"] == "Test Task"
        assert task["priority"] == 3

    def test_message_operations(self, db):
        """Test message save and retrieve."""
        db.register_agent("agent1", "pm")
        db.register_agent("agent2", "ui")

        db.save_message(
            message_id="msg1",
            from_agent="agent1",
            to_agent="agent2",
            message_type="task",
            content="Build the UI",
            priority=3
        )

        messages = db.get_pending_messages("agent2")
        assert len(messages) == 1
        assert messages[0]["content"] == "Build the UI"

    def test_notification_operations(self, db):
        """Test notification create and retrieve."""
        db.register_agent("agent1", "pm")

        db.create_notification(
            notification_id="notif1",
            agent_id="agent1",
            title="Test",
            message="Test notification",
            priority=5
        )

        notifications = db.get_unread_notifications()
        assert len(notifications) == 1

        db.acknowledge_notification("notif1")
        notifications = db.get_unread_notifications()
        assert len(notifications) == 0

    def test_pending_questions(self, db):
        """Test pending question operations."""
        db.register_agent("agent1", "pm")

        db.add_pending_question(
            question_id="q1",
            agent_id="agent1",
            question="Should we use React or Vue?",
            priority=3
        )

        questions = db.get_pending_questions("agent1")
        assert len(questions) == 1
        assert "React or Vue" in questions[0]["question"]

        db.answer_question("q1", "Use React")
        questions = db.get_pending_questions("agent1")
        assert len(questions) == 0

    def test_decision_log(self, db):
        """Test decision logging."""
        db.create_project("proj1", "Project", "/tmp/proj")
        db.register_agent("agent1", "pm")

        db.log_decision(
            decision_id="dec1",
            project_id="proj1",
            agent_id="agent1",
            decision_type="architecture",
            description="Use microservices",
            rationale="Better scalability"
        )

        decisions = db.get_decisions("proj1")
        assert len(decisions) == 1
        assert decisions[0]["description"] == "Use microservices"

        decisions = db.get_decisions("proj1", decision_type="architecture")
        assert len(decisions) == 1
