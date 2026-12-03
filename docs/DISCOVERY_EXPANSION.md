# Company career-page discovery expansion

## New source: SmartRecruiters

The SmartRecruiters connector uses the public Posting API:

- List active company postings: `GET /v1/companies/{companyIdentifier}/postings`
- Fetch each posting's full details: `GET /v1/companies/{companyIdentifier}/postings/{postingId}`
- Uses the posting's candidate-facing `applyUrl` when supplied.
- Paginates the public listing endpoint and reads job-description and qualifications sections.
- Does not use credentials or submit applications.

Official API documentation: https://developers.smartrecruiters.com/docs/endpoints

## New source: Workable

The Workable connector uses the public careers widget endpoint observed on Workable-hosted career pages:

- `GET https://apply.workable.com/api/v1/widget/accounts/{accountSlug}?details=true`
- Reads job title, description, location, remote flag, employment type, published date and candidate application URL.
- This endpoint is documented in a community-maintained, live-tested ATS endpoint reference, not Workable's official developer documentation. Treat it as a best-effort connector and verify each board locally.

## New source: Workday

The Workday connector uses the public CXS job-search and job-detail endpoints exposed by Workday-hosted employer career sites. Registry entries store the complete employer career URL; the connector derives the tenant and site name from that URL, pages the public job list, and retrieves job descriptions and candidate-facing URLs from each posting. This endpoint format is based on a community-maintained, live-tested ATS reference; verify each tenant/site before relying on it.

## New companies added

The registry expansion adds 25 career boards:

- Lever: 100ms and Acceldata
- SmartRecruiters: PhonePe, LinkedIn, Eurofins, Ally, Brady Corporation, QAD and Nagarro
- Workable: Weekday AI, Apna, 2070Health, Innovaccer Analytics, Lokal App, Exponent Energy, Proximity Works, Fortanix, Trackier, Richpanel, BestEx Research, Unifize and Mindera
- Workday: NVIDIA, 4flow and ABB

Company names, ATS systems and board slugs were sourced from public employer career pages and a public India technology-company career directory. These are candidate registry entries, not a claim that every API slug has passed a live API check. Run the verifier; fix or deactivate any failed board before relying on it. An employer being in the registry does not mean it currently has a suitable React vacancy.

## Verify boards

```cmd
python scripts\\verify_company_registry.py
python scripts\\verify_lever_sites.py
python scripts\\verify_ashby_sites.py
python scripts\\verify_smartrecruiters_sites.py
```

## Scan

```cmd
python scripts\\test_live_matching.py
```

The scanner only uses active registry rows and preserves original employer application URLs. Failed boards are reported individually. Do not interpret a zero-job result as proof that the company has no jobs unless its board verification succeeded.

### India / subcontinent region gate

Every fetched job passes through `matching/region.py` before it is scored or
saved. A role is kept only when its location is:

- India, an Indian city/state, or the Indian subcontinent, or
- an unrestricted remote role (for example `Remote`, `Remote - Worldwide`).

Remote roles tied to another country (`Remote, United States`,
`Remote - Toronto`) and non-remote foreign locations (`Berlin, Germany`,
`Morocco`, `Toronto, Canada`) are excluded, even when an ATS board is marked
`India` in `config/companies.csv`.

Empty locations are kept by default because some boards omit a location, but
the dashboard and shortlist re-apply the same gate so previously saved foreign
rows are hidden too. To permanently remove old non-India rows:

```cmd
python scripts\prune_non_india_jobs.py
python scripts\prune_non_india_jobs.py --apply
```

### Applied status across reposts

