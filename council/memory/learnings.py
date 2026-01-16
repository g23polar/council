"""Learning and memory system for agents."""

import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from dataclasses import dataclass


@dataclass
class Learning:
    """Represents a learning entry."""

    category: str  # mistake, pattern, preference
    title: str
    content: str
    context: Optional[str] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_markdown(self) -> str:
        """Convert to markdown format."""
        return f"""### {self.title}
*{self.timestamp.strftime('%Y-%m-%d %H:%M')}*

{self.content}

{f"**Context:** {self.context}" if self.context else ""}

---
"""


class LearningsManager:
    """Manages agent learnings in markdown files.

    Each agent has three learning files:
    - mistakes.md: Errors and corrections to avoid
    - patterns.md: Successful patterns to reuse
    - preferences.md: User preferences learned over time
    """

    def __init__(self, base_path: Path):
        """Initialize the learnings manager.

        Args:
            base_path: Base directory for storing learnings (e.g., data/learnings)
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_agent_path(self, agent_id: str) -> Path:
        """Get the learnings directory for an agent."""
        path = self.base_path / agent_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _get_file_path(self, agent_id: str, category: str) -> Path:
        """Get the file path for a specific learning category."""
        return self._get_agent_path(agent_id) / f"{category}.md"

    def _ensure_file(self, file_path: Path, category: str, agent_id: str) -> None:
        """Ensure the learning file exists with a header."""
        if not file_path.exists():
            headers = {
                "mistakes": f"# Mistakes & Corrections - {agent_id}\n\nLearnings from errors to avoid in the future.\n\n",
                "patterns": f"# Successful Patterns - {agent_id}\n\nPatterns and approaches that have worked well.\n\n",
                "preferences": f"# User Preferences - {agent_id}\n\nPreferences learned from user interactions.\n\n",
            }
            file_path.write_text(headers.get(category, f"# {category.title()} - {agent_id}\n\n"))

    def add_learning(
        self,
        agent_id: str,
        category: str,
        title: str,
        content: str,
        context: str = None
    ) -> Learning:
        """Add a new learning for an agent.

        Args:
            agent_id: The agent's ID
            category: Type of learning (mistake, pattern, preference)
            title: Short title for the learning
            content: Full description of the learning
            context: Optional context about when this was learned

        Returns:
            The created Learning object
        """
        learning = Learning(
            category=category,
            title=title,
            content=content,
            context=context,
        )

        file_path = self._get_file_path(agent_id, category + "s")  # pluralize
        self._ensure_file(file_path, category + "s", agent_id)

        # Append to file
        with open(file_path, "a") as f:
            f.write(learning.to_markdown())

        return learning

    def add_mistake(self, agent_id: str, title: str, what_happened: str, correction: str, context: str = None) -> Learning:
        """Record a mistake and its correction.

        Args:
            agent_id: The agent's ID
            title: Short title for the mistake
            what_happened: Description of what went wrong
            correction: How to avoid this in the future
            context: Optional context
        """
        content = f"**What happened:** {what_happened}\n\n**Correction:** {correction}"
        return self.add_learning(agent_id, "mistake", title, content, context)

    def add_pattern(self, agent_id: str, title: str, pattern: str, when_to_use: str, example: str = None) -> Learning:
        """Record a successful pattern.

        Args:
            agent_id: The agent's ID
            title: Short title for the pattern
            pattern: Description of the pattern
            when_to_use: When this pattern should be applied
            example: Optional example of usage
        """
        content = f"**Pattern:** {pattern}\n\n**When to use:** {when_to_use}"
        if example:
            content += f"\n\n**Example:**\n```\n{example}\n```"
        return self.add_learning(agent_id, "pattern", title, content)

    def add_preference(self, agent_id: str, title: str, preference: str, source: str = "user") -> Learning:
        """Record a user preference.

        Args:
            agent_id: The agent's ID
            title: Short title for the preference
            preference: Description of the preference
            source: Where this preference came from
        """
        content = f"**Preference:** {preference}\n\n**Source:** {source}"
        return self.add_learning(agent_id, "preference", title, content)

    def get_learnings(self, agent_id: str, category: str = None) -> str:
        """Get learnings for an agent.

        Args:
            agent_id: The agent's ID
            category: Optional category to filter by (mistakes, patterns, preferences)

        Returns:
            Concatenated markdown content of learnings
        """
        agent_path = self._get_agent_path(agent_id)

        if category:
            file_path = agent_path / f"{category}.md"
            if file_path.exists():
                return file_path.read_text()
            return ""

        # Get all learnings
        content = []
        for cat in ["mistakes", "patterns", "preferences"]:
            file_path = agent_path / f"{cat}.md"
            if file_path.exists():
                content.append(file_path.read_text())

        return "\n\n".join(content)

    def get_recent_learnings(self, agent_id: str, max_entries: int = 10) -> str:
        """Get the most recent learnings for context injection.

        This provides a condensed view suitable for injecting into agent context.

        Args:
            agent_id: The agent's ID
            max_entries: Maximum number of entries to return

        Returns:
            Condensed learning summary
        """
        all_learnings = self.get_learnings(agent_id)

        if not all_learnings:
            return "No learnings recorded yet."

        # Parse and get recent entries
        entries = all_learnings.split("---")
        recent = entries[-max_entries:] if len(entries) > max_entries else entries

        return f"""## Recent Learnings Summary

