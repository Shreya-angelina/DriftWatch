"""Seed a running DriftWatch API with a demo model, baseline and three production batches.

    python -m scripts.seed_demo                      # API at http://localhost:8000
    python -m scripts.seed_demo --email admin@driftwatch.local        # prompts for the password
    API_KEY=... python -m scripts.seed_demo                           # or an API key (editor role)
    python -m scripts.seed_demo --api http://localhost:8000 --name "Churn demo 2"

Uses only the public HTTP API, so it doubles as an end-to-end smoke test.
"""

import argparse
import getpass
import os
import sys
import tempfile
import time
from pathlib import Path

import httpx

from scripts.demo_data import MODEL_CONTRACT, write_csvs
from scripts.demo_suite import SPECS, generate

POLL_SECONDS, POLL_TIMEOUT = 1.0, 180


def _check(response: httpx.Response) -> dict | list:
    if response.is_error:
        req = response.request
        sys.exit(f"{req.method} {req.url} -> {response.status_code}\n{response.text}")
    return response.json()


def _upload(client: httpx.Client, url: str, path: Path, **data: str) -> dict:
    with path.open("rb") as handle:
        return _check(client.post(url, files={"file": (path.name, handle, "text/csv")}, data=data))


def _seed_model(
    client, api, files, *, name, description, version, tags, contract, batch_keys
) -> None:
    model = _check(
        client.post(
            f"{api}/models",
            json={
                "name": name,
                "description": description,
                "model_version": version,
                "tags": tags,
                **contract,
            },
        )
    )
    print(f"model      {model['name']}  ({model['id']})")

    dataset = _upload(client, f"{api}/models/{model['id']}/datasets", files["reference"])
    roles = {c["name"]: c["role"] for c in dataset["columns"]}
    features = [n for n, r in roles.items() if r == "feature"]
    print(f"reference  {dataset['row_count']} rows, features: {features}")

    baseline = _check(
        client.post(f"{api}/models/{model['id']}/baselines", json={"dataset_id": dataset["id"]})
    )
    print(f"baseline   {baseline['name']}  ({baseline['feature_count']} features)")

    for key in batch_keys:
        batch = _upload(client, f"{api}/models/{model['id']}/batches", files[key], name=key)
        deadline = time.time() + POLL_TIMEOUT
        while batch["status"] in {"pending", "processing"} and time.time() < deadline:
            time.sleep(POLL_SECONDS)
            batch = _check(client.get(f"{api}/batches/{batch['id']}"))
        drift = batch.get("drift_score")
        if drift is None:
            print(f"batch      {key:<18} {batch['status']}  {batch.get('error_message') or ''}")
            continue
        print(
            f"batch      {key:<18} {batch['status']:<10} health={batch['health']:<9} "
            f"mean PSI={drift:.3f}  "
            f"drifted={batch['drifted_feature_count']}/{batch['total_feature_count']}"
        )

    alerts = _check(client.get(f"{api}/alerts", params={"model_id": model["id"]}))
    print(f"alerts     {len(alerts)} fired\n")


def _existing_names(client, api) -> set[str]:
    return {m["name"] for m in _check(client.get(f"{api}/models"))}


def _authenticate(client: httpx.Client, api: str, args) -> None:
    """The API requires sign-in by default: use --email (prompted password) or an API key."""
    if args.email:
        res = client.post(
            f"{api}/auth/login",
            json={"email": args.email, "password": getpass.getpass("Password: ")},
        )
        info = _check(res)
        client.headers["X-CSRF-Token"] = info["csrf_token"]
    elif args.api_key:
        client.headers["X-API-Key"] = args.api_key


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--name", default="Churn predictor (demo)")
    parser.add_argument("--rows", type=int, default=4000)
    parser.add_argument(
        "--suite",
        action="store_true",
        help="also seed 5 extra models (existing names are skipped)",
    )
    parser.add_argument("--suite-only", action="store_true", help="seed only the five extra models")
    parser.add_argument("--email", help="sign in as this editor/admin (password is prompted)")
    parser.add_argument(
        "--api-key",
        default=os.environ.get("API_KEY"),
        help="X-API-Key (editor role); defaults to $API_KEY",
    )
    args = parser.parse_args()

    api = args.api.rstrip("/") + "/api/v1"
    with tempfile.TemporaryDirectory() as tmp, httpx.Client(timeout=180) as client:
        _authenticate(client, api, args)
        existing = _existing_names(client, api) if (args.suite or args.suite_only) else set()

        if not args.suite_only:
            files = write_csvs(Path(tmp), args.rows)
            _seed_model(
                client,
                api,
                files,
                name=args.name,
                description="Synthetic churn classifier used to demo drift detection.",
                version="1.4.0",
                tags=["demo", "classification"],
                contract=MODEL_CONTRACT,
                batch_keys=("day1_stable", "day2_mild_drift", "day3_severe_drift"),
            )

        if args.suite or args.suite_only:
            for spec in SPECS:
                if spec.name in existing:
                    print(f"skip       {spec.name} (already exists)\n")
                    continue
                folder = Path(tmp) / spec.key
                folder.mkdir()
                files = {}
                for key, frame in generate(spec, rows=max(args.rows * 3 // 4, 1500)).items():
                    files[key] = folder / f"{key}.csv"
                    frame.to_csv(files[key], index=False)
                _seed_model(
                    client,
                    api,
                    files,
                    name=spec.name,
                    description=spec.description,
                    version=spec.version,
                    tags=spec.tags,
                    contract=spec.contract,
                    batch_keys=spec.batches,
                )

        print(f"Open the UI, or explore: {args.api.rstrip('/')}/docs")


if __name__ == "__main__":
    main()
