# Company career-page discovery expansion

## New source: SmartRecruiters

The SmartRecruiters connector uses the public Posting API:

- List active company postings: `GET /v1/companies/{companyIdentifier}/postings`
- Fetch each posting's full details: `GET /v1/companies/{companyIdentifier}/postings/{postingId}`
- Uses the posting's candidate-facing `applyUrl` when supplied.
- Paginates the public listing endpoint and reads job-description and qualifications sections.
- Does not use credentials or submit applications.

Official API documentation: https://developers.smartrecruiters.com/docs/endpoints

## New companies added

The registry expansion adds 9 company career boards:

- 100ms and Acceldata (Lever)
- PhonePe, LinkedIn, Eurofins, Ally, Brady Corporation, QAD and Nagarro (SmartRecruiters)

Their career-board URLs/identifiers were sourced from the employers' published SmartRecruiters/Lever career pages and public listings. The local verification scripts must be run to confirm each public API identifier before relying on it. An employer being in the registry does not mean it currently has a suitable React vacancy.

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
