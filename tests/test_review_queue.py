import pytest

from src.config import Config
from src.web.review_queue import QueueItem, ReviewQueue


def _config(tmp_path) -> Config:
    return Config(
        bitbucket_email="me@example.com",
        bitbucket_api_token="tok",
        bitbucket_workspace="my-ws",
        project_keys=[],
        poll_interval_minutes=10,
        mcp_url="http://mcp:7390/mcp",
        mcp_config_path=str(tmp_path / "mcp-config.json"),
        kiro_mcp_config_path=str(tmp_path / "pr-reviewer.json"),
        cursor_mcp_config_path=str(tmp_path / "workspace" / ".cursor" / "mcp.json"),
        cursor_workspace=str(tmp_path / "workspace"),
        db_path=str(tmp_path / "reviewed.db"),
    )


def _failed_item() -> QueueItem:
    return QueueItem(
        id="fail-1",
        pr_url="https://bitbucket.org/my-ws/my-repo/pull-requests/5",
        repo_slug="my-repo",
        pr_id=5,
        status="failed",
        error="boom",
        finished_at="2026-09-04T00:00:00+00:00",
    )


@pytest.mark.asyncio
async def test_retry_failed_resets_item_to_pending(tmp_path):
    queue = ReviewQueue(config=_config(tmp_path), client=object(), _items=[_failed_item()])
    item = await queue.retry_failed("fail-1")
    assert item is not None
    assert item.status == "pending"
    assert item.error is None
    assert item.finished_at is None


@pytest.mark.asyncio
async def test_retry_failed_returns_none_for_completed_item(tmp_path):
    completed = _failed_item()
    completed.status = "completed"
    completed.outcome = "approved"
    queue = ReviewQueue(config=_config(tmp_path), client=object(), _items=[completed])
    assert await queue.retry_failed("fail-1") is None


@pytest.mark.asyncio
async def test_delete_failed_removes_item(tmp_path):
    queue = ReviewQueue(config=_config(tmp_path), client=object(), _items=[_failed_item()])
    assert await queue.delete_failed("fail-1") is True
    assert queue.list_items() == []


@pytest.mark.asyncio
async def test_delete_failed_rejects_non_failed_item(tmp_path):
    pending = _failed_item()
    pending.status = "pending"
    pending.error = None
    queue = ReviewQueue(config=_config(tmp_path), client=object(), _items=[pending])
    assert await queue.delete_failed("fail-1") is False
    assert len(queue.list_items()) == 1