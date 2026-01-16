"""CLI entry point for the council system."""

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown

from council.orchestrator import Council, CouncilConfig, DEFAULT_AGENTS, AGENT_REGISTRY

app = typer.Typer(
    name="council",
    help="Multi-agent AI engineering team orchestration system",
    no_args_is_help=True,
)
console = Console()

# Global council instance (lazy loaded)
_council: Optional[Council] = None


def get_council() -> Council:
    """Get or create the global council instance."""
    global _council
    if _council is None:
        _council = Council()
    return _council


@app.command()
def start(
    project_path: Path = typer.Argument(..., help="Path to the project directory"),
    name: str = typer.Option(None, "--name", "-n", help="Project name"),
    include_integration: bool = typer.Option(False, "--integration", "-i", help="Include Integration Engineer"),
    agents: str = typer.Option(None, "--agents", "-a", help="Comma-separated list of agents to start"),
):
    """Start the council on a project directory."""
    config = CouncilConfig(
        project_path=project_path.resolve(),
        include_integration=include_integration,
    )

    council = Council(config)

    # Parse agent list if provided
    agent_list = None
    if agents:
        agent_list = [a.strip() for a in agents.split(",")]

    console.print(f"[bold green]Starting council on:[/bold green] {project_path}")

    if council.start(project_path, agent_list):
        console.print("[bold green]✓[/bold green] Council started successfully!")
        console.print()

        # Show agent status
        status = council.get_status()
        table = Table(title="Active Agents")
        table.add_column("Agent", style="cyan")
        table.add_column("Role", style="green")
        table.add_column("Status", style="yellow")

        for agent_id, info in status["agents"].items():
            table.add_row(agent_id, info["display_name"], info["status"])

        console.print(table)
        console.print()
        console.print("[dim]Use 'council attach' to view the tmux session[/dim]")
        console.print("[dim]Use 'council agent <name>' to interact with an agent[/dim]")
    else:
        console.print("[bold red]✗[/bold red] Failed to start council")
        raise typer.Exit(1)


@app.command()
def stop():
    """Stop all agents and clean up."""
    council = get_council()
    council.stop()
    console.print("[bold green]✓[/bold green] Council stopped")


@app.command()
def attach():
    """Attach to the council tmux session."""
    council = get_council()
    if not council.attach():
        console.print("[bold red]✗[/bold red] No active council session found")
        console.print("[dim]Start a session with: council start <project_path>[/dim]")
        raise typer.Exit(1)


@app.command()
def agent(
    name: str = typer.Argument(..., help="Agent name or alias (e.g., pm, ui, backend)"),
):
    """Go to an agent's terminal and see their pending questions."""
    council = get_council()

    # Get pending questions for this agent
    questions = council.get_agent_questions(name)

    if questions:
        console.print(f"\n[bold yellow]Pending questions from {name}:[/bold yellow]\n")
        for q in questions:
            console.print(Panel(
                q["question"],
                title=f"[{q['priority']}] Question ID: {q['question_id'][:8]}",
                border_style="yellow"
            ))
            console.print()
    else:
        console.print(f"\n[dim]No pending questions from {name}[/dim]\n")

    # Focus the agent's pane
    if council.focus_agent(name):
        console.print(f"[dim]Switched to {name}'s terminal[/dim]")
    else:
        console.print(f"[bold red]✗[/bold red] Could not find agent: {name}")


@app.command()
def message(
    agent_name: str = typer.Argument(..., help="Agent to message"),
    content: str = typer.Argument(..., help="Message content"),
):
    """Send a message to an agent."""
    council = get_council()

    if council.send_to_agent(agent_name, content):
        console.print(f"[bold green]✓[/bold green] Message sent to {agent_name}")
    else:
        console.print(f"[bold red]✗[/bold red] Failed to send message")
        raise typer.Exit(1)


@app.command()
def task(
    agent_name: str = typer.Argument(..., help="Agent to assign task to"),
    description: str = typer.Argument(..., help="Task description"),
    context: str = typer.Option("", "--context", "-c", help="Additional context"),
):
    """Assign a task to an agent."""
    council = get_council()

    if council.assign_task(agent_name, description, context):
        console.print(f"[bold green]✓[/bold green] Task assigned to {agent_name}")
    else:
        console.print(f"[bold red]✗[/bold red] Failed to assign task")
        raise typer.Exit(1)


@app.command()
def notifications():
    """Show all unread notifications."""
    council = get_council()
    notifs = council.get_notifications()

    if not notifs:
        console.print("[dim]No unread notifications[/dim]")
        return

    console.print(f"\n[bold]Notifications ({len(notifs)} unread)[/bold]\n")

    for n in notifs:
        priority_colors = {1: "red", 3: "yellow", 5: "blue", 7: "green", 9: "dim"}
        color = priority_colors.get(n["priority"], "white")

        console.print(Panel(
            f"{n['message']}\n\n[dim]Go to agent: council agent {n['agent_id']}[/dim]",
            title=f"[{color}]{n['title']}[/{color}] - {n['agent_role']}",
            border_style=color
        ))
        console.print()


@app.command()
def answer(
    agent_name: str = typer.Argument(..., help="Agent with the question"),
    question_id: str = typer.Argument(..., help="Question ID to answer"),
    response: str = typer.Argument(..., help="Your answer"),
):
    """Answer a pending question from an agent."""
    council = get_council()

    if council.answer_question(agent_name, question_id, response):
        console.print(f"[bold green]✓[/bold green] Answer sent to {agent_name}")
    else:
        console.print(f"[bold red]✗[/bold red] Failed to send answer")
        raise typer.Exit(1)


