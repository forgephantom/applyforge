#!/usr/bin/env python3
"""Build the single shared review-context pack for one resume build.

Token efficiency (v2.12.2, binding): the JD and the resume are loaded
ONCE by this script — a plain Python process, zero LLM tokens — and
every review agent works from its brief in the pack, never re-reading
the source files. Reviewers output short structured verdicts only
(score, vote, concrete fixes with line references), never re-quoted
resume/JD text or long prose.

Usage:
    python3 review_context.py --jd JD.md --pdf Resume.pdf \\
        --skills top10.json [--score ats_score.json] \\
        --out review_context.json

Inputs:
    --jd      Job description text or Markdown.
    --pdf     Built one-page resume PDF (text via pdftotext).
    --skills  JSON file with the JD's top-10 skills list.
    --score   Optional ats_score.json from a previous ats_score.py run.
              When present, the ATS brief carries the measured score;
              otherwise it says the score has not run yet.
    --skill   The review-loop SKILL.md, used only to size the old-loop
              baseline (reviewers used to re-read the whole skill file
              per round). Defaults to skills/jd-resume-review-loop/SKILL.md
              next to this script.
    --rounds  Review rounds the old loop took (default 2, as the Tesla
              Diagnostics build did). The baseline scales with rounds;
              the new loop re-briefs only changed lines on later rounds.
    --out     Path to write review_context.json (the pack).

What the pack contains:
    jd_text, resume_text, sections, skills, score, and one brief per
    agent. Each brief is the smallest slice that agent needs:
      role_fetcher    job URL only — it produces JD.md, never reads the resume
      skills_fetcher  JD text only — skills come from the JD, never the resume
      ats             measured score table (overall / Skills / Experience + employer)
      hiring_manager  Experience bullets + top-10 list
      technical       Skills section + Experience bullets + top-10 list
      executive       name + headline + Summary + first two Experience bullets
      hr              employer / date / title header lines + Education (no bullets)
      ai_voice        full resume text + banned-word list
      company_lens    top-10 list + Experience bullets (proving lines)
      grammar         full resume text (mechanical pass, not a voter)

Token budget: estimates use 1 token ~= 4 characters of English text.
The script prints the measured budget table: new-loop input (sum of
briefs + one tight role prompt per agent) and terse outputs (150 tokens
each, the schema cap) versus the old loop, where each of the seven
reviewers re-read the whole skill file + JD + resume every round and
wrote long prose. The new loop must come in under the old loop for the
same build — the pack is what makes the fetcher, grammar, and reviewer
agents affordable: they share one read instead of each paying for it.
"""

import argparse
import json
import os
import sys

from ats_score import extract_pdf_text, parse_experience_blocks, split_sections

# One tight role prompt per agent (characters). Reviewers get their brief
# plus this line — never the full SKILL.md, never the source files.
ROLE_PROMPTS = {
    "role_fetcher": "Fetch the live posting at the given URL and save the full JD as JD.md plus a one-line header (role | company | location | req ID). No resume read.",
    "skills_fetcher": "From the JD text only, output top10.json: the JD's 10 technical skills in its exact wording, with aliases and any honest omission + reason. JSON only, no prose.",
    "ats": "Read the measured score table. Output: score, vote, and each failing skill with exactly where it is missing (Skills section / Experience bullets / employer).",
    "hiring_manager": "Judge the Experience bullets against the top-10 list. Output: score, vote, and bullets that only list duties, with line numbers.",
    "technical": "Check technical credibility, depth, and terminology in Skills + Experience against the top-10 list. Output: score, vote, and wrong or thin lines with line numbers.",
    "executive": "Six-second test on title + Summary + first two bullets. Output: score, vote, and the one-line pitch plus what is unclear.",
    "hr": "Check timeline, title-scope consistency, and level fit from the header lines. Output: score, vote, and each flag with its line.",
    "ai_voice": "Scan the resume text for banned words, em dashes, semicolons, smart quotes, and machine phrasing. Output: score, vote, and each hit with line + plain replacement.",
    "company_lens": "For each top-10 skill, quote the exact Experience bullet that proves it, or name it as a gap. Output: score, vote, and gaps.",
    "grammar": "Mechanical grammar pass on the resume text. Output: each fix as line number + corrected line, or the word CLEAN. No vote.",
}

