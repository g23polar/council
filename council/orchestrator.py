"""Main orchestration logic for the council system."""

import uuid
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

from council.agent import Agent, AgentStatus
from council.agents import (
    BusinessSpecialist,
    ProductManager,
    UIEngineer,
    BackendEngineer,
    IntegrationEngineer,
)
from council.memory.database import Database
from council.memory.learnings import LearningsManager
from council.communication.message_bus import MessageBus, Message, MessageType
from council.communication.notifications import NotificationManager, NotificationPriority
from council.terminal.tmux_manager import get_tmux_manager, TmuxManager
from council.terminal.pane_router import PaneRouter


# Agent class registry for dynamic enrollment
AGENT_REGISTRY = {
    "business_specialist": BusinessSpecialist,
    "product_manager": ProductManager,
    "ui_engineer": UIEngineer,
    "backend_engineer": BackendEngineer,
    "integration_engineer": IntegrationEngineer,
}

# Default agents to start with a project
DEFAULT_AGENTS = [
    "business_specialist",
    "product_manager",
    "ui_engineer",
    "backend_engineer",
]


@dataclass
class CouncilConfig:
    """Configuration for the council system."""

    data_dir: Path = field(default_factory=lambda: Path.home() / ".council")
    project_path: Path = None
    project_id: str = None
    auto_start_agents: bool = True
    include_integration: bool = False


