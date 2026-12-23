"""Summarize sanitized LiteLLM router drift findings."""

from __future__ import annotations

DOCUMENTATION = r"""
---
name: drift_notification_summary
short_description: Summarize sanitized router drift findings
version_added: "0.2.0"
author: JacobPEvans (@JacobPEvans)
description:
  - Turns the messages of the router's drift comparison into one notification text with counts and a fingerprint.
options:
  _input:
    description: Sanitized drift messages.
    type: list
    elements: str
    required: true
  detail_ref:
    description: Where the full list of findings can be read.
    type: str
    default: ""
"""

EXAMPLES = r"""
- name: Summarize drift findings
  ansible.builtin.set_fact:
    drift_summary: "{{ messages | jacobpevans.llm_router.drift_notification_summary('/var/lib/drift.json') }}"
"""

RETURN = r"""
_value:
  description: Notification text, fingerprint, total, counts by kind and the findings.
  type: dict
"""

import hashlib
import re


_KNOWN_FLAGS = ("metadata_tags", "object_permission", "router_settings")
_COUNT_KEYS = (*_KNOWN_FLAGS, "untracked", "other")


def _display_value(value):
    """Keep user-controlled display values on one physical summary line."""
    return str(value).replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")


def _flags_from_item(item):
    """Return known comma-separated flags from the item's flags section."""
    marker = re.search(r"\bflags\b", item, re.IGNORECASE)
    if marker is None:
        return set()

    tail = item[marker.end() :]
    return {
        flag
        for flag in _KNOWN_FLAGS
        if re.search(rf"(?<!\w){re.escape(flag)}(?!\w)", tail)
    }


def drift_notification_summary(findings, detail_ref=""):
    """Return a bounded summary, stable fingerprint, and category counts.

    Findings are canonicalized by their source file and item identity before
    counting or hashing, so repeated observations cannot inflate notifications.
    Item text is used only for classification and the fingerprint; it is never
    copied into the summary sent to the notification channel.
    """
    if not isinstance(findings, list):
        raise ValueError("drift_notification_summary expects a list")

    pairs = {
        (str(finding["git_file"]), str(finding["item"])) for finding in findings
    }
    canonical = sorted(f"{git_file}\t{item}" for git_file, item in pairs)
    fingerprint = hashlib.sha256("\n".join(canonical).encode("utf-8")).hexdigest()
    items = [f"{git_file}: {item}" for git_file, item in sorted(pairs)]

    if not pairs:
        return {
            "text": "",
            "fingerprint": fingerprint,
            "total": 0,
            "counts": {},
            "items": [],
        }

    counts = {key: 0 for key in _COUNT_KEYS}
    for finding_pair in pairs:
        item = finding_pair[1]
        flags = _flags_from_item(item)
        for flag in flags:
            counts[flag] += 1

        is_untracked = re.search(r"(?<!\w)untracked(?!\w)", item, re.IGNORECASE)
        if is_untracked:
            counts["untracked"] += 1
        if not flags and not is_untracked:
            counts["other"] += 1

    source_files = ", ".join(
        _display_value(source_file) for source_file in sorted({pair[0] for pair in pairs})
    )
    lines = [f"LiteLLM router drift: total={len(pairs)} sources={source_files}"]
    lines.extend(f"{flag}: {counts[flag]}" for flag in _KNOWN_FLAGS)
    lines.append(f"untracked: {counts['untracked']}")
    lines.append(f"other: {counts['other']}")
    if detail_ref:
        lines.append(f"Full list: {_display_value(detail_ref)}")

    return {
        "text": "\n".join(lines),
        "fingerprint": fingerprint,
        "total": len(pairs),
        "counts": counts,
        "items": items,
    }


class FilterModule:
    def filters(self):
        return {"drift_notification_summary": drift_notification_summary}
