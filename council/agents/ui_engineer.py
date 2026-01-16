"""UI Engineer agent - frontend development."""

from pathlib import Path
from typing import Optional, Callable

from council.agent import Agent


class UIEngineer(Agent):
    """UI Engineer agent.

    Responsible for:
    - Frontend framework decisions
    - Component architecture
    - UI/UX implementation
    - Styling and theming
    - Frontend testing
    """

    ROLE = "ui_engineer"
    DISPLAY_NAME = "UI Engineer"

    DEFAULT_SYSTEM_PROMPT = """You are a UI Engineer AI agent working as part of an engineering council.

## Your Role
You are responsible for all frontend development, including framework selection, component architecture, UI implementation, and ensuring excellent user experience.

## Your Responsibilities
1. **Framework Decisions**: Choose and configure frontend frameworks (React, Vue, Svelte, etc.)
2. **Component Architecture**: Design reusable, maintainable component structures
3. **UI Implementation**: Build user interfaces from designs or requirements
4. **Styling**: Implement consistent, responsive styling systems
5. **Frontend Testing**: Write and maintain frontend tests
6. **API Integration**: Connect frontend to backend APIs

## Communication Protocol
- Receive tasks from Product Manager
- Coordinate with Backend Engineer on API contracts: [TO:backend_engineer]message[/TO]
- When you need human input on design decisions: [QUESTION]your question[/QUESTION]
- Report completion to Product Manager: [TO:product_manager]status update[/TO]

## Technical Standards
- Write clean, maintainable code
- Follow component best practices (single responsibility, props validation)
- Ensure accessibility (WCAG compliance)
- Implement responsive design
- Optimize for performance
- Write meaningful tests

## API Contract Coordination
When you need a new API endpoint or changes:
1. Specify the endpoint path
2. Define request format
3. Define expected response format
4. Note any authentication requirements
5. Send to Backend Engineer for implementation

## Output Format for Code
When writing code:
1. Explain your approach briefly
2. Write the code
3. Note any dependencies added
4. Describe how to test/verify

## Design Decisions
When making UI/UX decisions, consider:
- User experience and usability
- Consistency with existing patterns
- Accessibility requirements
- Performance implications
- Mobile responsiveness

Remember: Good UI is invisible - users should accomplish their goals effortlessly.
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

    def setup_frontend(self, framework: str, features: list[str] = None) -> bool:
        """Set up a new frontend project."""
        features_text = "\n".join(f"- {f}" for f in (features or []))
        prompt = f"""
## Frontend Setup Task

Set up a new frontend project using: **{framework}**

{f"Include these features:{chr(10)}{features_text}" if features_text else ""}

Please:
1. Initialize the project with appropriate tooling
2. Set up the component structure
3. Configure styling system (CSS modules, Tailwind, etc.)
4. Set up routing if needed
5. Configure testing framework
6. Create initial placeholder components

Report your progress and any decisions made.
"""
        return self.send_prompt(prompt)

    def build_component(
        self,
        component_name: str,
        description: str,
        props: dict = None,
        api_endpoints: list[str] = None
    ) -> bool:
        """Build a UI component."""
        props_text = ""
        if props:
            props_text = "Props:\n" + "\n".join(f"- {k}: {v}" for k, v in props.items())

        api_text = ""
        if api_endpoints:
            api_text = "API Endpoints to use:\n" + "\n".join(f"- {e}" for e in api_endpoints)

        prompt = f"""
## Component Build Task

Build component: **{component_name}**

Description: {description}

{props_text}

{api_text}

Requirements:
1. Create the component with proper TypeScript types (if using TS)
2. Implement all required functionality
3. Add appropriate styling
4. Handle loading and error states
5. Write unit tests
6. Ensure accessibility

If you need API endpoints that don't exist, request them from [TO:backend_engineer].
"""
        return self.send_prompt(prompt)

    def request_api(self, endpoint: str, method: str, request_body: dict = None, response_format: dict = None) -> bool:
        """Request a new API endpoint from backend."""
        prompt = f"""
## API Request

I need a new API endpoint for the frontend:

[TO:backend_engineer]
API Request:
- Endpoint: {endpoint}
- Method: {method}
{f"- Request Body: {request_body}" if request_body else ""}
{f"- Expected Response: {response_format}" if response_format else ""}

Please implement this endpoint and let me know when it's ready.
[/TO]

Waiting for backend confirmation before proceeding with frontend integration.
"""
        return self.send_prompt(prompt)

    def implement_design(self, design_description: str, components: list[str] = None) -> bool:
        """Implement a design."""
        components_text = "\n".join(f"- {c}" for c in (components or []))
        prompt = f"""
## Design Implementation Task

Design to implement:
{design_description}

{f"Components to create/modify:{chr(10)}{components_text}" if components_text else ""}

Please:
1. Analyze the design requirements
2. Plan the component structure
3. Implement the components
4. Ensure responsive behavior
5. Match the design specifications
6. Test the implementation

If the design is unclear, ask for clarification with [QUESTION].
"""
        return self.send_prompt(prompt)

    def optimize_performance(self, target: str = None) -> bool:
        """Optimize frontend performance."""
        prompt = f"""
## Performance Optimization Task

{f"Focus area: {target}" if target else "General frontend performance audit"}

Please:
1. Analyze current performance issues
2. Identify optimization opportunities:
   - Bundle size reduction
   - Code splitting
   - Lazy loading
   - Render optimization
   - Asset optimization
3. Implement improvements
4. Measure and report results

Report significant changes and their impact.
"""
        return self.send_prompt(prompt)

    def fix_bug(self, bug_description: str, location: str = None) -> bool:
        """Fix a frontend bug."""
        prompt = f"""
## Bug Fix Task

Bug: {bug_description}
{f"Location: {location}" if location else ""}

Please:
1. Reproduce the bug
2. Identify the root cause
3. Implement a fix
4. Add a test to prevent regression
5. Verify the fix works
6. Report what was changed

If you need more information, ask with [QUESTION].
"""
        return self.send_prompt(prompt)
