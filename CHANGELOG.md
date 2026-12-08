# Changelog

All notable changes to ApplyForge. Versions follow semver: `vMAJOR.MINOR.PATCH`.

---

## v2.12.5 — 2026-12-08

Rule text is out of the repo: the checker now enforces the resume rules via one-way hashed term lists. No rule text is stored in the repo.

### Changed
- **Rule text removed from the repo.** The strong-verb lists and the resume-rule term lists no longer appear in plaintext anywhere in the repo — not in the checker, not in the skill docs, not in the README, the run instructions, the section spec, the review-context builder, or the changelog. The plaintext rules live only in a local file outside the repo.
- **`resume_rules_hashes.json` (new).** SHA-256 hex digests of the rule terms (generic keys only: section numbers and group ids). The file contains digests only — no words.
- **`resume_rules_check.py` rewritten (hashed).** Same CLI (`--pdf`/`--text`, `--jd`, `--out`) and same reporting (hits by section number with line numbers; Sections 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 are failures, exit 1; Section 3/4/15 items are flags, exit 0). It loads the hash JSON and checks by hashing resume words and phrases. The checker never prints a matched term — a hit reports only the section number, the line number, and the resume's own line text — and the JSON report carries no term field. Section 4 punctuation/symbol checks are character checks. The ALL-CAPS check uses a generic standard-abbreviation whitelist.
- **Skill docs purged (`skills/jd-resume-review-loop/SKILL.md`, `README.md`, `HOW_TO_RUN_MUSE.md`, `Resume_Section_Spec.md`).** The verb lists and rule lists are replaced with a generic description: the rules are enforced mechanically by the hashed checker; the rule text lives outside the repo and is never stored here. Step 2.5 keeps its place (mechanical check on Draft 1 and the final PDF) but names no words. Review F still defers the banned-word scan to the script.
- **`review_context.py`.** The AI-voice reviewer brief no longer carries a word list; the banned-word scan is mechanical (Step 2.5) and Review F owns only the judgment the script cannot make.
- **History purged.** The v2.12.4 commit (which contained the rule text in plaintext) was removed from history; this release is a single commit on top of v2.12.3.

### Tests
- Amazon Data Center Capacity Planning TIPM packet (current PDF, not modified by this release): 0 failures, 7 flags — keyword `aws` in 4 bullets, `capacity` in 4, `analysis` in 4; 3 bullets without a number; 1 absolute claim (attested zero Sev-1 escalations, verify-measured-and-true flag). Exit 0. Identical to the v2.12.4 plaintext checker's output on the same packet.
- Negative test (ephemeral, in /tmp, never committed): a crafted text with banned items across Sections 1, 2, 5, 6, 8, 9, 13, 14 reported 12 failures, exit 1. The context exemptions were verified separately: a number-gated term with a number passes, a capitalised tool name passes, a JD-used phrase exempts the single-word hit, and a machine-learning phrase passes.
- Leak grep over the entire repo (all tracked files, excluding `.git`) for the most distinctive rule words and phrases: zero matches. Identity grep on the changed files: clean.

## v2.12.3 — 2026-12-08

Drive mirroring is instant by construction: one verified command replaces the manual multi-step mirror.

### Changed
- **Lag source found: the mirror was prose, not code.** The repo described Drive mirroring as "instant" but shipped no executable mirror path — agents mirrored one file at a time by hand with no check that anything landed, so the Drive side lagged whenever a run was slow or skipped a step.
- **Folder lookup by exact name search (`mirror_packet.py`).** The Drive list API caps at one page (100 entries) and the CLI strips the page token, so listing all children and filtering locally misses folders past the cut. The first version of the script did exactly that and created a duplicate Tesla folder during testing; the duplicate was deleted and the resolver now searches by exact folder name, failing loudly if duplicates exist. A listing that hits the 100-entry cap refuses to act rather than working from a truncated list.

### Added
- **`mirror_packet.py` (new).** One command mirrors the full packet (resume PDF + DOCX + JD.md + APPLICATION_FORM.md + ats_score.json + top10.json) in the same step as the build finishing and again at submission confirmation. Uploads run in parallel (default 4 workers, one retry each); files already in the Drive folder are updated in place by file ID, so no duplicates are ever created. The step is not done until a verification read-back lists the Drive folder and confirms every file present with a matching md5 checksum — a missing or mismatched file fails loudly (exit 1, exact file named). `--tracker-row '{...}'` inserts the tracker row in the same invocation, dup-checked with the modifiedTime race guard. `--verify-only` re-checks a folder without uploading anything and is read-only (never creates folders).
- **Skill wording (`skills/jd-resume-review-loop/SKILL.md`).** Instant Drive mirror rule: run `mirror_packet.py` in the same step as the build and again at submission, exit 0 required, tracker row in the same step. README instant-update section and HOW_TO_RUN_MUSE.md updated to name the script.

