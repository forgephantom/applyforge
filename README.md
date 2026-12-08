# ApplyForge

![zero prompt](https://img.shields.io/badge/run-zero%20prompt-blue)
![auto-apply](https://img.shields.io/badge/auto--apply-daily-green)
![runs 24 hours](https://img.shields.io/badge/runs-24%20hours-blue)
![runs on any agent](https://img.shields.io/badge/runs%20on-any%20agent-purple)
![no installs](https://img.shields.io/badge/installs-none-orange)

**AI job-application autopilot.** Upload your base resume once — Muse
extracts your roles, finds matching jobs, and for every job runs your
resume through a **seven-reviewer quality loop** (ATS recruiter, hiring
manager, peer engineer, executive skim, HR red-flag screen, AI-voice
detector, company lens) plus a final **interview vote** — then applies, at
your configured daily volume (see `config.example.yaml`), running 24 hours,
on autopilot from the 3rd application. Your files
live in **Google Drive**, never on local disk, and this repo never holds
your personal data.

> **No prompt runs everything.** Load this repo into Muse (it reads every
> file, beginning to end) and it starts on its own — onboarding, role
> extraction, job matching, tailored resumes, applications — with no setup
> and nothing to paste. See §1.

> **Privacy by design:** this repo ships a blank template only. Your name,
> contact, employers, and metrics live in env vars and your Google Drive —
> never in this repository. Never list tools, metrics, dates, titles, or
> employers you cannot defend in an interview.

---

## 1. The pipeline (what happens)

```
You clone the repo into Muse
  -> Muse auto-syncs to the latest release first — always, with no manual
     update step, ever
  -> Muse asks you to upload your base resume (first run only)
  -> Muse asks your location and relocation: current city/state, willing
     to relocate, preferred locations if any
  -> Muse asks the candidate details companies mainly ask on their forms
     (see First-run onboarding) — asked once, remembered, never stored in
     this repo
  -> Muse extracts every role from it: titles, employers, dates, skills
  -> Muse searches jobs matching those roles: posted within your
     configured max posting age ONLY (HARD FILTER — anything older is
     skipped, no exceptions; prefer postings from the last 24–48 hours;
     rank newest first every hour), in your configured work locations
     (remote, hybrid, or onsite where you will work); LinkedIn first
     (main priority), then company career portals, then other job sites
  -> Auto-search runs every 60 minutes and applying starts on its own
  -> Sponsorship check per company (when your config requires
     sponsorship): USCIS H-1B Employer Data Hub record for the last
     5 years through the current year (plus site:h1bdata.info); apply
     ONLY to proven sponsors — everyone else is skipped, no exceptions.
     Then the role-level check: the JD and the form must not refuse
     sponsorship for this specific role. If your config does not
     require sponsorship, this check does not run.
  -> Fit gates (v2.11.0, all numeric, all measured before any resume is
     built, all configured in your config.yaml): experience band —
     your configured min/max years required (skip if the JD minimum
     exceeds your max, or the band floor exceeds your total years);
     coding cap — your configured max share of day-to-day duties
     (skip if the role's coding share is above it); location/onsite
     check (onsite roles must accept relocation, and the form must
     convey it). Record the measured values in the tracker
  -> Company size: NO bias — startups, early-stage, mid-size, and large
     companies are treated equally. No size, funding, or "well-known"
     preference. The only company requirement is the sponsorship
     check above, when your config requires sponsorship (USCIS H-1B
     last 5 years or explicit sponsorship in the posting).
  -> Existing-employer check: skip any company that already appears as an
     employer in your uploaded base resume (current or past) — never apply
     to a current or former employer, no exceptions
  -> Duplicate check across bots (strict): before any resume is built,
     check the shared Drive job_resumes record — if a packet for this
     company + role already exists (from ANY bot, on ANY platform), skip.
     Never apply twice to the same company + role, no exceptions
  -> For each job, up to your configured daily volume, running 24 hours:
       read JD -> Draft 1 (keep EVERY section from the uploaded base resume:
       Projects, Publications, Awards, whatever the candidate included — never
       drop a section; order sections by experience: under 3 yrs =
       Summary, Education, Projects, Skills, Experience; 3+ yrs =
       Summary, Experience, Skills, Projects, Education)
       -> Early exit: if Draft 1 already covers 90%+ of the JD's top-10
          keywords and has no red flags, skip the remaining review rounds
          and ship it — never review for the sake of reviewing.
       -> Otherwise, parallel reviews: ATS recruiter, hiring manager,
          peer engineer, executive 6-second skim, HR red-flag screen,
          and AI-voice detector run IN PARALLEL on Draft 1 (never one
          after another), then one rewrite round, then the company-lens
          review and the unanimous interview vote (all seven reviewers).
       -> Volume mode (behind the hourly or daily target): a lighter
          4-reviewer parallel pass (ATS, hiring manager, peer, AI-voice)
          + at most 1 rewrite round; ship if the average score is >= 8.5
          with no hard fails.
       -> build DOCX -> PDF -> layout MATCH check (exactly 1 page)
       -> fill application (upload the PDF resume ONLY on every portal —
          never the DOCX) -> smart form questions answered only from
          verified facts, in plain human writing — no AI bluff words
          (see §3, Smart form questions) -> submit
       -> resume, JD, and filled form are each written to Google Drive
          instantly, the moment they exist — never batched, never held
          until submission; filed pieces stay even if the application
          is later parked
```

### Starting (no prompt needed)

Loading the repo is the entire setup. Muse reads every file, beginning to
end, then starts onboarding automatically — no prompt to paste:

1. Muse asks you to **upload your base resume** (first run only).
2. Muse asks your **location and relocation**: current city/state, willing
   to relocate, preferred locations if any.
3. Muse asks the **candidate details companies mainly ask** on their forms
   (full list in First-run onboarding below). Asked once, remembered.
4. Muse asks you to **connect Google Drive**: Muse app → Settings →
   Connectors → Google Drive → Connect. (See `CONNECTORS.md`.)
5. Muse asks **where your Drive `job_resumes` folder is** — remembered as
   `OUT_BASE`; every application packet is filed under it.
6. Muse recommends connecting **Gmail** the same way, so it can verify
   application confirmations.
7. Muse checks your resume's **section coverage** for your experience band
   and tells you what's missing so you can reupload before the first build.

Before the first search, copy `config.example.yaml` to `config.yaml` and
set your own values — coding cap, experience band, target lanes,
sponsorship, work locations, relocation, daily volume, max posting age.
No threshold is hardcoded: different users target different domains.
`config.yaml` is git-ignored, so your settings never leave your machine.

Then it extracts every role from your resume and starts the apply loop. If
Muse doesn't start on its own, just say **"start"** — that's the only
trigger phrase, and the only thing you ever type to begin.

### Sponsorship check (before every application)

When your config requires sponsorship (`require_sponsorship: true`),
apply ONLY to companies that sponsor visas — strictly. **Before** any
resume is built:

1. Pull the company's H-1B record from the USCIS H-1B Employer Data Hub
   (supplemented by `site:h1bdata.info <Company>`), covering the last 5
   years through the current year: filings, approvals, and any explicit
   sponsorship statement in the posting.
2. **Apply only if** the company shows H-1B activity in that 5-year window
   or the posting explicitly offers sponsorship. Any company without it is
   skipped — no exceptions.
3. **Role-level check (v2.10.0):** a company that passes the gate can
   still refuse sponsorship for a specific role. Read the JD and the
   application form for role-level refusal language ("unable to support
   sponsorship for this role", "no sponsorship available for this
   position", "must be authorized to work without sponsorship"). If the
   role refuses sponsorship, skip it even when the company sponsors
   other roles — company-level filings do not predict role-level
   refusal. Case study: a company with active H-1B filings declined a
   candidate with "we are unable to support sponsorship for candidates
   in this role" one day after submission.
4. Log the signal per application: proven sponsor (years active) / no
   qualifying history — skipped. Record the signal strength in the
   tracker's Sponsorship Signal column.

Your work-authorization answers stay exactly as they are — the check changes
*which companies* get applications, never what you claim. Nothing is
misrepresented to pass it. If your config does not require sponsorship,
skip this check entirely.

### Fit gates (v2.11.0 — numeric, configured, measured before any resume is built)

These gates were prose before v2.10.0, or missing entirely. Each one is
now a number with a measurement method, and the measured values go in the
tracker so decline patterns become answerable from records. Every
threshold comes from your `config.yaml` (copy `config.example.yaml` and
set your own values) — no threshold is hardcoded, because different
users target different domains and hold different preferences.

1. **Experience band: your configured min–max years required.** How to
   count: read the JD's stated requirement ("3–5 years", "5+ years",
   "minimum 4 years") and record the minimum and maximum in the
   tracker's Required Years column. Skip the role if the JD minimum
   exceeds your configured max years, or if the band floor exceeds
   your total years of professional experience. A JD with no stated
   years requirement passes this gate; record it as "not stated".
2. **Coding cap: your configured max share of day-to-day duties.** How
   to estimate: count the JD's duty bullets (the "What you'll do" /
   responsibilities list). A bullet counts as coding if its primary
   verb is writing, building, or shipping production application code
   (feature work, services, APIs). Automation, scripting, tooling, and
   infrastructure as code written as part of operations work do NOT
   count as coding. Coding share = coding bullets / total duty
   bullets; record it in the tracker's Coding Share column. Skip the
   role if the coding share is above your configured cap (or the JD's
   title and summary describe a role outside your target lanes). When
   the split is genuinely unclear, record the estimate and the
   reasoning in the packet, and apply your configured cap to the
   estimate.
3. **Location / onsite check.** How to check: read the JD's location
   requirement (remote, hybrid, onsite + city) and record it in the
   tracker. Skip roles outside your configured work locations. For
   onsite roles, if your config says you will relocate, verify the
   application form conveys "open to relocate" (or the equivalent the
   form asks) before submitting — a form that never asks, and never
   records, relocation willingness leaves the employer to assume
   local-only. If the JD restricts to a metro you cannot reach
   ("Bay Area only", "must be local"), skip the role. Record the
   employer's location requirement in the packet.

### Existing-employer check (before every application)

Never apply to a company you already work for or have worked for. **Before**
any resume is built:

1. Take the employer list from the Experience section of your uploaded base
   resume — every current and past employer.
2. **Skip any job whose company matches one of those employers** — no
   exceptions, even if the role, location, or team is different. A new role
   at a former employer is still a former employer.
3. Log the skip per application: existing employer — skipped.

### Duplicate check across bots (strict)

Different bots running this repo must never apply to the same job twice.
**Before** any resume is built:

1. **Fetch the Excel tracker first.** Every bot — Muse, Grok bot, Dots,
   Claude Duet, or any other — must fetch the shared
   `applications-tracker.xlsx` from the Drive `job_resumes` root and
   search it for the company + role + req ID. If a row exists — from any
   bot, on any platform, on any day — **skip the job. No exceptions.**
   If nothing is found in the sheet, apply. The sheet is the memory:
   no bot may apply without checking it first.
2. **One shared record.** Every bot must point at the SAME Drive
   `job_resumes` folder (same `OUT_BASE`) and the SAME tracker sheet.
   That folder and that sheet are the single record of what has been
   applied to. A bot with its own separate folder or its own separate
   sheet cannot see other bots' applications and will duplicate them.
3. **Check the folder too.** For every job, also search the shared folder
   for an existing packet for that company + role
   (`job_resumes/<Company>/<YYYY-MM-DD>_<Role-Slug>/`). If a packet
   exists — from any bot, on any platform, on any day — **skip the job.
   No exceptions.** The sheet is the primary check; the folder is the
   backup. Either one finding a match means skip.
4. **One application per company + role, ever.** Never re-apply to the
   same company + role, even if the earlier application came from another
   bot, another platform, or another day. Only the user can explicitly
   order a re-application, and then it is a new decision, not an automatic
   one.
5. **File before moving on.** Every submitted application is filed in the
   shared folder AND added to the tracker sheet immediately after
   submitting, so the next bot — or the next run — sees it. Never submit
   without filing, and never submit without updating the sheet.

### Application Tracker (Excel) — the single source of truth

`applications-tracker.xlsx` lives at the root of the Drive `job_resumes`
folder (and a blank template ships in this repo). It is the one record
every bot reads before applying and every bot updates after applying.

Columns:

| Column | What goes in it |
|---|---|
| Date Applied | `YYYY-MM-DD` of the submission |
| Company | Company name |
| Role | Role title as posted |
| Req ID | Req / job ID from the posting or portal |
| Platform | Greenhouse, Lever, Ashby, Workday, iCIMS, etc. |
| Location | City, state, or Remote |
| Status | Submitted, Parked, Rejected, Interview |
| Confirmation | Confirmation page text or email reference |
| Packet Path | Local packet folder path |
| Drive Folder | Drive folder link or ID for the packet |
| Notes | Anything else (salary entered, special answers) |
| Required Years | JD's stated experience requirement, as "min-max" (e.g. `3-5`, `5+`, `not stated`) — measured by the v2.10.0 experience-band gate |
| Coding Share | Estimated share of day-to-day duties that are production coding, as a fraction (e.g. `0.2`) — measured by the v2.10.0 coding-cap gate |
| Sponsorship Signal | H-1B sponsorship signal strength for this application: `proven` (filings in the 5-year window), `explicit` (posting offers sponsorship), or `role-refused` (company passes but the role refuses sponsorship — do not apply) |

**Instant update — automatically up to date, not later.** The moment an
application is submitted, the new row is added to the tracker sheet AND
the packet is mirrored to the Drive folder, in the same step. There is no
"update later" — the sheet and the Drive folder are up to date the instant
the application lands. A submission is not complete until the sheet row
and the Drive mirror both exist.

The mirror is one command, `mirror_packet.py` (repo root): `python3 mirror_packet.py --packet <role folder> --company <Company> --role-folder <YYYY-MM-DD>_<Role-Slug> [--tracker-row '{...}']`. It uploads the full packet in parallel, updates existing files in place by Drive file ID (no duplicates), then lists the Drive folder back and verifies every file by md5. The step is not done until it exits 0; a missing or mismatched file fails loudly with the exact file named. Folder lookup is by exact Drive name search, because the Drive list API caps at one page and listing-and-filtering can miss folders and create duplicates.

### Agent-agnostic rules

The rules in this repo live in the repo itself, not in any one app — any AI
agent that loads the repo end to end (Muse, Grok bot, Dots, Claude Duet, or
others) runs the same pipeline and the same checks.

### First-run onboarding

On the first run, Muse walks you through six steps — nothing to paste,
just answer. Onboarding also sets up your `config.yaml`: copy
`config.example.yaml` and set your gates (coding cap, experience band,
target lanes, sponsorship, work locations, relocation, daily volume,
max posting age) before the first search — the pipeline applies your
values, not hardcoded ones.

1. **Upload your base resume.** From it, Muse extracts every role (title,
   employer, start/end dates), skills and tools per role, education,
   certifications, and contact details.
2. **Location and relocation.** Current city and state, whether you are
   willing to relocate, and preferred locations if any. This is asked
   first, before any job search, because it filters every role.
3. **Candidate details companies mainly ask.** The fields that show up on
   almost every company application form, so the pipeline can fill any
   form without inventing anything:
   - Full name, email, phone
   - Location: city, state, country (from step 2)
   - LinkedIn profile URL, GitHub profile URL, portfolio or website URL
     (if you have them)
   - Work authorization: legally authorized to work in the US, and whether
     you need sponsorship now or in the future
   - Country of citizenship
   - Have you worked for this company before
   - Do you know / are you related to / were you referred by anyone at
     this company
   - How did you hear about us
   - Earliest start date (how soon you can start)
   - Salary expectations (a number, a range, or your rule for answering
     when a range is posted)
   - Willing to relocate, preferred locations (from step 2)
   - Education: highest degree, school, graduation year
   - Years of relevant experience
   Asked once and remembered. Nothing personal is written to this repo or
   to local disk.
4. **Connect Google Drive.** Muse app → Settings → Connectors → Google
   Drive → Connect. Full steps in `CONNECTORS.md`.
5. **Point at your Drive folder** (e.g. your Drive's `job_resumes` folder).
   That path becomes `OUT_BASE` — every application from then on is filed
   there.
6. **Connect Gmail** (recommended): Muse app → Settings → Connectors →
   Gmail → Connect, so Muse can verify application confirmations.
7. **Section-coverage check.** Muse compares your resume against the
   sections expected for your experience band (under 3 yrs: Summary,
   Education, Projects, Skills, Experience; 3+ yrs: Summary, Experience,
   Skills, Projects, Education) and tells you what's missing so you can
   reupload a complete resume before the first build.

Nothing personal is written to local disk or to this repo.

### No review gates (v2.8.2)

Muse never asks you to review a packet, resume, form, or upload before
acting — no approval step, no review step, for any task. It builds the
tailored resume, mirrors it to Drive, uploads the PDF to the portal, and
submits automatically, from the very first application. (The old first-2
approval gate — resume approval, then submission approval — is retired
as of v2.8.2.) The only things that ever come back to you are the two
full-autopilot exceptions: vacations, and form questions where there is
genuine doubt about the truthful answer. (Muse still never invents
employers, titles, dates, metrics, tools, salary, or work-authorization
facts, and still strips any number it cannot verify.)

### Non-blocking park-and-continue (v2.8.3 — hard)

A doubt or a blocker never stops the pipeline. If a form question has
genuine doubt about the truthful answer, or any blocker needs user input
(OTP code, sign-in, account creation, a fact only the user knows): park
the application IMMEDIATELY, record the exact question and the packet's
state in Drive (`parked/` under the role folder, plus `parked.json` at
the `job_resumes` root), and instantly move to the next verified keeper.
Never wait for the user. Parked items stay in the queue and are resumed
only when the user replies or on the next cycle. Parked applications do
NOT reduce the hourly or daily count — the hour's 5 must still come
from verified submittable roles.

### Daily volume: your configured target, continuous parallel pipeline

The pipeline runs around the clock and submits up to your configured
`max_applications_per_day` — that's the target, nothing more. Hunt,
verify, build, and apply run in parallel, continuously — never in
sequence, never waiting. The moment a role is verified as a firm keeper,
its packet is built and submitted immediately; the pipeline never waits
to batch roles and never waits for a "right time" in the hour. While
one role is being built or applied, hunters and verifiers keep working
the next roles in parallel. Each hour picks the top roles (newest
first — only postings within your configured max posting age are
eligible, prefer the last 24–48 hours); as soon as one is submitted,
the next keeper in the queue takes its place. Once the day's target
is reached, the pipeline stops submitting and keeps the queue warm
for the next day — the pipeline never idles while the target is unmet.

Each application is token-expensive: JD reading, multi-draft tailoring,
parallel review passes, PDF build, layout verification, and form filling.
Your configured daily target keeps volume serious while staying
sustainable, day and night.

### Verification never waits for the queue (deadlock fix, v2.8.0)

A weak conditional — a role that looks novel and in-fit but still needs
a live check (own board, dated H-1B filings, experience band,
sponsorship language, coding share) — becomes a firm keeper only after
a live-browser verification. The coordinator must run a verification
batch every hour on the live-looking weak conditionals, even when the
firm-keeper queue is empty. **The "queue empty" rule must never block
verification: verification is what fills the queue.** A coordinator that
only hunts while the queue is empty deadlocks — it finds nothing new,
verifies nothing, and submits nothing. Continuously: verify the queue,
build each keeper the moment it verifies, submit it immediately —
up to your configured daily volume.

### Google Drive, not local disk

Every piece is written to Drive instantly, the moment it exists — never
batched, never held until submission:

```
<Your Drive>/job_resumes/<Company>/<YYYY-MM-DD>_<Role-Slug>/
  <First>_<Last>_Resume.pdf     (the file actually uploaded)
  <First>_<Last>_Resume.docx    (spare copy — filed in Drive, never uploaded
                               to a portal)
  JD.md                         (the job description as posted)
  APPLICATION_FORM.md           (every question + the submitted answer)
  parked/                       (if parked: the exact blocking question +
                               packet state — see Non-blocking
                               park-and-continue)
```

**Instant updates — automatically up to date, not later.** The JD is
written to Drive the moment it is read, the tailored resume the moment it
is built, and the filled form the moment it is filled — each piece lands
in Drive immediately, before submission. The moment an application is
submitted, the packet mirror is complete AND the new row is added to
`applications-tracker.xlsx` at the `job_resumes` root, in the same step.
The Drive folder and the tracker sheet are up to date the instant the
application lands — never "later", never batched, never at the end of the
day. A submission is not complete until both exist. Filed pieces stay
even if the application is later parked or skipped; they are the record
of what was prepared. Nothing is deleted to make room.

Control the root with `OUT_BASE` (set during onboarding):

```bash
OUT_BASE="/path/to/your/Google Drive/job_resumes" \
APPLICANT_NAME="Jane Doe" COMPANY=Acme ROLE_SLUG=Backend-Engineer \
node build_resume.js
```

| Env var | Default | Purpose |
|---|---|---|
| `APPLICANT_NAME` | `YOUR FULL NAME` | Identity + filename base (`First_Last_Resume`) |
| `COMPANY` | `ExampleCorp` | Company folder |
| `ROLE_SLUG` | `Example-Role` | Role folder suffix (keep filesystem-safe) |
| `RUN_DATE` | today (`YYYY-MM-DD`) | Date folder prefix |
| `OUT_BASE` | Google Drive `job_resumes` if a Drive mount is found, else `~/Desktop/job_resumes` | Root — set this to your Drive folder during onboarding |

---

## 2. You install nothing

There is nothing to install on your machine — no Node, no Python, no
LibreOffice, no fonts. **Muse runs everything** in its own environment:
dependency setup, resume builds, PDF conversion, and layout verification.

All you do:

1. Get the Muse app at [muse.ai](https://muse.ai) — iPhone (App Store),
   Android (Google Play), the Mac app, or the web app, which works on any OS
   including Windows.
2. Bring this repo into Muse so it can read every file, beginning to end.
   Pick whichever your Muse surface supports:

   **Clone it** (recommended — keeps you on the latest release):
   ```bash
   git clone https://github.com/forgephantom/applyforge.git
   ```
   Then point Muse at the cloned folder (upload it, attach it, or open the
   folder in the desktop app).

   > **Staying updated:** fully automatic — every run starts by syncing
   > your copy to the latest GitHub release before anything else runs. There
   > is no manual update step; you never need to pull, re-download, or
   > paste an update prompt. (ZIP downloads: syncing needs the git
   > history, so prefer the one-time clone above — after that, updates are
   > automatic.)

   **Or download the ZIP:** open
   [github.com/forgephantom/applyforge](https://github.com/forgephantom/applyforge),
   click **Code → Download ZIP**, unzip it, and give the folder to Muse.

   **Or grab a release:** tagged versions with changelogs live under
   [Releases](https://github.com/forgephantom/applyforge/releases) —
   download the source ZIP for the version you want.
3. Done — Muse starts onboarding on its own: resume upload, Drive/Gmail
   connect, `OUT_BASE`. If it doesn't start, just say **"start"**.

### How to use on every platform — Muse, Grok bot, Dots, Claude Duet

ApplyForge is a set of rules in this repo, not a feature of any one app.
Any AI agent that can read these files end to end runs the same pipeline.
The steps are the same on every platform:

1. Give the agent this repo — clone it, upload the folder, or attach the
   files, whichever the platform supports.
2. Ask the agent to read every file, beginning to end.
3. The agent starts onboarding on its own: upload your base resume, connect
   Google Drive, point at your Drive `job_resumes` folder, connect Gmail.
   Onboarding also connects the shared `applications-tracker.xlsx` at the
   `job_resumes` root — the agent fetches it before every application and
   updates it after every submission.
4. If it doesn't start, just say **"start"** — that's the only trigger
   phrase, on every platform.

Platform notes:

- **Muse** — Get the app at [muse.ai](https://muse.ai) — iPhone (App Store),
  Android (Google Play), the Mac app, or the web app. Clone the repo and
  point Muse at the folder. Drive and Gmail connect from Settings →
  Connectors. See `CONNECTORS.md`.
- **Grok bot** — Load the repo files into Grok, ask it to read every file
  beginning to end, then say **"start"**. Connect Drive and Gmail however
  Grok supports them; the pipeline and the rules are unchanged.
- **Dots** — Load the repo files into Dots, ask it to read every file
  beginning to end, then say **"start"**. Same pipeline, same rules.
- **Claude Duet** — Load the repo files into Claude Duet, ask it to read
  every file beginning to end, then say **"start"**. Same pipeline, same
  rules.

Whatever the platform, the agent always syncs to the latest release first,
so every user — new or existing — runs the current rules with no manual
update and no impact on existing packets or approvals.

Muse handles the rest, including installing the pinned dependencies
(`docx@8.5.0`, `pymupdf`, `pypdf`) the first time it builds, and verifying
the sample template renders exactly 1 page before your first real run.

---

## 3. Per-application quality loop (runs automatically)

Every single application goes through this — including the auto-approved ones.
The bar is **10/10 from every reviewer**; any score below 10 sends the draft
back for another pass (max 3 full rounds), and nothing ships until **all seven
reviewers vote "interview"**. **Fast apply (v2.8.3):** after Draft 1, the six
independent reviewers run in parallel, never one after another. **Early
exit:** a Draft 1 covering 90%+ of the JD's top-10 keywords with no red
flags skips the remaining rounds and ships. **Volume mode** (behind the
hourly or daily target): a lighter 4-reviewer parallel pass (ATS, hiring
manager, peer, AI-voice) + at most 1 rewrite round; ship if the average
score is >= 8.5 with no hard fails.

1. **Reads the JD** — must-have skills, nice-to-haves, exact keywords,
   seniority, top responsibilities.
2. **Draft 1** — rewrites the title line (`<JD role> • <lane descriptor>`),
   summary, skills, and bullets against the JD using your real history
   (maximum honest keyword match). The summary's first line states your
   years, lane identity, and strongest attested scale or outcome.
3. **Early-exit check.** If Draft 1 already covers 90%+ of the JD's
   top-10 keywords (in context — Skills section plus at least one
   Experience bullet each) and has no red flags (no banned words, no
   AI phrasing, no timeline/title/level issues), skip to step 7
   (Build + verify). Never review for the sake of reviewing.
   **Mechanical rules check (v2.12.5):** before any review runs,
   `python3 resume_rules_check.py --pdf <draft>.pdf --jd JD.md` must
   report zero Section 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
   failures (resume rules in `skills/jd-resume-review-loop/SKILL.md`,
   enforced by one-way hashed term lists). Section 1, 2, 5, 6, 7, 8,
   9, 10, 11, 12, 13, 14 failures block the build; Section 3/4/15
   items are flags that go to the reviewers. The check runs again on
   the final PDF — a packet with an unrun or failing checker step is
   incomplete.
4. **Parallel reviews (standard mode).** Reviews A–F run IN PARALLEL on
   Draft 1 — never one after another:
   - **A — ATS recruiter.** Keyword coverage must-have by must-have,
     scannability, parsing risks. Score out of 10.
   - **B — hiring manager.** Credibility and impact. Hard **impact
     gate**: every bullet must carry ownership, scale, or a measurable
     outcome — duty-only bullets fail, no matter how well they match
     keywords. Score out of 10.
   - **C — peer engineer.** Would the tooling and scale claims survive
     a technical screen? Catches misused terms and fluff an engineer
     would spot. Score out of 10.
   - **D — executive skim.** The 6-second test: title + summary + first
     two bullets must say who you are and why you're strong instantly.
     Score out of 10.
   - **E — HR red-flag screen.** Timeline gaps, title-scope
     consistency, level fit, verification risk. Score out of 10.
   - **F — AI-voice detector.** Scans for AI phrasings (em dashes,
     "not only/but also", triple parallelisms, transitional filler
     openers, uniform bullet rhythm, hedged claims) and rewrites
     anything that reads machine-generated. The banned-word scan
     itself is mechanical since v2.12.5: `resume_rules_check.py`
     runs before the reviews and its Section 1, 2, 5, 6, 7, 8, 9, 10,
     11, 12, 13, 14 failures are fixed first; Review F still owns the
     judgment the script cannot make (voice, rhythm, hedged claims).
     Any
     AI-sounding phrase, em dash, triple parallelism, or hedged fluff
     FAILS the application — the flagged lines must be rewritten in
     plain human writing before submit, no exceptions. Score out of 10.
   One rewrite round fixes every flagged issue.
5. **Company lens + interview vote.** Review G (company lens) reads the
   revised draft exactly as the hiring company sees it: a 10-second fit
   verdict, requirement-by-requirement traceability with quoted proof
   lines, interview triggers, and company-side risks. Then all seven
   reviewers vote "interview" or "no interview" with a one-line reason.
   Any "no" triggers a targeted revision and a re-vote. Dissent after
   3 rounds is shown to you with the reason.
6. **Volume mode (behind the hourly or daily target).** A lighter
   4-reviewer parallel pass (ATS, hiring manager, peer, AI-voice) +
   at most 1 rewrite round. Ship if the average score is >= 8.5 with
   no hard fails. A hard fail is any red flag, banned word, AI
   phrasing, invented fact, duty-only bullet, or failed layout MATCH.
   The company-lens review and interview vote still run.
7. **Build + verify** — writes the `.docx`, converts to PDF with
   LibreOffice, runs `compare_layout.py` against your original PDF. If
   section headers shifted or it spilled to 2 pages, Muse trims words and
   rebuilds until **MATCH** (identical spacing, exactly 1 page).
8. **Apply + record** — fills the application from your verified facts,
   submits automatically, no approval step, and saves the full packet
   (PDF + DOCX + JD + every question/answer) to your Drive folder.
   Resume, JD, and form are each written instantly, the moment they exist
   (see Instant updates); filed pieces stay even if the application is
   later parked.

### Smart form questions — answered correctly, no AI bluff words

Application forms ask open-ended screening questions ("Why this role?",
"Describe a project where you...", "What makes you a good fit?"). These
are answered from the verified fact base only — the uploaded base resume
plus the onboarding answers — and in plain human writing:

1. **Correct first.** Every claim must trace to the resume or the
   onboarding answers: a real employer, a real project, a real number. If
   a question cannot be answered from verified facts, park it immediately
   under the non-blocking park-and-continue rule (record the exact
   question and the packet state in Drive, move to the next keeper) —
   never invent a story, a metric, or a skill to fill the box.
2. **No AI bluff words.** No buzzwords from the ban list (enforced
   mechanically by `resume_rules_check.py`; the list lives outside
   this repo), no em dashes, no semicolons in body text, no smart
   quotes, no filler phrases, no hedged filler. Short sentences,
   plain words, straight quotes only when truly needed.
   Any AI-sounding phrase, em dash, triple parallelism, or hedged
   fluff FAILS the application — the answer must be rewritten in plain
   human writing before submit, no exceptions.
3. **Defensible in an interview.** Write every answer as if the
   interviewer will ask you to prove it on the spot — because they will.
   If you could not defend a sentence in an interview, do not write it.

After a batch, Muse reports: all seven scores before/after, the interview
vote, top 3 changes, JD coverage %, anything omitted, and every claim
you'd need to defend in an interview.

---

## 4. How it works (technical)

```
Base resume (uploaded once, kept private)
  -> extracted profile: roles, employers, dates, skills
  -> job search matched to those roles
  -> per job: JD -> content rewrite (honesty rules, no fabrication)
            -> resume_rules_check.py on Draft 1 (resume rules,
               Sections 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
               failures block, Section 3/4/15 flags go to the
               reviewers)
            -> fast-apply review: early exit if Draft 1 covers 90%+ of
               top-10 JD keywords with no red flags; otherwise six
               reviewers IN PARALLEL (ATS, hiring manager, peer engineer,
               executive skim, HR red flags, AI-voice detector), one
               rewrite round, then company lens
            -> unanimous interview vote (10/10 bar per reviewer;
               volume mode: 4-reviewer parallel pass, ship at avg >= 8.5
               with no hard fails)
            -> build_resume.js (docx lib: constants S_NAME..S_SK,
               helpers name/subtitle/contact/section/summary/skill/
               jobline/role/bullet/certline/eduline,
               Letter page, 0.22"/0.6" margins, Carlito, navy 1F3864)
            -> <First>_<Last>_Resume.docx (filed in Google Drive)
            -> LibreOffice (soffice --headless --convert-to pdf)
            -> <First>_<Last>_Resume.pdf (the upload)
            -> compare_layout.py (PyMuPDF: section header Y-positions +
               line counts vs the original; MATCH = identical spacing, 1 page)
            -> application submitted -> packet saved to Drive
```

Why it is built this way:

- **Content and layout are separated.** `Resume_Section_Spec.md` governs
  *what* to write (8 fixed sections, bullet template, ban list: plain hyphens
  only, no em dashes, no AI bluff words).
  `build_resume.js` governs *how it looks*. Muse edits strings, never
  sizes or spacing.
- **Rewritten text reflows lines**, so a longer bullet pushes every section
  below it down. `compare_layout.py` catches this numerically (header heights
  in points + lines per section) and Muse trims words until MATCH.
- **Pinned toolchain matters:** `docx@8.5.0` (v9 renders spacing differently),
  real Carlito font (substitutes shift line wraps), LibreOffice conversion.
- **Honesty gate:** role titles, employers, dates, metrics, and skills must be
  real and defensible. Anything in the JD without real backing is reported as
  omitted, not added. Disputed numbers are stripped, never shipped.
- **The repo stays data-free:** your resume, tailored outputs, and
  application records live in Google Drive. Cloning this repo gives a new
  user the pipeline, not your data.

---

## 5. Files

| File | What it is |
|---|---|
| `build_resume.js` | Layout engine + sample content. Edit strings only; your real data comes from env vars or your private copy. |
| `config.example.yaml` | Example user configuration: coding cap, experience band, target lanes, sponsorship, work locations, relocation, daily volume, max posting age. Copy to `config.yaml` (git-ignored) and set your own values — no threshold is hardcoded. |
| `ats_score.py` | Computed ATS score: `python3 ats_score.py --jd JD.md --pdf Resume.pdf --skills top10.json --out ats_score.json`. Measures JD top-10 coverage (overall / Skills / Experience) from the extracted PDF text, with per-skill employer attribution from Experience bullets only. Gate: overall, Skills, and Experience 10/10 on all non-omitted skills to submit; an honest omission needs a documented reason in top10.json. |
| `review_context.py` | Shared review-context pack: loads the JD + resume once (zero LLM tokens) and writes `review_context.json` with one minimal brief per agent (role fetcher, skills fetcher, seven reviewers, grammar pass), plus the measured token budget vs the old loop. |
| `decline_ingest.py` + `DECLINE_INGESTION.md` | Decline feedback loop: triage Gmail decline emails into a JSON file, then the script sets matched tracker rows to Rejected and appends cool-down rows in the same step (dry-run first). |
| `applications-tracker.xlsx` | Blank application tracker template. Lives at the Drive `job_resumes` root; every bot fetches it before applying and updates it the moment an application is submitted. Columns: Date Applied, Company, Role, Req ID, Platform, Location, Status, Confirmation, Packet Path, Drive Folder, Notes, Required Years, Coding Share, Sponsorship Signal. |
| `skills/jd-resume-review-loop/SKILL.md` | The seven-reviewer quality loop skill: the full review sequence, scoring rules, interview vote, and style bans. Load it into Muse (or any agent) to run the loop. |
| `Resume_Section_Spec.md` | Content rules: sections, bullet template, honesty/ban rules. |
| `compare_layout.py` | Layout verifier: `python3 compare_layout.py ORIG.pdf NEW.pdf`. |
| `HOW_TO_RUN_MUSE.md` | Zero-prompt quick guide: load the repo, Muse starts on its own. No installs. |
| `CONNECTORS.md` | Connecting Google Drive and Gmail from the Muse app (Settings → Connectors), and switching accounts later. |
| `package.json` / `requirements.txt` | Pinned deps. |

## 6. Troubleshooting

Everything below is Muse's job to fix — just describe the symptom in chat.

- **PDF is 2 pages:** tailored text ran long. Ask Muse to shorten
  summary/bullets a few words (keep metrics + tool names) and rebuild. Never
  shrink fonts/margins.
- **Wraps differ from the original:** wrong font or wrong docx version in
  Muse's environment — ask Muse to reinstall the pinned deps (`docx@8.5.0`,
  Carlito) and rebuild.
- **Verification never reaches MATCH:** Muse is editing layout numbers
  instead of trimming words — remind it: content strings only, constants
  untouched.
- **Drive folder not found:** re-run onboarding and give the exact Drive path;
  it becomes `OUT_BASE` for every later run.

## 7. Found an issue?

Open an [issue](https://github.com/forgephantom/applyforge/issues) — reported
problems are triaged and fixed automatically, no waiting on a maintainer.
