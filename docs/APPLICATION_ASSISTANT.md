# Company-portal application assistant

> For the separate opt-in Naukri/LinkedIn auto-apply and daily-post workflow,
> see [AUTO_APPLY.md](AUTO_APPLY.md). That workflow uses a persistent login
> profile, submits only with an explicit `--apply`, and keeps the conservative
> assistant below unchanged.


The scanner continues to discover jobs from the configured company ATS boards. Use the original `job_url` from a shortlisted result to launch a local, visible browser session:

```cmd
pip install -r requirements-application.txt
python -m playwright install chromium
copy config\\applicant.example.json config\\applicant.json
notepad config\\applicant.json
python scripts\\prepare_application.py --url "https://company.example/jobs/123"
```

Fill in `config/applicant.json` with your own verified details and set `resume_path` to a local PDF/DOC/DOCX resume. Relative resume paths are resolved from the project root. Keep your real profile and resume local; both are ignored by Git.

The assistant opens the employer's original application page in a visible Chromium window. It only fills common fields when the field label clearly matches a supplied profile value (name, email, phone, location, LinkedIn, portfolio, website, and an optional cover-letter text). It uploads a resume only when it finds a clearly labelled resume/CV upload control. It does not invent answers, select eligibility or demographic options, bypass CAPTCHA/OTP/login, or click Submit. Complete remaining questions yourself, review every field and attachment, and submit manually if you choose.

This browser workflow is intentionally generic and works best on standard HTML forms. Some portals render custom controls, require authentication, use multi-step flows, or prohibit automation. In those cases, use the opened page manually. The tool does not guarantee that a form is complete or that an application was received.

## Why not submit through ATS APIs?

Public job-board endpoints generally expose published job data, but application submission is not universally public. Greenhouse's submission endpoint requires an employer-issued Job Board API key; Ashby's custom application submission requires the employer's `candidatesWrite` permission; Lever's custom apply endpoint is intended for integrations with the relevant API access. This project does not have employer credentials, and should not attempt to impersonate an employer integration. The visible company-hosted application page is therefore the broadly usable route.

## Safety and privacy

- Never commit `config/applicant.json`, resumes, passwords, session cookies, or tokens.
- Do not put passwords or OTPs in the profile JSON.
- The browser is visible and stays under your control.
- No application is submitted automatically.
- Only use the workflow where permitted by the employer portal's terms and automation controls.