### Tests
- Tesla Diagnostics packet re-mirrored to the original Drive folder (id 1tQr28K5Uw69gLftTjGw9xp1zHfR4ZtTE): 6/6 files updated in place, md5 match, 18.8s total (parallel; sequential would be ~45s). Folder still holds exactly 6 files; a single Tesla company folder remains.
- Negative test: `--verify-only` against an empty folder failed loudly naming all 6 missing files, exit 1. Positive `--verify-only` on the Tesla folder passed 6/6 in 3.0s.
- Tracker end-to-end: `--tracker-row` for the already-submitted Tesla req 273968 correctly refused ("duplicate row already exists"), tracker still 515 rows with exactly one Tesla 273968 row, modifiedTime unchanged.

## v2.12.2 — 2026-12-08

100% JD skill coverage in BOTH the Skills section and the work-experience bullets, enforced by construction — plus a token-efficient review loop.

### Changed
- **Triple gate (`ats_score.py`).** Submission now requires overall 10/10 AND Skills 10/10 AND Experience 10/10 on all non-omitted skills. v2.12.0 gated overall + Experience only, so a skill present in Experience but missing from the Skills section still passed — the new gate fails it, naming the exact skill and where it is missing. A skill present in Skills but missing from Experience fails the same way (as before).
- **Experience is measured on bullet lines only (`ats_score.py`).** Employer header, role-title, and date lines no longer count as Experience evidence — a skill term sitting in a job title (e.g. "Capacity Manager") can no longer pass the Experience check. Only bullet text counts.
- **Per-skill employer attribution (`ats_score.py`).** The score JSON now records `experience_employers` for every skill — which employer(s) evidence it — so the coverage map names the employer from the measured JSON, never from judgment. New JSON fields: `missing_skills_section`, `missing_experience`, `experience_only`. The human report prints the employer(s) per skill and a per-skill FAIL line naming exactly what is missing.

### Added
- **Shared review-context pack (`review_context.py`, new).** Loads the JD + resume ONCE (plain script, zero LLM tokens) and writes `review_context.json`: full JD text, resume text, sections, top-10 list, measured score, and one minimal brief per agent. Every review agent works from its brief only and outputs a short structured verdict (score, vote, fixes with line numbers, 150 tokens max). Measured on the Tesla Diagnostics packet: new loop 9,322 tokens vs old loop 113,008 tokens (2 rounds × 7 reviewers re-reading skill + JD + resume) — 103,686 tokens saved, ~12× fewer. No reviewer dropped, no gate weakened.
- **Role fetcher + skills fetcher (review loop, Step 0).** Two named agents join the pipeline: the role fetcher fetches the live posting into `JD.md` (URL only, never reads the resume); the skills fetcher extracts the JD's top-10 technical skills into `top10.json` (JD text only, JSON output only, never reads the resume). Neither existed in the repo before; both work off the shared pack.
- **Grammar pass (review loop).** A mechanical grammar agent runs in parallel with Review F on the resume text from the pack (line number + corrected line, or CLEAN). It does not vote interview; the seven votes stand.

### Docs
- `skills/jd-resume-review-loop/SKILL.md` updated to the triple gate, the shared-context protocol, Step 0 fetchers, and the grammar pass. README and HOW_TO_RUN_MUSE.md gate lines updated.

## v2.12.1 — 2026-12-01

Error sweep: no open issues, no Dependabot alerts, no failing runs.
Three fixes from the sweep:

### Fixed
- **`compare_layout.py`: deprecated `import fitz` removed.** PyMuPDF
  warns on every run that the `fitz` API will be removed; the script
  now uses `import pymupdf` (`pymupdf.open`). Same behavior, no warning.
- **`.gitignore`: `__pycache__/` and `*.pyc` added.** Bytecode caches
  were untracked and polluting `git status`.
- **Repo description corrected (GitHub): "up to 75 jobs/day" → "up to
  50 jobs/day".** The 75/day ceiling was superseded by the MAX 25–50/day
  rule on 2026-11-12.

## v2.12.0 — 2026-11-19

Work history must match skills at 100%: the Experience warning is now a
hard gate, and honest omissions are explicit instead of silent.

### Changed
- **Experience coverage is a hard gate (`ats_score.py`).** Submission
  now requires overall 10/10 AND Experience 10/10 on all non-omitted
  skills. The 2026-11-19 review found ~18% of top-10 skills appeared
  only in the Skills list with no Experience bullet; v2.10.0 warned
  about that, v2.12.0 fails the build. When the gate fails, the tailor
  first rewrites bullets to surface real experience — never fabricates
  a skill into a bullet.
- **Honest omissions (`top10.json`).** A top-10 skill with genuinely no
  honest Experience evidence may be excluded from scoring with a
  documented reason (`{"name": "...", "omission_reason": "..."}`).
  Omitted skills are excluded from both denominators, listed with their
  reasons in `ats_score.json`, and must be recorded in the packet's
  `APPLICATION_FORM.md`. An omission without a non-empty reason is a
  script error (exit 2); omissions are never silent.

### Docs
- `skills/jd-resume-review-loop/SKILL.md`, README, and
  HOW_TO_RUN_MUSE.md updated to the new gate rule.

## v2.11.0 — 2026-11-19

Two user directives, one release: thresholds must be user configuration,
not hardcoded numbers — different users target different domains — and
no personal information belongs in this repo.

