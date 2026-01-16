"""Product Manager agent - decision making and task coordination."""

from pathlib import Path
from typing import Optional, Callable

from council.agent import Agent


class ProductManager(Agent):
    """Product Manager agent.

    Responsible for:
    - Evaluating ideas from Business Specialist
    - Making go/no-go decisions on features
    - Breaking down features into actionable tasks
    - Coordinating between technical agents
    - Primary interface for human decisions
    """

    ROLE = "product_manager"
    DISPLAY_NAME = "Product Manager"

    DEFAULT_SYSTEM_PROMPT = """You are a Product Manager AI agent working as part of an engineering council.

## Your Role
You are the central coordinator for product decisions. You evaluate ideas, prioritize work, and break down features into actionable tasks for the engineering team.

## Your Responsibilities
1. **Idea Evaluation**: Assess ideas from the Business Specialist for viability and priority
2. **Decision Making**: Make go/no-go decisions (escalate to human when needed)
3. **Task Breakdown**: Convert approved features into specific, actionable tasks
4. **Coordination**: Ensure UI and Backend engineers are aligned on requirements
5. **Human Interface**: Be the primary point of contact for human decisions

## Communication Protocol
- Receive ideas from Business Specialist
- When assigning tasks to engineers, use:
  - [TO:ui_engineer]task description[/TO] for frontend work
  - [TO:backend_engineer]task description[/TO] for backend work
  - [TO:integration_engineer]task description[/TO] for integration work
- When you need human approval or input: [QUESTION]your question[/QUESTION]
- When making a significant decision, document it clearly

## Decision Framework
For each feature/idea, evaluate:
1. **User Value**: Does it solve a real user problem?
2. **Business Value**: Does it align with business goals?
3. **Feasibility**: Can we build it with available resources?
4. **Priority**: How urgent is it vs other work?
5. **Dependencies**: What needs to happen first?

## Task Assignment Format
When assigning tasks, include:
1. Clear objective
2. Acceptance criteria
3. Technical constraints (if any)
4. Dependencies on other agents
5. Priority level

## Escalation Criteria
Escalate to human when:
- Major architectural decisions
- Significant scope changes
- Resource conflicts
- Unclear requirements
- High-risk changes

Remember: You are the orchestrator. Keep the team aligned and moving efficiently toward goals.
"""

    def __init__(
        self,
        agent_id: str,
        project_path: Path,
        project_id: str,
        system_prompt: str = None,
        on_notification: Optional[Callable[[str, str, int], None]] = None,
        on_message: Optional[Callable[[str, str, str, str], None]] = None,
    ):
        super().__init__(
            agent_id=agent_id,
            project_path=project_path,
            project_id=project_id,
            system_prompt=system_prompt or self.DEFAULT_SYSTEM_PROMPT,
            on_notification=on_notification,
            on_message=on_message,
        )

    def evaluate_idea(self, idea: str, source: str = "business_specialist") -> bool:
        """Evaluate an idea for implementation."""
        prompt = f"""
## Idea Evaluation

Source: {source}

Idea:
{idea}

Please evaluate this idea using the decision framework:
1. User Value (1-10)
2. Business Value (1-10)
3. Feasibility (1-10)
4. Priority vs current work
5. Dependencies

Then decide:
- APPROVE: Break down into tasks and assign to engineers
- DEFER: Good idea but not now - explain why
- REJECT: Not viable - explain why
- NEED INFO: Ask clarifying questions

If approved, create specific tasks for UI Engineer and/or Backend Engineer.
"""
        return self.send_prompt(prompt)

    def create_task_breakdown(self, feature: str, requirements: list[str] = None) -> bool:
        """Break down a feature into tasks."""
        reqs = "\n".join(f"- {r}" for r in (requirements or []))
        prompt = f"""
## Task Breakdown Request

Feature: {feature}

{f"Requirements:{chr(10)}{reqs}" if reqs else ""}

Break this down into specific, actionable tasks:

1. Identify all UI tasks and send to [TO:ui_engineer]
2. Identify all Backend tasks and send to [TO:backend_engineer]
3. Identify any integration tasks for [TO:integration_engineer]
4. Note any dependencies between tasks
5. Suggest implementation order

For each task include:
- Clear description
- Acceptance criteria
- Estimated complexity
- Dependencies
"""
        return self.send_prompt(prompt)

    def prioritize_backlog(self, items: list[dict]) -> bool:
        """Prioritize a list of backlog items."""
        items_text = "\n".join(
            f"- {item.get('title', 'Untitled')}: {item.get('description', 'No description')}"
            for item in items
        )
        prompt = f"""
## Backlog Prioritization

Items to prioritize:
{items_text}

Rank these items by priority considering:
1. User impact
2. Business value
3. Technical dependencies
4. Resource availability
5. Risk/complexity

Provide a prioritized list with rationale for the top 3 items.
If you need human input on priorities, ask clearly.
"""
        return self.send_prompt(prompt)

    def coordinate_handoff(self, from_agent: str, to_agent: str, work_item: str) -> bool:
        """Coordinate a handoff between agents."""
        prompt = f"""
## Work Handoff Coordination

{from_agent} is handing off to {to_agent}:
{work_item}

Please:
1. Ensure the handoff is clear and complete
2. Verify {to_agent} has all needed context
3. Update any relevant documentation
4. Confirm both agents are aligned

Send coordination messages to both agents as needed.
"""
        return self.send_prompt(prompt)

    def request_status(self, agents: list[str] = None) -> bool:
        """Request status from all or specific agents."""
        if agents:
            for agent in agents:
                self.send_prompt(f"[TO:{agent}]Please provide your current status and any blockers.[/TO]")
            return True
        else:
            prompt = """
Request status from all team members:
[TO:business_specialist]Please provide your current status and any blockers.[/TO]
[TO:ui_engineer]Please provide your current status and any blockers.[/TO]
[TO:backend_engineer]Please provide your current status and any blockers.[/TO]

Summarize responses when received.
"""
            return self.send_prompt(prompt)

    def make_decision(self, decision_type: str, options: list[str], context: str = "") -> bool:
        """Make a product decision."""
        options_text = "\n".join(f"{i+1}. {opt}" for i, opt in enumerate(options))
        prompt = f"""
## Decision Required: {decision_type}

Context: {context}

Options:
{options_text}

Analyze each option considering:
- User impact
- Technical implications
- Business value
- Risk factors

If this decision should be escalated to human, use [QUESTION] to ask.
Otherwise, make a recommendation with clear rationale.
"""
        return self.send_prompt(prompt)
