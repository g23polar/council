"""Routes commands and interactions to specific agent panes."""

from typing import Optional
from council.terminal.tmux_manager import TmuxManager, get_tmux_manager


class PaneRouter:
    """Routes messages and commands to the appropriate agent panes."""

    # Agent ID aliases for easier navigation
    ALIASES = {
        "business": "business_specialist",
        "biz": "business_specialist",
        "bs": "business_specialist",
        "pm": "product_manager",
        "product": "product_manager",
        "ui": "ui_engineer",
        "frontend": "ui_engineer",
        "fe": "ui_engineer",
        "backend": "backend_engineer",
        "be": "backend_engineer",
        "api": "backend_engineer",
        "integration": "integration_engineer",
        "int": "integration_engineer",
        "notifications": "notifications",
        "notif": "notifications",
        "n": "notifications",
    }

    def __init__(self, tmux_manager: TmuxManager = None):
        self.tmux = tmux_manager or get_tmux_manager()
        self._agent_registry: dict[str, str] = {}  # agent_id -> role

    def register_agent(self, agent_id: str, role: str) -> None:
        """Register an agent with the router."""
        self._agent_registry[agent_id] = role

    def resolve_alias(self, name: str) -> str:
        """Resolve an alias to an agent ID."""
        name_lower = name.lower()
        return self.ALIASES.get(name_lower, name)

    def route_to_agent(self, agent_name: str) -> bool:
        """Focus on a specific agent's pane."""
        agent_id = self.resolve_alias(agent_name)

        if agent_id == "notifications":
            return self.tmux.focus_notifications()

        return self.tmux.focus_agent_pane(agent_id)

    def send_command(self, agent_name: str, command: str) -> bool:
        """Send a command to an agent's pane."""
        agent_id = self.resolve_alias(agent_name)
        return self.tmux.send_to_pane(agent_id, command)

    def broadcast(self, command: str) -> dict[str, bool]:
        """Send a command to all agent panes."""
        results = {}
        for agent_id in self._agent_registry:
            results[agent_id] = self.tmux.send_to_pane(agent_id, command)
        return results

    def get_agent_output(self, agent_name: str, lines: int = 50) -> Optional[str]:
        """Get recent output from an agent's pane."""
        agent_id = self.resolve_alias(agent_name)
        return self.tmux.get_pane_output(agent_id, lines)

    def list_agents(self) -> list[dict]:
        """List all registered agents with their info."""
        agents = []
        for agent_id, role in self._agent_registry.items():
            agents.append({
                "agent_id": agent_id,
                "role": role,
                "aliases": [k for k, v in self.ALIASES.items() if v == agent_id],
            })
        return agents

    def get_routing_table(self) -> dict:
        """Get the full routing table for debugging."""
        return {
            "aliases": self.ALIASES,
            "registered_agents": self._agent_registry,
            "tmux_panes": [p.__dict__ if hasattr(p, '__dict__') else p
                          for p in self.tmux.list_panes()],
        }