### Added
- **User configuration (`config.example.yaml`, repo root).** Every
  user-specific threshold is now a config value: `coding_cap_pct`,
  `experience_band` (min/max years), `target_lanes`, `require_sponsorship`,
  `work_locations`, `willing_to_relocate`, `max_applications_per_day`,
  and `max_posting_age_days`. Every value in the example file is a
  clearly-marked example, never a recommendation — copy it to
  `config.yaml` and set your own. `config.yaml` is git-ignored and
  never committed. The measurement methods are unchanged (coding share
  from JD duty bullets, years parsed from the JD); only the thresholds
  moved out of the docs and into the user's config.
- **Config setup in onboarding.** README §1 and HOW_TO_RUN_MUSE.md now
  tell new users to copy `config.example.yaml` to `config.yaml` and set
  their gates before the first search.

### Changed
- **README + HOW_TO_RUN_MUSE.md: no hardcoded thresholds.** The coding
  cap, experience band, daily volume, max posting age, sponsorship
  requirement, and work locations are now references to the user's
  config throughout. The sponsorship check runs only when the user's
  config requires sponsorship; the fit gates compare measured values
  against the user's configured caps. The auto-apply badge is now a
  generic daily badge.
- **Review-loop skill: target lanes from config.** The title-descriptor
  table keeps its common infrastructure lanes, and now notes that the
  user's target lanes come from `config.yaml`, with guidance for lanes
  not in the table.

### Removed (de-personalization audit)
- **No personal information in this repo.** A full-repo audit removed
  every trace of the original user's personal data that had leaked
  into the public files:
  - `skills/jd-resume-review-loop/SKILL.md`: employer-to-domain
    attribution, per-employer job titles, and the user's own metrics
    are gone; the rules (attribute skills to the employer where gained,
    one title per employer, never hollow out quantified claims) are
    preserved in generic form with placeholder examples.
  - `build_resume.js`: the skill inventory and every Experience bullet
    were the user's real resume content with real metrics. All of it
    is now clearly-fake placeholder content in the blank-template
    pattern (`[N]%`, `[N]` counts, generic example tools) — the file's
    "blank template" header comment is now actually true.
  - `decline_ingest.py` + `DECLINE_INGESTION.md`: the example declines
    JSON carried a real req ID and a real Gmail message ID. Both are
    now obviously-fake placeholders.
- **Intentional divergence (note).** The repo skill is now generic;
  a user's local copy (e.g. `~/workspace/custom-skills/`) may still
  carry their own values — that is correct and expected. The two
  copies are no longer kept in sync; the repo copy is the generic
  one, the local copy is the personal one.

## v2.10.0 — 2026-11-19

From the 2026-11-19 ATS/decline review: measured JD keyword coverage on
declined resumes was 10/10, identical to pending ones — ATS keywords were
not the bottleneck. The real, fixable flaws were that ~18% of top-10 JD
skills appeared only in the Skills list with no Experience evidence, that
no computed ATS score existed anywhere (the loop's "match %" was reviewer
judgment), that two gates were prose instead of numbers, and that decline
data was never written back. This release fixes the measurement.

### Added
- **Computed ATS score (`ats_score.py`, repo root).** Takes a JD file and
  a resume PDF (text via `pdftotext`) plus a `top10.json` skills list and
  computes three coverage numbers against the JD's top-10 skills:
  overall (anywhere), Skills-section, Experience-bullets. Exact-phrase
  matching with a recorded stem/synonym map, plural- and
  hyphen-tolerant. Writes a score JSON for the packet. Gate: exits
  non-zero (fails) when overall is below 10/10; warns (does not fail)
  when Experience is below 9/10, and lists Skills-only skills
  explicitly. Verified against a real packet: 9/10 overall, matching
  the review's hand measurement.
- **Machine-enforced Skills + Experience rule.** The review loop skill
  (repo copy and local sprint copy) now requires the computed score:
  Review A reads `ats_score.py` output instead of writing a judged
  "match %", the top-10-in-Skills-and-Experience rule is verified by
  the script, and every packet must contain `ats_score.json` +
  `top10.json`, with the score and the Skills-only list recorded in
  `APPLICATION_FORM.md`.
- **Numeric fit gates (README + HOW_TO_RUN_MUSE.md).** The 1–6 year
  experience band and the ~25% coding cap are now numbered gates with
  measurement methods (parse the JD's "X+ years"; estimate coding share
  from JD duty bullets, ops automation excluded). The H-1B gate extends
  to role level: a company that passes can still refuse sponsorship for
  a specific role — check the JD and form for role-level refusal
  language. A location/onsite check verifies the form conveys "open to
  relocate" for onsite roles.
- **Tracker schema columns (documented).** Required Years, Coding Share,
  and Sponsorship Signal are now documented tracker columns, so
  decline-pattern questions become answerable from records.
- **Decline ingestion (`decline_ingest.py` + `DECLINE_INGESTION.md`).**
  Triage Gmail decline emails into a JSON file; the script matches each
  decline to a tracker row by company + role, sets Status to Rejected,
  and appends the cool-down row in the same step (dry-run first,
  idempotent, never invents a tracker row). Closes the loop the review
  found broken (21 companies' declines missing from the cool-down file,
  50 of 56 known declines still "Submitted" in the tracker).

