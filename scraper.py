"""
scraper.py – Website scraping utilities for the Web Research Tool.
Only gathers publicly accessible information from target sites.
"""

import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Optional

try:
    import trafilatura
    HAS_TRAFILATURA = True
except ImportError:
    HAS_TRAFILATURA = False


class WebScraper:
    """Scrape public information from websites."""

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    # Pages worth discovering
    KEY_PAGE_CATEGORIES = {
        "about": ["about", "about-us", "who-we-are", "our-story", "company", "overview"],
        "team": [
            "team", "our-team", "leadership", "management", "board",
            "executives", "people", "staff", "directors", "officers",
        ],
        "news": [
            "news", "press", "press-releases", "media",
            "newsroom", "announcements", "updates", "blog",
        ],
        "contact": ["contact", "contact-us", "reach-us", "get-in-touch"],
        "investors": ["investor", "investors", "investor-relations", "ir", "financial", "sedar"],
    }

    # Keywords that suggest a heading is a job title line (not a person name)
    EXEC_TITLE_KEYWORDS = [
        "ceo", "chief executive", "cto", "cfo", "coo", "cmo", "ciso",
        "president", "vice president", "vp", "director", "managing director",
        "general manager", "partner", "founder", "co-founder", "chairman",
        "board member", "officer", "head of", "senior vice", "executive vice",
        "principal", "advisor", "counsel", "secretary", "treasurer",
    ]

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    # -------------------------------------------------------------------------
    # Core fetch helpers
    # -------------------------------------------------------------------------

    def normalize_url(self, url: str) -> str:
        """Ensure the URL has an http(s) scheme."""
        url = url.strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        return url

    def get_base_url(self, url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch *url* and return a BeautifulSoup instance, or None on error."""
        try:
            resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            resp.raise_for_status()
            try:
                return BeautifulSoup(resp.text, "lxml")
            except Exception:
                return BeautifulSoup(resp.text, "html.parser")
        except Exception:
            return None

    def fetch_clean_text(self, url: str) -> str:
        """Return clean readable text from *url* (uses trafilatura when available)."""
        if HAS_TRAFILATURA:
            try:
                downloaded = trafilatura.fetch_url(url)
                text = trafilatura.extract(
                    downloaded, include_links=False, include_images=False, no_fallback=False
                )
                return text or ""
            except Exception:
                pass
        # Fallback: plain BS4 text
        soup = self.fetch_page(url)
        if soup:
            return soup.get_text(separator=" ", strip=True)
        return ""

    # -------------------------------------------------------------------------
    # Company / site-level extraction
    # -------------------------------------------------------------------------

    def extract_company_info(self, url: str) -> dict:
        """Return a dict with company name, description, contacts, social links, etc."""
        url = self.normalize_url(url)
        base_url = self.get_base_url(url)

        result = {
            "url": url,
            "base_url": base_url,
            "domain": urlparse(url).netloc,
            "name": "",
            "description": "",
            "emails": [],
            "phones": [],
            "social_links": {},
            "key_pages": {},
            "address": "",
            "error": None,
        }

        soup = self.fetch_page(url)
        if not soup:
            result["error"] = "Could not fetch the website. It may be blocking scrapers or unreachable."
            return result

        # Company name ----------------------------------------------------------
        og_site_name = soup.find("meta", property="og:site_name")
        if og_site_name and og_site_name.get("content"):
            result["name"] = og_site_name["content"].strip()
        if not result["name"] and soup.title and soup.title.string:
            title = soup.title.string.strip()
            # Strip trailing " | Tagline" etc.
            title = re.sub(r"\s*[\|–—\-]+\s*.{0,60}$", "", title).strip()
            result["name"] = title

        # Description -----------------------------------------------------------
        desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
            "meta", property="og:description"
        )
        if desc_tag and desc_tag.get("content"):
            result["description"] = desc_tag["content"].strip()

        # Contacts from full page text ------------------------------------------
        page_text = soup.get_text(separator=" ")
        result["emails"] = self._extract_emails(page_text)
        result["phones"] = self._extract_phones(page_text)

        # Address heuristic (look for schema.org PostalAddress) -----------------
        addr_el = soup.find(attrs={"itemtype": re.compile(r"PostalAddress", re.I)})
        if addr_el:
            result["address"] = addr_el.get_text(separator=", ", strip=True)[:200]

        # Social links ----------------------------------------------------------
        social_patterns = {
            "LinkedIn": ["linkedin.com/company", "linkedin.com/in"],
            "Twitter / X": ["twitter.com/", "x.com/"],
            "Facebook": ["facebook.com/"],
            "Instagram": ["instagram.com/"],
            "YouTube": ["youtube.com/"],
        }
        for a in soup.find_all("a", href=True):
            href = a["href"]
            for platform, patterns in social_patterns.items():
                if platform not in result["social_links"] and any(p in href for p in patterns):
                    result["social_links"][platform] = href

        # Discover key sub-pages -----------------------------------------------
        result["key_pages"] = self._find_key_pages(base_url, soup)

        return result

    def _find_key_pages(self, base_url: str, soup: BeautifulSoup) -> dict:
        """Return a mapping of category → URL for pages like About, Team, News, etc."""
        domain = urlparse(base_url).netloc
        found: dict = {}

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            full_url = urljoin(base_url, href)
            if urlparse(full_url).netloc != domain:
                continue

            href_lower = href.lower()
            link_text = a.get_text(strip=True).lower()

            for category, keywords in self.KEY_PAGE_CATEGORIES.items():
                if category not in found:
                    if any(kw in href_lower or kw in link_text for kw in keywords):
                        found[category] = full_url

        return found

    # -------------------------------------------------------------------------
    # People extraction
    # -------------------------------------------------------------------------

    def extract_people_from_page(self, page_url: str) -> list[dict]:
        """
        Extract named individuals from a team / leadership / about page.
        Returns a list of dicts: {name, title, bio, source_url}.
        """
        soup = self.fetch_page(page_url)
        if not soup:
            return []

        people: list[dict] = []
        seen: set[str] = set()

        # 1. schema.org/Person markup ------------------------------------------
        person_schemas = soup.find_all(attrs={"itemtype": re.compile(r"Person", re.I)})
        for el in person_schemas:
            name_el = el.find(attrs={"itemprop": "name"})
            title_el = el.find(attrs={"itemprop": "jobTitle"})
            desc_el = el.find(attrs={"itemprop": "description"})
            if name_el:
                name = name_el.get_text(strip=True)
                if name and name not in seen:
                    seen.add(name)
                    people.append(
                        {
                            "name": name,
                            "title": title_el.get_text(strip=True) if title_el else "",
                            "bio": desc_el.get_text(strip=True)[:500] if desc_el else "",
                            "source_url": page_url,
                        }
                    )

        if people:
            return people

        # 2. Heuristic: name heading + adjacent title paragraph ----------------
        for heading in soup.find_all(["h2", "h3", "h4", "h5"]):
            name = heading.get_text(strip=True)

            # Basic sanity checks
            if not (4 <= len(name) <= 80):
                continue
            if any(c in name for c in ["|", "/", "<", ">"]):
                continue
            skip_words = {
                "home", "about", "contact", "services", "team", "news",
                "leadership", "management", "our team", "meet the team",
            }
            if name.lower() in skip_words:
                continue

            # Look for a job title in the next 4 sibling elements
            title = ""
            bio = ""
            for sibling in heading.find_next_siblings()[:5]:
                sibling_text = sibling.get_text(strip=True)
                sibling_lower = sibling_text.lower()
                if any(kw in sibling_lower for kw in self.EXEC_TITLE_KEYWORDS):
                    title = sibling_text[:150]
                    # Grab the next <p> as bio
                    bio_el = sibling.find_next_sibling("p")
                    if bio_el:
                        bio = bio_el.get_text(strip=True)[:500]
                    break

            if title and name not in seen:
                seen.add(name)
                people.append(
                    {
                        "name": name,
                        "title": title,
                        "bio": bio,
                        "source_url": page_url,
                    }
                )

        return people[:30]

    # -------------------------------------------------------------------------
    # News / press releases
    # -------------------------------------------------------------------------

    def extract_news_from_page(self, news_url: str, limit: int = 25) -> list[dict]:
        """Extract news headline items from a company news/press page."""
        soup = self.fetch_page(news_url)
        if not soup:
            return []

        base_url = self.get_base_url(news_url)
        items: list[dict] = []
        seen_urls: set[str] = set()

        # Try <article> or common news-list containers first
        containers = soup.find_all(
            ["article", "li", "div"],
            class_=re.compile(r"news|press|article|post|release|item|entry", re.I),
        )
        if not containers:
            containers = soup.find_all(["article", "li"])

        for container in containers:
            if len(items) >= limit:
                break

            link_el = container.find("a", href=True)
            if not link_el:
                continue

            title_el = container.find(["h1", "h2", "h3", "h4", "h5"])
            title = (
                title_el.get_text(strip=True)
                if title_el
                else link_el.get_text(strip=True)
            )
            if len(title) < 10:
                continue

            href = urljoin(base_url, link_el["href"])
            if href in seen_urls:
                continue
            seen_urls.add(href)

            # Date
            date = ""
            date_el = container.find(
                ["time", "span", "p"],
                class_=re.compile(r"date|time|published|when", re.I),
            )
            if date_el:
                date = date_el.get("datetime", "") or date_el.get_text(strip=True)

            # Snippet
            snippet = ""
            p_el = container.find("p")
            if p_el:
                snippet = p_el.get_text(strip=True)[:300]

            items.append({"title": title, "url": href, "date": date, "snippet": snippet})

        return items

    # -------------------------------------------------------------------------
    # Contact extraction helpers
    # -------------------------------------------------------------------------

    def _extract_emails(self, text: str) -> list[str]:
        pattern = r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
        emails = re.findall(pattern, text)
        # Drop image-file false positives
        filtered = [
            e for e in set(emails)
            if not re.search(r"\.(png|jpg|gif|svg|webp|ico)$", e, re.I)
        ]
        return filtered[:10]

    def _extract_phones(self, text: str) -> list[str]:
        patterns = [
            r"\+?1?[\s.\-]?\(?[0-9]{3}\)?[\s.\-][0-9]{3}[\s.\-][0-9]{4}",
            r"\+[1-9][0-9]{6,14}",
        ]
        phones: list[str] = []
        for pat in patterns:
            phones.extend(re.findall(pat, text))
        return list({p.strip() for p in phones if len(p.strip()) >= 10})[:5]
