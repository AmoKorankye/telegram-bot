import os
from tavily import TavilyClient


def web_search(query: str, num_results: int = 5) -> str:
    """Search the internet for information using a search engine.

    Args:
        query: The search query to look up
        num_results: Number of results to return (default 5)
    """
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return "Error: TAVILY_API_KEY not set. Cannot perform web search."

    try:
        client = TavilyClient(api_key=api_key)
        response = client.search(query=query, max_results=num_results)
        results = response.get("results", [])
        if not results:
            return f"No results found for '{query}'."
        lines = []
        for i, r in enumerate(results, 1):
            title = r.get("title", "No title")
            snippet = r.get("content", "")[:200]
            url = r.get("url", "")
            lines.append(f"{i}. {title}\n   {snippet}\n   {url}")
        return f"Search results for '{query}':\n\n" + "\n\n".join(lines)
    except Exception as e:
        return f"Web search failed: {e}"
