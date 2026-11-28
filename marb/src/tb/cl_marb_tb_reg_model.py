from cocotb.triggers import RisingEdge
from pyuvm import uvm_subscriber

from cl_marb_common import (
    CTRL_REG_ADDR,
    CTRL_REG_ENABLE_MASK,
    CTRL_REG_MODE_MASK,
    DPRIO_FIELD_MASK,
    DPRIO_FIELD_WIDTH,
    DPRIO_REG_ADDR,
    MarbMode,
)
from uvc.apb import OpType


class cl_marb_tb_reg_model(uvm_subscriber):
    """Mirror register writes observed by the APB monitor."""

    def __init__(self, name="cl_marb_tb_reg_model", parent=None):
        super().__init__(name, parent)
        self.reset()

    def reset(self):
        self.ctrl = 0
        self.dprio = 0

    async def run_phase(self):
        while True:
            await RisingEdge(self.vif.rst)
            self.reset()

    def write(self, item):
        if item.op == OpType.WR and item.slverr == 0:
            self.write_register(int(item.addr), int(item.data), int(item.strb))

    def write_register(self, address, data, strobe):
        if address not in (CTRL_REG_ADDR, DPRIO_REG_ADDR):
            return
        register = "ctrl" if address == CTRL_REG_ADDR else "dprio"
        byte_mask = sum(0xFF << (8 * byte) for byte in range(4) if strobe & (1 << byte))
        value = (getattr(self, register) & ~byte_mask) | (data & byte_mask)
        setattr(self, register, value)

    @property
    def enable(self):
        return bool(self.ctrl & CTRL_REG_ENABLE_MASK)

    @property
    def mode(self):
        mode = (self.ctrl & CTRL_REG_MODE_MASK) >> 1
        return MarbMode(mode) if mode in (MarbMode.STATIC, MarbMode.DYNAMIC) else mode

    @property
    def priorities(self):
        return tuple(
            (self.dprio >> (DPRIO_FIELD_WIDTH * client)) & DPRIO_FIELD_MASK
            for client in range(3)
        )

    @property
    def prio0(self):
        return self.priorities[0]

    @property
    def prio1(self):
        return self.priorities[1]

    @property
    def prio2(self):
        return self.priorities[2]
