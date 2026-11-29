#!/usr/bin/env bash
set -e -o pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source .venv/bin/activate
mkdir -p report/A4

for per_batch in 5 25 100; do
  total=$((10 * per_batch))
  output="report/A4/coverage_${total}_transfers"

  COCOTB_RANDOM_SEED=1795951200 make -C marb/src/tb cl_marb_random_test \
    COCOTB_PLUSARGS="+randomized_requests_per_batch=${per_batch}" \
    2>&1 | tee "${output}.log"

  cp marb/src/tb/sim_build/cl_marb_random_test_0_cov.txt "${output}.txt"
  cp marb/src/tb/sim_build/cl_marb_random_test_0_cov.xml "${output}.xml"
done
