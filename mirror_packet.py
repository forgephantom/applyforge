#!/usr/bin/env python3
"""Mirror a job-application packet to Google Drive instantly, with verification.

The Drive mirror used to be a manual, multi-step sequence run by whoever was
driving the build: one `hatch_gws_cli` call per file, no check that anything
landed, no failure contract. When the agent was slow, busy, or skipped a
step, the Drive side lagged behind the submission. This script makes the
mirror instant by construction:

- One command mirrors the whole packet (PDF + DOCX + JD.md +
  APPLICATION_FORM.md when it exists + ats_score.json + top10.json) in the
  SAME step as the build finishing, and again at submission confirmation.
- Files already in the Drive folder are updated IN PLACE by file ID, so no
  duplicates are ever created; missing files are created.
- Uploads run in parallel (default 4 workers) with one retry each.
- The step is NOT done until a verification read-back lists the Drive
  folder and confirms every expected file is present with a matching md5
  checksum. A missing or mismatched file fails loudly (exit 1, exact file
  named). There is no "mirror later".
- With --tracker-row, the tracker row is inserted in the SAME invocation
  (same step as the mirror), with the modifiedTime race guard and one
  retry; a duplicate company + role + req ID aborts the tracker update
  without touching the mirror.

Upload route (do not change without proving a faster reliable one):
  create: hatch_gws_cli drive files create
          --params '{"ignoreDefaultVisibility":true}'
          --json '{"name":"<name>","parents":["<folder-id>"]}'
          --upload <absolute-local-path>
  update: hatch_gws_cli drive files update
          --params '{"fileId":"<id>"}' --upload <path>
The `drive +upload` helper is NOT used (it fails with a file-fd error).

Exit codes: 0 = mirrored and verified (and tracker row added, if asked).
1 = verification failed (missing or md5-mismatched file named on stdout).
2 = usage / setup error (missing packet files, CLI missing, tracker error).

Usage:
  python3 mirror_packet.py --packet <local packet dir>
      --company <Company> --role-folder <YYYY-MM-DD_Role-Slug>
      [--drive-root <job_resumes folder id>] [--jobs 4]
      [--tracker-row '{"date_applied":"2026-12-08","company":"...","role":"...",
                      "req_id":"...","platform":"...","location":"...",
                      "status":"Submitted","confirmation":"...",
                      "packet_path":"...","drive_folder":"<filled in>",
                      "notes":"..."}']
      [--verify-only] [--timeout 120]

Defaults: --drive-root is the Drive job_resumes root, --tracker-file-id the
tracker at its root. The --tracker-row drive_folder value is filled in
automatically from the resolved role folder; pass "" or omit it.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import time

DRIVE_ROOT_DEFAULT = "1pgw_ekYBuUgLQSDjp1e2lioHkTly26KR"
TRACKER_FILE_DEFAULT = "1X88dZsldYWE5_wEzGsP6kCV7WY0v3REm"
FOLDER_MIME = "application/vnd.google-apps.folder"

# Packet files, in mirror order. The resume PDF/DOCX are found by glob
# (*_Resume.pdf / *_Resume.docx) so no personal name is hard-coded here.
FIXED_FILES = ["JD.md", "APPLICATION_FORM.md", "ats_score.json", "top10.json"]
REQUIRED_FILES = ["JD.md"]  # plus the resume PDF and DOCX, both required


class MirrorError(Exception):
    """A Drive call failed; the step must fail loudly, never silently."""


def fail(code, message):
    print("FAIL: " + message)
    sys.exit(code)


def cli(args, timeout=120):
    """Run one hatch_gws_cli command, return parsed JSON stdout."""
    try:
        proc = subprocess.run(
            ["hatch_gws_cli"] + args,
            capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise MirrorError("hatch_gws_cli is not on PATH; Drive mirror cannot run.")
    except subprocess.TimeoutExpired:
        raise MirrorError("hatch_gws_cli timed out: " + " ".join(args))
    if proc.returncode != 0:
        raise MirrorError("hatch_gws_cli failed: " + " ".join(args) + "\n"
                          + (proc.stderr or proc.stdout).strip())
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise MirrorError("hatch_gws_cli returned non-JSON output: "
                          + proc.stdout[:500])


def find_by_name(parent_id, name, folders_only=False, timeout=120):
    """Find children of a folder by EXACT name via a Drive search query.

    This must be a name query, not a list-all-children filter: the CLI
    strips nextPageToken from list responses, so a plain list is capped at
    one page (100 entries) and anything past the cut is invisible. The
    job_resumes root holds far more than 100 company folders, and the old
    list-and-filter resolver created a duplicate Tesla folder because the
    original sat past the page cut. An exact-name query returns at most a
    couple of entries, so the page cap never bites. More than one match
    means duplicate folders exist and is a loud failure, not a guess.
    """
    query = ("name = '%s' and '%s' in parents and trashed = false"
             % (name.replace("'", "\\'"), parent_id))
    if folders_only:
        query += " and mimeType = '%s'" % FOLDER_MIME
    out = cli(["drive", "files", "list", "--params", json.dumps({
        "q": query,
        "fields": "files(id,name,md5Checksum,size,mimeType)",
        "pageSize": 100,
    })], timeout=timeout)
    entries = out.get("files", [])
    if len(entries) >= 100:
        raise MirrorError(
            "Drive listing for %s returned 100 entries (page cap); "
            "refusing to act on a possibly truncated listing." % parent_id)
    return entries


def list_children(parent_id, folders_only=False, timeout=120):
    """List the children of a folder (single page).

    Only safe for small folders: the CLI strips nextPageToken, so this
    returns at most 100 entries. Role folders hold a handful of packet
    files, so that is fine here; company-folder resolution must use
    find_by_name instead. Callers that see exactly 100 entries must treat
    the listing as possibly truncated.
    """
    query = "'%s' in parents and trashed = false" % parent_id
    if folders_only:
        query += " and mimeType = '%s'" % FOLDER_MIME
    out = cli(["drive", "files", "list", "--params", json.dumps({
        "q": query,
        "fields": "files(id,name,md5Checksum,size,mimeType)",
        "pageSize": 100,
    })], timeout=timeout)
    entries = out.get("files", [])
    if len(entries) >= 100:
        raise MirrorError(
            "Drive listing for %s returned 100 entries (page cap); "
            "refusing to act on a possibly truncated listing." % parent_id)
    return entries


def resolve_folder(parent_id, name, timeout=120):
    """Return the Drive folder id for `name` under parent, creating it if absent."""
    matches = find_by_name(parent_id, name, folders_only=True, timeout=timeout)
    if len(matches) > 1:
        fail(2, "duplicate Drive folders named %r under %s (%s); "
             "remove the duplicate by hand before mirroring."
             % (name, parent_id, ", ".join(e["id"] for e in matches)))
    if matches:
        return matches[0]["id"]
    out = cli(["drive", "files", "create", "--params",
               json.dumps({"ignoreDefaultVisibility": True}), "--json",
               json.dumps({"name": name, "mimeType": FOLDER_MIME,
                           "parents": [parent_id]})], timeout=timeout)
    return out["id"]


def md5_of(path):
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expected_files(packet_dir):
    """Return {filename: local path} for the packet, failing fast on gaps."""
    found = {}
    for name in FIXED_FILES:
        path = os.path.join(packet_dir, name)
        if os.path.isfile(path):
            found[name] = path
    pdfs = sorted(f for f in os.listdir(packet_dir)
                  if f.endswith("_Resume.pdf"))
    docxs = sorted(f for f in os.listdir(packet_dir)
                   if f.endswith("_Resume.docx"))
    for name in pdfs[:1] + docxs[:1]:
        found[name] = os.path.join(packet_dir, name)
    missing = [n for n in REQUIRED_FILES if n not in found]
    if not pdfs:
        missing.append("*_Resume.pdf")
    if not docxs:
        missing.append("*_Resume.docx")
    if missing:
        fail(2, "packet %s is missing required file(s): %s"
             % (packet_dir, ", ".join(missing)))
    return found


def upload_one(task):
    """Upload one file (create or update in place). Returns (name, seconds, action)."""
    name, path, existing_id, parent_id, timeout = task
    start = time.monotonic()
    if existing_id:
        cli(["drive", "files", "update", "--params",
             json.dumps({"fileId": existing_id}), "--upload", path],
            timeout=timeout)
        action = "updated"
    else:
        cli(["drive", "files", "create", "--params",
             json.dumps({"ignoreDefaultVisibility": True}), "--json",
             json.dumps({"name": name, "parents": [parent_id]}),
             "--upload", path], timeout=timeout)
        action = "created"
    return name, time.monotonic() - start, action


def upload_with_retry(task, timeout):
    try:
        return upload_one(task)
    except MirrorError:
        # One retry on a failed upload before giving up.
        return upload_one(task)


def verify(folder_id, expected, timeout=120):
    """Read the Drive folder back; return a list of problem strings (empty = pass)."""
    remote = {e["name"]: e for e in list_children(folder_id, timeout=timeout)}
    problems = []
    for name, path in sorted(expected.items()):
        entry = remote.get(name)
        if entry is None:
            problems.append("%s — missing from Drive folder" % name)
        elif entry.get("md5Checksum") and entry["md5Checksum"] != md5_of(path):
            problems.append("%s — md5 mismatch (local %s, Drive %s)"
                            % (name, md5_of(path), entry["md5Checksum"]))
    return problems


def insert_tracker_row(tracker_file_id, row, timeout=120):
    """Insert one row at row 2 of the tracker (dup-checked, race-guarded)."""
    from datetime import datetime

    import openpyxl

    work = "/tmp/mirror_tracker_work.xlsx"
    # Keep openpyxl temp files off the 512M /tmp tmpfs when possible.
    tmpdir = os.environ.get("TMPDIR") or "/home/hatch/workspace/tmp"
    if os.path.isdir(tmpdir):
        work = os.path.join(tmpdir, "mirror_tracker_work.xlsx")

    def modified_time():
        out = cli(["drive", "files", "get", "--params", json.dumps(
            {"fileId": tracker_file_id, "fields": "modifiedTime"})],
            timeout=timeout)
        return out["modifiedTime"]

    def do_insert():
        cli(["drive", "files", "get", "--params", json.dumps(
            {"fileId": tracker_file_id, "alt": "media"}),
            "--output", work], timeout=timeout)
        book = openpyxl.load_workbook(work)
        sheet = book["Applications"]
        for r in range(2, sheet.max_row + 1):
            company = str(sheet.cell(r, 2).value or "").strip().lower()
            req = str(sheet.cell(r, 4).value or "").strip()
            if company == row["company"].strip().lower() \
                    and req == row["req_id"].strip():
                return "duplicate"
        sample = sheet.cell(2, 1).value
        date_val = (datetime.strptime(row["date_applied"], "%Y-%m-%d")
                    if isinstance(sample, datetime) else row["date_applied"])
        values = [date_val, row["company"], row["role"], row["req_id"],
                  row.get("platform", ""), row.get("location", ""),
                  row.get("status", "Submitted"), row.get("confirmation", ""),
                  row.get("packet_path", ""), row.get("drive_folder", ""),
                  row.get("notes", "")]
        sheet.insert_rows(2)
        for col, value in enumerate(values, start=1):
            sheet.cell(2, col).value = value
        book.save(work)
        return "inserted"

    before = modified_time()
    result = do_insert()
    if result == "duplicate":
        print("tracker: duplicate row already exists, no row added.")
        return
    after = modified_time()
    if after != before:
        print("tracker: changed during edit, re-downloading and retrying once.")
        result = do_insert()
        if result == "duplicate":
            print("tracker: duplicate row appeared in fresh copy, no row added.")
            return
    cli(["drive", "files", "update", "--params",
         json.dumps({"fileId": tracker_file_id}), "--upload", work],
        timeout=timeout)
    print("tracker: row inserted at row 2 for %s %s (%s)."
          % (row["company"], row["role"], row["req_id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", required=True,
                        help="local packet directory")
    parser.add_argument("--company", required=True)
    parser.add_argument("--role-folder", required=True,
                        help="role folder name, e.g. 2026-12-07_Role-Slug")
    parser.add_argument("--drive-root", default=DRIVE_ROOT_DEFAULT)
    parser.add_argument("--tracker-file-id", default=TRACKER_FILE_DEFAULT)
    parser.add_argument("--tracker-row", default=None,
                        help="JSON object for one tracker row (same step)")
    parser.add_argument("--jobs", type=int, default=4,
                        help="parallel uploads (default 4)")
    parser.add_argument("--verify-only", action="store_true",
                        help="only verify the Drive folder, upload nothing")
    parser.add_argument("--timeout", type=int, default=120,
                        help="seconds per Drive call (default 120)")
    opts = parser.parse_args()

    if not os.path.isdir(opts.packet):
        fail(2, "packet directory not found: %s" % opts.packet)
    expected = expected_files(opts.packet)
    started = time.monotonic()

    if opts.verify_only:
        # Read-only: never create folders while verifying.
        company = find_by_name(opts.drive_root, opts.company,
                               folders_only=True, timeout=opts.timeout)
        if not company:
            fail(1, "company folder %r not found under Drive root."
                 % opts.company)
        role = find_by_name(company[0]["id"], opts.role_folder,
                            folders_only=True, timeout=opts.timeout)
        if not role:
            fail(1, "role folder %r not found under %s."
                 % (opts.role_folder, opts.company))
        role_id = role[0]["id"]
    else:
        company_id = resolve_folder(opts.drive_root, opts.company,
                                    timeout=opts.timeout)
        role_id = resolve_folder(company_id, opts.role_folder,
                                 timeout=opts.timeout)
    print("Drive folder: %s/%s (id %s)" % (opts.company, opts.role_folder, role_id))

    if opts.verify_only:
        problems = verify(role_id, expected, timeout=opts.timeout)
        if problems:
            for problem in problems:
                print("FAIL: " + problem)
            sys.exit(1)
        print("verified: %d/%d files present with matching md5 (%.1fs)."
              % (len(expected), len(expected), time.monotonic() - started))
        return

    remote = {e["name"]: e["id"]
              for e in list_children(role_id, timeout=opts.timeout)}
    tasks = [(name, path, remote.get(name), role_id, opts.timeout)
             for name, path in sorted(expected.items())]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        for name, seconds, action in pool.map(
                lambda t: upload_with_retry(t, opts.timeout), tasks):
            results.append((name, seconds, action))
            print("  %s %s (%.1fs)" % (action, name, seconds))

    problems = verify(role_id, expected, timeout=opts.timeout)
    if problems:
        for problem in problems:
            print("FAIL: " + problem)
        sys.exit(1)
    print("mirrored + verified: %d/%d files, md5 match, %.1fs total."
          % (len(expected), len(expected), time.monotonic() - started))

    if opts.tracker_row:
        try:
            row = json.loads(opts.tracker_row)
        except json.JSONDecodeError:
            fail(2, "--tracker-row is not valid JSON.")
        for key in ("date_applied", "company", "role", "req_id"):
            if not row.get(key):
                fail(2, "--tracker-row is missing required key: %s" % key)
        row.setdefault("drive_folder", role_id)
        row.setdefault("packet_path", "job_resumes/%s/%s/"
                      % (opts.company, opts.role_folder))
        insert_tracker_row(opts.tracker_file_id, row, timeout=opts.timeout)
        print("done: mirror verified + tracker row in the same step (%.1fs)."
              % (time.monotonic() - started))


if __name__ == "__main__":
    try:
        main()
    except MirrorError as err:
        fail(2, str(err))