@app.command()
def enroll(
    role: str = typer.Argument(..., help="Unique role identifier"),
    display_name: str = typer.Option(..., "--name", "-n", help="Display name for the agent"),
    prompt_file: Path = typer.Option(None, "--prompt-file", "-p", help="File containing system prompt"),
    prompt: str = typer.Option(None, "--prompt", help="System prompt (inline)"),
):
    """Enroll a new custom agent role."""
    council = get_council()

    # Get system prompt
    system_prompt = ""
    if prompt_file:
        system_prompt = prompt_file.read_text()
    elif prompt:
        system_prompt = prompt
    else:
        console.print("[bold red]✗[/bold red] Must provide --prompt or --prompt-file")
        raise typer.Exit(1)

    if council.enroll_agent(role, display_name, system_prompt):
        console.print(f"[bold green]✓[/bold green] Enrolled new agent: {display_name} ({role})")
    else:
        console.print(f"[bold red]✗[/bold red] Failed to enroll agent")
        raise typer.Exit(1)


@app.command()
def projects():
    """List all projects."""
    council = get_council()
    project_list = council.db.list_projects()

    if not project_list:
        console.print("[dim]No projects found[/dim]")
        return

    table = Table(title="Projects")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="green")
    table.add_column("Path", style="blue")
    table.add_column("Status", style="yellow")

    for p in project_list:
        table.add_row(p["project_id"], p["name"], p["path"], p["status"])

    console.print(table)


@app.command("switch")
def switch_project(
    project_id: str = typer.Argument(..., help="Project ID to switch to"),
):
    """Switch to a different project."""
    council = get_council()
    project = council.db.get_project(project_id)

    if not project:
        console.print(f"[bold red]✗[/bold red] Project not found: {project_id}")
        raise typer.Exit(1)

    # Stop current session
    council.stop()

    # Start new session
    if council.start(Path(project["path"])):
        console.print(f"[bold green]✓[/bold green] Switched to project: {project['name']}")
    else:
        console.print(f"[bold red]✗[/bold red] Failed to switch projects")
        raise typer.Exit(1)


@app.command()
def learnings(
    agent_name: str = typer.Argument(..., help="Agent to view learnings for"),
    category: str = typer.Option(None, "--category", "-c", help="Category: mistakes, patterns, preferences"),
):
    """View learnings for an agent."""
    council = get_council()
    agent_id = council.router.resolve_alias(agent_name)

    content = council.learnings.get_learnings(agent_id, category)

    if not content:
        console.print(f"[dim]No learnings found for {agent_name}[/dim]")
        return

    console.print(Markdown(content))


@app.command("learn-mistake")
def learn_mistake(
    agent_name: str = typer.Argument(..., help="Agent to record learning for"),
    title: str = typer.Option(..., "--title", "-t", help="Short title"),
    what_happened: str = typer.Option(..., "--what", "-w", help="What went wrong"),
    correction: str = typer.Option(..., "--correction", "-c", help="How to avoid it"),
):
    """Record a mistake for an agent's learning."""
    council = get_council()
    council.record_mistake(agent_name, title, what_happened, correction)
    console.print(f"[bold green]✓[/bold green] Mistake recorded for {agent_name}")


@app.command("learn-pattern")
def learn_pattern(
    agent_name: str = typer.Argument(..., help="Agent to record learning for"),
    title: str = typer.Option(..., "--title", "-t", help="Short title"),
    pattern: str = typer.Option(..., "--pattern", "-p", help="The successful pattern"),
    when_to_use: str = typer.Option(..., "--when", "-w", help="When to use this pattern"),
):
    """Record a successful pattern for an agent."""
    council = get_council()
    council.record_pattern(agent_name, title, pattern, when_to_use)
    console.print(f"[bold green]✓[/bold green] Pattern recorded for {agent_name}")


@app.command()
def status():
    """Show council status."""
    council = get_council()
    info = council.get_status()

    if not info["project_id"]:
        console.print("[dim]No active council session[/dim]")
        return

    console.print(f"\n[bold]Project:[/bold] {info['project_path']}")
    console.print(f"[bold]Project ID:[/bold] {info['project_id']}")
    console.print()

    # Agents table
    if info["agents"]:
        table = Table(title="Agents")
        table.add_column("ID", style="cyan")
        table.add_column("Role", style="green")
        table.add_column("Status", style="yellow")
        table.add_column("Questions", style="magenta")

        for agent_id, agent_info in info["agents"].items():
            table.add_row(
                agent_id,
                agent_info["display_name"],
                agent_info["status"],
                str(agent_info["pending_questions"])
            )

        console.print(table)
    else:
        console.print("[dim]No agents running[/dim]")

    console.print()

    # Notifications summary
    notif_summary = info["notifications"]
    console.print(f"[bold]Notifications:[/bold] {notif_summary['unread']} unread, {notif_summary['action_required']} action required")


@app.command("list-agents")
def list_agents():
    """List available agent roles."""
    table = Table(title="Available Agent Roles")
    table.add_column("Role ID", style="cyan")
    table.add_column("Type", style="green")

    for role in AGENT_REGISTRY:
        table.add_row(role, "Built-in")

    council = get_council()
    for role in council._custom_agents:
        table.add_row(role, "Custom")

    console.print(table)
    console.print()
    console.print("[dim]Default agents:[/dim]", ", ".join(DEFAULT_AGENTS))


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
