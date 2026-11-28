"""Directed A2 traffic: reads and writes in static and dynamic modes."""

import cocotb
from cocotb.triggers import ClockCycles, Combine, ReadOnly, RisingEdge

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from uvc.sdt import AccessType, cl_sdt_seq_item, cl_sdt_single_seq


class cl_marb_basic_seq(cl_marb_tb_base_seq):
    NUM_TRANSACTIONS = 12
    READ_DATA_BY_ADDRESS = {0x10: 0xA1, 0x20: 0xB2, 0x30: 0xC3}

    def __init__(self, name="cl_marb_basic_seq"):
        super().__init__(name)
        self.completed_transactions = 0
        self.memory_responses = 0

    async def transfer(self, sequencer, name, access, addr, data):
        seq = cl_sdt_single_seq.create(name)
        item = cl_sdt_seq_item.create(f"{name}_item")
        item.access = access
        item.addr = addr
        item.data = data
        item.no_producer_consumer_delays = 1
        item.consumer_delay_rdwr1_ack1 = 0
        seq.s_item = item
        seq.delay_before_transaction = 0
        await seq.start(sequencer)
        return await seq.get_response()

    async def respond_to_memory(self):
        # Observe each pending request before choosing the consumer response.
        # Values depend on the actual MIF address, never the service order.
        mif = self.cfg.mif_cfg.vif
        for index in range(self.NUM_TRANSACTIONS):
            while True:
                await RisingEdge(mif.clk)
                await ReadOnly()
                if mif.rd.value == 1 or mif.wr.value == 1:
                    break

            assert mif.addr.value.is_resolvable, "MIF request has an unknown address"
            addr = int(mif.addr.value)
            assert addr in self.READ_DATA_BY_ADDRESS, f"Unexpected MIF address {addr:#04x}"
            access = AccessType.RD if mif.rd.value == 1 else AccessType.WR
            data = self.READ_DATA_BY_ADDRESS[addr] if access == AccessType.RD else 0
            if access == AccessType.RD:
                self.sequencer.logger.info(f"MIF read: address={addr:#04x}, response={data:#04x}")

            await self.transfer(
                self.sequencer.mif_sequencer,
                f"memory_response_{index}",
                access, addr, data,
            )
            self.memory_responses += 1

    async def client_transfer(self, client, mode, access):
        addr = client * 0x10
        name = f"{mode.name}_{access.name}_client{client}"
        if access == AccessType.RD:
            response = await self.sequencer.read(client, addr, name=name)
            # Expected data comes from this client's request, independently of MIF.
            expected = self.READ_DATA_BY_ADDRESS[addr]
            actual = int(response.data)
            assert actual == expected, (
                f"CIF{client} read {actual:#04x} at address {addr:#04x}, "
                f"expected {expected:#04x}"
            )
            self.sequencer.logger.info(f"CIF{client} read checked: {actual:#04x}")
        else:
            await self.sequencer.write(client, addr, client * 0x11, name=name)
        self.completed_transactions += 1

    async def client_batch(self, mode, access):
        self.sequencer.logger.info(f"A2 batch: {mode.name} {access.name}")
        tasks = [
            cocotb.start_soon(self.client_transfer(client, mode, access))
            for client in (1, 2, 3)
        ]
        try:
            await Combine(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
        await ClockCycles(self.cfg.mif_cfg.vif.clk, 2)

    async def body(self):
        await super().body()
        clk = self.cfg.mif_cfg.vif.clk
        memory_task = cocotb.start_soon(self.respond_to_memory())
        try:
            # Static priority: CIF1 before CIF2 before CIF3.
            await self.sequencer.write_ctrl_reg(False, MarbMode.STATIC)
            await self.sequencer.write_dprio_reg(0, 0, 0)
            await self.sequencer.write_ctrl_reg(True, MarbMode.STATIC)
            await self.client_batch(MarbMode.STATIC, AccessType.WR)
            await self.client_batch(MarbMode.STATIC, AccessType.RD)
            self.sample_register_coverage()

            # Reconfigure only after all requests have completed and while disabled.
            await self.sequencer.write_ctrl_reg(False, MarbMode.STATIC)
            await self.sequencer.write_dprio_reg(10, 20, 30)
            await self.sequencer.write_ctrl_reg(False, MarbMode.DYNAMIC)
            await ClockCycles(clk, self.cfg.dprio_reg_write_delay)
            await self.sequencer.write_ctrl_reg(True, MarbMode.DYNAMIC)
            await self.client_batch(MarbMode.DYNAMIC, AccessType.WR)
            await self.client_batch(MarbMode.DYNAMIC, AccessType.RD)
            self.sample_register_coverage()

            await memory_task
            assert self.completed_transactions == self.NUM_TRANSACTIONS
            assert self.memory_responses == self.NUM_TRANSACTIONS
            await self.sequencer.write_ctrl_reg(False, MarbMode.DYNAMIC)
            await ClockCycles(clk, 2)
            self.sequencer.logger.info("A2 completed: 12 client transfers and 12 memory responses")
        finally:
            if not memory_task.done():
                memory_task.cancel()
