#!/usr/bin/env python3
"""Check Hugging Face login and access to Anukom's gated datasets."""

from __future__ import annotations

import os
import sys
import tempfile

from huggingface_hub import snapshot_download, whoami
from huggingface_hub.errors import GatedRepoError, RepositoryNotFoundError

REPOS = [
    "openlanguagedata/flores_plus",
    "ai4bharat/IN22-Gen",
    "ai4bharat/IN22-Conv",
    "ai4bharat/BPCC",
]


def main() -> None:
    token = os.environ.get("HF_TOKEN")
    print(f"HF_TOKEN env: {'set' if token else 'not set'}")
    try:
        me = whoami(token=token)
        print(f"logged in as: {me.get('name')}")
    except Exception as e:
        print(f"not logged in: {e}")
        print("\nRun:  hf auth login")
        print("or:   export HF_TOKEN=hf_xxx")
        sys.exit(1)

    ok = True
    with tempfile.TemporaryDirectory() as td:
        for repo in REPOS:
            try:
                snapshot_download(
                    repo_id=repo,
                    repo_type="dataset",
                    allow_patterns=["README.md"],
                    local_dir=f"{td}/{repo.replace('/', '__')}",
                    token=token,
                )
                print(f"OK       {repo}")
            except GatedRepoError:
                print(f"GATED    {repo}  (accept terms on the dataset page)")
                ok = False
            except RepositoryNotFoundError:
                print(f"MISSING  {repo}")
                ok = False
            except Exception as e:
                print(f"ERROR    {repo}: {e}")
                ok = False

    print("\nAll accessible." if ok else "\nSome datasets are not accessible yet.")
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