# Banned words (from skills/jd-resume-review-loop/SKILL.md). The AI-voice
# brief carries this list so the agent never re-reads the skill file.
BANNED_WORDS = [
    "leverage", "utilize", "spearheaded", "orchestrated", "delve",
    "robust", "seamless", "cutting-edge", "innovative", "dynamic",
    "holistic", "synergy", "foster", "pivotal", "streamline", "empower",
    "passionate", "results-driven", "detail-oriented",
    "proven track record", "responsible for", "adept at", "well-versed",
]

# Terse-output cap: each agent's verdict may be at most this many tokens
# (~600 characters). Fixes reference line numbers; no re-quoting.
OUTPUT_TOKEN_CAP = 150

# Old loop: each reviewer wrote long prose. Measured from the Tesla build
# review rounds (reviewer verdicts ran several hundred tokens each).
OLD_OUTPUT_TOKENS_PER_REVIEWER = 600


def estimate_tokens(text):
    """Rough token estimate: 1 token ~= 4 characters of English text."""
    return max(1, len(text) // 4)


def build_briefs(jd_text, resume_text, sections, skills, score):
    """One minimal slice per agent, from the already-loaded documents."""
    blocks = parse_experience_blocks(sections["experience"])
    bullets = []
    for block in blocks:
        for bullet in block["bullets"]:
            bullets.append(f"{block['employer']} — {bullet}")
    bullet_text = "\n".join(bullets)

    skill_names = []
    for entry in skills:
        skill_names.append(entry["name"] if isinstance(entry, dict) else entry)
    top10_text = "\n".join(f"{i + 1}. {name}"
                           for i, name in enumerate(skill_names))

    header_lines = [line.strip() for line in
                    sections["experience"].splitlines()
                    if line.strip() and not line.strip().startswith(
                        ("●", "•", "·", "-", "*"))]
    hr_text = "\n".join(header_lines)
    if "education" in sections:
        hr_text += "\n" + sections["education"].strip()

    resume_lines = [line for line in resume_text.splitlines() if line.strip()]
    head = "\n".join(resume_lines[:2])
    first_bullets = "\n".join(bullets[:2])

    if score is not None:
        rows = []
        for entry in score.get("per_skill", []):
            at = ", ".join(entry.get("experience_employers", []))
            rows.append(
                f"[{'Y' if entry['overall'] else '-'}"
                f"{'Y' if entry['skills_section'] else '-'}"
                f"{'Y' if entry['experience'] else '-'}] "
                f"{entry['skill']}" + (f" (at: {at})" if at else ""))
        ats_text = (
            f"Overall {score['overall']['matched']}/{score['overall']['total']}, "
            f"Skills {score['skills_section']['matched']}/{score['skills_section']['total']}, "
            f"Experience {score['experience']['matched']}/{score['experience']['total']}\n"
            + "\n".join(rows))
        if score.get("skills_only"):
            ats_text += "\nSKILLS-ONLY: " + ", ".join(score["skills_only"])
        if score.get("experience_only"):
            ats_text += "\nEXPERIENCE-ONLY: " + ", ".join(score["experience_only"])
        if score.get("missing_skills_section"):
            ats_text += ("\nMISSING from Skills: "
                         + ", ".join(score["missing_skills_section"]))
        if score.get("missing_experience"):
            ats_text += ("\nMISSING from Experience: "
                         + ", ".join(score["missing_experience"]))
    else:
        ats_text = "Score not run yet — run ats_score.py first."

    return {
        "role_fetcher": "Input: job posting URL only. No JD read, no resume read.",
        "skills_fetcher": jd_text,
        "ats": ats_text,
        "hiring_manager": top10_text + "\n\n" + bullet_text,
        "technical": ("TOP-10:\n" + top10_text + "\n\nSKILLS SECTION:\n"
                      + sections["skills"].strip()
                      + "\n\nEXPERIENCE BULLETS:\n" + bullet_text),
        "executive": head + "\n\n" + sections.get("summary", "").strip()
                     + "\n\n" + first_bullets,
        "hr": hr_text,
        "ai_voice": ("BANNED WORDS: " + ", ".join(BANNED_WORDS)
                     + "\n\nRESUME TEXT:\n" + resume_text),
        "company_lens": top10_text + "\n\n" + bullet_text,
        "grammar": resume_text,
    }


def budget_table(briefs, jd_text, resume_text, skill_path, rounds):
    """Measured token budget: new loop vs old loop, same build."""
    skill_text = ""
    if skill_path and os.path.exists(skill_path):
        with open(skill_path, encoding="utf-8") as f:
            skill_text = f.read()
    per_agent = {}
    new_input = 0
    for agent, brief in briefs.items():
        tokens = estimate_tokens(brief + ROLE_PROMPTS.get(agent, ""))
        per_agent[agent] = tokens
        new_input += tokens
    new_output = OUTPUT_TOKEN_CAP * len(briefs)
    new_total = new_input + new_output

    old_per_reviewer = estimate_tokens(skill_text + jd_text + resume_text)
    old_input = old_per_reviewer * 7 * rounds
    old_output = OLD_OUTPUT_TOKENS_PER_REVIEWER * 7 * rounds
    old_total = old_input + old_output

    return {
        "per_agent_input_tokens": per_agent,
        "new_input_tokens": new_input,
        "new_output_tokens": new_output,
        "new_total_tokens": new_total,
        "old_input_tokens_per_reviewer_per_round": old_per_reviewer,
        "old_total_tokens": old_total,
        "rounds": rounds,
        "saved_tokens": old_total - new_total,
        "under_old_loop": new_total < old_total,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Build the shared review-context pack for one build.")
    parser.add_argument("--jd", required=True, help="Job description file")
    parser.add_argument("--pdf", required=True, help="Built resume PDF")
    parser.add_argument("--skills", required=True,
                        help="JSON file with the JD top-10 skills list")
    parser.add_argument("--score", help="Optional ats_score.json")
    parser.add_argument("--skill",
                        default=os.path.join(os.path.dirname(
                            os.path.abspath(__file__)),
                            "skills", "jd-resume-review-loop", "SKILL.md"),
                        help="Review-loop SKILL.md (old-loop baseline only)")
    parser.add_argument("--rounds", type=int, default=2,
                        help="Review rounds the old loop took (default 2)")
    parser.add_argument("--out", required=True,
                        help="Write review_context.json to this path")
    args = parser.parse_args()

    with open(args.jd, encoding="utf-8") as f:
        jd_text = f.read()
    with open(args.skills, encoding="utf-8") as f:
        skills = json.load(f)
    score = None
    if args.score:
        with open(args.score, encoding="utf-8") as f:
            score = json.load(f)
    resume_text = extract_pdf_text(args.pdf)
    sections = split_sections(resume_text)
    briefs = build_briefs(jd_text, resume_text, sections, skills, score)
    budget = budget_table(briefs, jd_text, resume_text, args.skill,
                          args.rounds)

    pack = {
        "jd_text": jd_text,
        "resume_text": resume_text,
        "sections": sections,
        "skills": skills,
        "score": score,
        "briefs": briefs,
        "role_prompts": ROLE_PROMPTS,
        "output_token_cap": OUTPUT_TOKEN_CAP,
        "budget": budget,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(pack, f, indent=2)

    print(f"Review context pack: {args.out}")
    print(f"  JD {len(jd_text)} chars, resume {len(resume_text)} chars, "
          f"{len(skills)} skills — loaded once, shared by all agents.")
    print("  Brief input tokens per agent:")
    for agent, tokens in budget["per_agent_input_tokens"].items():
        print(f"    {agent:16s} {tokens}")
    print(f"  New loop total: {budget['new_total_tokens']} tokens "
          f"(input {budget['new_input_tokens']} + outputs "
          f"{budget['new_output_tokens']}, cap {OUTPUT_TOKEN_CAP} each)")
    print(f"  Old loop total: {budget['old_total_tokens']} tokens "
          f"({args.rounds} rounds x 7 reviewers re-reading skill + JD + resume)")
    print(f"  Saved: {budget['saved_tokens']} tokens "
          f"({'UNDER' if budget['under_old_loop'] else 'OVER'} old loop)")
    if not budget["under_old_loop"]:
        print("  WARNING: new loop is not under the old loop. Tighten briefs.")
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
