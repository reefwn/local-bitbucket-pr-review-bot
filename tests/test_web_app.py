import asyncio
import time
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from src.config import Config
from src.web.app import create_app


def _config(tmp_path):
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


def test_health(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.json() == {"status": "ok"}


def test_index_serves_form_with_url_input_and_submit(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "pr_urls_bulk" in resp.text
    assert "drop-zone" in resp.text
    assert "Queue reviews" in resp.text
    assert "<button" in resp.text
    assert "data-action=\"retry-review\"" in resp.text
    assert "data-action=\"retry-queue\"" in resp.text
    assert "data-action=\"delete-queue\"" in resp.text


def test_index_serves_admin_settings_view(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.get("/")
    assert "admin-config-view" in resp.text
    assert "config-tab-login" in resp.text
    assert "config-tab-order" in resp.text
    assert 'aria-label="Settings"' in resp.text


def test_provider_config_returns_default_and_persists_update(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    assert client.get("/config/providers").json() == {"providers": ["claude", "codex", "cursor", "kiro"]}

    updated = client.put("/config/providers", json={"providers": ["codex", "kiro", "cursor", "claude"]})
    assert updated.status_code == 200
    assert updated.json() == {"providers": ["codex", "kiro", "cursor", "claude"]}
    assert client.get("/config/providers").json() == {"providers": ["codex", "kiro", "cursor", "claude"]}


def test_provider_config_rejects_incomplete_order(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.put("/config/providers", json={"providers": ["claude", "codex"]})
    assert resp.status_code == 422


def test_reviews_empty_before_any_review(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.get("/reviews")
    assert resp.status_code == 200
    body = resp.json()
    assert body["reviews"] == []
    assert body["total"] == 0
    assert body["page"] == 1
    assert body["total_pages"] == 1


def test_reviews_lists_reviewed_prs_after_a_successful_review(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.return_value = "approved"

    async def fake_get(path, params=None):
        if path.endswith("/comments"):
            return {"values": []}
        return {"source": {"commit": {"hash": "hash-a"}}}

    fake_client.get.side_effect = fake_get
    app = create_app(config, client=fake_client)

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.return_value = {"result": "ok"}
        client = TestClient(app)
        client.post("/review", json={"pr_url": "https://bitbucket.org/my-ws/my-repo/pull-requests/5"})
        resp = client.get("/reviews")

    assert resp.status_code == 200
    body = resp.json()
    reviews = body["reviews"]
    assert len(reviews) == 1
    assert reviews[0]["repo_slug"] == "my-repo"
    assert reviews[0]["pr_id"] == 5
    assert reviews[0]["pr_url"] == "https://bitbucket.org/my-ws/my-repo/pull-requests/5"
    assert reviews[0]["outcome"] == "approved"
    assert body["total"] == 1


def test_reviews_paginates_at_ten_per_page_by_default(tmp_path):
    config = _config(tmp_path)
    from src.db import init_db, mark_reviewed

    init_db(config.db_path)
    for i in range(25):
        mark_reviewed(config.db_path, "my-repo", i, f"2026-09-04T{i:02d}:00:00+00:00", f"hash-{i}")

    app = create_app(config, client=AsyncMock())
    client = TestClient(app)

    page_1 = client.get("/reviews").json()
    assert len(page_1["reviews"]) == 10
    assert page_1["page"] == 1
    assert page_1["total"] == 25
    assert page_1["total_pages"] == 3
    assert page_1["reviews"][0]["pr_id"] == 24

    page_3 = client.get("/reviews?page=3").json()
    assert len(page_3["reviews"]) == 5
    assert page_3["page"] == 3

    page_4 = client.get("/reviews?page=4").json()
    assert page_4["reviews"] == []


def test_review_rejects_malformed_url(tmp_path):
    app = create_app(_config(tmp_path), client=AsyncMock())
    client = TestClient(app)
    resp = client.post("/review", json={"pr_url": "not-a-url"})
    assert resp.status_code == 400


def test_review_success_marks_reviewed(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.return_value = "approved"

    async def fake_get(path, params=None):
        if path.endswith("/comments"):
            return {"values": []}
        return {"source": {"commit": {"hash": "hash-a"}}}

    fake_client.get.side_effect = fake_get
    app = create_app(config, client=fake_client)

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.return_value = {"result": "ok"}
        client = TestClient(app)
        resp = client.post(
            "/review",
            json={"pr_url": "https://bitbucket.org/my-ws/my-repo/pull-requests/5"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["repo_slug"] == "my-repo"
    assert body["pr_id"] == 5
    assert body["outcome"] == "approved"
    mock_run_review.assert_called_once()

    from src.db import is_reviewed
    assert is_reviewed(config.db_path, "my-repo", 5, "hash-a") is True


def test_review_records_changes_requested_outcome(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.return_value = "changes_requested"

    async def fake_get(path, params=None):
        if path.endswith("/comments"):
            return {"values": []}
        return {"source": {"commit": {"hash": "hash-a"}}}

    fake_client.get.side_effect = fake_get
    app = create_app(config, client=fake_client)

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.return_value = {"result": "ok"}
        client = TestClient(app)
        resp = client.post(
            "/review",
            json={"pr_url": "https://bitbucket.org/my-ws/my-repo/pull-requests/5"},
        )

    assert resp.status_code == 200
    assert resp.json()["outcome"] == "changes_requested"

    from src.db import list_recent_reviews
    reviews = list_recent_reviews(config.db_path)
    assert reviews[0]["outcome"] == "changes_requested"


def test_review_records_unknown_outcome_when_lookup_fails(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.side_effect = Exception("bitbucket api down")

    async def fake_get(path, params=None):
        if path.endswith("/comments"):
            return {"values": []}
        return {"source": {"commit": {"hash": "hash-a"}}}

    fake_client.get.side_effect = fake_get
    app = create_app(config, client=fake_client)

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.return_value = {"result": "ok"}
        client = TestClient(app)
        resp = client.post(
            "/review",
            json={"pr_url": "https://bitbucket.org/my-ws/my-repo/pull-requests/5"},
        )

    # The review itself still succeeds; outcome just falls back to 'unknown'.
    assert resp.status_code == 200
    assert resp.json()["outcome"] == "unknown"


def _fake_pr_get(path, params=None):
    if path.endswith("/comments"):
        return {"values": []}
    return {"source": {"commit": {"hash": "hash-a"}}}


def test_enqueue_reviews_processes_queue_sequentially(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.return_value = "approved"
    fake_client.get.side_effect = _fake_pr_get
    app = create_app(config, client=fake_client)

    urls = [
        "https://bitbucket.org/my-ws/repo-a/pull-requests/1",
        "https://bitbucket.org/my-ws/repo-b/pull-requests/2",
    ]

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.return_value = {"result": "ok"}
        with TestClient(app) as client:
            resp = client.post("/reviews/queue", json={"pr_urls": urls})
            assert resp.status_code == 200
            body = resp.json()
            assert len(body["enqueued"]) == 2

            for _ in range(100):
                queue = client.get("/reviews/queue").json()["items"]
                if queue and all(i["status"] in ("completed", "failed") for i in queue):
                    break
                time.sleep(0.05)

            queue = client.get("/reviews/queue").json()["items"]
            assert len(queue) == 2
            assert all(i["status"] == "completed" for i in queue)
            assert mock_run_review.call_count == 2


def test_queue_retry_and_delete_failed_item(tmp_path):
    config = _config(tmp_path)
    app = create_app(config, client=AsyncMock())
    item_id = "fail-abc"
    with TestClient(app) as client:
        app.state.review_queue._items.append(_failed_item_for_web(item_id))

        assert client.post("/reviews/queue/nope/retry").status_code == 404

        retry = client.post(f"/reviews/queue/{item_id}/retry")
        assert retry.status_code == 200
        assert retry.json()["item"]["status"] == "pending"

        app.state.review_queue._items[0].status = "failed"
        delete = client.delete(f"/reviews/queue/{item_id}")
        assert delete.status_code == 200
        assert delete.json() == {"deleted": True}
        assert client.get("/reviews/queue").json()["items"] == []


def _failed_item_for_web(item_id: str):
    from src.web.review_queue import QueueItem

    return QueueItem(
        id=item_id,
        pr_url="https://bitbucket.org/my-ws/my-repo/pull-requests/5",
        repo_slug="my-repo",
        pr_id=5,
        status="failed",
        error="still broken",
        enqueued_at="2026-09-04T00:00:00+00:00",
        finished_at="2026-09-04T00:00:00+00:00",
    )


def test_enqueue_rejects_duplicate_active_items(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()
    fake_client.get_review_outcome.return_value = "approved"
    fake_client.get.side_effect = _fake_pr_get
    app = create_app(config, client=fake_client)
    url = "https://bitbucket.org/my-ws/my-repo/pull-requests/5"

    async def hang_review(*_args, **_kwargs):
        await asyncio.Event().wait()

    with patch("src.web.review_service.execute_review", side_effect=hang_review):
        with TestClient(app) as client:
            first = client.post("/reviews/queue", json={"pr_urls": [url]})
            second = client.post("/reviews/queue", json={"pr_urls": [url]})
            assert first.status_code == 200
            assert second.status_code == 200
            assert len(second.json()["enqueued"]) == 0
            assert second.json()["rejected"][0]["error"] == "Already queued or in progress."


def test_review_returns_json_error_when_run_review_fails(tmp_path):
    config = _config(tmp_path)
    fake_client = AsyncMock()

    async def fake_get(path, params=None):
        if path.endswith("/comments"):
            return {"values": []}
        return {"source": {"commit": {"hash": "hash-a"}}}

    fake_client.get.side_effect = fake_get
    app = create_app(config, client=fake_client)

    with patch("src.web.review_service.run_review") as mock_run_review:
        mock_run_review.side_effect = Exception("claude blew up")
        client = TestClient(app)
        resp = client.post(
            "/review",
            json={"pr_url": "https://bitbucket.org/my-ws/my-repo/pull-requests/5"},
        )

    assert resp.status_code == 502
    body = resp.json()
    assert "claude blew up" in body["detail"]
