from cocotb.triggers import RisingEdge
from pyuvm import uvm_root

from cl_marb_common import MarbMode


def _bit_is_one(signal):
    """Safely read a 1-bit cocotb signal as bool."""
    if signal is None or signal.value is None:
        return False
    try:
        return bool(int(signal.value))
    except ValueError:
        return False


def _int_val(signal):
    """Safely read a multi-bit cocotb signal as int, or None if X/Z."""
    if signal is None or signal.value is None:
        return None
    try:
        return int(signal.value)
    except ValueError:
        return None


class cl_marb_timing_checker:
    """Pin/cycle-level timing and arbitration checker for Memory Arbiter (A7)."""

    DPRIO_UPDATE_CYCLES = 6

    def __init__(self, client_vifs, mif_vif, reg_model=None, name="marb_timing_checker"):
        if len(client_vifs) != 3:
            raise ValueError("Expected exactly 3 client SDT interfaces")
        self.name = name
        self.client_vifs = list(client_vifs)
        self.mif_vif = mif_vif
        self.reg_model = reg_model
        self.clk = self.mif_vif.clk
        self.rst = self.mif_vif.rst

        self.passed = True
        self.active_service_client = None  # Index 0..2 while a MIF op is in progress
        self._last_observed_prios = None
        self._prio_update_countdown = 0
        self._pending_prio_apply_on_dynamic = False

    def _fail(self, msg):
        self.passed = False
        uvm_root().logger.error(f"[{self.name}] {msg}")

    def _reset_state(self):
        self.active_service_client = None
        self._last_observed_prios = None
        self._prio_update_countdown = 0
        self._pending_prio_apply_on_dynamic = False

    def _requesting_clients(self):
        """Return indices (0, 1, 2) of clients currently asserting rd or wr."""
        reqs = []
        for idx, cif in enumerate(self.client_vifs):
            if _bit_is_one(cif.rd) or _bit_is_one(cif.wr):
                reqs.append(idx)
        return reqs

    def _acked_clients(self):
        """Return indices (0, 1, 2) of clients receiving ack on this cycle."""
        return [idx for idx, cif in enumerate(self.client_vifs) if _bit_is_one(cif.ack)]

    def _update_priority_timing(self):
        """Track the 6-cycle dynamic priority update delay after register changes."""
        if self.reg_model is None:
            return

        prios = self.reg_model.priorities
        if self._last_observed_prios is None:
            self._last_observed_prios = prios
        elif prios != self._last_observed_prios:
            self._last_observed_prios = prios
            self._prio_update_countdown = self.DPRIO_UPDATE_CYCLES
            self._pending_prio_apply_on_dynamic = True

        # Countdown advances once priorities are updated in dynamic mode
        if self.reg_model.mode == MarbMode.DYNAMIC and self._pending_prio_apply_on_dynamic:
            if self._prio_update_countdown > 0:
                self._prio_update_countdown -= 1
            if self._prio_update_countdown == 0:
                self._pending_prio_apply_on_dynamic = False

    def _expected_winner(self, req_clients):
        """Pick expected client index (0..2) from req_clients given mode & priorities."""
        if not req_clients:
            return None

        if self.reg_model is None or self.reg_model.mode == MarbMode.STATIC:
            # Static priority: CIF1 (0) > CIF2 (1) > CIF3 (2)
            return min(req_clients)

        # Dynamic priority: highest priority value wins; ties break by lowest index
        prios = self.reg_model.priorities
        return max(req_clients, key=lambda idx: (prios[idx], -idx))

    async def check_assertions(self):
        while True:
            await RisingEdge(self.clk)

            if _bit_is_one(self.rst):
                self._reset_state()
                continue

            self._update_priority_timing()

            reqs = self._requesting_clients()
            client_acks = self._acked_clients()
            mif_rd = _bit_is_one(self.mif_vif.rd)
            mif_wr = _bit_is_one(self.mif_vif.wr)
            mif_ack = _bit_is_one(self.mif_vif.ack)
            mif_active_req = mif_rd or mif_wr

            # DR08: At most one CIF may be ACK'ed in the same clock cycle
            if len(client_acks) > 1:
                self._fail(f"Multiple CIFs ACK'ed on same clock cycle: clients={client_acks}")

            # Disabled arbiter should not grant/ACK new transactions
            if self.reg_model is not None and not self.reg_model.enable:
                if mif_ack or client_acks:
                    self._fail(
                        f"ACK asserted while MARB disabled: mif_ack={mif_ack}, client_acks={client_acks}"
                    )
                continue

            # If a client transaction is already in flight on MIF, don't swap winner mid-service
            if self.active_service_client is not None:
                if not mif_active_req and not mif_ack:
                    self._fail(
                        f"MIF request dropped before completion while serving client {self.active_service_client}"
                    )
                if mif_ack:
                    self.active_service_client = None
                continue

            # When a new MIF request is asserted and reqs are present, verify winner
            if mif_active_req and reqs:
                expected = self._expected_winner(reqs)
                mif_addr = _int_val(self.mif_vif.addr)

                # Match MIF request against requesting clients (by op type and/or addr if available)
                matching_clients = []
                for idx in reqs:
                    cif = self.client_vifs[idx]
                    same_op = (mif_rd and _bit_is_one(cif.rd)) or (mif_wr and _bit_is_one(cif.wr))
                    cif_addr = _int_val(cif.addr)
                    same_addr = (mif_addr is None or cif_addr is None or mif_addr == cif_addr)
                    if same_op and same_addr:
                        matching_clients.append(idx)

                if matching_clients and expected not in matching_clients:
                    self._fail(
                        f"Arbitration mismatch: expected client {expected} among reqs={reqs} "
                        f"(mode={self.reg_model.mode if self.reg_model else 'N/A'}, "
                        f"prios={self.reg_model.priorities if self.reg_model else 'N/A'}), "
                        f"but MIF matches clients={matching_clients}"
                    )

                if not mif_ack:
                    self.active_service_client = expected if expected in matching_clients else (
                        matching_clients[0] if matching_clients else expected
                    )