class Council:
    """Main orchestrator for the multi-agent engineering team.

    Manages:
    - Agent lifecycle (creation, start, stop)
    - Inter-agent communication
    - Human notifications
    - Project context
    - Learning/memory system
    """

    def __init__(self, config: CouncilConfig = None):
        self.config = config or CouncilConfig()

        # Ensure data directory exists
        self.config.data_dir.mkdir(parents=True, exist_ok=True)

        # Initialize core systems
        self.db = Database(self.config.data_dir / "council.db")
        self.learnings = LearningsManager(self.config.data_dir / "learnings")
        self.tmux = get_tmux_manager()
        self.router = PaneRouter(self.tmux)
        self.message_bus = MessageBus(self.db)
        self.notifications = NotificationManager(self.db, self.tmux)

        # Agent management
        self.agents: dict[str, Agent] = {}
        self._custom_agents: dict[str, type] = {}  # For enrolled custom agents

        # Current project
        self.project_id: Optional[str] = self.config.project_id
        self.project_path: Optional[Path] = self.config.project_path

    def initialize_project(self, project_path: Path, name: str = None, description: str = "") -> str:
        """Initialize a new project.

        Args:
            project_path: Path to the project directory
            name: Project name (defaults to directory name)
            description: Project description

        Returns:
            The project ID
        """
        project_path = Path(project_path).resolve()
        project_path.mkdir(parents=True, exist_ok=True)

        project_id = str(uuid.uuid4())[:8]
        name = name or project_path.name

        # Create project in database
        self.db.create_project(
            project_id=project_id,
            name=name,
            path=str(project_path),
            description=description,
        )

        self.project_id = project_id
        self.project_path = project_path

        return project_id

    def start(self, project_path: Path = None, agents: list[str] = None) -> bool:
        """Start the council for a project.

        Args:
            project_path: Path to the project (uses existing if not provided)
            agents: List of agent roles to start (uses defaults if not provided)

        Returns:
            True if successful
        """
        if project_path:
            self.project_path = Path(project_path).resolve()
            # Check if project exists or create new
            existing = self.db.get_active_project()
            if existing and existing["path"] == str(self.project_path):
                self.project_id = existing["project_id"]
            else:
                self.project_id = self.initialize_project(self.project_path)

        if not self.project_path:
            print("Error: No project path specified")
            return False

        # Create tmux session
        if not self.tmux.create_session(str(self.project_path)):
            print("Warning: Could not create tmux session, running in fallback mode")

        # Determine which agents to start
        agent_roles = agents or DEFAULT_AGENTS
        if self.config.include_integration and "integration_engineer" not in agent_roles:
            agent_roles.append("integration_engineer")

        # Start agents
        for role in agent_roles:
            self._start_agent(role)

        return True

    def _start_agent(self, role: str) -> Optional[Agent]:
        """Start a single agent.

        Args:
            role: The agent role to start

        Returns:
            The started Agent or None if failed
        """
        # Get agent class
        agent_class = AGENT_REGISTRY.get(role) or self._custom_agents.get(role)
        if not agent_class:
            print(f"Error: Unknown agent role: {role}")
            return None

        agent_id = role
        agent = agent_class(
            agent_id=agent_id,
            project_path=self.project_path,
            project_id=self.project_id,
            on_notification=self._handle_notification,
            on_message=self._handle_message,
        )

        # Create tmux pane for agent
        pane_id = self.tmux.create_agent_pane(
            agent_id=agent_id,
            role=agent.DISPLAY_NAME,
            project_path=str(self.project_path),
        )

        # Register with database
        self.db.register_agent(agent_id, role, pane_id)

        # Subscribe to message bus
        self.message_bus.subscribe(agent_id, lambda m: self._deliver_message_to_agent(agent, m))

        # Register with router
        self.router.register_agent(agent_id, role)

        # Inject learnings
        learnings = self.learnings.get_recent_learnings(agent_id)
        if learnings and "No learnings" not in learnings:
            agent.inject_learning(learnings)

        # Start the agent process
        if self.config.auto_start_agents:
            agent.start()

        self.agents[agent_id] = agent
        return agent

    def _handle_notification(self, agent_id: str, message: str, priority: int) -> None:
        """Handle a notification from an agent."""
        agent = self.agents.get(agent_id)
        role = agent.DISPLAY_NAME if agent else "Unknown"

        self.notifications.create(
            agent_id=agent_id,
            agent_role=role,
            title="Agent needs attention",
            message=message,
            priority=NotificationPriority(priority),
            project_id=self.project_id,
            action_required=True,
        )

    def _handle_message(self, from_agent: str, to_agent: str, msg_type: str, content: str) -> None:
        """Handle inter-agent message."""
        self.message_bus.publish(
            from_agent=from_agent,
            to_agent=to_agent,
            message_type=MessageType(msg_type) if msg_type in MessageType.__members__.values() else MessageType.INFO,
            content=content,
            project_id=self.project_id,
        )

    def _deliver_message_to_agent(self, agent: Agent, message: Message) -> None:
        """Deliver a message to an agent."""
        agent.receive_message(
            from_agent=message.from_agent,
            message_type=message.message_type.value,
            content=message.content,
        )

    def stop(self) -> None:
        """Stop all agents and clean up."""
        for agent in self.agents.values():
            agent.stop()

        self.agents.clear()
        self.tmux.kill_session()

    def enroll_agent(self, role: str, display_name: str, system_prompt: str) -> bool:
        """Enroll a new custom agent role.

        Args:
            role: Unique identifier for the role
            display_name: Human-readable name
            system_prompt: System prompt for the agent

        Returns:
            True if successful
        """
        if role in AGENT_REGISTRY or role in self._custom_agents:
            print(f"Error: Agent role '{role}' already exists")
            return False

        # Create a custom agent class dynamically
        custom_class = type(
            f"Custom{role.title().replace('_', '')}Agent",
            (Agent,),
            {
                "ROLE": role,
                "DISPLAY_NAME": display_name,
                "DEFAULT_SYSTEM_PROMPT": system_prompt,
            }
        )

        self._custom_agents[role] = custom_class

        # Start the agent if council is running
        if self.project_path and self.project_id:
            self._start_agent(role)

        return True

    def send_to_agent(self, agent_name: str, message: str) -> bool:
        """Send a message to an agent from the human.

        Args:
            agent_name: Agent ID or alias
            message: Message to send

        Returns:
            True if successful
        """
        agent_id = self.router.resolve_alias(agent_name)
        agent = self.agents.get(agent_id)

        if not agent:
            print(f"Error: Agent '{agent_name}' not found")
            return False

        return agent.send_prompt(f"[Human]: {message}")

    def assign_task(self, agent_name: str, task: str, context: str = "") -> bool:
        """Assign a task to an agent.

        Args:
            agent_name: Agent ID or alias
            task: Task description
            context: Additional context

        Returns:
            True if successful
        """
        agent_id = self.router.resolve_alias(agent_name)
        agent = self.agents.get(agent_id)

        if not agent:
            print(f"Error: Agent '{agent_name}' not found")
            return False

        # Record task in database
        task_id = str(uuid.uuid4())[:8]
        self.db.create_task(
            task_id=task_id,
            project_id=self.project_id,
            title=task[:100],
            description=task,
            created_by="human",
        )
        self.db.update_task(task_id, assigned_to=agent_id, status="in_progress")

        return agent.send_task(task, context)

    def get_notifications(self) -> list[dict]:
        """Get all unread notifications."""
        return [n.to_dict() for n in self.notifications.get_unread()]

    def acknowledge_notification(self, notification_id: str) -> bool:
        """Acknowledge a notification."""
        return self.notifications.acknowledge(notification_id)

    def get_agent_questions(self, agent_name: str = None) -> list[dict]:
        """Get pending questions from agents.

        Args:
            agent_name: Specific agent or None for all

        Returns:
            List of pending questions
        """
        if agent_name:
            agent_id = self.router.resolve_alias(agent_name)
            agent = self.agents.get(agent_id)
            if agent:
                return [
                    {
                        "question_id": q.question_id,
                        "agent_id": agent_id,
                        "question": q.question,
                        "priority": q.priority.value,
                        "created_at": q.created_at.isoformat(),
                    }
                    for q in agent.get_pending_questions()
                ]
            return []

        # All agents
        questions = []
        for agent_id, agent in self.agents.items():
            for q in agent.get_pending_questions():
                questions.append({
                    "question_id": q.question_id,
                    "agent_id": agent_id,
                    "question": q.question,
                    "priority": q.priority.value,
                    "created_at": q.created_at.isoformat(),
                })

        return sorted(questions, key=lambda q: q["priority"])

    def answer_question(self, agent_name: str, question_id: str, answer: str) -> bool:
        """Answer a pending question from an agent.

        Args:
            agent_name: Agent ID or alias
            question_id: ID of the question
            answer: The answer

        Returns:
            True if successful
        """
        agent_id = self.router.resolve_alias(agent_name)
        agent = self.agents.get(agent_id)

        if not agent:
            print(f"Error: Agent '{agent_name}' not found")
            return False

        success = agent.answer_question(question_id, answer)

        if success:
            # Clear the notification for this question
            self.notifications.acknowledge(question_id)

        return success

    def record_mistake(self, agent_name: str, title: str, what_happened: str, correction: str) -> None:
        """Record a mistake for an agent's learning."""
        agent_id = self.router.resolve_alias(agent_name)
        self.learnings.add_mistake(agent_id, title, what_happened, correction)

    def record_pattern(self, agent_name: str, title: str, pattern: str, when_to_use: str) -> None:
        """Record a successful pattern for an agent."""
        agent_id = self.router.resolve_alias(agent_name)
        self.learnings.add_pattern(agent_id, title, pattern, when_to_use)

    def record_preference(self, agent_name: str, title: str, preference: str) -> None:
        """Record a user preference for an agent."""
        agent_id = self.router.resolve_alias(agent_name)
        self.learnings.add_preference(agent_id, title, preference)

    def get_status(self) -> dict:
        """Get overall council status."""
        return {
            "project_id": self.project_id,
            "project_path": str(self.project_path) if self.project_path else None,
            "agents": {
                agent_id: agent.get_status()
                for agent_id, agent in self.agents.items()
            },
            "notifications": self.notifications.get_summary(),
            "message_bus": self.message_bus.get_stats(),
        }

    def focus_agent(self, agent_name: str) -> bool:
        """Focus on a specific agent's terminal pane.

        Args:
            agent_name: Agent ID or alias

        Returns:
            True if successful
        """
        return self.router.route_to_agent(agent_name)

    def focus_notifications(self) -> bool:
        """Focus on the notifications pane."""
        return self.router.route_to_agent("notifications")

    def list_agents(self) -> list[dict]:
        """List all registered agents."""
        return self.router.list_agents()

    def attach(self) -> bool:
        """Attach to the tmux session."""
        return self.tmux.attach_session()
