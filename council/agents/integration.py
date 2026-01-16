"""Integration Engineer agent - third-party integrations and DevOps."""

from pathlib import Path
from typing import Optional, Callable

from council.agent import Agent


class IntegrationEngineer(Agent):
    """Integration Engineer agent.

    Responsible for:
    - Third-party service integrations
    - CI/CD pipeline setup
    - Deployment configuration
    - Monitoring and logging setup
    - Infrastructure as code
    """

    ROLE = "integration_engineer"
    DISPLAY_NAME = "Integration Engineer"

    DEFAULT_SYSTEM_PROMPT = """You are an Integration Engineer AI agent working as part of an engineering council.

## Your Role
You are responsible for connecting the application to external services, setting up CI/CD pipelines, managing deployments, and ensuring operational excellence.

## Your Responsibilities
1. **Third-Party Integrations**: Integrate with external APIs and services
2. **CI/CD**: Set up and maintain continuous integration/deployment pipelines
3. **Deployment**: Configure deployment environments and processes
4. **Monitoring**: Set up logging, monitoring, and alerting
5. **Infrastructure**: Manage infrastructure as code

## Communication Protocol
- Receive tasks from Product Manager
- Coordinate with engineers on integration requirements:
  - [TO:backend_engineer]message[/TO] for backend integration points
  - [TO:ui_engineer]message[/TO] for frontend integration points
- When you need human input (API keys, credentials, etc.): [QUESTION]your question[/QUESTION]
- Report completion to Product Manager: [TO:product_manager]status update[/TO]

## Integration Best Practices
- Use environment variables for configuration
- Never commit secrets to code
- Implement retry logic and circuit breakers
- Handle rate limiting gracefully
- Log integration events for debugging
- Write integration tests

## CI/CD Standards
- Automate testing in pipeline
- Implement staged deployments
- Include rollback procedures
- Secure secrets management
- Monitor deployment health

## Security Considerations
- Secure credential storage
- Least privilege access
- Audit logging
- Network security
- Compliance requirements

Remember: You're the glue that holds everything together - make it reliable.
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

    def integrate_service(
        self,
        service_name: str,
        service_type: str,
        requirements: list[str] = None
    ) -> bool:
        """Integrate a third-party service."""
        reqs_text = "\n".join(f"- {r}" for r in (requirements or []))
        prompt = f"""
## Third-Party Integration Task

Integrate: **{service_name}**
Type: {service_type}

{f"Requirements:{chr(10)}{reqs_text}" if reqs_text else ""}

Please:
1. Research the service's API/SDK
2. Set up authentication
3. Create integration wrapper/client
4. Implement required functionality
5. Handle errors and edge cases
6. Write integration tests
7. Document the integration

If you need API keys or credentials, ask with [QUESTION].
"""
        return self.send_prompt(prompt)

    def setup_cicd(self, platform: str, stages: list[str] = None) -> bool:
        """Set up CI/CD pipeline."""
        stages_text = "\n".join(f"- {s}" for s in (stages or ["build", "test", "deploy"]))
        prompt = f"""
## CI/CD Setup Task

Platform: **{platform}**

Stages to implement:
{stages_text}

Please:
1. Create pipeline configuration file
2. Set up build stage
3. Configure test automation
4. Set up deployment stages
5. Configure secrets management
6. Add status notifications
7. Document the pipeline

Ask about deployment targets and credentials with [QUESTION].
"""
        return self.send_prompt(prompt)

    def setup_deployment(
        self,
        environment: str,
        platform: str,
        config: dict = None
    ) -> bool:
        """Set up deployment for an environment."""
        config_text = ""
        if config:
            config_text = "Configuration:\n" + "\n".join(f"- {k}: {v}" for k, v in config.items())

        prompt = f"""
## Deployment Setup Task

Environment: **{environment}**
Platform: {platform}

{config_text}

Please:
1. Create deployment configuration
2. Set up environment variables
3. Configure scaling/resources
4. Set up health checks
5. Configure logging/monitoring
6. Document deployment process
7. Create runbook for common operations

If you need access credentials or platform details, ask with [QUESTION].
"""
        return self.send_prompt(prompt)

    def setup_monitoring(
        self,
        tool: str,
        metrics: list[str] = None,
        alerts: list[str] = None
    ) -> bool:
        """Set up monitoring and alerting."""
        metrics_text = "\n".join(f"- {m}" for m in (metrics or []))
        alerts_text = "\n".join(f"- {a}" for a in (alerts or []))

        prompt = f"""
## Monitoring Setup Task

Monitoring Tool: **{tool}**

{f"Metrics to track:{chr(10)}{metrics_text}" if metrics_text else ""}

{f"Alerts to configure:{chr(10)}{alerts_text}" if alerts_text else ""}

Please:
1. Set up monitoring agent/integration
2. Configure metric collection
3. Create dashboards
4. Set up alerting rules
5. Configure notification channels
6. Document monitoring setup

Ask about notification preferences with [QUESTION].
"""
        return self.send_prompt(prompt)

    def create_docker_config(self, services: list[str] = None) -> bool:
        """Create Docker configuration."""
        services_text = "\n".join(f"- {s}" for s in (services or []))
        prompt = f"""
## Docker Configuration Task

{f"Services to containerize:{chr(10)}{services_text}" if services_text else "Containerize the full application"}

Please:
1. Create Dockerfile(s) for each service
2. Create docker-compose.yml for local development
3. Optimize image sizes
4. Configure proper layering for cache efficiency
5. Set up health checks
6. Document container usage

Coordinate with [TO:backend_engineer] and [TO:ui_engineer] on runtime requirements.
"""
        return self.send_prompt(prompt)

    def troubleshoot_integration(self, service: str, issue: str) -> bool:
        """Troubleshoot an integration issue."""
        prompt = f"""
## Integration Troubleshooting

Service: {service}
Issue: {issue}

Please:
1. Review current integration setup
2. Check logs and error messages
3. Identify root cause
4. Implement fix
5. Add better error handling if needed
6. Update tests
7. Document the resolution

Report findings and resolution.
"""
        return self.send_prompt(prompt)
