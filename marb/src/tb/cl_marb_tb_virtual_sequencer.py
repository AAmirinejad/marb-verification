from pyuvm import ConfigDB, uvm_sequencer

from cl_marb_common import (
    CTRL_REG_ADDR,
    CTRL_REG_ENABLE_MASK,
    CTRL_REG_MODE_MASK,
    DPRIO_FIELD_MASK,
    DPRIO_FIELD_WIDTH,
    DPRIO_REG_ADDR,
    MarbMode,
)
from uvc.apb import OpType, cl_apb_seq_item, cl_apb_single_seq
from uvc.sdt import AccessType, cl_sdt_seq_item, cl_sdt_single_seq

class cl_marb_tb_virtual_sequencer(uvm_sequencer):

    def __init__(self, name, parent):
        super().__init__(name, parent)

        # Configuration object handler
        self.cfg = None

        # APB agent sequencer
        self.apb_agent_sequencer = None

        self.reg_model = None

        # Handles to the active client and memory-interface sequencers.
        self.client1_sequencer = None
        self.client2_sequencer = None
        self.client3_sequencer = None
        self.mif_sequencer = None

    def build_phase(self):
        self.logger.info("Start build_phase() -> MARB virtual sequencer")
        super().build_phase()

        # Get the configuration object
        self.cfg = ConfigDB().get(
            context    = self,
            inst_name  = "",
            field_name = "cfg",
        )

        self.logger.info("End build_phase() -> MARB virtual sequencer")


    async def read(self, client, address, *, delay_before_transaction=0, name="client_read"):
        """Read through CIF1, CIF2, or CIF3 and return the SDT response.

        The CIF monitor records the request in the reference model at issue time.
        """
        return await self._client_transfer(
            client, address, AccessType.RD, 0, delay_before_transaction, name
        )

    async def write(self, client, address, data, *, delay_before_transaction=0, name="client_write"):
        """Write through CIF1, CIF2, or CIF3 and return the SDT response."""
        return await self._client_transfer(
            client, address, AccessType.WR, data, delay_before_transaction, name
        )

    async def _client_transfer(self, client, address, access, data, delay, name):
        seq = cl_sdt_single_seq.create(name)
        seq.s_item = cl_sdt_seq_item.create(f"{name}_item")
        seq.s_item.access = access
        seq.s_item.addr = address
        seq.s_item.data = data
        seq.s_item.no_producer_consumer_delays = 1
        seq.s_item.consumer_delay_rdwr1_ack1 = 0
        seq.delay_before_transaction = delay
        return await self.send_client_request(client, seq)

    async def send_client_request(self, client, seq):
        """Start a prepared SDT sequence on the selected client."""
        if client not in (1, 2, 3):
            raise ValueError(f"Invalid CIF number: {client}. Use 1, 2, or 3.")
        sequencers = (self.client1_sequencer, self.client2_sequencer, self.client3_sequencer)
        await seq.start(sequencers[client - 1])
        return await seq.get_response()

    async def send_mif_response(self, item, *, name="mif_response"):
        """Run one consumer response and wait for its SDT handshake."""
        seq = cl_sdt_single_seq.create(name)
        seq.s_item = item
        await seq.start(self.mif_sequencer)
        return await seq.get_response()

    async def write_ctrl_reg(self, enabled, mode):
        """Writes the enabled and mode field of the control register.

        Args:
            enabled (bool): Enable value.
            mode (MarbMode): Arbitration mode.

        Returns:
            None
        """

        self.logger.debug(f"Writing ctrl_reg; enable: {enabled}, mode: {MarbMode(mode)}")
        # Setting enable and mode
        ctrl_value =  (enabled & CTRL_REG_ENABLE_MASK) | \
                     ((mode << 1) & CTRL_REG_MODE_MASK)

        apb_seq = cl_apb_single_seq("write_ctrl_reg")
        apb_seq.s_item = cl_apb_seq_item.create(
            name       = "write_ctrl_reg.apb_item",
        )
        apb_seq.s_item.op = OpType.WR
        apb_seq.s_item.addr = CTRL_REG_ADDR
        apb_seq.s_item.data = ctrl_value

        await apb_seq.start(self.apb_agent_sequencer)
        apb_rsp = await apb_seq.get_response()
        if apb_rsp.slverr:
            self.logger.error("CTRL register write failed")

    async def read_ctrl_reg(self):
        """Reads the control register.

        Returns:
            LogicArray: CTRL register value.
        """
        apb_seq = cl_apb_single_seq("read_ctrl_reg")
        apb_seq.s_item = cl_apb_seq_item.create(
            name       = "read_ctrl_reg.apb_item",
        )
        apb_seq.s_item.op   = OpType.RD
        apb_seq.s_item.addr = CTRL_REG_ADDR

        await apb_seq.start(self.apb_agent_sequencer)
        apb_rsp = await apb_seq.get_response()
        return apb_rsp.data

    async def write_dprio_reg(self, prio0, prio1, prio2):
        """Write the priorities in the dprio register.

        Args:
            prio0 (int): CIF0 priority.
            prio1 (int): CIF1 priority.
            prio2 (int): CIF2 priority.

        Returns:
            None
        """
        self.logger.debug(f"Writign dprio_reg; PRIO0: {prio0}, PRIO1: {prio1}, PRIO2: {prio2} ")
        dprio_value =  (prio0 & DPRIO_FIELD_MASK) | \
                      ((prio1 & DPRIO_FIELD_MASK) << DPRIO_FIELD_WIDTH) | \
                      ((prio2 & DPRIO_FIELD_MASK) << 2*DPRIO_FIELD_WIDTH)
        apb_seq = cl_apb_single_seq("write_dprio_reg")
        apb_seq.s_item = cl_apb_seq_item.create(
            name       = "write_dprio_reg.apb_item",
        )
        apb_seq.s_item.op   = OpType.WR
        apb_seq.s_item.addr = DPRIO_REG_ADDR
        apb_seq.s_item.data = dprio_value

        await apb_seq.start(self.apb_agent_sequencer)
        apb_rsp = await apb_seq.get_response()
        if apb_rsp.slverr:
            self.logger.error("DPRIO register write failed")

    async def read_dprio_reg(self):
        """Read the value of the dprio register.

        Returns:
            LogicArray: DPRIO register value.
        """
        apb_seq = cl_apb_single_seq("read_dprio_reg")
        apb_seq.s_item = cl_apb_seq_item.create(
            name       = "read_dprio_reg.apb_item",
        )
        apb_seq.s_item.op   = OpType.RD
        apb_seq.s_item.addr = DPRIO_REG_ADDR

        await apb_seq.start(self.apb_agent_sequencer)
        apb_rsp = await apb_seq.get_response()
        return apb_rsp.data
