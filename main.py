"""Mini Redis 실행 파일 — ``python3 main.py`` (Windows 는 ``python main.py``)."""

import sys

from mini_redis.cli import main

if __name__ == "__main__":
    sys.exit(main())
