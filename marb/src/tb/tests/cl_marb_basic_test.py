import pyuvm
from cocotb.triggers import with_timeout
from pyuvm import uvm_factory

from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from vseqs.cl_marb_basic_seq import cl_marb_basic_seq


@pyuvm.test()
class cl_marb_basic_test(cl_marb_tb_base_test):
    def start_of_simulation_phase(self):
        super().start_of_simulation_phase()
        uvm_factory().set_type_override_by_type(
            original_type=cl_marb_tb_base_seq,
            override_type=cl_marb_basic_seq,
        )

    async def run_phase(self):
        self.raise_objection()
        try:
            # The base test starts clock/reset and factory-creates the sequence.
            await super().run_phase()
            # The watchdog diagnoses a stalled test, not a DUT latency violation.
            await with_timeout(
                self.virtual_sequence.start(seqr=self.marb_tb_env.virtual_sequencer),
                20, "us",
            )
        finally:
            self.drop_objection()
