# Council - Multi-Agent AI Engineering Team

A Python-based orchestration system that manages a team of specialized AI agents (Business Specialist, Product Manager, UI Engineer, Backend Engineer) that collaborate to build applications.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      TMUX SESSION: council                       │
├─────────────┬─────────────┬─────────────┬─────────────┬─────────┤
│ Notifications│  Business   │   Product   │     UI      │ Backend │
│    Pane     │  Specialist │   Manager   │  Engineer   │ Engineer│
│             │             │             │             │         │
│ [!] PM needs│  Claude CLI │  Claude CLI │  Claude CLI │ Claude  │
│    input    │   Process   │   Process   │   Process   │   CLI   │
│ [link: pm]  │             │             │             │         │
└─────────────┴─────────────┴─────────────┴─────────────┴─────────┘
```

## Installation

```bash
# Install the package
pip install -e .

# Or with development dependencies
pip install -e ".[dev]"
```

### Requirements
- Python 3.10+
- tmux (for multi-pane terminal)
- Claude CLI (`claude` command must be available)

## Quick Start

```bash
# Start the council on a new project
council start ./my-project

# Attach to the tmux session to see all agents
council attach

# Check notifications
council notifications

# Go to a specific agent
council agent pm    # Product Manager
council agent ui    # UI Engineer
council agent be    # Backend Engineer
council agent biz   # Business Specialist
```

## CLI Commands

### Project Management

```bash
# Start council on a project
council start /path/to/project [--name "Project Name"] [--integration]

# Stop all agents
council stop

# Attach to tmux session
council attach

# List projects
council projects

# Switch to a different project
council switch <project_id>

# Check status
council status
```

### Agent Interaction

```bash
# Go to an agent's terminal (and see pending questions)
council agent <name>

# Send a message to an agent
council message <agent> "your message"

# Assign a task to an agent
council task <agent> "task description" [--context "additional context"]

# Answer a pending question
council answer <agent> <question_id> "your answer"
```

### Agent Aliases
- `pm`, `product` → Product Manager
- `ui`, `frontend`, `fe` → UI Engineer
- `backend`, `be`, `api` → Backend Engineer
- `business`, `biz`, `bs` → Business Specialist
- `integration`, `int` → Integration Engineer
- `notifications`, `notif`, `n` → Notifications pane

### Custom Agents

```bash
# Enroll a new agent role
council enroll devops --name "DevOps Engineer" --prompt-file prompts/devops.md

# Or with inline prompt
council enroll qa --name "QA Engineer" --prompt "You are a QA Engineer..."

# List available agents
council list-agents
```

### Learnings System

```bash
# View learnings for an agent
council learnings <agent> [--category mistakes|patterns|preferences]

# Record a mistake
council learn-mistake <agent> --title "Title" --what "What happened" --correction "How to fix"

# Record a successful pattern
council learn-pattern <agent> --title "Title" --pattern "The pattern" --when "When to use"
```

## Agent Roles

### Business Specialist
- Market research and competitive analysis
- Feature ideation based on market gaps
- Business viability assessment
- Sends ideas to Product Manager

### Product Manager (Central Coordinator)
- Evaluates ideas from Business Specialist
- Makes go/no-go decisions (escalates to human when needed)
- Breaks down features into tasks for engineers
- Primary interface for human decisions

### UI Engineer
- Frontend framework selection
- Component architecture
- UI/UX implementation
- Coordinates with Backend on API contracts

### Backend Engineer
- API design and implementation
- Database schema design
- Authentication/security
- Coordinates with UI on API contracts

### Integration Engineer (Optional)
- Third-party integrations
- CI/CD pipeline setup
- Deployment configuration
- Monitoring setup

## Inter-Agent Communication

Agents communicate using special markers in their output:

```
[TO:agent_id]message content[/TO]  - Send to specific agent
[QUESTION]question text[/QUESTION] - Ask human for input
```

The message bus handles routing between agents, and questions trigger notifications.

## Semi-Autonomous Operation

Agents work independently but pause at:
- Key decision points
- When blocked or need clarification
- Before destructive operations
- On task completion for review

## Data Storage

- **SQLite database**: Agent states, messages, tasks, decisions
- **Markdown files**: Agent learnings (mistakes, patterns, preferences)

Default location: `~/.council/`

## Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=council
```

## Project Structure

```
council/
├── council/
│   ├── __init__.py
│   ├── main.py              # CLI entry point
│   ├── orchestrator.py      # Main orchestration
│   ├── agent.py             # Base Agent class
│   ├── agents/              # Role implementations
│   ├── communication/       # Message bus & notifications
│   ├── memory/              # Database & learnings
│   ├── terminal/            # tmux management
│   └── projects/            # Multi-project support
├── prompts/agents/          # System prompts (customizable)
├── tests/
├── pyproject.toml
└── README.md
```

## Customization

### Custom System Prompts
Edit files in `prompts/agents/` to customize agent behavior.

### Enrolling New Agents
Create a prompt file and use:
```bash
council enroll <role_id> --name "Display Name" --prompt-file prompts/custom.md
```

## License

MIT
