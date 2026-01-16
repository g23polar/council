"""Tests for the learnings system."""

import pytest
import tempfile
from pathlib import Path

from council.memory.learnings import LearningsManager


@pytest.fixture
def learnings():
    """Create a temporary learnings manager."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield LearningsManager(Path(tmpdir))


class TestLearningsManager:
    """Tests for LearningsManager class."""

    def test_add_mistake(self, learnings):
        """Test recording a mistake."""
        learning = learnings.add_mistake(
            agent_id="ui_engineer",
            title="CSS Bug",
            what_happened="Forgot to add responsive styles",
            correction="Always test on mobile viewport"
        )

        assert learning.category == "mistake"
        assert learning.title == "CSS Bug"

        # Verify it was saved
        content = learnings.get_learnings("ui_engineer", "mistakes")
        assert "CSS Bug" in content
        assert "responsive styles" in content

    def test_add_pattern(self, learnings):
        """Test recording a pattern."""
        learning = learnings.add_pattern(
            agent_id="backend_engineer",
            title="Error Handling Pattern",
            pattern="Use try-catch with specific error types",
            when_to_use="When calling external APIs",
            example="try:\n  response = api.call()\nexcept ApiError as e:\n  handle(e)"
        )

        assert learning.category == "pattern"

        content = learnings.get_learnings("backend_engineer", "patterns")
        assert "Error Handling Pattern" in content
        assert "external APIs" in content

    def test_add_preference(self, learnings):
        """Test recording a preference."""
        learning = learnings.add_preference(
            agent_id="product_manager",
            title="Communication Style",
            preference="User prefers bullet points over paragraphs"
        )

        assert learning.category == "preference"

        content = learnings.get_learnings("product_manager", "preferences")
        assert "Communication Style" in content
        assert "bullet points" in content

    def test_get_all_learnings(self, learnings):
        """Test getting all learnings for an agent."""
        learnings.add_mistake("agent1", "Mistake 1", "desc", "fix")
        learnings.add_pattern("agent1", "Pattern 1", "desc", "when")
        learnings.add_preference("agent1", "Pref 1", "desc")

        all_content = learnings.get_learnings("agent1")

        assert "Mistake 1" in all_content
        assert "Pattern 1" in all_content
        assert "Pref 1" in all_content

    def test_get_recent_learnings(self, learnings):
        """Test getting recent learnings."""
        for i in range(15):
            learnings.add_mistake(
                "agent1",
                f"Mistake {i}",
                f"Description {i}",
                f"Fix {i}"
            )

        recent = learnings.get_recent_learnings("agent1", max_entries=5)

        # Should have limited entries
        assert "Mistake 14" in recent
        assert "Mistake 10" in recent

    def test_search_learnings(self, learnings):
        """Test searching learnings."""
        learnings.add_mistake("agent1", "API Error", "API returned 500", "Add retry")
        learnings.add_mistake("agent1", "UI Bug", "Button not visible", "Fix z-index")
        learnings.add_pattern("agent1", "API Pattern", "Use retry logic", "For API calls")

        results = learnings.search_learnings("agent1", "API")

        assert len(results) >= 2
        assert any("API Error" in r for r in results)
        assert any("API Pattern" in r for r in results)

    def test_get_summary(self, learnings):
        """Test getting learnings summary."""
        learnings.add_mistake("agent1", "M1", "d", "f")
        learnings.add_mistake("agent1", "M2", "d", "f")
        learnings.add_pattern("agent1", "P1", "d", "w")
        learnings.add_preference("agent1", "Pref1", "d")

        summary = learnings.get_summary("agent1")

        assert summary["total_entries"] == 4
        assert summary["categories"]["mistakes"] == 2
        assert summary["categories"]["patterns"] == 1
        assert summary["categories"]["preferences"] == 1

    def test_clear_learnings(self, learnings):
        """Test clearing learnings."""
        learnings.add_mistake("agent1", "M1", "d", "f")
        learnings.add_pattern("agent1", "P1", "d", "w")

        # Clear only mistakes
        learnings.clear_learnings("agent1", "mistakes")

        content = learnings.get_learnings("agent1", "mistakes")
        assert content == ""

        # Patterns should still exist
        content = learnings.get_learnings("agent1", "patterns")
        assert "P1" in content

    def test_empty_learnings(self, learnings):
        """Test getting learnings for agent with none."""
        content = learnings.get_learnings("nonexistent_agent")
        assert content == ""

        recent = learnings.get_recent_learnings("nonexistent_agent")
        assert "No learnings" in recent
