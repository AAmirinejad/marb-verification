# Memory Arbiter Verification

This project verifies a memory arbiter for the DTU course **02207 Verification of Digital Systems**. The arbiter serves read and write requests from three clients through a shared memory interface. It supports static and dynamic priorities configured over APB and broadcasts a CRC-8 checksum for each completed memory transfer.

The cocotb and PyUVM testbench uses directed tests and PyVSC constrained-random traffic. Protocol assertions check the SDT and sSDT interfaces, a timing checker checks arbitration and acknowledgement routing, and a scoreboard compares transfer contents and CRC values. Functional coverage records which register settings and traffic patterns the tests exercise.

[Project report](Report.pdf) · [Assignment specification](assignment.pdf) · [Verification plan](report/A1/svp.csv)

## Setup

Use Linux or a Linux container with Bash, Python 3.12 with `venv` support, Make, and Icarus Verilog. Use a checkout path without spaces. From the repository root, create and activate the Python environment.

```bash
bash setup_env.sh
source .venv/bin/activate
```

## Run the tests

Run the full regression with a fixed seed.

```bash
COCOTB_RANDOM_SEED=1795951200 make -C marb/src/tb regression
```

Run an individual test with `make -C marb/src/tb <test_name>`.

| Test | What it exercises |
| --- | --- |
| `cl_marb_basic_test` | Concurrent read and write requests in static and dynamic modes. |
| `cl_marb_reconfigure_test` | A priority change with requests waiting for service. |
| `cl_marb_random_test` | Randomized traffic and memory response delays across register configurations. |

Simulation results, coverage reports, and waveforms are written to `marb/src/tb/sim_build/`. The scoreboard writes its CRC comparison logs to [`report/A6/`](report/A6/).

## Coverage experiments

Run the coverage comparison with 30 batches and 3, 9, or 18 requests per batch.

```bash
bash report/A4/run_coverage.sh
```

The comparison restricts dynamic priorities to nonzero values because the unrestricted run exposed a zero-priority arbitration defect. The archived reports and failure log document both runs. [Coverage results](report/A4/nonzero_priority_coverage/) · [Failure log](report/A4/zero_priority_failure/coverage_90_transfers.failed.log)

With the virtual environment active, open a saved coverage report in PyUCIS Viewer.

```bash
pyucis-viewer report/A4/nonzero_priority_coverage/coverage_540_transfers.xml
```
