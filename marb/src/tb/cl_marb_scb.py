from pathlib import Path

import cocotb
from pyuvm import uvm_root, uvm_scoreboard, uvm_tlm_analysis_fifo


class cl_marb_scb(uvm_scoreboard):
    """Compare completed memory transfers with the CIF-based predictions."""

    def __init__(self, name, parent):
        super().__init__(name, parent)

        self.success = 0
        self.failure = 0
        self._crc_log_rows = []

    def build_phase(self):
        super().build_phase()
        self.consumer_fifo = uvm_tlm_analysis_fifo("consumer_fifo", self)
        self.ref_fifo = uvm_tlm_analysis_fifo("ref_fifo", self)

    def _compare_pairs(self):
        while self.consumer_fifo.can_get() and self.ref_fifo.can_get():
            _, actual = self.consumer_fifo.try_get()
            _, expected = self.ref_fifo.try_get()
            matched = actual == expected
            if matched:
                self.success += 1
            else:
                self.failure += 1
                self.logger.error(f"Expected {expected} but observed {actual}")
            expected_ns, observed_ns = (
                "-" if item.checksum_time_ns is None else str(item.checksum_time_ns)
                for item in (expected, actual)
            )
            crc_result = "PASS" if actual.checksum == expected.checksum else "FAIL"
            overall_result = "PASS" if matched else "FAIL"
            self._crc_log_rows.append(
                f"{self.success + self.failure}\t{expected_ns}\t{observed_ns}\t{expected.addr:#04x}"
                f"\t{expected.checksum:#04x}\t{actual.checksum:#04x}\t{crc_result}\t{overall_result}\n"
            )

    async def run_phase(self):
        while True:
            await self.consumer_fifo.peek()
            await self.ref_fifo.peek()
            self._compare_pairs()

    def extract_phase(self):
        # The connector publishes its last complete pairs before scoreboard extraction.
        self._compare_pairs()
        test_name = uvm_root().uvm_test_top.get_type_name()
        test_number = cocotb.plusargs.get("test_number", 0)
        output_dir = Path(__file__).resolve().parents[3] / "report" / "A6"
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{test_name}_{test_number}_crc.txt"
        with path.open("w", encoding="utf-8") as log:
            log.write(f"CRC scoreboard for {test_name} #{test_number}\n")
            log.write(
                "Transfer\tCIF prediction (ns)\tDUT CRC sample (ns)\tAddress\t"
                "Expected CRC\tObserved CRC\tCRC result\tOverall result\n"
            )
            log.writelines(self._crc_log_rows)
            log.write(
                f"\nMatched: {self.success}, mismatched: {self.failure}, "
                f"unmatched expected: {self.ref_fifo.used()}, "
                f"unmatched actual: {self.consumer_fifo.used()}\n"
            )
        self.logger.info(f"CRC comparison log written to {path}")

    def check_phase(self):
        self.logger.info(f"Scoreboard matched {self.success} transfers with {self.failure} mismatches")
        assert self.consumer_fifo.is_empty() and self.ref_fifo.is_empty(), (
            f"Unmatched scoreboard items: {self.ref_fifo.used()} expected, "
            f"{self.consumer_fifo.used()} actual"
        )
        assert self.failure == 0, f"Scoreboard found {self.failure} mismatched transfers"
