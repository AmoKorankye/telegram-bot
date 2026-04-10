import os

import httpx

_LINEAR_API_URL = "https://api.linear.app/graphql"

# Caches for team and state lookups (name -> id)
_team_cache: dict[str, str] = {}
_state_cache: dict[str, dict[str, str]] = {}  # team_id -> {state_name -> state_id}


def _query(graphql: str, variables: dict | None = None) -> dict:
    """Execute a GraphQL query against the Linear API."""
    api_key = os.getenv("LINEAR_API_KEY")
    if not api_key:
        raise RuntimeError("LINEAR_API_KEY not set.")
    resp = httpx.post(
        _LINEAR_API_URL,
        json={"query": graphql, "variables": variables or {}},
        headers={"Authorization": api_key, "Content-Type": "application/json"},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if "errors" in data:
        raise RuntimeError(data["errors"][0].get("message", str(data["errors"])))
    return data["data"]


def _resolve_team_id(team_name: str) -> str:
    """Resolve a team name to its Linear UUID. Caches results."""
    key = team_name.lower()
    if key in _team_cache:
        return _team_cache[key]
    data = _query(
        "query { teams { nodes { id name } } }"
    )
    for t in data["teams"]["nodes"]:
        _team_cache[t["name"].lower()] = t["id"]
    if key not in _team_cache:
        available = ", ".join(t["name"] for t in data["teams"]["nodes"])
        raise RuntimeError(f"Team '{team_name}' not found. Available teams: {available}")
    return _team_cache[key]


def _resolve_state_id(team_id: str, state_name: str) -> str:
    """Resolve a workflow state name to its Linear UUID for a given team."""
    if team_id in _state_cache and state_name.lower() in _state_cache[team_id]:
        return _state_cache[team_id][state_name.lower()]
    data = _query(
        """query($teamId: String!) {
            workflowStates(filter: { team: { id: { eq: $teamId } } }) {
                nodes { id name }
            }
        }""",
        {"teamId": team_id},
    )
    states = {}
    for s in data["workflowStates"]["nodes"]:
        states[s["name"].lower()] = s["id"]
    _state_cache[team_id] = states
    if state_name.lower() not in states:
        available = ", ".join(s["name"] for s in data["workflowStates"]["nodes"])
        raise RuntimeError(f"Status '{state_name}' not found. Available: {available}")
    return states[state_name.lower()]


def list_linear_issues(
    team: str = "",
    status: str = "",
    assignee: str = "",
    limit: int = 10,
) -> str:
    """List Linear issues, optionally filtered by team, status, or assignee name.

    Args:
        team: Team name to filter by (e.g. "Engineering")
        status: Status name to filter by (e.g. "In Progress", "Todo", "Done")
        assignee: Assignee display name to filter by
        limit: Maximum number of issues to return (default 10)
    """
    try:
        filters = {}
        if team:
            team_id = _resolve_team_id(team)
            filters["team"] = {"id": {"eq": team_id}}
        if status:
            filters["state"] = {"name": {"eqIgnoreCase": status}}
        if assignee:
            filters["assignee"] = {"displayName": {"containsIgnoreCase": assignee}}

        data = _query(
            """query($limit: Int!, $filter: IssueFilter) {
                issues(first: $limit, filter: $filter, orderBy: updatedAt) {
                    nodes {
                        identifier
                        title
                        state { name }
                        assignee { name }
                        priority
                        updatedAt
                    }
                }
            }""",
            {"limit": limit, "filter": filters if filters else None},
        )
        issues = data["issues"]["nodes"]
        if not issues:
            return "No issues found matching your filters."

        priority_labels = {0: "None", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}
        lines = []
        for i in issues:
            assignee_name = i["assignee"]["name"] if i.get("assignee") else "Unassigned"
            pri = priority_labels.get(i.get("priority", 0), "None")
            lines.append(
                f"- {i['identifier']}  {i['title']}\n"
                f"  Status: {i['state']['name']} | Priority: {pri} | Assignee: {assignee_name}"
            )
        header = f"Linear issues ({len(issues)}):"
        return header + "\n" + "\n".join(lines)
    except Exception as e:
        return f"Error listing Linear issues: {e}"


def get_linear_issue(issue_id: str) -> str:
    """Get full details of a Linear issue including description, labels, and comments.

    Args:
        issue_id: The issue identifier (e.g. "ENG-142") or UUID
    """
    try:
        data = _query(
            """query($id: String!) {
                issueSearch(query: $id, first: 1) {
                    nodes {
                        identifier
                        title
                        description
                        state { name }
                        assignee { name }
                        priority
                        team { name }
                        labels { nodes { name } }
                        createdAt
                        updatedAt
                        comments { nodes { body user { name } createdAt } }
                    }
                }
            }""",
            {"id": issue_id},
        )
        issues = data["issueSearch"]["nodes"]
        if not issues:
            return f"Issue '{issue_id}' not found."
        i = issues[0]

        priority_labels = {0: "None", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}
        pri = priority_labels.get(i.get("priority", 0), "None")
        assignee_name = i["assignee"]["name"] if i.get("assignee") else "Unassigned"
        labels = ", ".join(l["name"] for l in i.get("labels", {}).get("nodes", []))
        labels_str = labels if labels else "None"

        lines = [
            f"{i['identifier']}: {i['title']}",
            f"Status: {i['state']['name']} | Priority: {pri} | Team: {i['team']['name']}",
            f"Assignee: {assignee_name}",
            f"Labels: {labels_str}",
        ]

        if i.get("description"):
            lines.append(f"\nDescription:\n{i['description'][:500]}")

        comments = i.get("comments", {}).get("nodes", [])
        if comments:
            lines.append(f"\nComments ({len(comments)}):")
            for c in comments[:5]:
                author = c.get("user", {}).get("name", "Unknown")
                date = c["createdAt"][:10] if c.get("createdAt") else ""
                body = c.get("body", "")[:150]
                lines.append(f"- {author} ({date}): {body}")

        return "\n".join(lines)
    except Exception as e:
        return f"Error fetching issue: {e}"


def search_linear_issues(query: str, limit: int = 10) -> str:
    """Search Linear issues by keyword across titles and descriptions.

    Args:
        query: Search keyword or phrase
        limit: Maximum number of results (default 10)
    """
    try:
        data = _query(
            """query($query: String!, $limit: Int!) {
                issueSearch(query: $query, first: $limit) {
                    nodes {
                        identifier
                        title
                        state { name }
                        assignee { name }
                        priority
                    }
                }
            }""",
            {"query": query, "limit": limit},
        )
        issues = data["issueSearch"]["nodes"]
        if not issues:
            return f"No issues found matching '{query}'."

        priority_labels = {0: "None", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}
        lines = []
        for i in issues:
            assignee_name = i["assignee"]["name"] if i.get("assignee") else "Unassigned"
            pri = priority_labels.get(i.get("priority", 0), "None")
            lines.append(
                f"- {i['identifier']}  {i['title']}\n"
                f"  Status: {i['state']['name']} | Priority: {pri} | Assignee: {assignee_name}"
            )
        return f"Search results for '{query}' ({len(issues)}):\n" + "\n".join(lines)
    except Exception as e:
        return f"Error searching Linear: {e}"


def list_linear_projects(limit: int = 10) -> str:
    """List Linear projects with their status and associated teams.

    Args:
        limit: Maximum number of projects to return (default 10)
    """
    try:
        data = _query(
            """query($limit: Int!) {
                projects(first: $limit, orderBy: updatedAt) {
                    nodes {
                        id
                        name
                        state
                        progress
                        teams { nodes { name } }
                    }
                }
            }""",
            {"limit": limit},
        )
        projects = data["projects"]["nodes"]
        if not projects:
            return "No projects found."

        lines = []
        for p in projects:
            teams = ", ".join(t["name"] for t in p.get("teams", {}).get("nodes", []))
            progress = int((p.get("progress", 0) or 0) * 100)
            lines.append(
                f"- {p['name']}\n"
                f"  Status: {p.get('state', 'unknown')} | Progress: {progress}% | Teams: {teams or 'None'}"
            )
        return f"Projects ({len(projects)}):\n" + "\n".join(lines)
    except Exception as e:
        return f"Error listing projects: {e}"


def create_linear_issue(
    title: str,
    team: str,
    description: str = "",
    priority: int = 0,
    assignee: str = "",
) -> str:
    """Create a new Linear issue. Requires user approval before executing.

    Args:
        title: Title of the issue
        team: Team name (e.g. "Engineering")
        description: Detailed description of the issue (optional)
        priority: Priority level 0-4: 0=None, 1=Urgent, 2=High, 3=Medium, 4=Low (optional)
        assignee: Display name of the assignee (optional)
    """
    try:
        team_id = _resolve_team_id(team)
        input_data: dict = {
            "title": title,
            "teamId": team_id,
            "priority": priority,
        }
        if description:
            input_data["description"] = description

        if assignee:
            # Resolve assignee by searching team members
            members_data = _query(
                """query($teamId: String!) {
                    team(id: $teamId) {
                        members { nodes { id name } }
                    }
                }""",
                {"teamId": team_id},
            )
            members = members_data["team"]["members"]["nodes"]
            matched = [m for m in members if assignee.lower() in m["name"].lower()]
            if matched:
                input_data["assigneeId"] = matched[0]["id"]

        data = _query(
            """mutation($input: IssueCreateInput!) {
                issueCreate(input: $input) {
                    success
                    issue { identifier title state { name } }
                }
            }""",
            {"input": input_data},
        )
        result = data["issueCreate"]
        if result["success"]:
            issue = result["issue"]
            return (
                f"Issue created: {issue['identifier']} - {issue['title']}\n"
                f"Status: {issue['state']['name']}"
            )
        return "Failed to create issue."
    except Exception as e:
        return f"Error creating issue: {e}"


def update_linear_issue_status(issue_id: str, status: str) -> str:
    """Update the status of a Linear issue. Requires user approval before executing.

    Args:
        issue_id: The issue identifier (e.g. "ENG-142")
        status: The new status name (e.g. "In Progress", "Done", "Todo")
    """
    try:
        # First find the issue to get its UUID and team
        search_data = _query(
            """query($q: String!) {
                issueSearch(query: $q, first: 1) {
                    nodes { id team { id } }
                }
            }""",
            {"q": issue_id},
        )
        issues = search_data["issueSearch"]["nodes"]
        if not issues:
            return f"Issue '{issue_id}' not found."
        issue_uuid = issues[0]["id"]
        team_id = issues[0]["team"]["id"]

        state_id = _resolve_state_id(team_id, status)

        data = _query(
            """mutation($id: String!, $input: IssueUpdateInput!) {
                issueUpdate(id: $id, input: $input) {
                    success
                    issue { identifier title state { name } }
                }
            }""",
            {"id": issue_uuid, "input": {"stateId": state_id}},
        )
        result = data["issueUpdate"]
        if result["success"]:
            issue = result["issue"]
            return f"Updated {issue['identifier']} ({issue['title']}) to: {issue['state']['name']}"
        return "Failed to update issue status."
    except Exception as e:
        return f"Error updating issue: {e}"