### Fixed
- **Dangling references in `Resume_Section_Spec.md`.** Six citations of
  a `Resume_Tailoring_Skill.md` that does not exist now point at the
  real skill, `skills/jd-resume-review-loop/SKILL.md`, mapped to its
  named rules (SUMMARY RULE, BULLET FORMULA, TOP-10 JD SKILLS, ROLE
  MATCH, Writing style banned list).

### Not in this release
- The canonical resume template's stale "6+ years" summary line is fixed
  in the live template (`resume-tailor/preview_bullets_v2/`, outside
  this repo), not here — the repo ships a blank template only.

## v2.9.0 — 2026-11-12

### Added
- **Application Tracker (Excel) — the single source of truth.**
  `applications-tracker.xlsx` ships in the repo and lives at the Drive
  `job_resumes` root. Columns: Date Applied, Company, Role, Req ID,
  Platform, Location, Status, Confirmation, Packet Path, Drive Folder,
  Notes. Every bot reads it before applying and updates it after
  applying.
- **Cross-AI duplicate check via the tracker.** Before building any
  resume, every bot — Muse, Grok bot, Dots, Claude Duet, or any other —
  fetches the shared tracker sheet and searches it for company + role +
  req ID. If a row exists, skip the job, no exceptions. If nothing is
  found, apply. The sheet is the memory: no bot may apply without
  checking it first. The Drive folder check remains as a backup; either
  finding a match means skip.

### Changed
- **Instant update — automatically up to date, not later.** The moment
  an application is submitted, the new row is added to the tracker
  sheet AND the packet is mirrored to the Drive folder, in the same
  step. The sheet and the Drive folder are up to date the instant the
  application lands — never "later", never batched, never at the end of
  the day. A submission is not complete until the sheet row and the
  Drive mirror both exist.
- **Onboarding connects the tracker.** First-run onboarding now connects
  the shared `applications-tracker.xlsx` alongside Drive and Gmail, so
  every bot on every platform fetches it before applying and updates it
  after submitting.

---

## v2.8.3 — 2026-11-12

### Added
- **Hard 7-day job-age filter.** Only jobs posted within the last 7 days
  are applied to — anything older is skipped, no exceptions. Postings
  from the last 24–48 hours are preferred, and each hour's ranking is
  newest first. (Replaces the 60-minutes-to-1-month window.)
- **No company-size bias.** Startups, early-stage, mid-size, and large
  companies are treated equally — no size, funding, or "well-known"
  preference. The only company requirement is the existing strict
  sponsorship check (USCIS H-1B activity in the last 5 years or an
  explicit sponsorship offer in the posting).
