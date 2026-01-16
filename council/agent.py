"""Base Agent class with Claude CLI integration."""

import subprocess
import threading
import queue
import json
import uuid
from pathlib import Path
from typing import Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from pydantic import BaseModel


class AgentStatus(str, Enum):
    """Agent status states."""

    IDLE = "idle"
    ACTIVE = "active"
    PAUSED = "paused"  # Waiting for human input
    BLOCKED = "blocked"  # Blocked on dependency
    ERROR = "error"


class QuestionPriority(int, Enum):
    """Priority levels for questions."""

    CRITICAL = 1  # Blocking, needs immediate answer
    HIGH = 3  # Important decision
    NORMAL = 5  # Standard question
    LOW = 7  # Nice to have input


@dataclass
class PendingQuestion:
    """A question awaiting human response."""

    question_id: str
    question: str
    context: Optional[str] = None
    options: Optional[list[str]] = None
    priority: QuestionPriority = QuestionPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.now)
    answer: Optional[str] = None


@dataclass
class AgentContext:
    """Context maintained by an agent."""

    project_path: Path
    project_id: str
    current_task: Optional[str] = None
    task_history: list[str] = field(default_factory=list)
    conversation_history: list[dict] = field(default_factory=list)


class Agent:
    """Base class for all council agents.

    Each agent wraps a Claude Code CLI subprocess and manages
    communication, state, and inter-agent messaging.
    """

    # To be overridden by subclasses
    ROLE = "base"
    DISPLAY_NAME = "Base Agent"

    def __init__(
        self,
        agent_id: str,
        project_path: Path,
        project_id: str,
        system_prompt: str = "",
        on_notification: Optional[Callable[[str, str, int], None]] = None,
        on_message: Optional[Callable[[str, str, str, str], None]] = None,
    ):
        self.agent_id = agent_id
        self.project_path = Path(project_path)
        self.project_id = project_id
        self.system_prompt = system_prompt

        self.status = AgentStatus.IDLE
        self.pending_questions: list[PendingQuestion] = []
        self.context = AgentContext(
            project_path=self.project_path,
            project_id=project_id,
        )

        # Callbacks
        self._on_notification = on_notification
        self._on_message = on_message

        # Process management
        self._process: Optional[subprocess.Popen] = None
        self._output_queue: queue.Queue = queue.Queue()
        self._input_queue: queue.Queue = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self._running = False

    @property
    def is_running(self) -> bool:
        """Check if the agent process is running."""
        return self._running and self._process is not None

    def start(self) -> bool:
        """Start the Claude CLI subprocess for this agent."""
        if self.is_running:
            return True

        try:
            # Build the claude command with system prompt
            cmd = [
                "claude",
                "--print",  # Output mode for programmatic use
                "--output-format", "stream-json",  # JSON streaming output
            ]

            if self.system_prompt:
                cmd.extend(["--system-prompt", self.system_prompt])

            # Start the process
            self._process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(self.project_path),
                text=True,
                bufsize=1,  # Line buffered
            )

            self._running = True
            self.status = AgentStatus.ACTIVE

            # Start output reader thread
            self._reader_thread = threading.Thread(
                target=self._read_output,
                daemon=True,
            )
            self._reader_thread.start()

            return True

        except FileNotFoundError:
            print(f"Error: 'claude' CLI not found. Please install Claude Code.")
            self.status = AgentStatus.ERROR
            return False
        except Exception as e:
            print(f"Error starting agent {self.agent_id}: {e}")
            self.status = AgentStatus.ERROR
            return False

    def stop(self) -> None:
        """Stop the agent process."""
        self._running = False

        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            finally:
                self._process = None

        self.status = AgentStatus.IDLE

    def _read_output(self) -> None:
        """Background thread to read process output."""
        while self._running and self._process:
            try:
                line = self._process.stdout.readline()
                if not line:
                    if self._process.poll() is not None:
                        break
                    continue

                self._output_queue.put(line.strip())
                self._process_output_line(line.strip())

            except Exception as e:
                if self._running:
                    print(f"Error reading output from {self.agent_id}: {e}")
                break

    def _process_output_line(self, line: str) -> None:
        """Process a line of output from Claude CLI."""
        try:
            data = json.loads(line)

            # Handle different message types from Claude CLI
            msg_type = data.get("type", "")

            if msg_type == "assistant":
                # Claude's response text
                content = data.get("content", "")
                self._handle_response(content)

            elif msg_type == "tool_use":
                # Claude is using a tool
                tool_name = data.get("name", "")
                self._handle_tool_use(tool_name, data)

            elif msg_type == "error":
                # Error from Claude
                error = data.get("error", "Unknown error")
                self._handle_error(error)

        except json.JSONDecodeError:
            # Plain text output
            pass

    def _handle_response(self, content: str) -> None:
        """Handle a response from Claude."""
        # Check for special markers that indicate needing human input
        if "[NEED_INPUT]" in content or "[QUESTION]" in content:
            self._extract_and_queue_question(content)

        # Check for inter-agent message markers
        if "[TO:" in content:
            self._extract_and_send_message(content)

    def _handle_tool_use(self, tool_name: str, data: dict) -> None:
        """Handle tool use by Claude."""
        # Track what tools the agent is using
        pass

    def _handle_error(self, error: str) -> None:
        """Handle an error from Claude."""
        self.status = AgentStatus.ERROR
        if self._on_notification:
            self._on_notification(
                self.agent_id,
                f"Error: {error}",
                QuestionPriority.CRITICAL.value,
            )

    def _extract_and_queue_question(self, content: str) -> None:
        """Extract question from response and queue for human."""
        # Simple extraction - look for content between markers
        question_text = content

        # Try to parse structured question
        if "[QUESTION]" in content:
            parts = content.split("[QUESTION]")
            if len(parts) > 1:
                question_text = parts[1].split("[/QUESTION]")[0].strip()

        question = PendingQuestion(
            question_id=str(uuid.uuid4()),
            question=question_text,
            context=self.context.current_task,
        )

        self.pending_questions.append(question)
        self.status = AgentStatus.PAUSED

        # Notify human
        if self._on_notification:
            self._on_notification(
                self.agent_id,
                f"Question: {question_text[:100]}...",
                question.priority.value,
            )

    def _extract_and_send_message(self, content: str) -> None:
        """Extract inter-agent message and send via callback."""
        # Parse [TO:agent_id] message content [/TO]
        import re
        pattern = r"\[TO:(\w+)\](.*?)\[/TO\]"
        matches = re.findall(pattern, content, re.DOTALL)

        for target_agent, message in matches:
            if self._on_message:
                self._on_message(
                    self.agent_id,
                    target_agent,
                    "info",
                    message.strip(),
                )

    def send_prompt(self, prompt: str) -> bool:
        """Send a prompt to the agent."""
        if not self.is_running or not self._process:
            return False

        try:
            self._process.stdin.write(prompt + "\n")
            self._process.stdin.flush()
            return True
        except Exception as e:
            print(f"Error sending prompt to {self.agent_id}: {e}")
            return False

    def send_task(self, task: str, context: str = "") -> bool:
        """Send a task to the agent with optional context."""
        self.context.current_task = task

        full_prompt = f"""
## New Task
{task}

## Context
{context if context else 'No additional context.'}

## Instructions
- Work on this task autonomously
- If you need human input, wrap your question in [QUESTION]...[/QUESTION] markers
- If you need to communicate with another agent, use [TO:agent_id]message[/TO] markers
- When you complete the task, summarize what you did
"""
        return self.send_prompt(full_prompt)

    def answer_question(self, question_id: str, answer: str) -> bool:
        """Provide an answer to a pending question."""
        for q in self.pending_questions:
            if q.question_id == question_id:
                q.answer = answer
                self.pending_questions.remove(q)

                # Resume agent with the answer
                self.status = AgentStatus.ACTIVE
                return self.send_prompt(f"Human response to your question: {answer}")

        return False

    def get_pending_questions(self) -> list[PendingQuestion]:
        """Get all pending questions sorted by priority."""
        return sorted(self.pending_questions, key=lambda q: q.priority.value)

    def get_output(self, timeout: float = 0.1) -> Optional[str]:
        """Get next output line from the agent."""
        try:
            return self._output_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def get_all_output(self) -> list[str]:
        """Get all available output."""
        output = []
        while True:
            try:
                output.append(self._output_queue.get_nowait())
            except queue.Empty:
                break
        return output

    def receive_message(self, from_agent: str, message_type: str, content: str) -> bool:
        """Receive a message from another agent."""
        prompt = f"""
## Message from {from_agent}
Type: {message_type}

{content}

## Instructions
Process this message and continue your work. If you need to respond to {from_agent}, use [TO:{from_agent}]your response[/TO].
"""
        return self.send_prompt(prompt)

    def inject_learning(self, learning: str) -> bool:
        """Inject a learning/correction into the agent's context."""
        prompt = f"""
## Important Learning
The following is important context from past experience:

{learning}

Please keep this in mind for your current and future work.
"""
        return self.send_prompt(prompt)

    def get_status(self) -> dict:
        """Get the agent's current status."""
        return {
            "agent_id": self.agent_id,
            "role": self.ROLE,
            "display_name": self.DISPLAY_NAME,
            "status": self.status.value,
            "project_id": self.project_id,
            "current_task": self.context.current_task,
            "pending_questions": len(self.pending_questions),
            "is_running": self.is_running,
        }

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False
