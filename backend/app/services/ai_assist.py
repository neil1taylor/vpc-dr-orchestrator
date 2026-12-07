"""AI-Assisted resource grouping and runbook generation.

Phase 1 (MVP): Rule-based heuristics for resource grouping.
Phase 3: watsonx.ai-powered runbook generation, optimization, and plan explanation.

Groups discovered resources into logical application groups based on:
- Name prefix patterns (e.g., "prod-web-*", "staging-api-*")
- VPC membership
- Subnet co-location
- Role detection from naming conventions (web, app, db, cache, worker)
"""

import json
import logging
import re
from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.resource import Resource
from app.models.runbook import Runbook

logger = logging.getLogger(__name__)

# Role detection patterns
ROLE_PATTERNS = {
    "web": re.compile(r"(web|nginx|httpd|frontend|ui|www)", re.IGNORECASE),
    "app": re.compile(r"(app|api|backend|service|server)", re.IGNORECASE),
    "database": re.compile(r"(db|database|postgres|mysql|mongo|redis|cache)", re.IGNORECASE),
    "worker": re.compile(r"(worker|queue|job|batch|cron|scheduler)", re.IGNORECASE),
    "bastion": re.compile(r"(bastion|jump|gateway|vpn)", re.IGNORECASE),
    "loadbalancer": re.compile(r"(lb|load.?balance|haproxy|alb)", re.IGNORECASE),
}


