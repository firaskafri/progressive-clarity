# Progressive Clarity Product Page

Standalone source for the Progressive Clarity page, download catalog, favicon,
and social image served under `https://firaskafri.com/progressive-clarity/`.

## Verification

Use Node 24 and Python 3.11 or newer.

```sh
corepack pnpm install --frozen-lockfile
corepack pnpm verify
python3.11 scripts/sync_downloads.py --verify-output
python3.11 -m unittest discover -s scripts -p 'test_*.py'
```

## Page experience

The page leads with a written answer-first example, then a clearly labeled
before/after comparison. The conversation demo demonstrates Focused → Full →
Focused; it is illustrative copy, not live model output or benchmark evidence.
Installation uses native disclosures so visitors can read just their app’s
instructions. Prompts and Claude Code commands have local clipboard controls;
unsupported browsers retain selectable text without nonfunctional buttons.

`corepack pnpm verify` checks the content contract, social asset integrity,
keyboard tab behavior, and clipboard success/failure fallbacks. The October 2026
UX pass additionally exercised Chrome at 320, 375, 768, 1024, and 1440px using
the locally available Playwright and axe tooling. Automated WCAG checks are not
a substitute for assistive-technology testing or user research.

The Dockerfile includes `copy.js`, and the component serves it with `no-cache`
alongside the other mutable page scripts. Deploy all page assets together.

## Search and agent discovery

The product page has synchronized HTML/JSON-LD metadata, a canonical URL, and
entity-linked breadcrumbs. The domain’s root robots policy permits crawling,
and its main sitemap already includes the canonical product page; those shared
resources remain owned by the personal-site component.

`index.md` is generated from the public HTML, including closed disclosures and
all demo panels. `llms.txt` is a project-scoped resource index with version-pinned
runtime/specification links and the authoritative download ledger. Both are
discoverable in the HTML head and footer; Caddy sets the Markdown MIME type,
canonical Link header, and revalidation policy.

After editing HTML or release metadata, run `corepack pnpm generate:agents`, then
`corepack pnpm verify`. Checks reject stale generated content, metadata drift,
missing deployment assets, and unsupported rating claims. Generator unit tests
run with the Python test suite. The files add no tracking or new dependencies.

`llms.txt` is a discovery proposal, not an access policy or a ranking guarantee.
No special AI schema, crawler-specific content, fabricated reviews, or automatic
skill-execution instructions are added. Production indexing and field Core Web
Vitals require post-deployment checks and Search Console access.

## Social preview

The evergreen 1200 × 630 share card uses the product palette and the message
“Answer first. Depth when it helps.” Its canonical source is
`assets/progressive-clarity-social-card.svg`. After editing it, run
`corepack pnpm render:social` to regenerate the PNG and checksum manifest, then
`corepack pnpm verify`.

Open Graph, Twitter, and JSON-LD share the same image URL. When changing the
design, update its `v` query parameter in `index.html` and the expected URL in
`scripts/verify_page.cjs` so image caches can distinguish the new revision.
Deploy the page and image together using the component target below. Social
platforms may still require a re-scrape of the page to refresh existing previews.

## Release metadata

The current page contract is protocol `0.5` with published package `0.5.1`.
`downloads/artifacts-v2.json` is the canonical release ledger. It retains
immutable versioned packages, records source-publication provenance, and names
the current version targeted by mutable aliases. `downloads/artifacts.json` is
the compatibility view for consumers of the original alias manifest.

A package is `published` only when its ledger entry records a matching Git tag,
full source revision, and release date. Package `0.5.1` is pinned to tag
`v0.5.1` at revision `3e6eb8f1b85e33c4c7386d55584f2666ade9836c`.
Package `0.5.0` remains a retained release.
Machine-readable package claims must use the same status and package version as
the ledger.

## Public installation

Downloadable package `0.5.1` is published on GitHub. Claude Code users
can install that release from the public repository marketplace:

```sh
claude plugin marketplace add firaskafri/progressive-clarity
claude plugin install progressive-clarity@firas-kafri-plugins
```

OpenAI and Anthropic directory listings are separate submissions and may
still show an older approved package.

## Release ownership

The Firas release workflow checks out this repository's `main` branch, resolves
its exact commit, verifies this directory, and builds the Progressive Clarity
web component from that source. The page, versioned archives, mutable
aliases/manifests, favicon, and social image advance together. Runtime routing
and image publication remain owned by `firaskafri/firas`.
