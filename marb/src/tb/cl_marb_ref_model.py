"""A6 transaction-level CRC predictor for completed CIF transfers."""

from cocotb.simtime import get_sim_time
from pyuvm import uvm_analysis_port, uvm_subscriber

from cl_marb_seq_item import cl_marb_seq_item


def crc8(address, data, address_width=8, data_width=8):
    """CRC-8/SMBus over {address, data}, most significant bit first."""
    remainder = ((address << data_width) | data) << 8
    for bit in range(address_width + data_width - 1, -1, -1):
        if remainder & (1 << (bit + 8)):
            remainder ^= 0x107 << bit
    return remainder


class cl_marb_ref_model(uvm_subscriber):
    def build_phase(self):
        super().build_phase()
        self.ap = uvm_analysis_port("ap", self)

    def write(self, item):
        address_width = self.sdt_cfg.ADDR_WIDTH
        data_width = self.sdt_cfg.DATA_WIDTH
        checksum = crc8(int(item.addr), int(item.data), address_width, data_width)
        self.ap.write(cl_marb_seq_item.from_sdt(
            item, checksum, address_width, data_width, checksum_time_ns=get_sim_time("ns")
        ))
