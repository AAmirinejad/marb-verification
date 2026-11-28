"""Common configuration setup for virtual sequences."""

from pyuvm import uvm_sequence


class cl_marb_tb_base_seq(uvm_sequence):
    def __init__(self, name="cl_marb_tb_base_seq"):
        super().__init__(name)
        self.cfg = None

    async def pre_body(self):
        if self.sequencer is not None:
            self.sequencer.logger.debug("Getting configuration from virtual sequencer")
            self.cfg = self.sequencer.cfg