class AIAssist:
    """Rule-based resource grouping and runbook generation (MVP heuristics)."""

    async def suggest_application_grouping(self, resources: list[dict]) -> list[dict]:
        """Group resources into suggested applications using heuristics.

        Returns a list of suggested groups, each with:
        - name: suggested application name
        - confidence: 0-100 confidence in the grouping
        - resources: list of resource dicts in the group
        - reasoning: explanation of why grouped together
        """
        if not resources:
            return []

        # Step 1: Extract name prefixes
        prefix_groups = self._group_by_name_prefix(resources)

        # Step 2: Group by VPC
        vpc_groups = self._group_by_vpc(resources)

        # Step 3: Merge strategies — prefer name prefix groups, fall back to VPC
        suggestions = []
        assigned_ids = set()

        # Name-prefix based groups (higher confidence)
        for prefix, group_resources in prefix_groups.items():
            if len(group_resources) >= 2:
                resource_ids = {r.get("id") or r.get("crn") for r in group_resources}
                if resource_ids - assigned_ids:
                    roles = self._detect_roles(group_resources)
                    suggestions.append(
                        {
                            "name": self._generate_app_name(prefix, roles),
                            "confidence": min(85, 50 + len(group_resources) * 5),
                            "resources": group_resources,
                            "resource_ids": [r.get("id") or r.get("crn") for r in group_resources],
                            "reasoning": (
                                f"Resources share naming prefix '{prefix}' "
                                f"suggesting they belong to the same application"
                            ),
                            "detected_roles": roles,
                        }
                    )
                    assigned_ids.update(resource_ids)

        # VPC-based groups for remaining resources (lower confidence)
        for vpc_id, group_resources in vpc_groups.items():
            unassigned = [
                r for r in group_resources if (r.get("id") or r.get("crn")) not in assigned_ids
            ]
            if len(unassigned) >= 2:
                vpc_name = unassigned[0].get("vpc_name", vpc_id[:8])
                roles = self._detect_roles(unassigned)
                suggestions.append(
                    {
                        "name": f"{vpc_name}-app",
                        "confidence": min(60, 30 + len(unassigned) * 3),
                        "resources": unassigned,
                        "resource_ids": [r.get("id") or r.get("crn") for r in unassigned],
                        "reasoning": f"Resources are co-located in VPC '{vpc_name}'",
                        "detected_roles": roles,
                    }
                )
                assigned_ids.update(r.get("id") or r.get("crn") for r in unassigned)

        # Singleton resources
        for r in resources:
            rid = r.get("id") or r.get("crn")
            if rid not in assigned_ids:
                suggestions.append(
                    {
                        "name": f"{r.get('name', 'unknown')}-standalone",
                        "confidence": 20,
                        "resources": [r],
                        "resource_ids": [rid],
                        "reasoning": "Resource could not be grouped with others",
                        "detected_roles": self._detect_roles([r]),
                    }
                )

        return suggestions

    async def generate_runbook_basic(self, application_id: str) -> dict:
        """Generate a basic runbook template (MVP fallback — no watsonx)."""
        return {
            "application_id": application_id,
            "name": "Default Recovery Runbook",
            "steps": [
                {
                    "order": 1,
                    "action": "validate_snapshots",
                    "description": "Verify latest snapshots are available",
                },
                {
                    "order": 2,
                    "action": "prepare_target",
                    "description": "Prepare target region environment",
                },
                {
                    "order": 3,
                    "action": "restore_volumes",
                    "description": "Restore block storage from snapshots",
                },
                {
                    "order": 4,
                    "action": "provision_instances",
                    "description": "Provision VSIs from restored volumes",
                },
                {
                    "order": 5,
                    "action": "health_check",
                    "description": ("Run health checks on provisioned infrastructure"),
                },
                {
                    "order": 6,
                    "action": "dns_cutover",
                    "description": "Update DNS to point to target region",
                },
                {
                    "order": 7,
                    "action": "notify_stakeholders",
                    "description": "Send recovery completion notifications",
                },
            ],
        }

    # ------------------------------------------------------------------
    # Phase 3: watsonx.ai-powered methods
    # ------------------------------------------------------------------

    def _get_watsonx(self):
        """Lazy-load WatsonxProvider so the class works without watsonx configured."""
        from app.providers.ibm_cloud.watsonx import WatsonxProvider

        return WatsonxProvider()

    async def _load_app_context(self, application_id: UUID, db: AsyncSession) -> dict:
        """Load application and its resources to build LLM context."""
        app_result = await db.execute(select(Application).where(Application.id == application_id))
        app = app_result.scalar_one_or_none()
        if not app:
            return {}

        res_result = await db.execute(
            select(Resource).where(Resource.application_id == application_id)
        )
        resources = res_result.scalars().all()

        resource_summaries = []
        for r in resources:
            raw = {}
            if r.raw_data and r.raw_data != "{}":
                try:
                    raw = json.loads(r.raw_data)
                except (json.JSONDecodeError, TypeError):
                    pass
            resource_summaries.append(
                {
                    "name": r.name,
                    "type": r.resource_type,
                    "region": r.region,
                    "status": r.status,
                    "vpc_id": r.vpc_id,
                    "recovery_group": r.recovery_group,
                    "recovery_order": r.recovery_order,
                    "vcpu": raw.get("vcpu", {}).get("count") if r.resource_type == "vsi" else None,
                    "capacity_gb": raw.get("capacity") if r.resource_type == "volume" else None,
                }
            )

        return {
            "application_name": app.name,
            "description": app.description,
            "tier": app.tier,
            "source_region": app.source_region,
            "target_region": app.target_region,
            "confidence_score": app.confidence_score,
            "resources": resource_summaries,
        }

    def _build_runbook_prompt(self, ctx: dict) -> str:
        """Build a detailed prompt for AI runbook generation."""
        resources_text = "\n".join(
            f"  - {r['name']} (type={r['type']}, region={r['region']}, status={r['status']})"
            for r in ctx.get("resources", [])
        )

        return f"""You are an IBM Cloud disaster recovery expert. \
Generate a detailed recovery runbook for the following application.

Application: {ctx.get("application_name", "Unknown")}
Description: {ctx.get("description", "N/A")}
DR Tier: {ctx.get("tier", "essential")}
Source Region: {ctx.get("source_region", "N/A")}
Target Region: {ctx.get("target_region", "N/A")}

Resources:
{resources_text}

Generate a JSON array of runbook steps. Each step must have:
- "order": integer (sequential)
- "action": one of [validate_snapshots, restore_volumes, provision_instances, health_check,
  dns_cutover, lb_activation, email_notification, slack_notification, wait, confirmation_gate]
- "name": human-readable step name
- "description": detailed description of what this step does
- "params": object with relevant parameters

Consider the DR tier when choosing steps:
- essential: basic snapshot restore, DNS cutover
- business: add load balancer activation, confirmation gates
- critical: pre-provisioned standby, fast switchover, multiple notifications
- always_on: minimal steps (standby already running), just DNS and health checks

Respond with ONLY a valid JSON array, no other text."""

    def _parse_runbook_steps(self, raw_text: str) -> list[dict]:
        """Parse LLM response into runbook step dicts."""
        # Try to extract JSON array from the response
        text = raw_text.strip()

        # Try direct parse
        try:
            steps = json.loads(text)
            if isinstance(steps, list):
                return steps
        except json.JSONDecodeError:
            pass

        # Try to find JSON array in the text
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            try:
                steps = json.loads(text[start : end + 1])
                if isinstance(steps, list):
                    return steps
            except json.JSONDecodeError:
                pass

        logger.warning("Failed to parse watsonx runbook response, using fallback")
        return []

    async def generate_runbook(self, application_id: UUID, db: AsyncSession) -> dict:
        """Generate an AI-powered runbook using watsonx.ai.

        Builds a detailed prompt with the application's topology (resources, tier,
        regions), sends it to watsonx for generation, and parses the response into
        structured RunbookStep objects.

        Falls back to the basic template if watsonx is not configured or fails.
        """
        ctx = await self._load_app_context(application_id, db)
        if not ctx:
            return {"error": "Application not found", "steps": []}

        try:
            watsonx = self._get_watsonx()
            prompt = self._build_runbook_prompt(ctx)
            raw = await watsonx.generate_text(prompt)
            steps = self._parse_runbook_steps(raw)

            if steps:
                logger.info(
                    "AI generated %d runbook steps for app %s",
                    len(steps),
                    application_id,
                )
                return {
                    "application_id": str(application_id),
                    "name": f"AI-Generated Recovery Runbook — {ctx['application_name']}",
                    "source": "watsonx",
                    "steps": steps,
                }
        except Exception:
            logger.exception("watsonx runbook generation failed, using fallback")

        # Fallback to basic template
        return await self.generate_runbook_basic(str(application_id))

    async def optimize_runbook(self, runbook_id: UUID, db: AsyncSession) -> dict:
        """Send an existing runbook to watsonx for optimization suggestions.

        Analyzes the current runbook steps and returns recommendations for
        improving the recovery workflow (reordering, adding safety checks,
        removing redundant steps, etc.).
        """
        result = await db.execute(select(Runbook).where(Runbook.id == runbook_id))
        runbook = result.scalar_one_or_none()
        if not runbook:
            return {"error": "Runbook not found", "suggestions": []}

        steps = json.loads(runbook.steps_json)

        # Build the application context
        ctx = await self._load_app_context(runbook.application_id, db)

        steps_text = json.dumps(steps, indent=2)
        prompt = f"""You are an IBM Cloud disaster recovery expert. Analyze this recovery runbook
and suggest optimizations.

Application: {ctx.get("application_name", "Unknown")}
DR Tier: {ctx.get("tier", "essential")}
Source Region: {ctx.get("source_region", "N/A")}
Target Region: {ctx.get("target_region", "N/A")}

Current runbook steps:
{steps_text}

Analyze the runbook and provide optimization suggestions. For each suggestion provide:
- "category": one of [reorder, add_step, remove_step, modify_step, add_safety_check, performance]
- "title": short title
- "description": detailed explanation
- "priority": one of [high, medium, low]
- "affected_steps": list of step order numbers affected

Respond with ONLY a valid JSON array of suggestion objects, no other text."""

        try:
            watsonx = self._get_watsonx()
            raw = await watsonx.generate_text(prompt)
            text = raw.strip()

            suggestions = []
            try:
                suggestions = json.loads(text)
            except json.JSONDecodeError:
                start = text.find("[")
                end = text.rfind("]")
                if start != -1 and end != -1:
                    try:
                        suggestions = json.loads(text[start : end + 1])
                    except json.JSONDecodeError:
                        pass

            if isinstance(suggestions, list):
                return {
                    "runbook_id": str(runbook_id),
                    "runbook_name": runbook.name,
                    "source": "watsonx",
                    "suggestions": suggestions,
                }
        except Exception:
            logger.exception("watsonx runbook optimization failed")

        return {
            "runbook_id": str(runbook_id),
            "runbook_name": runbook.name,
            "source": "fallback",
            "suggestions": [
                {
                    "category": "add_safety_check",
                    "title": "Add confirmation gate before DNS cutover",
                    "description": (
                        "Consider adding an operator confirmation "
                        "step before the DNS cutover to allow "
                        "final verification."
                    ),
                    "priority": "medium",
                    "affected_steps": [],
                },
            ],
        }

    async def explain_recovery_plan(self, application_id: UUID, db: AsyncSession) -> dict:
        """Generate a natural-language explanation of the recovery plan.

        Uses watsonx to produce a human-friendly narrative explaining what
        will happen during a DR event for this application, suitable for
        stakeholder communication.
        """
        ctx = await self._load_app_context(application_id, db)
        if not ctx:
            return {"error": "Application not found", "explanation": ""}

        # Also load the runbook if available
        runbook_result = await db.execute(
            select(Runbook).where(
                Runbook.application_id == application_id,
                Runbook.is_default.is_(True),
            )
        )
        runbook = runbook_result.scalar_one_or_none()
        runbook_steps = ""
        if runbook:
            steps = json.loads(runbook.steps_json)
            runbook_steps = json.dumps(steps, indent=2)

        resources_text = "\n".join(
            f"  - {r['name']} ({r['type']})" for r in ctx.get("resources", [])
        )

        runbook_section = (
            "Recovery steps:\n" + runbook_steps
            if runbook_steps
            else "No specific runbook configured yet."
        )

        prompt = f"""You are an IBM Cloud disaster recovery expert \
writing for a business audience.
Explain the recovery plan for this application in clear, \
non-technical language.

Application: {ctx.get("application_name", "Unknown")}
Description: {ctx.get("description", "N/A")}
DR Tier: {ctx.get("tier", "essential")}
Source: {ctx.get("source_region", "N/A")} -> \
Target: {ctx.get("target_region", "N/A")}
Confidence Score: {ctx.get("confidence_score", 0)}%

Resources protected:
{resources_text}

{runbook_section}

Write a 3-5 paragraph explanation covering:
1. What is protected and how
2. What happens when a disaster is detected
3. Expected recovery timeline based on the {ctx.get("tier", "essential")} tier
4. What the operations team needs to do during recovery
5. Key risks and mitigation measures

Write in plain English suitable for executive stakeholders. Do NOT use JSON formatting."""

        try:
            watsonx = self._get_watsonx()
            explanation = await watsonx.generate_text(
                prompt, params={"max_new_tokens": 1024, "temperature": 0.5}
            )
            if explanation.strip():
                return {
                    "application_id": str(application_id),
                    "application_name": ctx["application_name"],
                    "source": "watsonx",
                    "explanation": explanation.strip(),
                }
        except Exception:
            logger.exception("watsonx plan explanation failed")

        # Fallback: generate a simple templated explanation
        tier_rto = {
            "essential": "4-8 hours",
            "business": "1-2 hours",
            "critical": "15-30 minutes",
            "always_on": "minutes",
        }
        tier_rpo = {
            "essential": "24 hours",
            "business": "1-4 hours",
            "critical": "15-60 minutes",
            "always_on": "near-zero",
        }
        tier = ctx.get("tier", "essential")

        return {
            "application_id": str(application_id),
            "application_name": ctx["application_name"],
            "source": "template",
            "explanation": (
                f"The application '{ctx['application_name']}' is "
                f"protected under the "
                f"{tier.replace('_', ' ').title()} DR tier. "
                f"It contains "
                f"{len(ctx.get('resources', []))} resources in "
                f"{ctx.get('source_region', 'the source region')} "
                f"with recovery configured to "
                f"{ctx.get('target_region', 'the target region')}."
                f"\n\n"
                f"In the event of a disaster, the recovery "
                f"process targets an RPO of "
                f"{tier_rpo.get(tier, '24 hours')} and an RTO of "
                f"{tier_rto.get(tier, '4-8 hours')}. "
                f"The system will restore infrastructure from "
                f"the most recent snapshots "
                f"and redirect traffic to the target region."
                f"\n\n"
                f"The current confidence score is "
                f"{ctx.get('confidence_score', 0)}%. "
                f"Ensure snapshots are up to date and the "
                f"recovery runbook is reviewed regularly."
            ),
        }

    def _group_by_name_prefix(self, resources: list[dict]) -> dict[str, list[dict]]:
        """Extract common name prefixes to group resources."""
        groups: dict[str, list[dict]] = defaultdict(list)

        for r in resources:
            name = r.get("name", "")
            # Try to extract a meaningful prefix (up to 2 hyphen-separated segments)
            parts = name.split("-")
            if len(parts) >= 2:
                prefix = "-".join(parts[:2])
                groups[prefix].append(r)
            elif len(parts) == 1 and name:
                groups[name].append(r)

        return dict(groups)

    def _group_by_vpc(self, resources: list[dict]) -> dict[str, list[dict]]:
        """Group resources by VPC ID."""
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in resources:
            vpc_id = r.get("vpc_id", "")
            if vpc_id:
                # Try to get vpc name from raw_data
                raw = r.get("raw_data", "{}")
                if isinstance(raw, str):
                    try:
                        raw = json.loads(raw)
                    except (json.JSONDecodeError, TypeError):
                        raw = {}
                vpc_name = raw.get("vpc", {}).get("name", "")
                if vpc_name:
                    r["vpc_name"] = vpc_name
                groups[vpc_id].append(r)
        return dict(groups)

    def _detect_roles(self, resources: list[dict]) -> list[str]:
        """Detect application roles from resource names."""
        detected = set()
        for r in resources:
            name = r.get("name", "")
            for role, pattern in ROLE_PATTERNS.items():
                if pattern.search(name):
                    detected.add(role)
        return sorted(detected)

    def _generate_app_name(self, prefix: str, roles: list[str]) -> str:
        """Generate a descriptive application name from prefix and roles."""
        if roles:
            role_suffix = "-".join(roles[:2])
            return f"{prefix}-{role_suffix}"
        return f"{prefix}-app"
