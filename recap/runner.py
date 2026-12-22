"""Run sources in parallel and isolate their failures."""
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor


def run(source: Callable) -> dict:
    # One broken source must not kill the recap: report it so the message can say so.
    try:
        return {"ok": True, "data": source()}
    except Exception as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"}


def run_all(sources: dict[str, Callable], workers: int = 5) -> dict:
    with ThreadPoolExecutor(workers) as pool:
        return dict(zip(sources, pool.map(run, sources.values())))
