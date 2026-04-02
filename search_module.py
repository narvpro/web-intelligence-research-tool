"""
search_module.py – DuckDuckGo-powered search for the Web Research Tool.
Queries only publicly indexed information.
"""

import time
from duckduckgo_search import DDGS


def _get_url(result: dict) -> str:
    """Normalise the URL field across different duckduckgo-search versions."""
    return result.get("href") or result.get("url") or ""


class SearchEngine:
    """Wrap DuckDuckGo searches with helpers for entity research."""

    def _run(self, search_type: str, query: str, max_results: int = 10) -> list[dict]:
        """Execute a DuckDuckGo search and return results, handling errors gracefully."""
        try:
            with DDGS() as ddgs:
                if search_type == "text":
                    return list(ddgs.text(query, max_results=max_results))
                elif search_type == "news":
                    return list(ddgs.news(query, max_results=max_results))
        except Exception:
            pass
        try:
            # Retry once after a short pause (rate-limit back-off)
            time.sleep(2)
            with DDGS() as ddgs:
                if search_type == "text":
                    return list(ddgs.text(query, max_results=max_results))
                elif search_type == "news":
                    return list(ddgs.news(query, max_results=max_results))
        except Exception:
            return []
        return []

    # -------------------------------------------------------------------------
    # Public search methods
    # -------------------------------------------------------------------------

    def search_web(
        self, query: str, max_results: int = 10, site: str = None
    ) -> list[dict]:
        """General web search. Optionally restrict to a domain with *site*."""
        if site:
            query = f"site:{site} {query}"
        return self._run("text", query, max_results)

    def search_news(self, query: str, max_results: int = 15) -> list[dict]:
        """Search recent news articles."""
        return self._run("news", query, max_results)

    def search_entity_on_site(
        self, entity: str, site_url: str, max_results: int = 10
    ) -> list[dict]:
        """Search for *entity* (person or company name) specifically on *site_url*."""
        domain = (
            site_url.replace("https://", "")
            .replace("http://", "")
            .split("/")[0]
        )
        return self.search_web(f'"{entity}"', max_results=max_results, site=domain)

    # -------------------------------------------------------------------------
    # Composite research profiles
    # -------------------------------------------------------------------------

    def research_person(
        self,
        name: str,
        company: str = None,
        additional_terms: str = None,
    ) -> dict:
        """
        Research a public figure using three angles:
        - General web results
        - News coverage
        - Professional / LinkedIn profiles
        Returns only publicly indexed information.
        """
        base = f'"{name}"'
        if company:
            base = f'{base} "{company}"'
        if additional_terms:
            base = f"{base} {additional_terms}"

        results: dict = {"web": [], "news": [], "professional": []}

        results["web"] = self.search_web(base, max_results=10)
        time.sleep(0.5)

        results["news"] = self.search_news(
            f'"{name}"' + (f' "{company}"' if company else ""), max_results=12
        )
        time.sleep(0.5)

        # LinkedIn / professional profile query
        linkedin_q = f'site:linkedin.com "{name}"'
        if company:
            linkedin_q += f' "{company}"'
        results["professional"] = self.search_web(linkedin_q, max_results=5)

        return results

    def research_company(
        self, company_name: str, website: str = None
    ) -> dict:
        """
        Research a company: news, general web results, and financial/governance news.
        """
        results: dict = {"web": [], "news": [], "financial": []}

        results["news"] = self.search_news(company_name, max_results=15)
        time.sleep(0.5)

        query = f'"{company_name}"'
        if website:
            domain = (
                website.replace("https://", "")
                .replace("http://", "")
                .split("/")[0]
            )
            query += f" OR site:{domain}"
        results["web"] = self.search_web(query, max_results=10)
        time.sleep(0.5)

        fin_q = f'"{company_name}" annual report OR executive OR CEO OR filing OR governance'
        results["financial"] = self.search_web(fin_q, max_results=6)

        return results