Jobs are matched by canonical URL/source id and by a normalized
company + title + primary-location fingerprint. When a role is applied to,
the same fingerprint (including a same-board repost with a new source id or
another board's copy) inherits that status, so it does not reappear as a new
not-applied job. The scanner also skips reporting such inherited rows as newly
discovered. Existing databases are migrated and cross-copy statuses are
propagated on startup. Click-tracking query parameters are stripped from URLs
before identity comparison.


## Employer-owned custom career sites

A new best-effort connector, `discovery/custom_career_site.py`, handles employer-owned career sites that are not represented by the six hosted ATS connectors.

### What it can extract

- Schema.org `JobPosting` JSON-LD embedded in a careers page or job-detail page.
- Job-detail links found on the employer's careers page, constrained to the same site.
- Job URLs discovered in a public sitemap.
- Title, description, job identifier, location, employment type and date posted.
- Remote work when the structured data explicitly declares `TELECOMMUTE` or the location itself says Remote.

The connector uses Python's standard library only. It makes public GET requests, uses a conservative request delay, caps the number of job pages per company, and does not execute JavaScript, log in, bypass anti-bot controls or submit applications.

### Important limitation

A page being reachable does not mean its job data is extractable. Many employer-owned sites load listings from a proprietary JSON endpoint or render the data client-side without JobPosting JSON-LD. Those sites need a separate, inspected adapter. The verifier deliberately reports a page with no structured postings as **not verified for extraction** rather than treating HTTP success as a successful job feed.

### Direct company career pages added as candidates

The following employer-owned career pages were added. Four are active with dedicated or structured feeds (Amazon, Atlassian, Microsoft Eightfold and Optum). The remaining four custom-page candidates (Apple, Google, Intuit and Synopsys) are `active=false` until local verification confirms that the public page exposes usable JobPosting structured data:

- Amazon — dedicated JSON feed adapter; https://www.amazon.jobs/en/search?country%5B%5D=IND
- Apple — https://jobs.apple.com/en-in/search?location=india-INDC
- Google — https://www.google.com/about/careers/applications/jobs/results/?location=India
- Intuit — https://jobs.intuit.com/
- Optum — https://careers.unitedhealthgroup.com/sitemap.xml (active; sitemap-driven JSON-LD)
- Synopsys — https://careers.synopsys.com/

These are direct career pages, not third-party job aggregators. The company list and classification as employer-owned sites were cross-checked against a public India technology-company career directory updated 23 November 2026. Official pages were opened where accessible. This is source discovery evidence, not proof that every page is compatible with the generic JSON-LD extractor.

### Verify and activate

Run:

```cmd
python scripts\verify_company_registry.py
```

For each CustomCareerSite candidate:

- **SUCCESS with jobs returned**: the connector extracted structured postings; change that row's `active` field to `true` if you want it included in scans.
- **Career page reachable, no JobPosting JSON-LD**: leave it inactive. It needs a dedicated adapter for its own public JSON endpoint or HTML structure.
- **HTTP/network failure**: leave it inactive and retry later; do not treat it as an empty vacancy feed.

Then run the usual local scanner:

```cmd
python scripts\test_live_matching.py
```

The generic connector is a foundation for custom-site support, not a universal scraper. The next adapters should be built from live inspection of each site's own public network responses, starting with sites that expose a stable unauthenticated JSON feed. Do not add guessed API URLs or bypass access controls.


### Dedicated custom-system adapter: Amazon

Amazon is not routed through an ATS connector. The scanner now calls its public employer-owned search feed:

- `GET https://www.amazon.jobs/en/search.json`
- Uses the India country filter `normalized_country_code[]=IND`.
- Pages in batches of 100, sorted by recent.
- Reassembles the posting description with basic and preferred qualifications.
- Preserves Amazon's candidate-facing job URL and stable posting identifier.
- Parses the posting date into ISO format.
- Caps at the endpoint's documented public pagination boundary; it does not use the unreliable `loc_query` filter.

The endpoint and its pagination quirks were cross-checked against public, recently live-tested endpoint references. This is an undocumented public search feed, so it remains a best-effort integration and should be rechecked by running the local verifier. It does not use credentials or any paid service.

### Next direct-site adapters

The research surfaced additional employer-specific systems worth implementing as separate connectors rather than pretending they are generic JSON-LD sites:

- Apple: server-rendered results with a client-side hydration payload; a documented search POST requires a CSRF token, so do not treat it as a simple anonymous JSON API.
- Google: internal RPC endpoint; higher maintenance risk than a stable public API.
- Intuit: employer-owned search site; endpoint needs inspection before an adapter is added.

These are candidates for subsequent company-specific adapters. Do not add guessed endpoints or mark them active before local verification.


### Dedicated custom-system adapter: Atlassian

Atlassian's employer-owned careers page calls a public JSON listings endpoint:

- `GET https://www.atlassian.com/endpoint/careers/listings`
- The response is a JSON array with job IDs, titles, location strings and candidate-facing posting/application URLs.
- The adapter validates the official careers host, normalizes the listings and retains the employer's job URL.
- The listing feed does not reliably provide full job descriptions or a true publication date, so skill/experience matching may be less precise than on feeds with full descriptions.

This endpoint and response shape were checked against a public provider implementation that identifies it as the same feed used by Atlassian's own career page. Verify it locally before relying on it.


### Dedicated custom-system adapter: Microsoft Eightfold

Microsoft's employer-owned careers portal uses the Eightfold PCSX search service. The adapter uses the public endpoints called by the careers experience:

- `GET https://apply.careers.microsoft.com/api/pcsx/search`
- Query includes `domain=microsoft.com`, `location=India`, `start` and `sort_by=timestamp`.
- The public search feed returns 10 positions per page.
- The adapter pages the India results and fetches each position's public `/api/pcsx/position_details` record (up to 200 details per scan) for the job description.
- It retains the career-site position URL, location, workplace type and available publication timestamp.

The PCSX routes are not a general supported third-party API contract; they are the public unauthenticated endpoints used by the employer's own career site. The endpoint pattern, pagination and details route were cross-checked against public live-tested references. Rate limits or site changes may affect it, so run the local verifier before relying on it.


### Direct-site adapter path: Optum / UnitedHealth Group (Radancy)

Optum's employer-owned career site uses a sitemap-driven structured-posting pattern:

- The search route is not crawled; public endpoint research reports that `/search-jobs/` is disallowed by the site's robots rules.
- The public `/sitemap.xml` lists job-detail URLs.
- Individual job pages expose Schema.org `JobPosting` JSON-LD.
- The registry therefore points the generic custom-site connector at the sitemap, not the blocked search route.
- The connector reads up to 60 job-detail pages per scan and extracts the structured title, description, location, employment type and posting date.

The sitemap/JSON-LD behavior was cross-checked against a public live-tested Radancy career-site reference. Keep the source active only while the local verifier succeeds, and respect any crawl-delay or robots changes.


## Additional public career systems

Four further public job-feed adapters have been added:

### Oracle Recruiting Cloud

- Configure a board as `tenant-host|site-number`, copied from the employer's actual `oraclecloud.com/hcmUI/CandidateExperience/.../sites/CX...` URL.
- Uses the candidate-facing `recruitingCEJobRequisitions` endpoint, then `recruitingCEJobRequisitionDetails` for a bounded number of full descriptions.
- The scanner defaults to an India location filter, pages in batches of 200, deduplicates requisitions by Oracle ID and caps detail requests.
- A tenant host or site number must never be guessed: Oracle can silently return a default site's results for an invalid site number.

### Teamtailor

- Configure the employer subdomain, for example `polestar`.
- Reads the employer's public `/jobs.json` JSON Feed, including Schema.org `JobPosting` data.
- Follows `next_url` only while it remains on the same employer host; rejects external pagination links.

### Jibe / iCIMS Talent Cloud

- Configure the exact employer career-site hostname.
- Reads the public `/api/jobs?page=N&limit=100` endpoint.
- Extracts nested job data, descriptions, locations and posting dates where supplied.
- Enforces a minimum five-second delay between pages, as requested by the referenced site's robots crawl-delay guidance.

### Phenom

- Configure `career-host|refNum|country|language` from the employer's own career page source/configuration.
- Uses the public `/widgets` read-only `refineSearch` and `jobDetail` calls.
- Uses 100 rows per page, a conservative delay, a 10,000-row result-window cap and a maximum of 100 detail requests per scan.
- Phenom can front another ATS (often Workday); duplicate records may exist until cross-source requisition deduplication is implemented.
- Only add tenants after verifying the exact host, refNum, country and language. A wrong refNum can return a successful but empty response.

The Oracle, Teamtailor, Jibe and Phenom endpoint shapes were researched from public endpoint references and should be treated as best-effort integrations, not vendor-supported third-party APIs. Verify each employer board locally before relying on it.
