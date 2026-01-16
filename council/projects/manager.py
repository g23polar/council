"""Project management for multi-project support."""

from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass

from council.memory.database import Database


@dataclass
class Project:
    """Represents a project."""

    project_id: str
    name: str
    path: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        """Create from dictionary."""
        return cls(
            project_id=data["project_id"],
            name=data["name"],
            path=data["path"],
            description=data.get("description", ""),
            status=data.get("status", "active"),
            created_at=datetime.fromisoformat(data["created_at"]) if isinstance(data.get("created_at"), str) else data.get("created_at", datetime.now()),
            updated_at=datetime.fromisoformat(data["updated_at"]) if isinstance(data.get("updated_at"), str) else data.get("updated_at", datetime.now()),
        )


class ProjectManager:
    """Manages multiple projects for the council.

    Handles:
    - Project creation and configuration
    - Switching between projects
    - Project-specific settings and history
    - Project archival and cleanup
    """

    def __init__(self, db: Database):
        self.db = db
        self._current_project: Optional[Project] = None

    @property
    def current_project(self) -> Optional[Project]:
        """Get the current active project."""
        if self._current_project:
            return self._current_project

        # Try to load from database
        data = self.db.get_active_project()
        if data:
            self._current_project = Project.from_dict(data)

        return self._current_project

    def create_project(
        self,
        path: Path,
        name: str = None,
        description: str = "",
    ) -> Project:
        """Create a new project.

        Args:
            path: Path to the project directory
            name: Project name (defaults to directory name)
            description: Project description

        Returns:
            The created Project
        """
        import uuid

        path = Path(path).resolve()
        path.mkdir(parents=True, exist_ok=True)

        project_id = str(uuid.uuid4())[:8]
        name = name or path.name

        self.db.create_project(
            project_id=project_id,
            name=name,
            path=str(path),
            description=description,
        )

        project = Project(
            project_id=project_id,
            name=name,
            path=str(path),
            description=description,
            status="active",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        return project

    def get_project(self, project_id: str) -> Optional[Project]:
        """Get a project by ID."""
        data = self.db.get_project(project_id)
        if data:
            return Project.from_dict(data)
        return None

    def list_projects(self, status: str = None) -> list[Project]:
        """List all projects, optionally filtered by status."""
        projects = []
        for data in self.db.list_projects():
            if status is None or data.get("status") == status:
                projects.append(Project.from_dict(data))
        return projects

    def switch_project(self, project_id: str) -> Optional[Project]:
        """Switch to a different project.

        Args:
            project_id: ID of the project to switch to

        Returns:
            The switched-to Project or None if not found
        """
        # Deactivate current project
        if self._current_project:
            self.db.update_project_status(self._current_project.project_id, "inactive")

        # Activate new project
        project = self.get_project(project_id)
        if project:
            self.db.update_project_status(project_id, "active")
            self._current_project = project

        return project

    def archive_project(self, project_id: str) -> bool:
        """Archive a project.

        Args:
            project_id: ID of the project to archive

        Returns:
            True if successful
        """
        project = self.get_project(project_id)
        if not project:
            return False

        self.db.update_project_status(project_id, "archived")

        if self._current_project and self._current_project.project_id == project_id:
            self._current_project = None

        return True

    def delete_project(self, project_id: str, delete_files: bool = False) -> bool:
        """Delete a project.

        Args:
            project_id: ID of the project to delete
            delete_files: Whether to also delete project files

        Returns:
            True if successful
        """
        project = self.get_project(project_id)
        if not project:
            return False

        if delete_files:
            import shutil
            project_path = Path(project.path)
            if project_path.exists():
                shutil.rmtree(project_path)

        self.db.update_project_status(project_id, "deleted")

        if self._current_project and self._current_project.project_id == project_id:
            self._current_project = None

        return True

    def get_project_stats(self, project_id: str) -> dict:
        """Get statistics for a project.

        Args:
            project_id: ID of the project

        Returns:
            Dictionary of project statistics
        """
        project = self.get_project(project_id)
        if not project:
            return {}

        # Get task counts
        all_tasks = self.db.list_tasks(project_id=project_id)
        tasks_by_status = {}
        for task in all_tasks:
            status = task.get("status", "unknown")
            tasks_by_status[status] = tasks_by_status.get(status, 0) + 1

        # Get agent assignments
        agents = self.db.list_agents(project_id=project_id)

        # Get decision count
        decisions = self.db.get_decisions(project_id)

        return {
            "project_id": project_id,
            "name": project.name,
            "status": project.status,
            "created_at": project.created_at.isoformat(),
            "tasks": {
                "total": len(all_tasks),
                "by_status": tasks_by_status,
            },
            "agents": len(agents),
            "decisions": len(decisions),
        }

    def find_project_by_path(self, path: Path) -> Optional[Project]:
        """Find a project by its path.

        Args:
            path: Path to search for

        Returns:
            Project if found, None otherwise
        """
        path_str = str(Path(path).resolve())

        for project_data in self.db.list_projects():
            if project_data["path"] == path_str:
                return Project.from_dict(project_data)

        return None

    def export_project_config(self, project_id: str) -> dict:
        """Export project configuration for backup/restore.

        Args:
            project_id: ID of the project

        Returns:
            Dictionary containing project configuration
        """
        project = self.get_project(project_id)
        if not project:
            return {}

        return {
            "project": {
                "id": project.project_id,
                "name": project.name,
                "path": project.path,
                "description": project.description,
            },
            "tasks": self.db.list_tasks(project_id=project_id),
            "decisions": self.db.get_decisions(project_id),
        }

    def import_project_config(self, config: dict, path: Path = None) -> Optional[Project]:
        """Import project configuration.

        Args:
            config: Configuration dictionary
            path: Override path for the project

        Returns:
            Created Project or None if failed
        """
        project_config = config.get("project", {})
        if not project_config:
            return None

        project_path = path or Path(project_config.get("path", "."))
        project = self.create_project(
            path=project_path,
            name=project_config.get("name"),
            description=project_config.get("description", ""),
        )

        # Import tasks
        for task in config.get("tasks", []):
            self.db.create_task(
                task_id=task["task_id"],
                project_id=project.project_id,
                title=task["title"],
                description=task.get("description", ""),
                created_by=task.get("created_by", "import"),
                priority=task.get("priority", 5),
            )

        # Import decisions
        for decision in config.get("decisions", []):
            self.db.log_decision(
                decision_id=decision["decision_id"],
                project_id=project.project_id,
                agent_id=decision["agent_id"],
                decision_type=decision["decision_type"],
                description=decision["description"],
                rationale=decision.get("rationale"),
            )

        return project
