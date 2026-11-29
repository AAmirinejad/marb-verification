import cocotb
from cocotb.triggers import ClockCycles, Combine, with_timeout

from cl_marb_common import MarbMode
from cl_marb_randomization import (
    cl_marb_random_config,
    create_random_client_request,
    create_random_mif_response,
)
from cl_marb_tb_base_seq import cl_marb_tb_base_seq


class cl_marb_random_seq(cl_marb_tb_base_seq):
    """Run constrained-random SDT traffic under several register configurations."""

    BATCH_COUNT = 10
    CLIENTS = (1, 2, 3)
    DEFAULT_RANDOMIZED_REQUESTS_PER_BATCH = 5

    def __init__(self, name="cl_marb_random_seq"):
        super().__init__(name)
        self.randomized_requests_per_batch = self.DEFAULT_RANDOMIZED_REQUESTS_PER_BATCH

    async def configure_batch(self, current_mode, config):
        """Program the next configuration with arbitration disabled."""
        await self.sequencer.write_ctrl_reg(False, current_mode)
        if config.mode == MarbMode.DYNAMIC:
            await self.sequencer.write_dprio_reg(config.prio0, config.prio1, config.prio2)
        if config.mode != current_mode:
            await self.sequencer.write_ctrl_reg(False, config.mode)
        if config.mode == MarbMode.DYNAMIC:
            await ClockCycles(self.cfg.mif_cfg.vif.clk, self.cfg.dprio_reg_write_delay)
        await self.sequencer.write_ctrl_reg(True, config.mode)

    async def respond_to_memory(self, request_count):
        """Supply one randomized MIF response per expected request."""
        for index in range(request_count):
            name = f"mif_response_{index}"
            item = create_random_mif_response(f"{name}_item")
            await self.sequencer.send_mif_response(item, name=name)

    async def run_client(self, client, batch_number, request_count):
        for index in range(request_count):
            name = f"batch_{batch_number}_cif{client}_request_{index}"
            request = create_random_client_request(name)
            await self.sequencer.send_client_request(client, request)

    async def run_batch(self, batch_number):
        request_count = self.randomized_requests_per_batch
        per_client, remainder = divmod(request_count, len(self.CLIENTS))
        tasks = [cocotb.start_soon(self.respond_to_memory(request_count))]
        tasks.extend(
            cocotb.start_soon(
                self.run_client(client, batch_number, per_client + (index < remainder))
            )
            for index, client in enumerate(self.CLIENTS)
        )
        try:
            # Scale the watchdog with the traffic count to catch a stalled handshake.
            timeout_ns = 200 * request_count
            await with_timeout(Combine(*tasks), timeout_ns, "ns")
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()

        # Wait for the final ACK and request to release before reconfiguring.
        await ClockCycles(self.cfg.mif_cfg.vif.clk, 1)

    async def body(self):
        await super().body()
        # Prepare the settings before traffic so the same seed gives the same
        # configurations when the traffic count changes.
        configurations = []
        for _ in range(self.BATCH_COUNT):
            config = cl_marb_random_config()
            config.randomize()
            configurations.append(config)

        current_mode = self.sequencer.reg_model.mode
        for batch_number, config in enumerate(configurations, start=1):
            self.sequencer.logger.info(
                f"Randomized batch {batch_number}/{self.BATCH_COUNT}: {config.mode.name}, "
                f"priorities ({config.prio0}, {config.prio1}, {config.prio2}), "
                f"{self.randomized_requests_per_batch} requests"
            )
            await self.configure_batch(current_mode, config)
            await self.run_batch(batch_number)
            self.sample_register_coverage()
            current_mode = config.mode

        await self.sequencer.write_ctrl_reg(False, current_mode)
