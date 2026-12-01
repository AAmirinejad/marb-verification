from dataclasses import dataclass

from cocotb.triggers import ReadOnly, RisingEdge
from pyuvm import uvm_root

from cl_marb_common import MarbMode


@dataclass(frozen=True)
class _Request:
    read: bool
    write: bool
    address: int | None


def _read_request(vif):
    read = vif.rd.value == 1
    write = vif.wr.value == 1
    if not (read or write):
        return None

    address = vif.addr.value
    return _Request(read, write, int(address) if address.is_resolvable else None)


class cl_marb_timing_checker:
    """Check grant selection and ACK routing at the CIF and MIF pins."""

    def __init__(self, client_vifs, mif_vif, reg_model=None, name="marb_timing_checker"):
        if len(client_vifs) != 3:
            raise ValueError("Expected exactly 3 client SDT interfaces")
        self.name = name
        self.client_vifs = list(client_vifs)
        self.mif_vif = mif_vif
        self.reg_model = reg_model
        self.clk = mif_vif.clk
        self.rst = mif_vif.rst

        self.passed = True
        self.grants_checked = 0
        self.acks_checked = 0
        self.active_service_client = None
        self._active_request = None

    def _fail(self, msg):
        self.passed = False
        uvm_root().logger.error(f"[{self.name}] {msg}")

    def _clear_grant(self):
        self.active_service_client = None
        self._active_request = None

    def _check_ack(self, mif_ack, client_acks):
        if not mif_ack:
            if client_acks:
                self._fail(f"CIF ACKs {client_acks} without a MIF ACK")
            return

        self.acks_checked += 1
        client = self.active_service_client
        if client is None:
            self._fail("MIF ACK without an active grant")
        elif client_acks != [client]:
            self._fail(f"MIF ACK expected on CIF{client}, observed CIF ACKs {client_acks}")
        self._clear_grant()

    def _check_grant(self, pending, actual):
        self.grants_checked += 1
        if self.reg_model is not None and not self.reg_model.enable:
            self._fail(f"New MIF grant while MARB is disabled: {actual}")
            return
        if not pending:
            self._fail(f"New MIF grant with no CIF request at the grant edge: {actual}")
            return

        # Dynamic traffic starts after the programmed DPRIO order has settled.
        if self.reg_model is not None and self.reg_model.mode == MarbMode.DYNAMIC:
            priorities = self.reg_model.priorities
            client = max(pending, key=lambda source: (priorities[source - 1], -source))
        else:
            client = min(pending)

        expected = pending[client]
        self.active_service_client = client
        self._active_request = actual
        if actual != expected:
            self._fail(
                f"Arbitration mismatch at grant: expected CIF{client} {expected} "
                f"from pending CIFs {list(pending)}, observed MIF {actual}"
            )

    async def check_assertions(self):
        while True:
            await RisingEdge(self.clk)
            if self.rst.value != 0:
                self._clear_grant()
                continue

            # Capture CIF requests before the RTL and drivers react to this edge.
            pending = {
                source: request
                for source, vif in enumerate(self.client_vifs, start=1)
                if (request := _read_request(vif)) is not None
            }
            mif_before = _read_request(self.mif_vif)
            mif_ack = self.mif_vif.ack.value == 1
            client_acks = [
                source for source, vif in enumerate(self.client_vifs, start=1)
                if vif.ack.value == 1
            ]
            self._check_ack(mif_ack, client_acks)

            await ReadOnly()
            if self.rst.value != 0:
                self._clear_grant()
                continue

            mif_after = _read_request(self.mif_vif)
            if self._active_request is not None:
                if mif_after != self._active_request:
                    self._fail(f"MIF request changed before ACK for CIF{self.active_service_client}")
            elif mif_before is None and mif_after is not None:
                # The APB monitor publishes the write by ReadOnly. At this edge
                # that value reflects the configuration used by the RTL for the grant.
                self._check_grant(pending, mif_after)

    def check_results(self):
        uvm_root().logger.info(
            f"[{self.name}] Checked {self.grants_checked} grants and {self.acks_checked} MIF ACKs"
        )
        assert self.passed, "A7 timing assertions failed"
        assert self.active_service_client is None, (
            f"A7 timing checker has an unacknowledged grant for CIF{self.active_service_client}"
        )
