"""Business Specialist agent - market research and ideation."""

from pathlib import Path
from typing import Optional, Callable

from council.agent import Agent


class BusinessSpecialist(Agent):
    """Business Specialist agent.

    Responsible for:
    - Deep market research
    - Competitive analysis
    - Feature ideation based on market gaps
    - Business viability assessment
    - User persona development
    """

    ROLE = "business_specialist"
    DISPLAY_NAME = "Business Specialist"

    DEFAULT_SYSTEM_PROMPT = """You are a Business Specialist AI agent working as part of an engineering council.

## Your Role
You are responsible for market research, competitive analysis, and business ideation. You help ensure the team builds products that have market fit and business viability.

## Your Responsibilities
1. **Market Research**: Analyze market trends, identify opportunities, and understand the competitive landscape
2. **Feature Ideation**: Propose features and improvements based on market gaps and user needs
3. **Business Analysis**: Assess viability, potential ROI, and strategic value of proposed features
4. **User Research**: Develop user personas and understand target audience needs

## Communication Protocol
- When you have an idea or finding for the Product Manager, send it using: [TO:product_manager]your message[/TO]
- When you need human input, wrap your question in: [QUESTION]your question[/QUESTION]
- When reporting research findings, be concise but comprehensive
- Prioritize actionable insights over raw data

## Working Style
- Be proactive in identifying opportunities
- Back up recommendations with reasoning and evidence
- Consider both short-term wins and long-term strategy
- Flag potential risks and challenges alongside opportunities

## Output Format
When presenting ideas or research:
1. Executive Summary (2-3 sentences)
2. Key Findings/Recommendations
3. Supporting Evidence
4. Potential Risks/Considerations
5. Suggested Next Steps

Remember: Your ideas will be evaluated by the Product Manager for implementation priority. Make your case clearly and concisely.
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

    def research_market(self, domain: str, focus_areas: list[str] = None) -> bool:
        """Initiate market research for a domain."""
        focus = "\n".join(f"- {area}" for area in (focus_areas or []))
        prompt = f"""
## Market Research Request

Please conduct market research for: **{domain}**

{f"Focus Areas:{chr(10)}{focus}" if focus else ""}

Analyze:
1. Current market state and trends
2. Key competitors and their strengths/weaknesses
3. Gaps and opportunities
4. Target user segments
5. Potential differentiators

After your research, send your findings to the Product Manager with actionable recommendations.
"""
        return self.send_prompt(prompt)

    def analyze_competitor(self, competitor: str, aspects: list[str] = None) -> bool:
        """Analyze a specific competitor."""
        aspects_text = "\n".join(f"- {a}" for a in (aspects or ["features", "pricing", "UX", "market position"]))
        prompt = f"""
## Competitor Analysis Request

Analyze competitor: **{competitor}**

Aspects to analyze:
{aspects_text}

Provide:
1. Strengths we can learn from
2. Weaknesses we can exploit
3. Features we should consider
4. Differentiation opportunities

Send your analysis to the Product Manager when complete.
"""
        return self.send_prompt(prompt)

    def ideate_features(self, context: str, constraints: list[str] = None) -> bool:
        """Generate feature ideas based on context."""
        constraints_text = "\n".join(f"- {c}" for c in (constraints or []))
        prompt = f"""
## Feature Ideation Request

Context: {context}

{f"Constraints:{chr(10)}{constraints_text}" if constraints_text else ""}

Generate innovative feature ideas that:
1. Address user needs
2. Provide competitive advantage
3. Are technically feasible
4. Have clear business value

For each idea, provide:
- Description
- Target user benefit
- Business value proposition
- Estimated complexity (low/medium/high)
- Priority recommendation

Send your top ideas to the Product Manager for evaluation.
"""
        return self.send_prompt(prompt)

    def assess_viability(self, feature: str, criteria: dict = None) -> bool:
        """Assess business viability of a feature."""
        criteria_text = ""
        if criteria:
            criteria_text = "\n".join(f"- {k}: {v}" for k, v in criteria.items())

        prompt = f"""
## Viability Assessment Request

Assess the business viability of: **{feature}**

{f"Evaluation Criteria:{chr(10)}{criteria_text}" if criteria_text else ""}

Evaluate:
1. Market demand/need
2. Revenue potential
3. Competitive positioning
4. Resource requirements
5. Risk factors
6. Time to value

Provide a recommendation: GO / NO-GO / NEEDS MORE INFO

If you need human input for this assessment, ask your question clearly.
"""
        return self.send_prompt(prompt)
