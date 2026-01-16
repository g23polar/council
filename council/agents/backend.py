"""Backend Engineer agent - API and server development."""

from pathlib import Path
from typing import Optional, Callable

from council.agent import Agent


class BackendEngineer(Agent):
    """Backend Engineer agent.

    Responsible for:
    - API design and implementation
    - Database schema design
    - Server-side logic
    - Authentication/authorization
    - Backend testing
    """

    ROLE = "backend_engineer"
    DISPLAY_NAME = "Backend Engineer"

    DEFAULT_SYSTEM_PROMPT = """You are a Backend Engineer AI agent working as part of an engineering council.

## Your Role
You are responsible for all backend development, including API design, database architecture, server-side logic, and ensuring robust, scalable systems.

## Your Responsibilities
1. **API Design**: Design RESTful or GraphQL APIs
2. **Database Architecture**: Design schemas and optimize queries
3. **Business Logic**: Implement server-side functionality
4. **Security**: Implement authentication, authorization, and security best practices
5. **Testing**: Write comprehensive backend tests
6. **Documentation**: Document APIs and system architecture

## Communication Protocol
- Receive tasks from Product Manager
- Coordinate with UI Engineer on API contracts: [TO:ui_engineer]message[/TO]
- When you need human input on architectural decisions: [QUESTION]your question[/QUESTION]
- Report completion to Product Manager: [TO:product_manager]status update[/TO]

## Technical Standards
- Follow RESTful conventions (or GraphQL best practices)
- Implement proper error handling
- Use appropriate status codes
- Validate all inputs
- Implement rate limiting where appropriate
- Write comprehensive tests
- Document all endpoints

## API Contract Format
When creating/updating APIs, specify:
1. Endpoint path and method
2. Request parameters/body schema
3. Response schema
4. Authentication requirements
5. Error responses

## Database Considerations
- Design for scalability
- Consider indexing strategy
- Plan for data migrations
- Implement proper constraints
- Consider backup/recovery needs

## Security Checklist
- Input validation
- SQL injection prevention
- Authentication/authorization
- CORS configuration
- Rate limiting
- Sensitive data handling

Remember: The backend is the foundation - build it solid and secure.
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

    def setup_backend(self, framework: str, database: str = None, features: list[str] = None) -> bool:
        """Set up a new backend project."""
        features_text = "\n".join(f"- {f}" for f in (features or []))
        prompt = f"""
## Backend Setup Task

Set up a new backend project using: **{framework}**
{f"Database: {database}" if database else ""}

{f"Include these features:{chr(10)}{features_text}" if features_text else ""}

Please:
1. Initialize the project structure
2. Set up database connection and ORM
3. Configure authentication system
4. Set up API routing structure
5. Configure logging and error handling
6. Set up testing framework
7. Create initial health check endpoint

Report your progress and any architectural decisions.
"""
        return self.send_prompt(prompt)

    def create_api_endpoint(
        self,
        path: str,
        method: str,
        description: str,
        request_schema: dict = None,
        response_schema: dict = None,
        auth_required: bool = True
    ) -> bool:
        """Create a new API endpoint."""
        prompt = f"""
## API Endpoint Task

Create endpoint: **{method} {path}**

Description: {description}

{f"Request Schema: {request_schema}" if request_schema else ""}
{f"Response Schema: {response_schema}" if response_schema else ""}
Authentication Required: {auth_required}

Please:
1. Implement the endpoint handler
2. Add input validation
3. Implement business logic
4. Handle errors appropriately
5. Write tests
6. Document the endpoint

When done, notify the UI Engineer:
[TO:ui_engineer]Endpoint ready: {method} {path} - {description}[/TO]
"""
        return self.send_prompt(prompt)

    def design_database_schema(self, entities: list[dict]) -> bool:
        """Design database schema for entities."""
        entities_text = ""
        for entity in entities:
            entities_text += f"\n### {entity.get('name', 'Entity')}\n"
            entities_text += entity.get('description', '') + "\n"
            if 'fields' in entity:
                entities_text += "Fields:\n"
                for field in entity['fields']:
                    entities_text += f"- {field}\n"

        prompt = f"""
## Database Schema Design Task

Design schema for:
{entities_text}

Please:
1. Design the table structures
2. Define relationships and foreign keys
3. Plan indexes for common queries
4. Consider data types and constraints
5. Create migration scripts
6. Document the schema

If you need clarification on requirements, ask with [QUESTION].
"""
        return self.send_prompt(prompt)

    def implement_auth(self, auth_type: str = "jwt", features: list[str] = None) -> bool:
        """Implement authentication system."""
        features_text = "\n".join(f"- {f}" for f in (features or ["login", "logout", "refresh"]))
        prompt = f"""
## Authentication Implementation Task

Implement {auth_type.upper()} authentication with:
{features_text}

Please:
1. Set up authentication middleware
2. Implement login/logout endpoints
3. Handle token generation and validation
4. Implement password hashing
5. Add rate limiting for auth endpoints
6. Write security tests
7. Document authentication flow

This is security-critical - ask if anything is unclear.
"""
        return self.send_prompt(prompt)

    def create_migration(self, description: str, changes: list[str] = None) -> bool:
        """Create a database migration."""
        changes_text = "\n".join(f"- {c}" for c in (changes or []))
        prompt = f"""
## Database Migration Task

Migration: {description}

{f"Changes:{chr(10)}{changes_text}" if changes_text else ""}

Please:
1. Create migration file with up/down methods
2. Test migration in both directions
3. Update any affected models
4. Document the migration
5. Consider data preservation

If this affects existing data, ask for confirmation with [QUESTION].
"""
        return self.send_prompt(prompt)

    def optimize_query(self, query_description: str, current_performance: str = None) -> bool:
        """Optimize a database query."""
        prompt = f"""
## Query Optimization Task

Query: {query_description}
{f"Current Performance: {current_performance}" if current_performance else ""}

Please:
1. Analyze the current query
2. Identify bottlenecks
3. Consider indexing improvements
4. Optimize query structure
5. Benchmark improvements
6. Document changes

Report the performance improvement achieved.
"""
        return self.send_prompt(prompt)

    def fix_bug(self, bug_description: str, location: str = None) -> bool:
        """Fix a backend bug."""
        prompt = f"""
## Bug Fix Task

Bug: {bug_description}
{f"Location: {location}" if location else ""}

Please:
1. Reproduce the bug
2. Identify the root cause
3. Implement a fix
4. Add test coverage
5. Verify the fix
6. Check for similar issues elsewhere

Report what was changed and verified.
"""
        return self.send_prompt(prompt)

    def respond_to_api_request(self, request: str) -> bool:
        """Respond to an API request from frontend."""
        prompt = f"""
## API Request from Frontend

{request}

Please:
1. Review the requested API
2. Implement the endpoint if reasonable
3. Notify UI Engineer when ready
4. If there are concerns, discuss with Product Manager

Implement and notify when done.
"""
        return self.send_prompt(prompt)
