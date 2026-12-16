# CefasDB example load tests

One command runs the [k6](https://grafana.com/docs/k6/) load scenarios for six CefasDB examples: Spring Boot, Quarkus, Go, Node.js, Python, and Rust.

## Run the suite

Requirements: Python 3.10+, Git, Docker with Linux containers and the Compose v2 plugin, and internet access for cloning and building the examples. No k6 installation or GitHub credentials are required.

```sh
git clone https://github.com/RuanNunes/cefasdb-loadtests.git
cd cefasdb-loadtests
python3 run.py
```

On Windows, use `py -3 run.py` if `python3` is not available. The Docker daemon must be able to mount local files from the machine running the script.

The runner clones each public `main` branch into a temporary directory and records its commit. It starts one stack at a time on an isolated Compose network with a random loopback host port. It uses the repository's k6 scenario when available and the bundled equivalent otherwise. After each test it removes the temporary stack and **its own** volumes and images; existing example stacks are not modified.

Defaults: 5 virtual users per example for 30 seconds, p95 below 500 ms, HTTP failures below 1%, and all functional checks passing. To run a subset or tune the load:

```sh
python3 run.py --example rust --example quarkus --vus 10 --duration 60 --p95-ms 750
```

## View the report

Open the `index.html` printed at the end of the run. Each run gets a new directory under `reports/` (override with `--output`). Keep that directory together: the HTML links to each example's log and raw k6 summary, as well as the unified `report.json`. The report shows pass/fail, request count, throughput, p95 latency, HTTP failure rate, check pass rate, and iterations.

If an example fails to clone, start, meet its thresholds, or clean up, the runner continues with the remaining examples, lists the failure in the report, and exits nonzero.

The examples perform different operations and issue different numbers of requests per iteration. Use this report to review regressions for each scenario, not to rank languages or benchmark CefasDB in isolation.
