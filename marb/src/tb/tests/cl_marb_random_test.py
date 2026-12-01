import cocotb
import pyuvm
from pyuvm import uvm_factory

from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from vseqs.cl_marb_random_seq import cl_marb_random_seq


@pyuvm.test()
class cl_marb_random_test(cl_marb_tb_base_test):
    def start_of_simulation_phase(self):
        super().start_of_simulation_phase()
        uvm_factory().set_type_override_by_type(
            original_type=cl_marb_tb_base_seq,
            override_type=cl_marb_random_seq,
        )

    async def run_phase(self):
        self.raise_objection()
        try:
            await super().run_phase()
            sequence = self.virtual_sequence
            sequence.randomized_batch_count = int(cocotb.plusargs.get(
                "randomized_batch_count", sequence.randomized_batch_count
            ))
            if sequence.randomized_batch_count <= 0:
                raise ValueError("randomized_batch_count must be positive")
            sequence.randomized_requests_per_batch = int(cocotb.plusargs.get(
                "randomized_requests_per_batch", sequence.randomized_requests_per_batch
            ))
            if sequence.randomized_requests_per_batch <= 0:
                raise ValueError("randomized_requests_per_batch must be positive")
            await sequence.start(seqr=self.marb_tb_env.virtual_sequencer)
        finally:
            self.drop_objection()

    def report_phase(self):
        sequence = self.virtual_sequence
        expected = sequence.randomized_batch_count * sequence.randomized_requests_per_batch
        actual = self.marb_tb_env.scoreboard.success
        assert actual == expected, f"Expected {expected} scoreboard matches, got {actual}"
        super().report_phase()
