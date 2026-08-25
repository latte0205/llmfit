import time

from llmfit.pulls import PullManager, valid_model_name


def wait_done(manager, job_id):
    for _ in range(100):
        job = manager.get(job_id)
        if job["status"] in ("complete", "error"):
            return job
        time.sleep(0.005)
    raise AssertionError("pull did not finish")


def test_model_name_validation_is_conservative():
    assert valid_model_name("llama3.2")
    assert valid_model_name("library/qwen2.5:7b")
    for value in ("", "two words", "http://host/x", "x?y", "x:y:z", None, "x" * 201):
        assert not valid_model_name(value)


def test_pull_job_tracks_progress_and_reuses_active_job():
    gate = []
    def stream(model):
        yield {"status": "pulling manifest"}
        while not gate:
            time.sleep(0.001)
        yield {"status": "downloading", "total": 100, "completed": 40}
        yield {"status": "success", "total": 100, "completed": 100}

    manager = PullManager(stream)
    first = manager.start("qwen:7b")
    assert manager.start("qwen:7b")["id"] == first["id"]
    gate.append(True)
    done = wait_done(manager, first["id"])
    assert done["status"] == "complete"
    assert done["percent"] == 100
    assert manager.get("missing") is None


def test_pull_errors_are_sanitized_and_terminal_jobs_are_bounded():
    def broken(model):
        raise RuntimeError("secret\ntrace detail")
        yield

    manager = PullManager(broken, max_terminal=2)
    ids = []
    results = []
    for i in range(3):
        job_id = manager.start(f"model{i}")["id"]
        ids.append(job_id)
        results.append(wait_done(manager, job_id))
    assert all(item["status"] == "error" for item in results)
    assert all("\n" not in item["error"] for item in results)
    assert sum(manager.get(job_id) is not None for job_id in ids) <= 2
