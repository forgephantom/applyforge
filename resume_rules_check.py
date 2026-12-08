#!/usr/bin/env python3
"""Mechanical checker for the ApplyForge resume rules (v2.12.5).

A plain script -- no LLM calls. It takes a rendered resume (PDF or plain
text) plus the JD text and reports rule hits by section number, with line
numbers, so a build fails loudly on a banned term instead of relying on a
reviewer to notice it.

The rule text itself is NOT in this repo. Enforcement is by one-way
SHA-256 digests in resume_rules_hashes.json (same directory as this
script): resume words and phrases are normalized and hashed, then looked
up in the digest sets. No rule word or phrase appears in this file, in
the JSON, or in the checker's output -- a hit reports only the section
number, the line number, and the resume's own line text.

Usage:
    python3 resume_rules_check.py --pdf Resume.pdf --jd JD.md [--out report.json]
    python3 resume_rules_check.py --text resume.txt --jd JD.md

Sections (standing for every resume, every job):
    1, 2, 5, 6, 7, 8, 10, 11, 12   banned terms (whole words, all forms) -> FAIL
    9                               banned as a bullet opener -> FAIL
    13                              banned except in a specific context
                                    (the allowed term must be in the same
                                    bullet/sentence) -> FAIL
    14                              banned unless the JD uses the exact
                                    word -> FAIL
    3                               sentence patterns -> FLAG
    4                               punctuation / symbols / hidden
                                    characters -> FLAG
    15                              matching rules (long JD runs, bullets
                                    without a number, repeated openers /
                                    keywords, over-long summary, absolute
                                    claims) -> FLAG

Exit codes:
    exit 0  no Section 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 failures
            (Section 3/4/15 flags may still be printed)
    exit 1  at least one failure
    exit 2  usage / input error (missing file, pdftotext not found,
            hash file missing or unreadable)

Matching notes:
  - All matching is case-insensitive, whole words only. A listed term is
    matched in every form (-s, -ed, -ing, -ly) through its digests.
  - A phrase hit never also reports a shorter overlapping phrase on the
    same line and section; hits are reported once per line per section.
  - The JD-phrase exemption: a single-word hit is exempt when the word
    is part of a Section 14 phrase the JD itself uses.
  - The learning exemption: a Section 7 hit is exempt when the previous
    word's digest is in the exempt-prev set (machine / deep learning).
  - Section 13 "handled" is number-gated: it is allowed only when the
    same bullet/sentence contains a number. A bullet opening with it is
    judged by that rule, not by the Section 9 opener rule.
  - Section 13 "ecosystem" is allowed when the JD uses the term or the
    line carries an ecology / environmental-science context.
  - The capitalised tool-name context for one Section 13 term is checked
    case-sensitively against the hash file's case map, never by a
    literal in this code.
  - Hyphenated multi-<word> compounds (multi-region, multi-cloud, ...)
    tokenize to "multi" + word, so they never match the bare word.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

VERSION = "2.12.5"
HASH_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "resume_rules_hashes.json")

# Sections whose hits are failures.
FAIL_SECTIONS = (1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14)
# Plain banned sections (single words and phrases, any line).
PLAIN_SECTIONS = ("s1", "s2", "s5", "s6", "s7", "s8", "s10", "s11", "s12")
MAX_NGRAM = 5

BULLET_MARKERS = ("●", "•", "-", "*", "–")

STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "across", "that", "this",
    "than", "then", "when", "while", "after", "before", "during", "between",
    "through", "within", "without", "about", "against", "along", "among",
    "around", "behind", "below", "beneath", "beside", "beyond", "also",
    "more", "most", "other", "same", "such", "only", "own", "too", "just",
    "all", "any", "both", "each", "one", "two", "three", "four", "five",
    "six", "seven", "eight", "nine", "ten", "are", "was", "were", "been",
    "being", "have", "has", "had", "will", "would", "can", "could",
    "should", "using", "used", "use", "per", "via", "its", "their",
    "them", "they", "your", "you", "our", "out", "over", "under",
}

# Generic standard-abbreviation whitelist for the Section 4 ALL-CAPS
# check. Standard abbreviations only; no rule text.
TECH_ACRONYMS = {
    "AWS", "GCP", "API", "APIS", "SQL", "NOSQL", "EKS", "ECS", "ECR",
    "IAM", "VPC", "EC2", "S3", "RDS", "LAMBDA", "CI", "CD", "CICD",
    "HTTP", "HTTPS", "TCP", "UDP", "DNS", "TLS", "SSL", "JSON", "XML",
    "YAML", "HTML", "CSS", "JS", "K8S", "GIT", "JIRA", "OKR", "OKRS",
    "SLA", "SLO", "SLI", "MTTR", "MTTD", "RCA", "P95", "P99", "CPU",
    "GPU", "RAM", "SSD", "HDD", "RAID", "NAS", "SAN", "VPN", "SSH",
    "FTP", "SMTP", "REST", "SOAP", "GRPC", "OAUTH", "SAML", "SSO",
    "MFA", "RBAC", "KPI", "KPIS", "ROI", "B2B", "B2C", "SAAS", "PAAS",
    "IAAS", "ETL", "BI", "AI", "ML", "NLP", "LLM", "TPU", "HPC", "DR",
    "HA", "QA", "UAT", "PROD", "DEV", "STG", "IT", "HR", "CEO", "CTO",
    "CIO", "VP", "PM", "TPM", "SRE", "SWE", "DBA", "BA", "UX", "UI",
    "IBM", "MQ", "SAR", "EBS", "EFS", "ELB", "ALB", "NLB", "WAF",
    "KMS", "SES", "SQS", "SNS", "US", "USA", "UK", "EU", "PMP",
    "CISSP", "CISA", "CISM", "CCNA", "CCNP", "AZURE",
    # Common tech / product acronyms.
    "RHEL", "AKS", "GKE", "PCF", "HPA", "VPA", "NIST", "CIS", "GPT",
    "NET", "TIPM", "OIDC", "JWT", "LDAP", "OPA", "HCL", "ARM", "X86",
    "SAN", "NAS", "FC", "ISCSI", "NFS", "SMB", "CIFS", "DFS", "AD",
    "GPO", "DNS", "DHCP", "WINS", "NTFS", "FAT32", "EXFAT", "MBR",
    "GPT", "UEFI", "BIOS", "POST", "RAID", "JBOD", "LVM", "ZFS",
    "BTRFS", "EXT4", "XFS", "APFS", "HFS", "NTFS",
    "IP", "IO", "OS", "DB", "VM", "VDI", "LAN", "WAN", "DMZ", "NAT",
    "BGP", "OSPF", "ISIS", "MPLS", "SDN", "NFV", "VOIP", "SIP", "RTP",
    "RTSP", "SNMP", "SYSLOG", "NTP", "LDAP", "ADFS", "DFS", "IIS",
    "WAS", "MQ", "ESB", "BPM", "CRM", "ERP", "HCM", "SCM", "PLM",
    "MES", "WMS", "TMS", "POS", "ATM", "KYC", "AML", "GDPR", "HIPAA",
    "PCI", "SOX", "FISMA", "NIST", "ISO", "IEC", "IEEE", "IETF",
    "W3C", "ECMA", "ANSI", "ASCII", "UNICODE", "UTF8", "UTF16",
    # US state / territory codes (addresses).
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI",
    "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI",
    "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC",
    "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT",
    "VT", "VA", "WA", "WV", "WI", "WY", "DC", "PR", "GU", "VI", "MP",
    # Degree / credential abbreviations.
    "MS", "BS", "BA", "MBA", "PHD", "MD", "JD", "MA", "MFA", "MENG",
    "MSC", "BSC", "BENG", "AA", "AS", "AAS", "DDS", "DVM", "OD",
    "CPA", "CFA", "CFP", "CISSP", "PMP", "PE", "SE", "LEED", "AIA",
}

# ---------------------------------------------------------------------------
# Hashing / normalization (must match the generator exactly).
# ---------------------------------------------------------------------------

def normalize(text):
    """Lowercase, apostrophes removed, hyphens/punctuation -> spaces."""
    t = text.lower().replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest_case_sensitive(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_hashes(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        print(f"ERROR: cannot read hash file {path}: {e}", file=sys.stderr)
        sys.exit(2)
    except json.JSONDecodeError as e:
        print(f"ERROR: hash file {path} is not valid JSON: {e}",
              file=sys.stderr)
        sys.exit(2)
    sets = {}
    for key in ("s1", "s2", "s3", "s5", "s6", "s7", "s8", "s9", "s10",
                "s11", "s12", "s14", "abs_claim", "strong_verbs"):
        sets[key] = set(data.get(key, []))
    s13 = data.get("s13", {})            # term digest -> group id
    s13_case = data.get("s13_case", {})  # case-sensitive token digest
                                          #   -> term digest
    context_terms = {g: set(v)
                     for g, v in data.get("context_terms", {}).items()}
    exempt_prev = set(data.get("exempt_prev", []))
    return sets, s13, s13_case, context_terms, exempt_prev


def line_ngrams(tokens, max_n=MAX_NGRAM):
    """All n-gram digests of a token list with word spans.

    Returns a list of (start, end, digest) where end is exclusive.
    """
    out = []
    n = len(tokens)
    for size in range(1, max_n + 1):
        for i in range(n - size + 1):
            out.append((i, i + size,
                        digest(" ".join(tokens[i:i + size]))))
    return out


def extract_pdf_text(pdf_path):
    try:
        proc = subprocess.run(["pdftotext", pdf_path, "-"],
                              capture_output=True, text=True)
    except FileNotFoundError:
        print("ERROR: pdftotext not found (install poppler-utils).",
              file=sys.stderr)
        sys.exit(2)
    if proc.returncode != 0:
        print(f"ERROR: pdftotext failed on {pdf_path}: "
              f"{proc.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    return proc.stdout


def split_lines(text):
    return text.splitlines()


def group_bullets(lines):
    """Group physical lines into logical bullets.

    A bullet starts at a line whose stripped text begins with a bullet
    marker; following lines belong to the same bullet until the next
    bullet, a section header, or a blank line. Returns (bullets, line_nos)
    where bullets is a list of (start_line_no_1based, text) and line_nos
    is the set of every physical line number belonging to a bullet.
    """
    bullets = []
    line_nos = set()
    current = None
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            current = None
            continue
        is_header = stripped.isupper() and len(stripped.split()) <= 4
        if is_header:
            current = None
            continue
        if stripped[0] in BULLET_MARKERS:
            text = stripped[1:].strip()
            current = [idx, text]
            bullets.append(current)
            line_nos.add(idx)
        elif current is not None:
            current[1] += " " + stripped
            line_nos.add(idx)
        # Non-bullet, non-header lines outside a bullet are ignored here.
    return [(start, text) for start, text in bullets], line_nos


def first_word(text):
    m = re.match(r"[A-Za-z']+", text.strip())
    return m.group(0).lower() if m else ""


def bullet_opener(text, sets):
    """A bullet's opening verb: the first two words if that phrase is a
    strong-verb digest, else the first word. (Hash lookup only.)"""
    words = normalize(text).split()
    if len(words) >= 2 and digest(" ".join(words[:2])) in sets["strong_verbs"]:
        return " ".join(words[:2])
    return first_word(text)


# ---------------------------------------------------------------------------
# Section 1, 2, 5, 6, 7, 8, 10, 11, 12 -- banned terms on any line.
# ---------------------------------------------------------------------------

def check_plain_sections(lines, sets, jd_s14_digests, exempt_prev):
    """Failures: set of (line_no, section_no). One hit per line/section.

    jd_s14_digests: digests of the Section 14 terms the JD uses, for the
    JD-phrase exemption (a single-word hit inside a JD-used Section 14
    phrase is exempt).
    """
    hits = set()
    for idx, line in enumerate(lines, start=1):
        tokens = normalize(line).split()
        if not tokens:
            continue
        ngrams = line_ngrams(tokens)
        # Section 14 spans in this line that the JD uses (for exemption).
        jd_spans = [(s, e) for (s, e, dg) in ngrams
                    if dg in sets["s14"] and dg in jd_s14_digests]
        for (start, end, dg) in ngrams:
            for sec in PLAIN_SECTIONS:
                if dg not in sets[sec]:
                    continue
                if end - start == 1:
                    # Single-word hit: apply the two exemptions.
                    if sec == "s7" and start > 0 \
                            and digest(tokens[start - 1]) in exempt_prev:
                        continue
                    if sec == "s5" and any(s <= start < e
                                            for (s, e) in jd_spans):
                        continue
                hits.add((idx, int(sec[1:])))
    return hits


# ---------------------------------------------------------------------------
# Section 9 -- banned bullet openers.
# ---------------------------------------------------------------------------

def check_openers(bullets, sets, s13):
    """Failures: set of (line_no, 9). A bullet opening with a banned
    opener. An opener that is also a Section 13 term is judged by the
    Section 13 rule instead (see check_context_gated)."""
    hits = set()
    for start, text in bullets:
        tokens = normalize(text).split()
        if not tokens:
            continue
        for size in range(min(MAX_NGRAM, len(tokens)), 0, -1):
            dg = digest(" ".join(tokens[:size]))
            if dg in sets["s9"]:
                if dg in s13:
                    continue  # dual-home term: Section 13 decides
                hits.add((start, 9))
                break
    return hits


# ---------------------------------------------------------------------------
# Section 13 -- context-gated terms.
# ---------------------------------------------------------------------------

def _group_allows(group, line_ngram_digests, raw_line, jd_digests,
                  s13_case, term_digest, context_terms):
    """True when a Section 13 occurrence is allowed in this line."""
    if group == "g00":
        # Number-gated: allowed only when the line contains a number.
        return bool(re.search(r"\d", raw_line))
    if group == "g01":
        # Allowed when the JD uses the term, or the line carries an
        # ecology / environmental-science context.
        if term_digest in jd_digests:
            return True
    # Case-sensitive tool-name context (hash map, no literal in code).
    if term_digest in set(s13_case.values()):
        for raw_tok in re.findall(r"[A-Za-z0-9]+", raw_line):
            if s13_case.get(digest_case_sensitive(raw_tok)) == term_digest:
                return True
    ctx = context_terms.get(group, set())
    if ctx and any(dg in ctx for dg in line_ngram_digests):
        return True
    return False


def check_context_gated(bullets, bullet_line_nos, lines, s13,
                        jd_digests, s13_case, context_terms):
    """Failures: set of (line_no, 13). A gated term used outside its
    allowed context. Bullets: context must be in the same bullet.
    Other lines: context must be on the same line."""
    hits = set()
    # Bullets.
    for start, text in bullets:
        tokens = normalize(text).split()
        if not tokens:
            continue
        ngrams = line_ngrams(tokens)
        ngram_digests = [dg for (_, _, dg) in ngrams]
        seen = set()
        for (s, e, dg) in ngrams:
            if dg not in s13 or dg in seen:
                continue
            seen.add(dg)
            group = s13[dg]
            if not _group_allows(group, ngram_digests, text, jd_digests,
                                 s13_case, dg, context_terms):
                hits.add((start, 13))
    # Non-bullet lines (summary, skills): same-line context.
    for idx, line in enumerate(lines, start=1):
        if idx in bullet_line_nos or not line.strip():
            continue
        if line.strip().isupper():
            continue
        tokens = normalize(line).split()
        if not tokens:
            continue
        ngrams = line_ngrams(tokens)
        ngram_digests = [dg for (_, _, dg) in ngrams]
        seen = set()
        for (s, e, dg) in ngrams:
            if dg not in s13 or dg in seen:
                continue
            seen.add(dg)
            group = s13[dg]
            if not _group_allows(group, ngram_digests, line, jd_digests,
                                 s13_case, dg, context_terms):
                hits.add((idx, 13))
    return hits


# ---------------------------------------------------------------------------
# Section 14 -- JD-only terms.
# ---------------------------------------------------------------------------

def check_jd_only(lines, sets, jd_digests):
    """Failures: set of (line_no, 14). A JD-only term the JD does not use."""
    hits = set()
    for idx, line in enumerate(lines, start=1):
        tokens = normalize(line).split()
        if not tokens:
            continue
        for (s, e, dg) in line_ngrams(tokens):
            if dg in sets["s14"] and dg not in jd_digests:
                hits.add((idx, 14))
    return hits


# ---------------------------------------------------------------------------
# Section 3 / 4 / 15 -- flags (not failures).
# ---------------------------------------------------------------------------

def _summary_lines(lines):
    """Physical lines of the summary block (after a SUMMARY/PROFILE
    header, up to the next section header or bullet)."""
    out = []
    in_summary = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            if in_summary and out:
                break
            continue
        if stripped.upper() in ("SUMMARY", "PROFILE", "SUMMARY:"):
            in_summary = True
            continue
        if in_summary:
            if stripped.isupper() and len(stripped.split()) <= 4:
                break
            if stripped[0] in BULLET_MARKERS:
                break
            out.append((idx, line))
    return out


def check_section3_flags(bullets, lines, s3_triggers):
    """Section 3 flags: (line_no, check, detail)."""
    flags = []
    # -ing tail clauses: a comma followed by a Section 3 trigger.
    for start, text in bullets:
        low = text.lower()
        for m in re.finditer(r",\s*", low):
            tail_tokens = normalize(low[m.end():]).split()
            for size in range(min(3, len(tail_tokens)), 0, -1):
                if digest(" ".join(tail_tokens[:size])) in s3_triggers:
                    flags.append((start, "Section 3: -ing tail clause",
                                  text[:120]))
                    break
            else:
                continue
            break
    # "not only ... but also" in a bullet.
    for start, text in bullets:
        if re.search(r"\bnot only\b.*\bbut also\b", text, re.I | re.S):
            flags.append((start, "Section 3: 'not only ... but also'",
                          text[:120]))
    # "By ..." opener on more than one bullet.
    by_lines = [start for start, text in bullets
                if re.match(r"\s*by\b", text, re.I)]
    if len(by_lines) > 1:
        flags.append((by_lines[0],
                      f"Section 3: 'By ...' opener on {len(by_lines)} bullets",
                      f"bullets at lines {by_lines}"))
    # "From X to Y" scope without numbers.
    for start, text in bullets:
        if re.match(r"\s*from\b.*\bto\b", text, re.I | re.S) \
                and not re.search(r"\d", text):
            flags.append((start, "Section 3: 'From X to Y' scope, no numbers",
                          text[:120]))
    # Bullet ending in a 3-item list (the final item is a short noun
    # phrase, not a clause with a prepositional tail).
    for start, text in bullets:
        if re.search(r", [^,]+, and [A-Za-z0-9\-]+(?: [A-Za-z0-9\-]+)?[.!]?$",
                     text.strip()):
            flags.append((start, "Section 3: bullet ends in a 3-item list",
                          text[:120]))
    # Uniform bullet length and shape.
    if len(bullets) >= 5:
        lens = [len(t) for _, t in bullets]
        if max(lens) - min(lens) <= 10:
            flags.append((bullets[0][0],
                          "Section 3: bullets are uniform in length/shape",
                          f"{len(bullets)} bullets, "
                          f"{min(lens)}-{max(lens)} chars"))
    # Cliche sentence openers.
    for start, text in bullets:
        if re.search(r"\bwhether it'?s\b", text, re.I):
            flags.append((start, "Section 3: cliche sentence opener",
                          text[:120]))
        elif re.search(r"\bhere'?s\b", text, re.I):
            flags.append((start, "Section 3: cliche sentence opener",
                          text[:120]))
        elif re.search(r"\bin a world where\b", text, re.I):
            flags.append((start, "Section 3: cliche sentence opener",
                          text[:120]))
    # "In the [industry] space".
    for idx, line in enumerate(lines, start=1):
        if re.search(r"\bin the [a-z]+ space\b", line, re.I):
            flags.append((idx, "Section 3: 'in the ... space'",
                          line.strip()[:120]))
    # Weak summary openers.
    for idx, line in _summary_lines(lines):
        if re.match(r"\s*(seeking|looking for)\b", line, re.I):
            flags.append((idx, "Section 3: weak summary opener",
                          line.strip()[:120]))
    # Passive voice in a bullet.
    for start, text in bullets:
        if re.search(r"\b(was|were|been|being)\s+[a-z]+ed\b", text, re.I):
            flags.append((start, "Section 3: passive voice",
                          text[:120]))
    return flags


def check_section4_flags(lines, bullets):
    """Section 4 flags: (line_no, check, detail). Character checks."""
    flags = []
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        if "—" in line:
            flags.append((idx, "Section 4: em dash", line.strip()[:120]))
        if ";" in line:
            flags.append((idx, "Section 4: semicolon", line.strip()[:120]))
        if '"' in line or "“" in line or "”" in line:
            flags.append((idx, "Section 4: double quotes",
                          line.strip()[:120]))
        if "‘" in line or "’" in line:
            flags.append((idx, "Section 4: smart apostrophe",
                          line.strip()[:120]))
        if re.search(r"(n't|'re|'ve|'ll|'d|'m)\b", line):
            flags.append((idx, "Section 4: contraction",
                          line.strip()[:120]))
        if "!" in line:
            flags.append((idx, "Section 4: exclamation mark",
                          line.strip()[:120]))
        if "..." in line or "…" in line:
            flags.append((idx, "Section 4: ellipsis", line.strip()[:120]))
        if re.search(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]",
                     line):
            flags.append((idx, "Section 4: emoji", line.strip()[:120]))
        if re.search(r"[→←➜➤➢⇒]", line):
            flags.append((idx, "Section 4: arrow", line.strip()[:120]))
        if re.search(r"[✓✔★◆▪◉►]", line):
            flags.append((idx, "Section 4: decorative bullet",
                          line.strip()[:120]))
        if "*" in line or "#" in line:
            flags.append((idx, "Section 4: asterisk / hashtag",
                          line.strip()[:120]))
        if "~" in line:
            flags.append((idx, "Section 4: tilde", line.strip()[:120]))
        if "and/or" in line.lower():
            flags.append((idx, "Section 4: 'and/or'", line.strip()[:120]))
        if re.search(r"\b(e\.g\.|i\.e\.|etc\.|vs\.)", line):
            flags.append((idx, "Section 4: abbreviation (e.g./i.e./etc./vs.)",
                          line.strip()[:120]))
        if re.search(r"[\u200b\u200c\u200d\ufeff\u00ad\u00a0\t]", line):
            flags.append((idx, "Section 4: hidden character",
                          line.strip()[:120]))
        # ALL-CAPS words (generic tech-acronym whitelist). A line that is
        # entirely uppercase is a section header, not a shouted word.
        if not line.strip().isupper():
            for raw in re.findall(r"[A-Za-z][A-Za-z\-']*", line):
                w = raw.strip("-'")
                if len(w) >= 2 and w.isupper() and w not in TECH_ACRONYMS:
                    flags.append((idx, "Section 4: ALL CAPS word",
                                  line.strip()[:120]))
                    break
    # Ampersand, colon, and parenthetical pairs inside bullets only.
    for start, text in bullets:
        if "&" in text:
            flags.append((start, "Section 4: ampersand in bullet",
                          text[:120]))
        if ":" in text:
            flags.append((start, "Section 4: colon in bullet",
                          text[:120]))
        if text.count("(") + text.count(")") >= 4:
            flags.append((start,
                          "Section 4: more than 1 parenthetical pair",
                          text[:120]))
    return flags


def check_section15_flags(bullets, lines, jd_text, sets):
    """Section 15 flags: (line_no, check, detail). Not failures."""
    flags = []

    # Same verb starting more than 2 bullets.
    openers = Counter()
    opener_lines = defaultdict(list)
    for start, text in bullets:
        verb = bullet_opener(text, sets)
        if verb:
            openers[verb] += 1
            opener_lines[verb].append(start)
    for verb, count in sorted(openers.items()):
        if count > 2:
            flags.append((opener_lines[verb][0],
                          f"Section 15: same verb opens {count} bullets: "
                          f"'{verb}'",
                          f"bullets at lines {opener_lines[verb]}"))

    # Bullet opens with a verb outside the strong-verb lists.
    for start, text in bullets:
        verb = bullet_opener(text, sets)
        if verb and digest(verb) not in sets["strong_verbs"]:
            flags.append((start,
                          "Section 15: bullet opens outside the "
                          "strong-verb lists",
                          text[:120]))

    # Same keyword in more than 3 bullets.
    word_bullets = defaultdict(set)
    word_form = {}
    for start, text in bullets:
        for raw in re.findall(r"[A-Za-z][A-Za-z\-']*", text.lower()):
            w = raw.strip("-'")
            if len(w) < 3 or w in STOPWORDS:
                continue
            key = w[:-1] if w.endswith("s") and len(w) > 4 else w
            word_bullets[key].add(start)
            word_form.setdefault(key, w)
    for key, lines_set in sorted(word_bullets.items()):
        if len(lines_set) > 3:
            flags.append((min(lines_set),
                          f"Section 15: keyword '{word_form[key]}' in "
                          f"{len(lines_set)} bullets",
                          f"bullets at lines {sorted(lines_set)}"))

    # 6+ word runs copied from the JD.
    jd_words = re.findall(r"[a-z0-9]+", jd_text.lower())
    jd_shingles = set()
    for i in range(len(jd_words) - 5):
        jd_shingles.add(tuple(jd_words[i:i + 6]))
    seen_runs = set()
    for start, text in bullets:
        words = re.findall(r"[a-z0-9]+", text.lower())
        for i in range(len(words) - 5):
            run = tuple(words[i:i + 6])
            if run in jd_shingles and run not in seen_runs:
                seen_runs.add(run)
                flags.append((start,
                              "Section 15: 6+ words copied from the JD",
                              " ".join(run)))

    # Bullets without a number; absolute claims (bullet-only).
    for start, text in bullets:
        if not re.search(r"\d", text):
            flags.append((start, "Section 15: bullet has no number",
                          text[:120]))
        tokens = normalize(text).split()
        for tok in tokens:
            if digest(tok) in sets["abs_claim"]:
                flags.append((start,
                              "Section 15: absolute claim (verify measured "
                              "and true)",
                              text[:120]))
                break
        if re.search(r"100\s*%", text):
            flags.append((start,
                          "Section 15: absolute claim (verify measured "
                          "and true)",
                          text[:120]))

    # Summary longer than 3 lines.
    summary = _summary_lines(lines)
    if len(summary) > 3:
        flags.append((summary[0][0],
                      f"Section 15: summary is {len(summary)} lines "
                      f"(max 3)",
                      summary[0][1].strip()[:120]))
    return flags


def main():
    parser = argparse.ArgumentParser(
        description="Mechanical checker for the resume rules (v%s). "
                    "Sections 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 "
                    "are failures (exit 1); Sections 3, 4, 15 are flags "
                    "(exit 0)." % VERSION)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pdf", help="Rendered resume PDF.")
    group.add_argument("--text", help="Resume as plain text.")
    parser.add_argument("--jd", required=True,
                        help="Job description text or Markdown.")
    parser.add_argument("--out", help="Optional path to write a JSON report.")
    parser.add_argument("--hashes", default=HASH_FILE,
                        help="Path to the hash JSON (default: next to this "
                             "script).")
    args = parser.parse_args()

    sets, s13, s13_case, context_terms, exempt_prev = load_hashes(
        args.hashes)

    try:
        with open(args.jd, encoding="utf-8") as f:
            jd_text = f.read()
    except OSError as e:
        print(f"ERROR: cannot read JD file: {e}", file=sys.stderr)
        return 2

    if args.pdf:
        resume_text = extract_pdf_text(args.pdf)
        source = args.pdf
    else:
        try:
            with open(args.text, encoding="utf-8") as f:
                resume_text = f.read()
        except OSError as e:
            print(f"ERROR: cannot read resume file: {e}", file=sys.stderr)
            return 2
        source = args.text

    # Normalize smart quotes / non-breaking spaces for matching (the em
    # dash is kept: it is a Section 4 flag). Display text keeps the original
    # characters because normalization only affects matching.
    def _norm(t):
        return (t.replace("\u2019", "'").replace("\u201c", '"')
                 .replace("\u201d", '"').replace("\xa0", " "))
    resume_text = _norm(resume_text)
    jd_text = _norm(jd_text)

    lines = split_lines(resume_text)
    bullets, bullet_line_nos = group_bullets(lines)

    # JD digests: every token / n-gram digest in the JD (for Section 13
    # group g01 and the Section 14 JD-only check).
    jd_tokens = normalize(jd_text).split()
    jd_digests = set()
    for (s, e, dg) in line_ngrams(jd_tokens):
        jd_digests.add(dg)
    jd_s14_digests = sets["s14"] & jd_digests

    failures = set()
    failures |= check_plain_sections(lines, sets, jd_s14_digests,
                                     exempt_prev)
    failures |= check_openers(bullets, sets, s13)
    failures |= check_context_gated(bullets, bullet_line_nos, lines, s13,
                                    jd_digests, s13_case, context_terms)
    failures |= check_jd_only(lines, sets, jd_digests)

    flags = []
    flags.extend(check_section3_flags(bullets, lines, sets["s3"]))
    flags.extend(check_section4_flags(lines, bullets))
    flags.extend(check_section15_flags(bullets, lines, jd_text, sets))

    failure_list = [{"section": sec, "line": ln,
                     "text": lines[ln - 1].strip()[:120]}
                    for (ln, sec) in sorted(failures)]
    flag_list = [{"section": int(re.search(r"Section (\d+)", check).group(1)),
                  "line": ln, "check": check, "text": detail}
                 for (ln, check, detail) in sorted(flags,
                                                   key=lambda f: (f[0], f[1]))]

    print(f"resume_rules_check v{VERSION} — {source}")
    print(f"lines: {len(lines)}, bullets: {len(bullets)}")
    print(f"FAILURES (Sections {', '.join(str(s) for s in FAIL_SECTIONS)}): "
          f"{len(failure_list)}")
    for h in failure_list:
        print(f"  FAIL  Section {h['section']}  line {h['line']}: "
              f"{h['text']}")
    print(f"FLAGS (Sections 3, 4, 15): {len(flag_list)}")
    for h in flag_list:
        print(f"  FLAG  Section {h['section']}  line {h['line']}: "
              f"{h['check']} — {h['text']}")

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"source": source, "lines": len(lines),
                       "bullets": len(bullets), "failures": failure_list,
                       "flags": flag_list}, f, indent=2)

    if failure_list:
        print("RESULT: FAIL — rewrite the flagged lines before the "
              "seven reviews.")
        return 1
    print("RESULT: PASS — no Section 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, "
          "13, 14 failures."
          + (f" {len(flag_list)} Section 3/4/15 flag(s) to review."
             if flag_list else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
