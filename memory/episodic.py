"""Episodic memory: process experience, not facts (spec Section 7).

One JSON line per research task: query type, which tools produced
cited results, which failed, fallback chains used, plan revisions,
error patterns, gaps disclosed. This is the raw material for Day 13
optimisation ("transcripts should be scheduled earlier in earnings
tasks") and for the Day 14 trace gallery.

JSON Lines on purpose: append-only, human-readable, diff-able, and a
corrupt line never destroys the whole log - it is skipped and
counted, honestly.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_EPISODIC_PATH = (
    Path(__file__).resolve().parent.parent / "chroma_db" / "episodes.jsonl")


class EpisodicLog:
    """Append-only JSONL episode log (in-memory when path is None)."""

    def __init__(self, path: str | Path | None = DEFAULT_EPISODIC_PATH,
                 in_memory: bool = False) -> None:
        self.path = None if in_memory else Path(path) \
            if path is not None else None
        self._episodes: list[dict[str, Any]] = []
        self.corrupt_lines = 0
        if self.path is not None and self.path.is_file():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    self._episodes.append(json.loads(line))
                except ValueError:
                    self.corrupt_lines += 1

    def record(self, query: str, query_type: str = "general",
               tools_used: list[str] | None = None,
               tools_failed: list[str] | None = None,
               fallbacks: list[str] | None = None,
               plan_revisions: int = 0,
               errors: list[str] | None = None,
               gaps: list[str] | None = None,
               memory_hits: int = 0,
               external_calls: int = 0,
               status: str = "completed",
               session_id: str | None = None) -> dict[str, Any]:
        episode = {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "query": query,
            "query_type": query_type,
            "tools_used": list(tools_used or []),
            "tools_failed": list(tools_failed or []),
            "fallbacks": list(fallbacks or []),
            "plan_revisions": plan_revisions,
            "errors": list(errors or []),
            "gaps": list(gaps or []),
            "memory_hits": memory_hits,
            # AB-4 (spec Section 11, corrected): hits / external calls.
            "memory_utilisation": (
                round(memory_hits / external_calls, 4)
                if external_calls else None),
            "status": status,
        }
        self._episodes.append(episode)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(episode) + "\n")
        return episode

    def episodes(self, query_type: str | None = None) -> list[dict[str, Any]]:
        if query_type is None:
            return list(self._episodes)
        return [e for e in self._episodes
                if e.get("query_type") == query_type]

    def stats(self) -> dict[str, Any]:
        """What experience says: tool reliability and recurring errors."""
        used, failed = Counter(), Counter()
        errors, fallbacks = Counter(), Counter()
        by_type: dict[str, Counter] = defaultdict(Counter)
        for episode in self._episodes:
            used.update(episode.get("tools_used", []))
            failed.update(episode.get("tools_failed", []))
            errors.update(episode.get("errors", []))
            fallbacks.update(episode.get("fallbacks", []))
            by_type[episode.get("query_type", "general")].update(
                episode.get("tools_used", []))
        reliability = {}
        for tool in sorted(set(used) | set(failed)):
            total = used[tool] + failed[tool]
            reliability[tool] = {
                "used": used[tool], "failed": failed[tool],
                "success_rate": round(used[tool] / total, 4) if total else None,
            }
        return {
            "episodes": len(self._episodes),
            "corrupt_lines_skipped": self.corrupt_lines,
            "tool_reliability": reliability,
            "recurring_errors": dict(errors.most_common()),
            "fallbacks_used": dict(fallbacks.most_common()),
            "best_tools_by_query_type": {
                qtype: [tool for tool, _ in counter.most_common(3)]
                for qtype, counter in sorted(by_type.items())},
            "plan_revisions_total": sum(
                e.get("plan_revisions", 0) for e in self._episodes),
        }
