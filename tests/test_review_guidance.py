from pathlib import Path

from src.review_guidance import discover_review_guidance_paths, load_review_guidance
from src.review_runner import build_prompt, run_review
from unittest.mock import MagicMock, patch


def test_discover_review_guidance_paths_finds_all_markdown(tmp_path: Path):
    (tmp_path / "review-guidance").mkdir()
    (tmp_path / "review-guidance" / "a.md").write_text("a", encoding="utf-8")
    nested = tmp_path / "review-guidance" / "nested"
    nested.mkdir()
    (nested / "b.md").write_text("b", encoding="utf-8")

    paths = discover_review_guidance_paths(str(tmp_path))

    assert paths == ["review-guidance/a.md", "review-guidance/nested/b.md"]


def test_load_review_guidance_auto_discovers_when_paths_none(tmp_path: Path):
    (tmp_path / "review-guidance").mkdir()
    (tmp_path / "review-guidance" / "one.md").write_text("One", encoding="utf-8")
    (tmp_path / "review-guidance" / "two.md").write_text("Two", encoding="utf-8")

    text = load_review_guidance(str(tmp_path), None, max_chars=0)

    assert "One" in text and "Two" in text


def test_load_review_guidance_concatenates_files(tmp_path: Path):
    (tmp_path / "AGENTS.md").write_text("# Agents\n\nRule A", encoding="utf-8")
    (tmp_path / "review-guidance").mkdir()
    (tmp_path / "review-guidance" / "rules.md").write_text("Rule B", encoding="utf-8")

    text = load_review_guidance(str(tmp_path), ["AGENTS.md", "review-guidance/rules.md"], 0)

    assert "### AGENTS.md" in text
    assert "Rule A" in text
    assert "### review-guidance/rules.md" in text
    assert "Rule B" in text


def test_load_review_guidance_skips_missing_and_traversal(tmp_path: Path):
    (tmp_path / "AGENTS.md").write_text("ok", encoding="utf-8")

    text = load_review_guidance(str(tmp_path), ["AGENTS.md", "missing.md", "../etc/passwd"], 0)

    assert "ok" in text
    assert "missing" not in text
    assert "passwd" not in text


def test_load_review_guidance_truncates_when_over_limit(tmp_path: Path):
    (tmp_path / "big.md").write_text("x" * 100, encoding="utf-8")

    text = load_review_guidance(str(tmp_path), ["big.md"], max_chars=50)

    assert "truncated" in text
    assert len(text) < 100


def test_build_prompt_includes_review_guidance():
    prompt = build_prompt("repo", 1, "", "Always require unit tests")
    assert "Always require unit tests" in prompt
    assert "review guidance" in prompt.lower()


def test_build_prompt_omits_guidance_block_when_empty():
    prompt = build_prompt("repo", 1, "", "")
    assert "Follow the bot's review guidance" not in prompt


def test_run_review_passes_guidance_into_prompt(tmp_path):
    config_path = str(tmp_path / "mcp.json")
    with patch("src.review_runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout='{"result": "ok"}', stderr="", returncode=0, args=[])
        run_review("my-repo", 42, "", config_path, review_guidance="Team rule Z")
        prompt = mock_run.call_args[0][0][2]  # claude -p <prompt>
        assert "Team rule Z" in prompt