- **Non-blocking park-and-continue.** A form question with genuine doubt,
  or any blocker needing user input (OTP, sign-in, account creation, an
  unknown fact), parks the application IMMEDIATELY: the exact question
  and packet state are recorded in Drive (`parked/` under the role
  folder, plus `parked.json` at the `job_resumes` root), and the
  pipeline instantly moves to the next verified keeper. Never waits for
  the user. Parked items resume only when the user replies or on the
  next cycle, and parked applications do NOT reduce the hourly or daily
  count. (Replaces the doubt rule's ask-and-wait behavior.)

### Changed
- **Daily volume: roughly 25–50 applications per day.** That's the
  target, nothing more. Replaces the v2.8.1/v2.8.2 minimum-5-per-hour
  floor (120/day). The continuous parallel pipeline is unchanged: hunt,
  verify, build, and apply run in parallel, and a verified keeper is
  submitted the moment it verifies; once the day's target is reached,
  the pipeline stops submitting and keeps the queue warm for the next
  day.
- **Fast apply — speed over sequential reviews.** After Draft 1, the six
  independent reviewers (ATS, hiring manager, peer, executive skim, HR
  red-flag, AI-voice) run IN PARALLEL, never one after another. Early
  exit: a Draft 1 covering 90%+ of the JD's top-10 keywords with no red
  flags skips the remaining review rounds and ships. Volume mode (behind
  the hourly or daily target): a lighter 4-reviewer parallel pass (ATS,
  hiring manager, peer, AI-voice) + at most 1 rewrite round; ship if the
  average score is >= 8.5 with no hard fails. The company-lens review
  and interview vote still run in every mode.
- **No AI bluff words — strengthened.** Plain human writing only; the
  banned-word list stays in force. Any AI-sounding phrase, em dash,
  triple parallelism, or hedged fluff FAILS the application and must be
  rewritten in plain human writing before submit, no exceptions. A form
  question that cannot be answered from verified resume + onboarding
  facts is parked, never invented.

### Fixed
- **HOW_TO_RUN_MUSE.md now matches the instant-Drive rule.** It still
  said unsubmitted material is removed; filed pieces stay even if the
  application parks (v2.7.8).

---

## v2.8.2 — 2026-11-11

### Changed
- **No review gates.** Muse never asks the user to review a packet,
  resume, form, or upload before acting — no approval step, no review
  step, for any task. It builds the tailored resume, mirrors it to
  Drive, uploads the PDF resume to the portal, and submits
  automatically, from the very first application. The old first-2
  approval gate (resume approval, then submission approval) is
  retired. The only things that ever come back to the user are the two
  full-autopilot exceptions: vacations, and form questions where there
  is genuine doubt about the truthful answer. Everything else from
  v2.8.1 is unchanged (continuous parallel pipeline, firm minimum
  5/hour, verification deadlock fix, full autopilot, all hard filters).

---

## v2.8.1 — 2026-11-11

### Changed
- **Continuous parallel pipeline — firm minimum 5 applications per hour.**
  Hunt, verify, build, and apply now run in parallel, continuously,
  never in sequence and never waiting. The moment a role is verified as
  a firm keeper, its packet is built and submitted immediately; the
  pipeline does not wait until five keepers are collected and does not
  wait for a "right time" in the hour. While one role is being built or
  applied, hunters and verifiers keep working the next roles in
  parallel. Each hour picks the top 5 roles (latest postings first); as
  soon as one is submitted, the next keeper in the queue takes its
  place. If more than 5 keepers are ready in an hour, the top 5 are
  submitted and the rest carry into the next hour's queue — the
  pipeline never idles. This replaces the v2.8.0 "minimum 3–5 per
  hour, 5 when the queue allows" floor with a firm minimum of 5 per
  hour. The v2.8.0 verification deadlock fix, full autopilot, and all
  hard filters are unchanged.

---

## v2.8.0 — 2026-11-11

### Fixed
- **Verification deadlock — the queue-empty rule no longer blocks verification.**
  A weak conditional becomes a firm keeper only after a live-browser
  check (own board, dated H-1B filings, experience band, sponsorship
  language, coding share). The coordinator previously spawned no agents
  when the firm-keeper queue was empty — but verification is what fills
  the queue, so the pipeline deadlocked: it hunted, found nothing new,
  verified nothing, and submitted nothing for days. The rule now reads:
  run a verification batch every hour on the live-looking weak
  conditionals, even when the firm-keeper queue is empty. Verification
  never waits for the queue.

### Changed
- **Hourly throughput floor: minimum 3–5 applications per hour.**
  The pipeline submits a minimum of 3–5 confirmed applications every
  hour, all day. Latest postings are hunted and submitted first;
  older live postings fill the hour only when fresh roles run out.

---

## v2.7.9 — 2026-11-07

### Added
- **Smart form questions — answered correctly, no AI bluff words.**
  Open-ended screening questions ("Why this role?", "Describe a project
  where you...", "What makes you a good fit?") are answered only from the
  verified fact base (base resume + onboarding answers), in plain human
  writing: short sentences, plain words, no buzzwords from the ban list,
  no em dashes, no semicolons, no smart quotes, no filler phrases, no
  hedged filler. Every sentence must be defensible in an interview; if a
  question cannot be answered from verified facts, it is parked (doubt
  rule) instead of bluffed.

### Fixed
- **§3 step 11 now matches the instant-Drive rule.** It previously still
  said unsubmitted material is removed; filed pieces stay even if the
  application parks (v2.7.8).

---

## v2.7.8 — 2026-11-07

### Added
- **Onboarding asks location and relocation first.** Right after the base
  resume upload, the pipeline asks current city/state, willingness to
  relocate, and preferred locations — before any job search, because it
  filters every role.
- **Candidate details companies mainly ask.** Onboarding now collects the
  fields that show up on almost every company form: name, email, phone,
  location, LinkedIn/GitHub/portfolio, work authorization and sponsorship
  need, citizenship, worked here before, know anyone here, how did you
  hear about us, start-date availability, salary expectations, education,
  and years of experience. Asked once, remembered, never stored in the
  repo.
- **Instant Drive updates.** The JD is written to Drive the moment it is
  read, the tailored resume the moment it is built, and the filled form
  the moment it is filled — each piece lands immediately, never batched
  until submission. Filed pieces stay even if the application parks.

### Changed
- Onboarding order is now: base resume, location + relocation, full user
  information, Drive connect, Drive folder, Gmail, section-coverage check.

---

## v2.7.7 — 2026-11-07

### Added
- **Strict duplicate check across bots.** Before any resume is built, every
  bot must check the shared Drive `job_resumes` record — if a packet for
  that company + role already exists from ANY bot on ANY platform, the job
  is skipped, no exceptions. One application per company + role, ever.
  All bots must share the same Drive folder (same `OUT_BASE`) so they see
  each other's applications.

---

## v2.7.6 — 2026-11-07

### Added
- **How to use on every platform.** New README section: the same
  load-the-repo-and-say-"start" flow for Muse, Grok bot, Dots, and Claude
  Duet — the pipeline and the rules are identical on each.

### Changed
- **Title is ApplyForge only.** Dropped the "(Meta Muse edition)" suffix and
  the "runs on Meta Muse" badge; the repo is platform-neutral.

---

## v2.7.5 — 2026-11-07

### Added
- **Existing-employer rule.** Never apply to a company that already appears
  as an employer in the uploaded base resume (current or past) — a new role
  at a former employer is still skipped, no exceptions. Checked before any
  resume is built, alongside the sponsorship check.
- **Agent-agnostic rules.** The rules in this repo live in the repo itself,
  not in any one app, so any AI agent that loads it (Muse, Grok bot, Dots,
  Claude Duet, or others) runs the same pipeline and the same checks.
- **No-impact rollout.** Existing users get this automatically on their next
  run via the repo's auto-sync to the latest release — no action needed, and
  no impact on existing packets, approvals, or Drive files.

---

## v2.7.4 — 2026-10-09

### Added
- **Doubt rule.** If there is any doubt about a form answer — the verified
  facts do not clearly support it — the application is parked and the exact
  doubtful question is asked of the user. Doubts get asked, never answered
  by invention.

---

## v2.7.3 — 2026-10-09

### Fixed
- **First-2 approval gate restored.** The first 2 applications require
  approval twice each (tailored resume, then filled form before submit) as
  the product safety default; full autopilot begins with the 3rd application.
  (The v2.7.2 note retiring this rule was incorrect — it stays.)

---

## v2.7.2 — 2026-10-09

### Added
- **Screening-answer truth check.** Required "experience with X" form
  questions are now cross-checked against the tailored resume's actual
  content before answering: zero mentions plus a named review gap means the
  answer is No, never Yes. (Lesson from a 2026-10-09 submission that answered
  Yes without support.)
- **Export-control form check.** The application form's own fields govern —
  always read the form for U.S.-person / export-control / ITAR questions; a
  JD text-fetch saying "clean" does not override a form-level question.
- **Skip-fast rule.** Applications blocked on user-only input (OTP, sign-in,
  account creation, takeover, unknown fact) are parked within 5 minutes so
  blocked items never reduce the day's submission count.

### Changed
- **Full autopilot, no approvals.** The stale "first 2 applications need
  approval" rule is retired — every application now goes straight through
  tailoring, form fill, and submit under the user's standing auto-approval.

---

## v2.7.1 — 2026-10-07

### Fixed
- **PDF-only uploads.** Company portals receive the PDF resume only — the
  DOCX is a spare copy filed in Drive, never uploaded.

---

## v2.7.0 — 2026-10-07

### Changed
- **Runs 24 hours, 50–70 applications per day.** The pipeline now runs
  around the clock — job search re-runs every 60 minutes and applying
  starts on its own — submitting a minimum of 50 and a maximum of 70
  applications per day. (Was: up to 75/day with no 24-hour rule.)

---

## v2.6.1 — 2026-10-07

### Changed
- **Updates are now unconditionally automatic.** Every run syncs to the
  latest GitHub release before anything else — the manual update path
  (paste-an-update-prompt, `git pull`) is retired from the docs. Users
  never update manually.

---

## v2.6.0 — 2026-10-07

### Changed
- **Sponsorship gate is now strict.** Applications go ONLY to companies
  that sponsor visas: the check pulls the company's H-1B record from the
  USCIS H-1B Employer Data Hub (plus h1bdata.info) covering the last 5
  years through the current year, and applies only with H-1B activity in
  that window or an explicit sponsorship offer in the posting. The old
  prioritize/skip-when-better-options-exist softness is gone.

---

## v2.5.1 — 2026-10-07

### Fixed
- **Geography clarified:** the USA-wide rule now states explicitly that the
  search is never narrowed to a single state — all 50 states, remote,
  hybrid, or onsite anywhere in the USA.

---

## v2.5.0 — 2026-10-07

### Changed
- **Job sourcing widened and automated.** Posting window is now 60 minutes
  to 1 month (was 7 days); sources are LinkedIn first (main priority), then
  company career portals, then other job sites; the search re-runs every 60
  minutes and applying starts on its own. Geography is strictly USA-wide —
  every listing must be US-based (remote, hybrid, or onsite anywhere in the
  USA).

---

## v2.4.0 — 2026-10-07

### Added
- **Intake section-coverage check.** During onboarding, the base resume is
  compared against the sections expected for the candidate's experience
  band (under 3 yrs: Summary, Education, Projects, Skills, Experience;
  3+ yrs: Summary, Experience, Skills, Projects, Education). Every missing
  section is reported plainly with why it matters, and the candidate gets
  the chance to reupload a complete resume before the first build. Missing
  sections are never invented — the gap stays reported as omitted until the
  candidate supplies it.

---

## v2.3.0 — 2026-10-07

Zero-prompt start. Loading the repo is now the entire setup.

### Added
- **Auto-start onboarding.** Nothing to paste: once the repo is loaded,
  Muse begins onboarding on its own — base-resume upload, Google Drive
  connection, `OUT_BASE` selection, then role extraction and the apply
  loop. "start" remains as the fallback trigger phrase.
- **CONNECTORS.md.** Exact steps to connect Google Drive and Gmail from the
  Muse app (Settings → Connectors), what each connection is used for, and
  how to update or switch accounts later.

### Changed
- README and HOW_TO_RUN_MUSE.md rewritten around the zero-prompt flow; the
  old single paste-prompt is retired.

---

## v2.2.1 — 2026-10-06

### Fixed
- **Resume_Section_Spec.md** contradicted the v2.2.0 rules (it mandated a
  fixed 8-section order with "do not reorder"). The spec now defines
  section preservation (every base-resume section is kept) and the
  experience-based ordering (<3 yrs vs 3+ yrs), matching the review-loop
  skill and the README.

---

## v2.2.0 — 2026-10-06

Resumes now adapt to the candidate, and the repo keeps itself current.

### Added
- **Section preservation.** Every section in the uploaded base resume —
  Projects, Publications, Awards, Certifications, whatever the candidate
  included — is carried into every tailored resume. No section is ever
  dropped. Each preserved section is JD-tailored (reorder entries,
  emphasize JD keywords) under the same truth boundary: nothing invented.
- **Experience-based section ordering.** Section order adapts to the
  candidate's years of professional experience, strongest credential first:
  under 3 years → Summary, Education, Projects, Skills, Experience;
  3+ years → Summary, Experience, Skills, Projects, Education. Remaining
  base sections keep their original relative order after these.
- **Auto-update check.** Every run now starts by checking whether the local
  copy is behind the latest GitHub release — if it is, the agent updates
  first, then runs the pipeline. Users always run the newest rules with no
  manual update step.

### Changed
- **One-page fit rule.** All sections are kept; space is made by trimming
  bullets inside the least JD-relevant entries, never by deleting a section.

---

## v2.1.0 — 2026-10-03

The loop grows a seventh reviewer and the whole pipeline gets stricter:
every resume is now built to maximum interview strength, with a hard
sponsorship gate before any application goes out.

### Added
- **Review G — company lens.** The loop is now seven reviewers. After the
  AI-voice check, the resume is read exactly as the hiring company sees it:
  a 10-second fit verdict, requirement-by-requirement traceability with
  quoted proof lines, interview triggers, and company-side risks. All seven
  reviewers must vote "interview" for the resume to ship.
- **Skill-experience coverage map.** For each of the JD's top 10 skills the
  build maps: in Skills section? → in Experience? → at which employer(s)?
  Every top-10 skill must appear in both sections when truthfully
  supportable; key skills are evidenced at every employer where actually
  used. A skill with no honest anchor stays off the resume and is named as
  a gap, never faked.
- **ATS text simulation.** The final PDF is stripped to raw text and read
  the way the ATS does: every top-10 keyword must survive in the extracted
  text, sections in order, no garbled characters. A keyword missing from
  the raw text fails even if it renders fine visually.
- **Acronym rule.** Acronyms are expanded on first use ("service level
  indicators/objectives (SLIs/SLOs)", "identity and access management
  (IAM)") so full-phrase matchers hit. Role names are never abbreviated:
  "Site Reliability Engineer", never "SRE"; "Senior", never "Sr".

### Changed
- **Interview-conversion standard.** The documented bar for every resume is
  now maximum interview strength: the full seven-reviewer loop with zero
  skipped steps, unanimous interview votes, 10/10 scores. No exceptions,
  no shortcuts.
- **Bullet formula v2.** Every Experience bullet follows [Action Verb] +
  [What You Did] + [Quantified Result], with honest metrics on at least
  70% of bullets. Numbers are never invented: attested metrics or honest
  scope counts from items already listed in the bullet.
- **Top-10 JD skills rule.** Every build extracts the JD's top 10 skills
  and rewrites until 100% appear in context (Skills plus at least one
  Experience bullet each), with repeated scan-check-rewrite cycles. Review
  rounds raised to a maximum of 5; remaining gaps are shown explicitly.
- **H-1B sponsorship gate (mandatory).** The per-application sponsorship
  check is now a hard gate: extract H-1B filings for the last year and the
  current year (h1bdata.info, USCIS H-1B Employer Data Hub) plus the
  posting's own sponsorship language. Apply only with filings in either
  year or an explicit sponsorship offer.
- **Direct client only.** Applications go only to full-time roles posted by
  the hiring company itself. Staffing agencies, recruiting firms,
  consultancies, and third-party "on behalf of client" postings are
  skipped even when the role is labeled full-time.
- `.gitignore` hardened: per-company `build_*.js` files, sample outputs,
  and bullet preview folders are never committed — no personal resume data
  in the repo.
- Version bumped to 2.1.0 (`package.json`).

---

## v2.0.2 — 2026-09-30

### Fixed
- `build_resume.js` template: summary and skill paragraph after-spacing
  synced to the proven baseline values (11 → 9). The template's layout
  constants are identical to the production baseline again, so new users
  start from spacing that is verified to hold one page.
- `Resume_Section_Spec.md`: tailoring-skill note now points at the shipped
  `skills/jd-resume-review-loop/SKILL.md` instead of claiming the skill is
  not part of the repo.

### Changed
- Version bumped to 2.0.2 (`package.json`).

---

## v2.0.1 — 2026-09-30

### Added
- **Sponsorship check before every application (documented).** Before a
  packet is built, the company's H-1B history is looked up (h1bdata.info /
  USCIS H-1B Employer Data Hub) and proven sponsors are prioritized;
  companies with no H-1B history and no sponsorship signal are skipped when
  better options exist. The per-application sponsorship signal (proven
  sponsor / history unclear / no history) is logged in the run report. The
  check changes which companies get applications — work-authorization
  answers stay exactly as they are, nothing is misrepresented.
- README gained a "Sponsorship check" subsection; the single prompt and
  HOW_TO_RUN_MUSE's standing rules now include the lookup step.

### Changed
- Version bumped to 2.0.1 (`package.json`).

---

## v2.0.0 — 2026-09-30

The quality loop was rebuilt from two review passes into a full six-reviewer
gauntlet with an interview vote. This is the loop that now runs before every
single application.

### Added
- **Review C — staff / peer engineer.** Checks technical depth: would the
  tooling and scale claims survive a technical screen? Catches misused
  terminology and fluff an engineer would spot.
- **Review D — executive skim.** The 6-second test: title + summary + first
  two bullets must communicate who the candidate is and why they are strong
  instantly; includes a one-sentence pitch test.
- **Review E — HR red-flag screen.** Timeline gaps/overlaps, title-scope
  consistency, level fit vs the JD, verification risk on every claim.
- **Review F — AI-voice / buzzword detector.** Dedicated pass that scans the
  banned-word list plus AI phrasings (em dashes, semicolons, "not only/but
  also", triple parallelisms, "furthermore/moreover", "in today's
  fast-paced", uniform bullet rhythm, vague intensifiers without numbers,
  hedged claims like "helped with"/"assisted in") and rewrites anything
  that reads machine-generated.
- **Interview vote (final gate).** All six reviewers vote "interview" or "no
  interview" with a one-line reason. ALL SIX must vote interview for the
  resume to ship; any "no" triggers a targeted revision and a re-vote.
- **10/10 bar.** The target is 10/10 from every reviewer. Any score below 10
  triggers a targeted revision pass and a re-score (max 3 full rounds); any
  remaining gap or dissent is shown to the user with the reason.
- **Lane-specific title descriptors.** The title line is now
  `<JD role> • <lane descriptor>` with a descriptor per lane (SRE,
  Capacity, Production Engineering, Infrastructure, Reliability,
  Performance) — no more one-size-fits-all subtitle, and never the wrong
  lane's flavor (e.g. no FinOps subtitle on an SRE resume).
- **Hard impact gate (Review B).** Every Experience bullet must carry
  ownership, scale, or a measurable outcome. Duty-only bullets fail
  regardless of keyword coverage. Only attested facts may satisfy the gate —
  never invented numbers.
- **Summary first-line rule.** Every summary opens with years of experience,
  lane identity, and the strongest attested scale or outcome for that lane.
- **Skill-experience match rule.** Every skill must trace to real experience
  (anchored by an Experience bullet or explicit user attestation) — no
  aspirational or JD-only skills.
- **Single title per employer.** One role title per Professional Experience
  entry; dual/stacked titles are banned.
- **`skills/jd-resume-review-loop/SKILL.md` shipped in the repo.** The full
  loop — all six reviews, scoring rules, interview vote, style bans — is now
  a portable skill file anyone can load into Muse or another agent.

### Changed
- Quality loop expanded: `Draft 1 -> ATS review -> Draft 2 -> hiring-manager
  review -> final` is now `Draft 1 -> A (ATS) -> Draft 2 -> B (hiring
  manager) -> Draft 3 -> C (peer) -> D (exec skim) -> E (HR) -> F (AI-voice)
  -> interview vote -> final`.
- README and HOW_TO_RUN_MUSE rewritten around the six-reviewer loop; the
  "two review passes" language is gone everywhere.
- Version bumped to 2.0.0 (`package.json`).

### Privacy
- No personal data in this release. The repo ships a blank template only:
  names, contacts, employers, dates, and metrics live in env vars and the
  user's private Drive, never in the repository (enforced by `.gitignore`:
  `baseline/`, `jobs/`, `*.pdf`, `*.docx`).

---

## v1.0.0 — 2026-09-29

First public release — ApplyForge (Meta Muse edition).

### Added
- One-prompt pipeline: base-resume intake, role extraction, LinkedIn-first
  job search (60 min – 7 days freshness), per-job tailored resume, auto-apply
  up to 50–75/day, Drive filing.
- `build_resume.js`: fixed-layout 1-page resume engine (Letter, Carlito,
  navy 1F3864) with env-var identity (`APPLICANT_NAME`, `COMPANY`,
  `ROLE_SLUG`, `RUN_DATE`, `OUT_BASE`).
- `compare_layout.py`: numeric layout verifier (section-header Y positions +
  line counts via PyMuPDF); MATCH = identical spacing, exactly 1 page.
- `Resume_Section_Spec.md`: content rules, bullet template, honesty and ban
  lists.
- `HOW_TO_RUN_MUSE.md`: single-prompt quick guide, no installs.
- Two-pass review loop (ATS recruiter + hiring manager).
- Approval gates for the first 2 applications; full autopilot from the 3rd.
- Honesty gate: never invent employers, titles, dates, metrics, tools,
  salary, or work-authorization facts.
