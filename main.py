#!/usr/bin/env python3
"""Sandbox entrypoint: hand the grader the bind receipt, nothing else."""
import os
import shutil


def main():
    source = "/bot/PREDICTED.json"
    if not os.path.exists(source):
        source = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(source, "/output/PREDICTED.json")
    print("PREDICTED.json copied to /output")


if __name__ == "__main__":
    main()