{chr(10).join(recent)}

*Apply these learnings to your current work.*
"""

    def search_learnings(self, agent_id: str, query: str) -> list[str]:
        """Search learnings for relevant entries.

        Args:
            agent_id: The agent's ID
            query: Search query

        Returns:
            List of relevant learning entries
        """
        all_learnings = self.get_learnings(agent_id)
        entries = all_learnings.split("---")

        query_lower = query.lower()
        relevant = [
            entry.strip()
            for entry in entries
            if query_lower in entry.lower() and entry.strip()
        ]

        return relevant

    def get_summary(self, agent_id: str) -> dict:
        """Get a summary of learnings for an agent.

        Args:
            agent_id: The agent's ID

        Returns:
            Summary dictionary with counts and recent entries
        """
        agent_path = self._get_agent_path(agent_id)

        summary = {
            "agent_id": agent_id,
            "categories": {},
            "total_entries": 0,
        }

        for cat in ["mistakes", "patterns", "preferences"]:
            file_path = agent_path / f"{cat}.md"
            if file_path.exists():
                content = file_path.read_text()
                # Count entries by counting "###" headers
                count = content.count("### ")
                summary["categories"][cat] = count
                summary["total_entries"] += count

        return summary

    def clear_learnings(self, agent_id: str, category: str = None) -> bool:
        """Clear learnings for an agent.

        Args:
            agent_id: The agent's ID
            category: Optional category to clear (or all if None)

        Returns:
            True if successful
        """
        agent_path = self._get_agent_path(agent_id)

        if category:
            file_path = agent_path / f"{category}.md"
            if file_path.exists():
                file_path.unlink()
            return True

        # Clear all
        for cat in ["mistakes", "patterns", "preferences"]:
            file_path = agent_path / f"{cat}.md"
            if file_path.exists():
                file_path.unlink()

        return True

    def export_learnings(self, agent_id: str, output_path: Path = None) -> str:
        """Export all learnings for an agent.

        Args:
            agent_id: The agent's ID
            output_path: Optional path to write export

        Returns:
            Exported content
        """
        content = self.get_learnings(agent_id)

        if output_path:
            output_path.write_text(content)

        return content

    def import_learnings(self, agent_id: str, content: str, category: str) -> bool:
        """Import learnings from content.

        Args:
            agent_id: The agent's ID
            content: Markdown content to import
            category: Category to import into

        Returns:
            True if successful
        """
        file_path = self._get_file_path(agent_id, category)
        self._ensure_file(file_path, category, agent_id)

        with open(file_path, "a") as f:
            f.write("\n\n" + content)

        return True
