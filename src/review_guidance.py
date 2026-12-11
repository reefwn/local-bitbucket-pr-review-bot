"""Load bot-wide markdown guidance injected into review prompts."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _safe_resolve(root: Path, relative_path: str) -> Path | None:
    """Resolve a path under ``root``, rejecting traversal outside the root."""
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        logger.warning("Skipping review guidance path outside root: %s", relative_path)
        return None
    return candidate


_DEFAULT_GUIDANCE_DIR = "review-guidance"


def discover_review_guidance_paths(root: str, subdirectory: str = _DEFAULT_GUIDANCE_DIR) -> list[str]:
    """Return sorted repo-relative paths for every ``.md`` file under ``subdirectory``."""
    base = Path(root).resolve()
    guide_dir = _safe_resolve(base, subdirectory)
    if guide_dir is None or not guide_dir.is_dir():
        return []
    return sorted(
        path.relative_to(base).as_posix()
        for path in guide_dir.rglob("*.md")
        if path.is_file()
    )


def _resolved_paths(root: str, relative_paths: list[str] | None) -> list[str]:
    if relative_paths is not None:
        return relative_paths
    return discover_review_guidance_paths(root)


def load_review_guidance(
    root: str,
    relative_paths: list[str] | None,
    max_chars: int,
) -> str:
    """Read and concatenate configured markdown files for the review prompt.

    When ``relative_paths`` is ``None``, every ``.md`` file under ``review-guidance/``
    is loaded (sorted by path). Missing explicit paths are skipped. Content is
    truncated to ``max_chars`` when positive.
    """
    paths = _resolved_paths(root, relative_paths)
    if not paths:
        return ""

    base = Path(root).resolve()
    sections: list[str] = []
    total = 0

    for relative_path in paths:
        file_path = _safe_resolve(base, relative_path)
        if file_path is None or not file_path.is_file():
            if file_path is not None:
                logger.debug("Review guidance file not found: %s", file_path)
            continue
        text = file_path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        header = f"### {relative_path}\n\n"
        block = header + text
        if max_chars > 0 and total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining <= len(header):
                sections.append(
                    f"### {relative_path}\n\n(truncated — review guidance size limit reached)"
                )
                break
            sections.append(block[:remaining] + "\n\n(truncated)")
            break
        sections.append(block)
        total += len(block)

    return "\n\n".join(sections)