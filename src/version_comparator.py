import re
import difflib
from typing import List, Dict, Any, Tuple


class VersionComparator:
    """
    Compares clause-level chunks between two versions of a regulation document.
    Detects:
      - unchanged (including renumbered clauses with near-identical text)
      - modified  (same clause ID or high text similarity with textual differences)
      - added     (present only in the newer version)
      - removed   (present only in the older version)
    """

    UNCHANGED_THRESHOLD = 0.95
    MODIFIED_SIMILARITY_THRESHOLD = 0.60

    @staticmethod
    def _normalize_text(text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").strip().lower())

    @staticmethod
    def _text_similarity(a: str, b: str) -> float:
        na = VersionComparator._normalize_text(a)
        nb = VersionComparator._normalize_text(b)
        if not na and not nb:
            return 1.0
        if not na or not nb:
            return 0.0
        return difflib.SequenceMatcher(None, na, nb).ratio()

    @staticmethod
    def _clause_key(chunk: Dict[str, Any]) -> str:
        clause = (chunk.get("clause") or "General Clause").strip()
        if clause.lower() == "general clause":
            return ""
        return clause.lower()

    @staticmethod
    def _build_diff(old_text: str, new_text: str) -> str:
        diff_lines = list(
            difflib.unified_diff(
                (old_text or "").splitlines(),
                (new_text or "").splitlines(),
                fromfile="Previous Version",
                tofile="Newer Version",
                lineterm=""
            )
        )
        return "\n".join(diff_lines)

    @classmethod
    def compare(
        cls,
        old_chunks: List[Dict[str, Any]],
        new_chunks: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Compares old_chunks against new_chunks and returns grouped results plus summary counts.
        """
        added: List[Dict[str, Any]] = []
        removed: List[Dict[str, Any]] = []
        modified: List[Dict[str, Any]] = []
        unchanged: List[Dict[str, Any]] = []

        matched_old = set()
        matched_new = set()

        # Pass 1: Match by explicit non-generic clause identifier
        old_by_clause: Dict[str, List[int]] = {}
        for i, c in enumerate(old_chunks):
            key = cls._clause_key(c)
            if key:
                old_by_clause.setdefault(key, []).append(i)

        for j, nc in enumerate(new_chunks):
            key = cls._clause_key(nc)
            if not key or key not in old_by_clause:
                continue
            candidates = [i for i in old_by_clause[key] if i not in matched_old]
            if not candidates:
                continue
            # Pick best text match among same-clause-ID candidates
            best_i = max(candidates, key=lambda i: cls._text_similarity(old_chunks[i].get("text", ""), nc.get("text", "")))
            oc = old_chunks[best_i]
            sim = cls._text_similarity(oc.get("text", ""), nc.get("text", ""))
            matched_old.add(best_i)
            matched_new.add(j)

            entry = {
                "old_clause": oc.get("clause", "General Clause"),
                "new_clause": nc.get("clause", "General Clause"),
                "old_page": oc.get("page_number", "N/A"),
                "new_page": nc.get("page_number", "N/A"),
                "old_version": oc.get("version", "N/A"),
                "new_version": nc.get("version", "N/A"),
                "old_doc": oc.get("doc_name", ""),
                "new_doc": nc.get("doc_name", ""),
                "similarity": round(sim, 3),
                "renumbered": False,
                "old_text": oc.get("text", ""),
                "new_text": nc.get("text", ""),
            }
            if sim >= cls.UNCHANGED_THRESHOLD:
                unchanged.append(entry)
            else:
                entry["diff"] = cls._build_diff(oc.get("text", ""), nc.get("text", ""))
                modified.append(entry)

        # Pass 2: Match remaining chunks by text similarity to handle renumbered clauses
        unmatched_old = [i for i in range(len(old_chunks)) if i not in matched_old]
        unmatched_new = [j for j in range(len(new_chunks)) if j not in matched_new]

        scored_pairs: List[Tuple[float, int, int]] = []
        for i in unmatched_old:
            for j in unmatched_new:
                sim = cls._text_similarity(old_chunks[i].get("text", ""), new_chunks[j].get("text", ""))
                if sim >= cls.MODIFIED_SIMILARITY_THRESHOLD:
                    scored_pairs.append((sim, i, j))

        scored_pairs.sort(key=lambda x: x[0], reverse=True)
        for sim, i, j in scored_pairs:
            if i in matched_old or j in matched_new:
                continue
            matched_old.add(i)
            matched_new.add(j)
            oc = old_chunks[i]
            nc = new_chunks[j]
            renumbered = cls._clause_key(oc) != cls._clause_key(nc)
            entry = {
                "old_clause": oc.get("clause", "General Clause"),
                "new_clause": nc.get("clause", "General Clause"),
                "old_page": oc.get("page_number", "N/A"),
                "new_page": nc.get("page_number", "N/A"),
                "old_version": oc.get("version", "N/A"),
                "new_version": nc.get("version", "N/A"),
                "old_doc": oc.get("doc_name", ""),
                "new_doc": nc.get("doc_name", ""),
                "similarity": round(sim, 3),
                "renumbered": renumbered,
                "old_text": oc.get("text", ""),
                "new_text": nc.get("text", ""),
            }
            if sim >= cls.UNCHANGED_THRESHOLD:
                unchanged.append(entry)
            else:
                entry["diff"] = cls._build_diff(oc.get("text", ""), nc.get("text", ""))
                modified.append(entry)

        # Remaining unmatched chunks are truly removed / added
        for i in range(len(old_chunks)):
            if i not in matched_old:
                oc = old_chunks[i]
                removed.append({
                    "clause": oc.get("clause", "General Clause"),
                    "page": oc.get("page_number", "N/A"),
                    "version": oc.get("version", "N/A"),
                    "doc": oc.get("doc_name", ""),
                    "text": oc.get("text", ""),
                })

        for j in range(len(new_chunks)):
            if j not in matched_new:
                nc = new_chunks[j]
                added.append({
                    "clause": nc.get("clause", "General Clause"),
                    "page": nc.get("page_number", "N/A"),
                    "version": nc.get("version", "N/A"),
                    "doc": nc.get("doc_name", ""),
                    "text": nc.get("text", ""),
                })

        return {
            "summary": {
                "added": len(added),
                "removed": len(removed),
                "modified": len(modified),
                "unchanged": len(unchanged),
            },
            "added": added,
            "removed": removed,
            "modified": modified,
            "unchanged": unchanged,
        }
