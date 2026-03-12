from __future__ import annotations

import argparse
import logging

from app.config import load_config
from app.service import ReferencePushService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="arXiv reference push service")
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path of YAML config file",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )
    config = load_config(args.config)
    service = ReferencePushService(config)

    if args.once:
        service.run_once()
    else:
        service.run_forever()


if __name__ == "__main__":
    main()

