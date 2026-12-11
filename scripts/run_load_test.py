import subprocess
import json
import csv
import time
import argparse

from pathlib import Path


USERS = [10, 25, 50, 100]
DURATION = "120s"
COOLDOWN = 15

BASE_DIR = Path(__file__).resolve().parent
SCRIPT = BASE_DIR / "load_test.js"


def run_test(users: int, output_dir: Path) -> dict:
    print(f"\nRunning test: {users} users", flush=True)

    command = [
        "docker", "run", "--rm", "-i",
        "--network", "host",
        "--cpuset-cpus", "4,5,10,11",
        "grafana/k6",
        "run",
        "--quiet",
        "--vus", str(users),
        "--duration", DURATION,
        "-"
    ]

    result = subprocess.run(
        command,
        input=SCRIPT.read_text(),
        stdout=subprocess.PIPE,
        text=True,
        check=True
    )

    data = json.loads(result.stdout)

    output_file = output_dir / f"{users}_users.json"

    output_file.write_text(
        json.dumps(data, indent=2)
    )

    metrics = data["metrics"]

    duration = metrics["http_req_duration"]["values"]
    requests = metrics["http_reqs"]["values"]
    failed = metrics["http_req_failed"]["values"]

    row = {
        "users": users,
        "requests": int(requests["count"]),
        "rps": round(requests["rate"], 2),
        "success_rps": round(
            requests["rate"] * (1 - failed["rate"]), 2
        ),
        "avg_ms": round(duration["avg"], 2),
        "min_ms": round(duration["min"], 2),
        "median_ms": round(duration["med"], 2),
        "max_ms": round(duration["max"], 2),
        "p95_ms": round(duration["p(95)"], 2),
        "p99_ms": round(duration["p(99)"], 2),
        "failed_percent": round(failed["rate"] * 100, 2)
    }

    print(json.dumps(row, indent=2))

    return row


def save_csv(results: list[dict], output_dir: Path):
    with open(
        output_dir / "summary.csv",
        "w",
        newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )

        writer.writeheader()
        writer.writerows(results)


def print_summary(results: list[dict]):
    print("\n" + "=" * 100)
    print("FINAL RESULTS")
    print("=" * 100)

    print(
        f"{'Users':>6}"
        f"{'Requests':>10}"
        f"{'RPS':>10}"
        f"{'OK RPS':>10}"
        f"{'Avg ms':>12}"
        f"{'Med ms':>12}"
        f"{'P95 ms':>12}"
        f"{'P99 ms':>12}"
        f"{'Failed %':>12}"
    )

    for row in results:
        print(
            f"{row['users']:>6}"
            f"{row['requests']:>10}"
            f"{row['rps']:>10.2f}"
            f"{row['success_rps']:>10.2f}"
            f"{row['avg_ms']:>12.2f}"
            f"{row['median_ms']:>12.2f}"
            f"{row['p95_ms']:>12.2f}"
            f"{row['p99_ms']:>12.2f}"
            f"{row['failed_percent']:>12.2f}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    args = parser.parse_args()

    output_dir = BASE_DIR / "results" / args.name
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []

    for index, users in enumerate(USERS):
        result = run_test(users, output_dir)
        results.append(result)

        save_csv(results, output_dir)

        if index < len(USERS) - 1:
            print(f"Cooldown: {COOLDOWN}s")
            time.sleep(COOLDOWN)

    print_summary(results)

    print(f"\nResults saved to: {output_dir}")


if __name__ == "__main__":
    main()