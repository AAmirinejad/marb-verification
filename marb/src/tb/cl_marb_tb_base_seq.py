"""Common configuration setup and register coverage for virtual sequences."""

from pyuvm import uvm_sequence

from cl_marb_register_coverage import covergroup_registers


class cl_marb_tb_base_seq(uvm_sequence):
    def __init__(self, name="cl_marb_tb_base_seq"):
        super().__init__(name)
        self.cfg = None
        self.register_covergroup = covergroup_registers(f"{name}.register_covergroup")

    async def pre_body(self):
        if self.sequencer is not None:
            self.sequencer.logger.debug("Getting configuration from virtual sequencer")
            self.cfg = self.sequencer.cfg

    def sample_register_coverage(self):
        reg_model = self.sequencer.reg_model
        self.register_covergroup.sample(
            int(reg_model.enable), int(reg_model.mode), *reg_model.priorities
        )
