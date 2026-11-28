from pyuvm import uvm_scoreboard, uvm_tlm_analysis_fifo


class cl_marb_scb(uvm_scoreboard):
    """Compare completed memory transfers with the CIF-based predictions."""

    def __init__(self, name, parent):
        super().__init__(name, parent)

        self.success = 0
        self.failure = 0

    def build_phase(self):
        super().build_phase()
        self.consumer_fifo = uvm_tlm_analysis_fifo("consumer_fifo", self)
        self.ref_fifo = uvm_tlm_analysis_fifo("ref_fifo", self)

    def _compare_pairs(self):
        while self.consumer_fifo.can_get() and self.ref_fifo.can_get():
            _, actual = self.consumer_fifo.try_get()
            _, expected = self.ref_fifo.try_get()
            if actual == expected:
                self.success += 1
            else:
                self.failure += 1
                self.logger.error(f"Expected {expected} but observed {actual}")

    async def run_phase(self):
        while True:
            await self.consumer_fifo.peek()
            await self.ref_fifo.peek()
            self._compare_pairs()

    def check_phase(self):
        self._compare_pairs()
        self.logger.info(f"Scoreboard matched {self.success} transfers with {self.failure} mismatches")
        assert self.consumer_fifo.is_empty() and self.ref_fifo.is_empty(), (
            f"Unmatched scoreboard items: {self.ref_fifo.used()} expected, "
            f"{self.consumer_fifo.used()} actual"
        )
        assert self.failure == 0, f"Scoreboard found {self.failure} mismatched transfers"
