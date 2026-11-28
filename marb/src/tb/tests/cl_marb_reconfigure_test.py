"""Reconfigure with one transfer in flight and two requests waiting."""

import cocotb
import pyuvm
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge, with_timeout

from cl_marb_common import MarbMode
from cl_marb_tb_base_seq import cl_marb_tb_base_seq
from cl_marb_tb_base_test import cl_marb_tb_base_test
from uvc.sdt import cl_sdt_single_seq


class cl_marb_reconfigure_seq(cl_marb_tb_base_seq):
    async def respond(self, read_data=0):
        response = cl_sdt_single_seq.create("memory_response")
        response.s_item.data = read_data
        response.s_item.no_producer_consumer_delays = 1
        await response.start(self.sequencer.mif_sequencer)
        await response.get_response()

    async def body(self):
        sequencer = self.sequencer
        mif = self.cfg.mif_cfg.vif
        await sequencer.write_ctrl_reg(True, MarbMode.STATIC)

        tasks = [cocotb.start_soon(sequencer.write(1, 0x01, 0xCB))]
        try:
            while True:
                await RisingEdge(mif.clk)
                await ReadOnly()
                if mif.wr.value == 1:
                    break
            await FallingEdge(mif.clk)

            # Hold the first ACK while CIF2 and then CIF3 request access.
            tasks.append(cocotb.start_soon(sequencer.write(2, 0x00, 0x00)))
            await ClockCycles(mif.clk, 2)
            tasks.append(cocotb.start_soon(sequencer.read(3, 0xE7)))
            await ClockCycles(mif.clk, 2)
            await sequencer.write_ctrl_reg(False, MarbMode.STATIC)
            await sequencer.write_ctrl_reg(False, MarbMode.DYNAMIC)

            await self.respond()
            await tasks[0]
            await sequencer.write_dprio_reg(10, 20, 30)
            assert sequencer.reg_model.priorities == (10, 20, 30)
            await ClockCycles(mif.clk, self.cfg.dprio_reg_write_delay)
            await sequencer.write_ctrl_reg(True, MarbMode.DYNAMIC)

            for _ in range(2):
                await self.respond(read_data=0xFF)
            await tasks[1]
            assert int((await tasks[2]).data) == 0xFF
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()


@pyuvm.test()
class cl_marb_reconfigure_test(cl_marb_tb_base_test):
    async def run_phase(self):
        self.raise_objection()
        try:
            await super().run_phase()
            sequence = cl_marb_reconfigure_seq.create("reconfigure_sequence")
            await with_timeout(
                sequence.start(self.marb_tb_env.virtual_sequencer), 20, "us"
            )
        finally:
            self.drop_objection()

    def report_phase(self):
        assert self.marb_tb_env.scoreboard.success == 3
        super().report_phase()
