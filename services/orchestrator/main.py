import json
import sys
from pathlib import Path

import redis

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from redteam.jobs import execute_run
from redteam.settings import get_settings


def main() -> None:
    settings = get_settings()
    client = redis.Redis.from_url(settings.redis_url)
    while True:
        item = client.brpop("redteam:jobs", timeout=5)
        if not item:
            continue
        job = json.loads(item[1])
        execute_run(job["run_id"], url_override=job.get("url"))


if __name__ == "__main__":
    main()
