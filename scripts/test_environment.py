"""Capture the environment used for a test run."""

from datetime import datetime, timezone
import argparse
import importlib.metadata
import json
import platform
import sys


DEFAULT_DISTRIBUTIONS = (
    "jsonschema",
    "pypdf",
    "openpyxl",
    "python-docx",
    "python-pptx",
    "reportlab",
)


def collect_test_environment(distributions=DEFAULT_DISTRIBUTIONS):
    dependencies = {}

    for name in distributions:
        try:
            dependencies[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            dependencies[name] = None

    return {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "operating_system": platform.system(),
        "machine": platform.machine(),
        "dependencies": dependencies,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Print the current ActionLens test environment as JSON."
    )
    parser.parse_args()
    print(json.dumps(collect_test_environment(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
