"""Tmux session and pane management for the council system."""

import subprocess
from typing import Optional
from dataclasses import dataclass, field

try:
    import libtmux
    LIBTMUX_AVAILABLE = True
except ImportError:
    LIBTMUX_AVAILABLE = False


@dataclass
class PaneInfo:
    """Information about a tmux pane."""

    pane_id: str
    agent_id: str
    role: str
    window_index: int
    pane_index: int


class TmuxManager:
    """Manages tmux sessions and panes for the council agents."""

    SESSION_NAME = "council"
    NOTIFICATION_PANE_NAME = "notifications"

    def __init__(self):
        self.server: Optional["libtmux.Server"] = None
        self.session: Optional["libtmux.Session"] = None
        self.panes: dict[str, PaneInfo] = {}
        self._notification_pane_id: Optional[str] = None

        if LIBTMUX_AVAILABLE:
            self.server = libtmux.Server()

    def _check_tmux_available(self) -> bool:
        """Check if tmux is available."""
        try:
            subprocess.run(["tmux", "-V"], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    def session_exists(self) -> bool:
        """Check if the council session already exists."""
        if not self.server:
            return False
        try:
            return self.server.has_session(self.SESSION_NAME)
        except Exception:
            return False

    def create_session(self, project_path: str) -> bool:
        """Create a new tmux session for the council."""
        if not LIBTMUX_AVAILABLE or not self._check_tmux_available():
            print("Error: tmux or libtmux not available")
            return False

        try:
            # Kill existing session if it exists
            if self.session_exists():
                self.kill_session()

            # Create new session with notification window
            self.session = self.server.new_session(
                session_name=self.SESSION_NAME,
                start_directory=project_path,
                window_name=self.NOTIFICATION_PANE_NAME,
            )

            # Get the notification pane
            notification_window = self.session.windows[0]
            notification_pane = notification_window.panes[0]
            self._notification_pane_id = notification_pane.pane_id

            # Send initial notification display command
            notification_pane.send_keys(
                "echo '=== Council Notifications ===' && "
                "echo 'Waiting for agents to start...' && "
                "echo '' && "
                "tail -f /tmp/council_notifications.log 2>/dev/null || "
                "echo 'No notifications yet.'"
            )

            return True

        except Exception as e:
            print(f"Error creating tmux session: {e}")
            return False

    def create_agent_pane(self, agent_id: str, role: str, project_path: str) -> Optional[str]:
        """Create a new pane for an agent."""
        if not self.session:
            if not self.session_exists():
                return None
            self.session = self.server.sessions.filter(session_name=self.SESSION_NAME)[0]

        try:
            # Create a new window for the agent
            window = self.session.new_window(
                window_name=agent_id,
                start_directory=project_path,
            )

            pane = window.panes[0]
            pane_id = pane.pane_id

            # Store pane info
            self.panes[agent_id] = PaneInfo(
                pane_id=pane_id,
                agent_id=agent_id,
                role=role,
                window_index=window.window_index,
                pane_index=0,
            )

            # Send initial message to pane
            pane.send_keys(f"echo '=== {role} ({agent_id}) ===' && echo 'Initializing...'")

            return pane_id

        except Exception as e:
            print(f"Error creating agent pane: {e}")
            return None

    def send_to_pane(self, agent_id: str, command: str) -> bool:
        """Send a command to an agent's pane."""
        if agent_id not in self.panes:
            return False

        try:
            pane_info = self.panes[agent_id]
            window = self.session.windows.filter(window_name=agent_id)[0]
            pane = window.panes[pane_info.pane_index]
            pane.send_keys(command)
            return True
        except Exception as e:
            print(f"Error sending to pane: {e}")
            return False

    def send_notification(self, message: str) -> bool:
        """Send a notification to the notification pane."""
        try:
            # Append to notification log file
            with open("/tmp/council_notifications.log", "a") as f:
                f.write(f"{message}\n")
            return True
        except Exception as e:
            print(f"Error sending notification: {e}")
            return False

    def focus_agent_pane(self, agent_id: str) -> bool:
        """Focus on a specific agent's pane."""
        if not self.session or agent_id not in self.panes:
            return False

        try:
            window = self.session.windows.filter(window_name=agent_id)[0]
            window.select()
            return True
        except Exception as e:
            print(f"Error focusing pane: {e}")
            return False

    def focus_notifications(self) -> bool:
        """Focus on the notifications pane."""
        if not self.session:
            return False

        try:
            window = self.session.windows.filter(window_name=self.NOTIFICATION_PANE_NAME)[0]
            window.select()
            return True
        except Exception as e:
            print(f"Error focusing notifications: {e}")
            return False

    def get_pane_output(self, agent_id: str, lines: int = 50) -> Optional[str]:
        """Get recent output from an agent's pane."""
        if agent_id not in self.panes:
            return None

        try:
            window = self.session.windows.filter(window_name=agent_id)[0]
            pane = window.panes[0]
            return "\n".join(pane.capture_pane(start=-lines))
        except Exception as e:
            print(f"Error capturing pane output: {e}")
            return None

    def list_panes(self) -> list[PaneInfo]:
        """List all agent panes."""
        return list(self.panes.values())

    def kill_agent_pane(self, agent_id: str) -> bool:
        """Kill an agent's pane/window."""
        if agent_id not in self.panes:
            return False

        try:
            window = self.session.windows.filter(window_name=agent_id)[0]
            window.kill()
            del self.panes[agent_id]
            return True
        except Exception as e:
            print(f"Error killing pane: {e}")
            return False

    def kill_session(self) -> bool:
        """Kill the entire council session."""
        try:
            if self.session:
                self.session.kill()
            elif self.session_exists():
                session = self.server.sessions.filter(session_name=self.SESSION_NAME)[0]
                session.kill()

            self.session = None
            self.panes = {}
            self._notification_pane_id = None

            # Clean up notification log
            try:
                import os
                os.remove("/tmp/council_notifications.log")
            except FileNotFoundError:
                pass

            return True
        except Exception as e:
            print(f"Error killing session: {e}")
            return False

    def attach_session(self) -> bool:
        """Attach to the council session (for CLI use)."""
        if not self.session_exists():
            return False

        try:
            subprocess.run(["tmux", "attach-session", "-t", self.SESSION_NAME])
            return True
        except Exception as e:
            print(f"Error attaching to session: {e}")
            return False

    def get_session_layout(self) -> dict:
        """Get information about the current session layout."""
        if not self.session:
            if not self.session_exists():
                return {}
            self.session = self.server.sessions.filter(session_name=self.SESSION_NAME)[0]

        layout = {
            "session_name": self.SESSION_NAME,
            "windows": [],
        }

        for window in self.session.windows:
            window_info = {
                "name": window.window_name,
                "index": window.window_index,
                "panes": len(window.panes),
            }
            layout["windows"].append(window_info)

        return layout


class TmuxManagerFallback:
    """Fallback manager when tmux is not available."""

    def __init__(self):
        self.panes: dict[str, dict] = {}

    def session_exists(self) -> bool:
        return False

    def create_session(self, project_path: str) -> bool:
        print("Warning: tmux not available, running in fallback mode")
        return True

    def create_agent_pane(self, agent_id: str, role: str, project_path: str) -> Optional[str]:
        self.panes[agent_id] = {"role": role, "path": project_path}
        return f"fallback_{agent_id}"

    def send_to_pane(self, agent_id: str, command: str) -> bool:
        print(f"[{agent_id}] Would execute: {command}")
        return True

    def send_notification(self, message: str) -> bool:
        print(f"[NOTIFICATION] {message}")
        return True

    def focus_agent_pane(self, agent_id: str) -> bool:
        print(f"Would focus on agent: {agent_id}")
        return True

    def focus_notifications(self) -> bool:
        print("Would focus on notifications")
        return True

    def get_pane_output(self, agent_id: str, lines: int = 50) -> Optional[str]:
        return None

    def list_panes(self) -> list:
        return [{"agent_id": k, **v} for k, v in self.panes.items()]

    def kill_agent_pane(self, agent_id: str) -> bool:
        if agent_id in self.panes:
            del self.panes[agent_id]
        return True

    def kill_session(self) -> bool:
        self.panes = {}
        return True

    def attach_session(self) -> bool:
        print("Cannot attach: tmux not available")
        return False

    def get_session_layout(self) -> dict:
        return {"fallback_mode": True, "panes": list(self.panes.keys())}


def get_tmux_manager() -> TmuxManager | TmuxManagerFallback:
    """Get the appropriate tmux manager based on availability."""
    if LIBTMUX_AVAILABLE:
        manager = TmuxManager()
        if manager._check_tmux_available():
            return manager
    return TmuxManagerFallback()
