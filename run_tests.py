#!/usr/bin/env python
"""
Test runner script for the DocEngine AI test suite.

Usage:
    python run_tests.py              # Run all tests
    python run_tests.py unit         # Run only unit tests
    python run_tests.py integration  # Run only integration tests
    python run_tests.py security     # Run only security tests
    python run_tests.py edge         # Run only edge case tests
    python run_tests.py coverage     # Run with coverage report
"""

import subprocess
import sys
import os


def run_command(cmd, description):
    """Run a command and return success status."""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {cmd}")
    print(f"{'='*60}\n")

    result = subprocess.run(cmd, shell=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    return result.returncode == 0


def main():
    test_type = sys.argv[1] if len(sys.argv) > 1 else "all"

    # Ensure we're in the project root
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    success = True

    if test_type in ("all", "unit"):
        success &= run_command(
            "python -m pytest tests/unit/ -v --tb=short",
            "Unit Tests"
        )

    if test_type in ("all", "integration"):
        success &= run_command(
            "python -m pytest tests/integration/ -v --tb=short",
            "Integration Tests"
        )

    if test_type in ("all", "security"):
        success &= run_command(
            "python -m pytest tests/security/ -v --tb=short",
            "Security Tests"
        )

    if test_type in ("all", "edge"):
        success &= run_command(
            "python -m pytest tests/edge_cases/ -v --tb=short",
            "Edge Case Tests"
        )

    if test_type == "coverage":
        success &= run_command(
            "python -m pytest tests/unit/ tests/integration/ tests/security/ tests/edge_cases/ "
            "--cov=backend/app --cov-report=html --cov-report=xml --cov-report=term-missing",
            "Full Test Suite with Coverage"
        )

    print(f"\n{'='*60}")
    if success:
        print("ALL TESTS PASSED")
    else:
        print("SOME TESTS FAILED")
    print(f"{'='*60}\n")

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
