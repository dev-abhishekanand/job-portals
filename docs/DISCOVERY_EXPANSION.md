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
