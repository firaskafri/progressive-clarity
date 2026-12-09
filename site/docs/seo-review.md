# SEO and agent discovery review — 22 October 2026

## Implemented

- Descriptive search title identifies an answer-first AI skill. Social cards
  retain the branded headline. JSON-LD matches the search title/description.
- The CreativeWork and WebPage reference each other; breadcrumb identity follows
  the actual site hierarchy. Protocol version is not confused with package version.
- A complete Markdown version is generated from public HTML, including native
  disclosures and every demo panel. It has an HTTP canonical link back to HTML.
- Project-scoped `llms.txt` links to Markdown, the immutable release ledger, and
  commit-pinned runtime/specification text. It retains advisory limitations and
  distinguishes published downloads from current development and host listings.
- HTML head, visible footer links, and HTTP Link headers expose agent resources.
- Docker includes the new files and fixes the missing script/policy allowlist.
- Automated checks cover metadata identity, breadcrumbs, HTML/Markdown discovery,
  stale generated files, deployment inventory, release coherence, and extraction.

## Verified existing infrastructure

The live root robots.txt allows all crawlers and advertises the domain sitemap.
The sitemap includes `https://firaskafri.com/progressive-clarity/`. Gateway routes
canonicalize missing trailing slashes and `index.html`. Content is available in
server-rendered HTML without JavaScript. The product page permits indexing and
large snippets/images; no cloaking, fake ratings, or keyword stuffing is added.
Shared robots/sitemap ownership remains with the personal-site component.

## Limitations

These code changes are not yet deployed. Local Docker is unavailable, so a full
container build and runtime header verification remain deployment gates. Search
Console is not authenticated; actual indexing/canonical selection, search traffic,
and field Core Web Vitals are not verified. Structured-data contract checks are
not a guarantee of Google rich-result eligibility or a full external validator.

The llms.txt format is a proposal. It does not grant crawler permission, cause
agents to install a skill, or guarantee citations. No extra training permissions
or crawler-specific instructions are introduced.

## References

- [Google: AI features and websites](https://developers.google.com/search/docs/appearance/ai-features)
- [Schema.org CreativeWork](https://schema.org/CreativeWork)
- [llms.txt proposal](https://llmstxt.org/)
