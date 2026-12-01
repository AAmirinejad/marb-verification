#!/usr/bin/env bash
# Run from the repository root with the default 30 batches and reproduction seed.
#   bash report/A4/run_coverage.sh
# Override the seed and batch count for another experiment.
#   COCOTB_RANDOM_SEED=1795951201 bash report/A4/run_coverage.sh 20
# The three runs use 3, 9, and 18 requests per batch.
# Completed runs save coverage. A failed run saves its log and stops the script.

set -e -o pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source .venv/bin/activate

failure_dir="report/A4/zero_priority_failure"
coverage_dir="report/A4/nonzero_priority_coverage"
mkdir -p "$failure_dir" "$coverage_dir"

batch_count="${1:-30}"
seed="${COCOTB_RANDOM_SEED:-1795951200}"
if [[ ! "$batch_count" =~ ^[1-9][0-9]*$ ]]; then
  echo "Batch count must be a positive integer." >&2
  exit 1
fi

for per_batch in 3 9 18; do
  total=$((batch_count * per_batch))
  report_name="coverage_${total}_transfers"
  output="${coverage_dir}/${report_name}"

  if ! COCOTB_RANDOM_SEED="$seed" make -C marb/src/tb cl_marb_random_test \
    COCOTB_PLUSARGS="+randomized_batch_count=${batch_count} +randomized_requests_per_batch=${per_batch}" \
    2>&1 | tee "${output}.pending.log"; then
    mv "${output}.pending.log" "${failure_dir}/${report_name}.failed.log"
    exit 1
  fi

  cp marb/src/tb/sim_build/cl_marb_random_test_0_cov.txt "${output}.txt"
  cp marb/src/tb/sim_build/cl_marb_random_test_0_cov.xml "${output}.xml"
  mv "${output}.pending.log" "${output}.log"
done
