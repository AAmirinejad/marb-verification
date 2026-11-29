"""Pair each completed MIF transfer with the corresponding CRC sample."""

from pyuvm import uvm_analysis_port, uvm_component, uvm_tlm_analysis_fifo

from cl_marb_seq_item import cl_marb_seq_item


class cl_marb_mif_crc_connector(uvm_component):
    def build_phase(self):
        super().build_phase()
        self.mif_fifo = uvm_tlm_analysis_fifo("mif_fifo", self)
        self.crc_fifo = uvm_tlm_analysis_fifo("crc_fifo", self)
        self.ap = uvm_analysis_port("ap", self)

    def _publish_pairs(self):
        while self.mif_fifo.can_get() and self.crc_fifo.can_get():
            _, transfer = self.mif_fifo.try_get()
            _, crc_sample = self.crc_fifo.try_get()
            self.ap.write(cl_marb_seq_item.from_sdt(
                transfer, crc_sample.data, self.sdt_cfg.ADDR_WIDTH, self.sdt_cfg.DATA_WIDTH,
                checksum_time_ns=crc_sample.sample_time_ns,
            ))

    async def run_phase(self):
        while True:
            # Leave both items in their FIFOs until a complete pair is available.
            await self.mif_fifo.peek()
            await self.crc_fifo.peek()
            self._publish_pairs()

    def extract_phase(self):
        # The test may end on the same edge on which the monitors send the last pair.
        self._publish_pairs()

    def check_phase(self):
        assert self.mif_fifo.is_empty() and self.crc_fifo.is_empty(), (
            f"Unpaired actual items: {self.mif_fifo.used()} MIF transfers, "
            f"{self.crc_fifo.used()} CRC samples"
        )
