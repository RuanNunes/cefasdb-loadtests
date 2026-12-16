import argparse
import html
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
K6_IMAGE = "grafana/k6:1.8.0"
EXAMPLES = {
    "spring": (8081, "Create and read back a product"),
    "quarkus": (8082, "Accept a webhook and reject its replay"),
    "go": (8080, "Read a tenant's audit timeline"),
    "node": (8080, "Read existing and missing user preferences"),
    "python": (8080, "Look up known and unknown inventory SKUs"),
    "rust": (8086, "Accept a webhook and reject its replay"),
}


def command(args, log, *, env=None, cwd=None):
    log.write(f"\n$ {' '.join(map(str, args))}\n".encode())
    log.flush()
    return subprocess.run(
        args, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=cwd, check=False,
    ).returncode


def run_example(name, settings, output, workspace):
    port, scenario = EXAMPLES[name]
    repo = f"https://github.com/RuanNunes/cefasdb-example-{name}"
    checkout = workspace / name
    project = f"cefasload-{secrets.token_hex(6)}-{name}"
    folder = output / name
    folder.mkdir()
    summary = folder / "summary.json"
    compose = ["docker", "compose", "-p", project, "-f", str(checkout / "compose.yaml")]
    # Use a random loopback host port; k6 reaches the app over the isolated Compose network.
    env = {**os.environ, "APP_PORT": "0", "COMPOSE_PROFILES": "", "GIT_TERMINAL_PROMPT": "0"}
    result = {"example": name, "scenario": scenario, "repository": repo, "errors": []}

    with (folder / "run.log").open("wb") as log:
        started = False
        stage = "Clone"
        try:
            code = command(
                ["git", "clone", "--depth", "1", "--branch", "main", repo, str(checkout)],
                log, env=env, cwd=workspace,
            )
            if code:
                raise RuntimeError(f"git clone exited with {code}")
            result["commit"] = subprocess.check_output(
                ["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True,
                stderr=log, cwd=workspace,
            ).strip()
            scripts = checkout / "loadtest"
            if (scripts / "scenario.js").is_file():
                result["source"] = "Repository"
            else:
                scripts = ROOT / "scenarios" / name
                result["source"] = "Bundled"
            stage = "Compose"
            started = True
            code = command(compose + ["up", "-d", "--build", "--wait", "--wait-timeout", "120", "app"], log, env=env)
            if code:
                raise RuntimeError(f"docker compose up exited with {code}")

            stage = "k6"
            user = ["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else []
            code = command([
                "docker", "run", "--rm", "--network", f"{project}_default",
                "--mount", f"type=bind,source={scripts},target=/scripts,readonly",
                "--mount", f"type=bind,source={folder},target=/results",
                *user, "-e", f"BASE_URL=http://app:{port}",
                "-e", f"LOAD_VUS={settings['vus']}", "-e", f"LOAD_DURATION={settings['duration']}s",
                "-e", f"LOAD_P95_MS={settings['p95_ms']}", K6_IMAGE,
                "run", "--summary-export=/results/summary.json", "/scripts/scenario.js",
            ], log)
            result["k6_exit"] = code
            if code:
                result["errors"].append(f"k6 exited with {code}")
            if summary.is_file():
                result["metrics"] = read_metrics(summary)
            else:
                result["errors"].append("k6 did not produce a summary")
        except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
            result["errors"].append(f"{stage}: {error}")
        finally:
            if started:
                for args, label in [
                    (["logs", "--no-color", "--tail", "50"], "Compose logs"),
                    (["down", "--volumes", "--rmi", "local"], "Compose cleanup"),
                ]:
                    try:
                        code = command(compose + args, log, env=env)
                        if code:
                            result["errors"].append(f"{label} exited with {code}")
                    except OSError as error:
                        result["errors"].append(f"{label}: {error}")
    return result


def read_metrics(summary):
    try:
        metrics = json.loads(summary.read_text(encoding="utf-8"))["metrics"]
        values = {
            "requests": metrics["http_reqs"]["count"],
            "rps": metrics["http_reqs"]["rate"],
            "p95": metrics["http_req_duration"]["p(95)"],
            "failure_rate": metrics["http_req_failed"]["value"],
            "check_rate": metrics["checks"]["value"],
            "iterations": metrics["iterations"]["count"],
        }
    except (KeyError, TypeError) as error:
        raise ValueError(f"Missing or invalid k6 summary metric: {error}") from error
    for name, value in values.items():
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"Invalid numeric k6 summary metric: {name}")
    return values


def write_report(output, settings, results):
    (output / "report.json").write_text(
        json.dumps({"settings": settings, "examples": results}, indent=2) + "\n", encoding="utf-8",
    )
    rows = []
    for result in results:
        name = html.escape(result["example"])
        metrics = result.get("metrics")
        status = "Failed" if result["errors"] else "Passed"
        values = (
            f'{metrics["requests"]:,}', f'{metrics["rps"]:.2f}', f'{metrics["p95"]:.2f}',
            f'{metrics["failure_rate"]:.2%}', f'{metrics["check_rate"]:.2%}', f'{metrics["iterations"]:,}',
        ) if metrics else ("—",) * 6
        cells = "".join(f"<td>{value}</td>" for value in values)
        commit = html.escape(result.get("commit", "")[:12])
        source = html.escape(result.get("source", "—"))
        errors = "<br>".join(html.escape(error) for error in result["errors"])
        summary = f' · <a href="{name}/summary.json">k6 JSON</a>' if (output / name / "summary.json").is_file() else ""
        rows.append(
            f'<tr><th scope="row"><a href="{html.escape(result["repository"])}">{name}</a>'
            f'<small>{html.escape(result["scenario"])}</small><code>{commit}</code></th>'
            f'<td>{source}</td><td><strong class="{status.lower()}">{status}</strong><small>{errors}</small></td>'
            f'{cells}<td><a href="{name}/run.log">Log</a>{summary}</td></tr>'
        )
    passed = sum(not result["errors"] for result in results)
    report = f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CefasDB examples — k6 report</title>
<style>
body {{ font: 1rem system-ui, sans-serif; color: #172033; background: #f4f6fb; margin: 2rem auto; padding: 0 1rem; max-width: 90rem; }}
a {{ color: #1548a1; }} small {{ display: block; margin-top: .3rem; }}
.scroll {{ overflow-x: auto; }} table {{ border-collapse: collapse; width: 100%; background: white; }}
th, td {{ padding: .8rem; text-align: left; border-bottom: 1px solid #d8deeb; vertical-align: top; }}
thead {{ background: #e8eef9; }} .passed {{ color: #12613b; }} .failed {{ color: #a12828; }}
</style>
<main>
<h1>CefasDB examples — k6 report</h1>
<p><strong>{passed} passed · {len(results) - passed} failed</strong></p>
<p>{settings["vus"]} VUs · {settings["duration"]} s per example · p95 target &lt; {settings["p95_ms"]} ms · <a href="report.json">Report JSON</a></p>
<p>Scenarios perform different operations. These results are not a ranking of languages or a database benchmark.</p>
<div class="scroll" role="region" aria-label="Example results" tabindex="0">
<table>
<thead><tr><th scope="col">Example / commit</th><th scope="col">Scenario source</th><th scope="col">Status</th><th scope="col">Requests</th><th scope="col">Req/s</th><th scope="col">p95 (ms)</th><th scope="col">HTTP failures</th><th scope="col">Checks passed</th><th scope="col">Iterations</th><th scope="col">Details</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</div>
</main>
</html>
"""
    (output / "index.html").write_text(report, encoding="utf-8")


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description="Run all CefasDB example load tests and generate an HTML report.")
    parser.add_argument("--vus", type=positive_int, default=5)
    parser.add_argument("--duration", type=positive_int, default=30, help="seconds per example")
    parser.add_argument("--p95-ms", type=positive_int, default=500)
    parser.add_argument("--example", choices=EXAMPLES, action="append", help="select examples; default: all six")
    parser.add_argument("--output", type=Path, default=Path("reports"), help="parent directory for run reports")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="run-", dir=args.output.resolve()))
    settings = {"vus": args.vus, "duration": args.duration, "p95_ms": args.p95_ms}
    results = []
    with tempfile.TemporaryDirectory(prefix="cefas-examples-") as temporary:
        for name in dict.fromkeys(args.example or EXAMPLES):
            print(f"Running {name} ...", flush=True)
            result = run_example(name, settings, output, Path(temporary))
            results.append(result)
            print("  " + ("; ".join(result["errors"]) or "Passed"), flush=True)
    write_report(output, settings, results)
    print(f"Report: {output / 'index.html'}")
    return int(any(result["errors"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
