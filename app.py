"""
app.py – Web Intelligence Research Tool
Run with:  streamlit run app.py
"""

import time
import streamlit as st

from scraper import WebScraper
from search_module import SearchEngine, _get_url

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Web Intelligence Research Tool",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-title  { font-size:2rem; font-weight:800; color:#1E3A8A; }
    .section-hdr { font-size:1.1rem; font-weight:700; color:#1D4ED8; margin-top:1rem; }
    .info-card   { background:#EFF6FF; border-left:4px solid #3B82F6;
                   border-radius:6px; padding:0.9rem 1rem; margin-bottom:0.8rem; }
    .person-card { background:#F9FAFB; border:1px solid #E5E7EB;
                   border-radius:8px; padding:0.8rem 1rem; margin-bottom:0.6rem; }
    .news-row    { border-bottom:1px solid #F3F4F6; padding:0.5rem 0; }
    .tag         { background:#DBEAFE; color:#1E40AF; padding:2px 8px;
                   border-radius:12px; font-size:0.78rem; margin-right:4px; }
    .disclaimer  { background:#FEF9C3; border-left:3px solid #CA8A04;
                   border-radius:4px; padding:0.6rem 0.8rem; font-size:0.8rem; color:#78350F; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------
_defaults = {
    "scraper": WebScraper(),
    "search": SearchEngine(),
    "company_data": None,
    "people": [],
    "news_items": [],
    "current_url": "",
    "site_search_results": [],
    "searched_news": [],
    "research_results": None,
    "research_subject": "",
    "research_target_name": "",
}
for k, v in _defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

scraper: WebScraper = st.session_state.scraper
search: SearchEngine = st.session_state.search

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🔍 Web Research Tool")
    st.markdown("---")

    target_url = st.text_input(
        "Target Website URL",
        placeholder="e.g., sedarplus.ca",
        help="Enter the website you want to scan for company and leadership information.",
    )

    if st.button("🚀 Scan Website", type="primary", use_container_width=True):
        if target_url.strip():
            url = scraper.normalize_url(target_url.strip())
            st.session_state.current_url = url

            with st.spinner("Fetching homepage …"):
                company_data = scraper.extract_company_info(url)
                st.session_state.company_data = company_data

            people: list = []
            key_pages: dict = company_data.get("key_pages", {})

            for page_type in ("team", "about", "investors"):
                if page_type in key_pages:
                    with st.spinner(f"Scanning {page_type} page …"):
                        found = scraper.extract_people_from_page(key_pages[page_type])
                        people.extend(found)

            # Deduplicate by name
            seen_names: set = set()
            unique_people: list = []
            for p in people:
                if p["name"] not in seen_names:
                    seen_names.add(p["name"])
                    unique_people.append(p)
            st.session_state.people = unique_people

            if "news" in key_pages:
                with st.spinner("Fetching news page …"):
                    st.session_state.news_items = scraper.extract_news_from_page(
                        key_pages["news"]
                    )

            if company_data.get("error"):
                st.error(company_data["error"])
            else:
                st.success(
                    f"Done! Found {len(unique_people)} people "
                    f"and {len(st.session_state.news_items)} news items."
                )
        else:
            st.error("Please enter a website URL.")

    st.markdown("---")
    st.markdown("### Quick Entity Search")
    quick_search = st.text_input("Name / company", placeholder="e.g., Jane Smith")
    q_type = st.selectbox("Type", ["Person", "Company"])

    if st.button("🔎 Search", use_container_width=True):
        if quick_search.strip():
            st.session_state.research_target_name = quick_search.strip()
            st.session_state._quick_type = q_type
            # Signal to switch to research tab via flag
            st.session_state._jump_to_research = True
        else:
            st.error("Enter a name to search.")

    st.markdown("---")
    st.markdown(
        """
        <div class="disclaimer">
        ⚠️ <strong>Ethical Use Notice</strong><br>
        This tool only gathers <em>publicly available</em> information.
        Use in compliance with applicable privacy laws (PIPEDA, GDPR, etc.)
        and each website's Terms of Service.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="main-title">🔍 Web Intelligence Research Tool</div>',
    unsafe_allow_html=True,
)
st.caption(
    "Aggregate publicly available information about companies and their leadership from any website."
)
st.divider()

tab_overview, tab_people, tab_news, tab_research = st.tabs(
    ["📊 Overview", "👥 People & Orgs", "📰 News & Media", "🔬 Research Profile"]
)

# ===========================================================================
# TAB 1 – Overview
# ===========================================================================
with tab_overview:
    if st.session_state.company_data:
        data = st.session_state.company_data

        col_left, col_right = st.columns([3, 2])

        with col_left:
            name = data.get("name") or data.get("domain", "Unknown Company")
            st.markdown(f"### 🏢 {name}")

            if data.get("description"):
                st.markdown(
                    f'<div class="info-card">{data["description"]}</div>',
                    unsafe_allow_html=True,
                )

            st.markdown(f"**Website:** [{data['url']}]({data['url']})")

            if data.get("address"):
                st.markdown(f"**Address:** {data['address']}")

            if data.get("key_pages"):
                st.markdown('<div class="section-hdr">🗺️ Discovered Pages</div>', unsafe_allow_html=True)
                for page_type, page_url in data["key_pages"].items():
                    st.markdown(f"- **{page_type.title()}:** [{page_url}]({page_url})")

        with col_right:
            # Metrics
            col_m1, col_m2 = st.columns(2)
            col_m1.metric("People found", len(st.session_state.people))
            col_m2.metric("News items", len(st.session_state.news_items))
            col_m3, col_m4 = st.columns(2)
            col_m3.metric("Pages discovered", len(data.get("key_pages", {})))
            col_m4.metric("Emails found", len(data.get("emails", [])))

            if data.get("emails"):
                st.markdown('<div class="section-hdr">📧 Contact Emails</div>', unsafe_allow_html=True)
                for email in data["emails"]:
                    st.code(email, language=None)

            if data.get("phones"):
                st.markdown('<div class="section-hdr">📞 Phone Numbers</div>', unsafe_allow_html=True)
                for phone in data["phones"]:
                    st.code(phone, language=None)

            if data.get("social_links"):
                st.markdown('<div class="section-hdr">🌐 Social Presence</div>', unsafe_allow_html=True)
                for platform, link in data["social_links"].items():
                    st.markdown(f"- **{platform}:** [{link}]({link})")
    else:
        st.info("👈 Enter a website URL in the sidebar and click **Scan Website** to get started.")
        st.markdown(
            """
            ### What this tool can discover from any public website:
            | Category | Examples |
            |---|---|
            | 🏢 Company info | Name, description, address |
            | 👥 Leadership & team | Names, titles, professional bios |
            | 📰 News & press releases | Headlines, dates, links |
            | 📞 Contact details | Public emails and phone numbers |
            | 🌐 Social presence | LinkedIn, Twitter/X, Facebook links |
            | 🔬 Research profiles | Web & news results for any person or company |

            **Example sites to try:** `sedarplus.ca`, `tsxventure.com`,
            `shopify.com`, `rbc.com`
            """
        )

# ===========================================================================
# TAB 2 – People & Orgs
# ===========================================================================
with tab_people:
    st.markdown("### 👥 People & Organizations")

    col_list, col_search = st.columns([3, 2])

    with col_list:
        if st.session_state.people:
            st.markdown(
                f"**{len(st.session_state.people)} people** found from the website scan:"
            )
            for i, person in enumerate(st.session_state.people):
                label = f"👤 {person['name']}"
                if person.get("title"):
                    label += f"  —  {person['title'][:60]}"
                with st.expander(label):
                    st.markdown(f"**Name:** {person['name']}")
                    if person.get("title"):
                        st.markdown(f"**Title:** {person['title']}")
                    if person.get("bio"):
                        st.markdown(f"**Public Bio:** {person['bio']}")
                    if person.get("source_url"):
                        st.markdown(
                            f"**Source page:** [{person['source_url']}]({person['source_url']})"
                        )
                    if st.button(
                        f"🔬 Research {person['name'].split()[0]}",
                        key=f"btn_research_{i}",
                    ):
                        st.session_state.research_target_name = person["name"]
                        st.info(
                            f"Switch to the **Research Profile** tab to see deep research on {person['name']}."
                        )
        else:
            st.info(
                "No people found yet – scan a website first or use the search tool on the right."
            )

    with col_search:
        st.markdown("#### 🔎 Search on Scanned Site")
        search_name = st.text_input(
            "Entity name", key="tab2_search_input", placeholder="Enter a name or company"
        )
        if st.button("Search on site", key="tab2_search_btn"):
            if search_name.strip() and st.session_state.current_url:
                with st.spinner("Searching …"):
                    results = search.search_entity_on_site(
                        search_name.strip(), st.session_state.current_url
                    )
                    st.session_state.site_search_results = results
            elif not st.session_state.current_url:
                st.error("Scan a website first to enable on-site search.")

        if st.session_state.site_search_results:
            st.markdown("**Results:**")
            for r in st.session_state.site_search_results:
                title = r.get("title", "")
                url = _get_url(r)
                body = r.get("body", "")
                if title and url:
                    st.markdown(f"**[{title}]({url})**")
                if body:
                    st.caption(body[:200])
                st.markdown("---")

# ===========================================================================
# TAB 3 – News & Media
# ===========================================================================
with tab_news:
    st.markdown("### 📰 News & Media Coverage")

    col_inp, col_btn = st.columns([4, 1])
    with col_inp:
        news_query = st.text_input(
            "Search news",
            placeholder="Company name, executive name, or topic …",
            key="news_query_input",
        )
    with col_btn:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🔍 Search", key="search_news_btn"):
            if news_query.strip():
                with st.spinner("Searching news …"):
                    st.session_state.searched_news = search.search_news(
                        news_query.strip(), max_results=20
                    )

    # News from website scan
    if st.session_state.news_items:
        st.markdown("#### 📋 From Website News Page")
        for item in st.session_state.news_items:
            with st.expander(f"📄 {item['title']}"):
                if item.get("date"):
                    st.caption(f"📅 {item['date']}")
                if item.get("snippet"):
                    st.write(item["snippet"])
                if item.get("url"):
                    st.markdown(f"[Read full article ↗]({item['url']})")

    # Dynamic news search results
    if st.session_state.searched_news:
        st.markdown("#### 🌐 News Search Results")
        for item in st.session_state.searched_news:
            with st.container():
                title = item.get("title", "")
                url = item.get("url", "") or _get_url(item)
                date = item.get("date", "")
                body = item.get("body", "")
                source = item.get("source", "")

                link_text = f"[{title}]({url})" if url else title
                st.markdown(f"**{link_text}**")
                meta = " · ".join(filter(None, [source, date]))
                if meta:
                    st.caption(meta)
                if body:
                    st.write(body[:300])
                st.markdown("---")

    if not st.session_state.news_items and not st.session_state.searched_news:
        st.info("Search for news above, or scan a website that has a news section.")

# ===========================================================================
# TAB 4 – Research Profile
# ===========================================================================
with tab_research:
    st.markdown("### 🔬 Deep Research Profile")
    st.markdown(
        "*Compile a profile from publicly indexed sources: web results, news coverage, "
        "and professional directories.*"
    )

    col_form, col_opts = st.columns([3, 2])

    with col_form:
        entity_name = st.text_input(
            "Name to research",
            value=st.session_state.research_target_name,
            placeholder="e.g., Jane Smith or Acme Corp",
        )
        entity_type = st.radio(
            "Entity type", ["Person", "Company"], horizontal=True
        )
        company_ctx = st.text_input(
            "Company / context (optional, helps narrow results)",
            placeholder="e.g., RBC Capital Markets",
        )
        extra_terms = st.text_input(
            "Extra search terms (optional)",
            placeholder='e.g., "annual report" OR interview OR biography',
        )

    with col_opts:
        st.markdown("#### Research scope")
        inc_news = st.checkbox("News coverage", value=True)
        inc_web = st.checkbox("Web results", value=True)
        inc_prof = st.checkbox("Professional profiles", value=True)
        st.markdown(
            """
            <div class="disclaimer">
            This research draws only from <strong>publicly indexed</strong>
            information. Private addresses, personal correspondence,
            and information about minors are deliberately excluded.
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.button("🚀 Start Research", type="primary"):
        if entity_name.strip():
            st.session_state.research_subject = entity_name.strip()
            with st.spinner(f"Researching {entity_name.strip()} …"):
                if entity_type == "Person":
                    res = search.research_person(
                        entity_name.strip(),
                        company=company_ctx.strip() or None,
                        additional_terms=extra_terms.strip() or None,
                    )
                else:
                    res = search.research_company(
                        entity_name.strip(),
                        website=st.session_state.current_url or None,
                    )
                st.session_state.research_results = res
        else:
            st.error("Please enter a name to research.")

    # -----------------------------------------------------------------------
    # Display research results
    # -----------------------------------------------------------------------
    if st.session_state.research_results:
        results = st.session_state.research_results
        subject = st.session_state.research_subject

        st.divider()
        st.markdown(f"## 📋 Report: {subject}")

        # If person was found during site scan, show their on-site profile first
        site_profile = next(
            (
                p
                for p in st.session_state.people
                if subject.lower() in p["name"].lower()
                or p["name"].lower() in subject.lower()
            ),
            None,
        )
        if site_profile:
            st.markdown("#### 👤 Profile (from scanned website)")
            st.markdown(
                f"""
                <div class="person-card">
                    <strong>Name:</strong> {site_profile['name']}<br>
                    <strong>Title:</strong> {site_profile.get('title', 'N/A')}<br>
                    {'<strong>Public Bio:</strong> ' + site_profile['bio'] if site_profile.get('bio') else ''}
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Professional / LinkedIn results
        if inc_prof and results.get("professional"):
            st.markdown("#### 💼 Professional Profiles")
            for r in results["professional"][:4]:
                title = r.get("title", "")
                url = _get_url(r)
                body = r.get("body", "")
                if title:
                    st.markdown(f"- **[{title}]({url})**" if url else f"- **{title}**")
                    if body:
                        st.caption(body[:200])

        # Web results
        if inc_web and results.get("web"):
            st.markdown("#### 🌐 Web Results")
            for r in results["web"][:8]:
                title = r.get("title", "")
                url = _get_url(r)
                body = r.get("body", "")
                if title:
                    st.markdown(f"**[{title}]({url})**" if url else f"**{title}**")
                    if body:
                        st.write(body[:300])
                    st.markdown("---")

        # News results
        if inc_news and results.get("news"):
            st.markdown("#### 📰 News Coverage")
            for item in results["news"][:12]:
                title = item.get("title", "")
                url = item.get("url", "") or _get_url(item)
                date = item.get("date", "")
                body = item.get("body", "")
                source = item.get("source", "")
                if title:
                    st.markdown(f"**[{title}]({url})**" if url else f"**{title}**")
                    meta = " · ".join(filter(None, [source, date]))
                    if meta:
                        st.caption(meta)
                    if body:
                        st.write(body[:280])
                    st.markdown("---")

        total = sum(
            len(v)
            for v in results.values()
            if isinstance(v, list)
        )
        if total == 0:
            st.warning(
                "No results found. Try a different spelling, add company context, "
                "or broaden the search terms."
            )
