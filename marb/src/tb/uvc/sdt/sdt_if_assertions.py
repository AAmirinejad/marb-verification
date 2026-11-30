"""Clocked assertions for the SDT interface requirements PR1 through PR5."""

import cocotb
from cocotb.simtime import get_sim_time
from cocotb.triggers import Combine, ReadOnly, RisingEdge


class if_sdt_assert_check:
    def __init__(self, vif, name=None):
        self.vif = vif
        self.name = vif.name if name is None else name
        self.passed = True

    async def check_assertions(self):
        as_single_request = cocotb.start_soon(self.single_request())
        as_address_value = cocotb.start_soon(self.address_value())
        as_write_data_value = cocotb.start_soon(self.write_data_value())
        as_ack_value = cocotb.start_soon(self.ack_value())
        as_read_data_value = cocotb.start_soon(self.read_data_value())

        await Combine(
            as_single_request, as_address_value, as_write_data_value,
            as_ack_value, as_read_data_value,
        )

    async def single_request(self):
        """PR1 requires read and write requests to be mutually exclusive."""
        while True:
            await RisingEdge(self.vif.clk)
            await ReadOnly()
            if self.vif.rst.value != 0:
                continue

            try:
                assert not (self.vif.rd.value == 1 and self.vif.wr.value == 1), (
                    "PR1 - rd and wr are both asserted"
                )
            except AssertionError as msg:
                self.passed = False
                print(f"SDT on {self.name} at {get_sim_time('ns')} ns - {msg}")

    async def address_value(self):
        """PR2 requires a valid address during a request."""
        while True:
            await RisingEdge(self.vif.clk)
            await ReadOnly()
            if self.vif.rst.value != 0:
                continue

            try:
                if self.vif.rd.value == 1 or self.vif.wr.value == 1:
                    addr = self.vif.addr.value
                    assert addr.is_resolvable, f"PR2 - addr is unresolved during a request ({addr})"
            except AssertionError as msg:
                self.passed = False
                print(f"SDT on {self.name} at {get_sim_time('ns')} ns - {msg}")

    async def write_data_value(self):
        """PR3 requires valid data during a write."""
        while True:
            await RisingEdge(self.vif.clk)
            await ReadOnly()
            if self.vif.rst.value != 0:
                continue

            try:
                if self.vif.wr.value == 1:
                    data = self.vif.wr_data.value
                    assert data.is_resolvable, f"PR3 - wr_data is unresolved during a write ({data})"
            except AssertionError as msg:
                self.passed = False
                print(f"SDT on {self.name} at {get_sim_time('ns')} ns - {msg}")

    async def ack_value(self):
        """PR4 requires an active request whenever ACK is asserted."""
        while True:
            await RisingEdge(self.vif.clk)
            await ReadOnly()
            if self.vif.rst.value != 0:
                continue

            try:
                if self.vif.ack.value == 1:
                    assert self.vif.rd.value == 1 or self.vif.wr.value == 1, (
                        "PR4 - ack is asserted while rd and wr are both inactive"
                    )
            except AssertionError as msg:
                self.passed = False
                print(f"SDT on {self.name} at {get_sim_time('ns')} ns - {msg}")

    async def read_data_value(self):
        """PR5 requires valid data during an acknowledged read."""
        while True:
            await RisingEdge(self.vif.clk)
            await ReadOnly()
            if self.vif.rst.value != 0:
                continue

            try:
                if self.vif.rd.value == 1 and self.vif.ack.value == 1:
                    data = self.vif.rd_data.value
                    assert data.is_resolvable, (
                        f"PR5 - rd_data is unresolved during an acknowledged read ({data})"
                    )
            except AssertionError as msg:
                self.passed = False
                print(f"SDT on {self.name} at {get_sim_time('ns')} ns - {msg}")
