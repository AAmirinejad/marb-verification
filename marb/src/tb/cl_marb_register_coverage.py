"""Functional coverage of exercised MARB register configurations."""

import vsc

from cl_marb_common import DPRIO_FIELD_MASK, DPRIO_FIELD_WIDTH, MarbMode


@vsc.covergroup
class covergroup_registers:
    def __init__(self, name):
        self.options.name = name

        self.with_sample(
            enable=vsc.bit_t(1),
            mode=vsc.bit_t(2),
            prio0=vsc.bit_t(DPRIO_FIELD_WIDTH),
            prio1=vsc.bit_t(DPRIO_FIELD_WIDTH),
            prio2=vsc.bit_t(DPRIO_FIELD_WIDTH),
        )

        self.cp_enable = vsc.coverpoint(
            self.enable,
            bins={"disabled": vsc.bin(0), "enabled": vsc.bin(1)},
        )
        self.cp_mode = vsc.coverpoint(
            self.mode,
            iff=self.enable == 1,
            bins={
                "static": vsc.bin(int(MarbMode.STATIC)),
                "dynamic": vsc.bin(int(MarbMode.DYNAMIC)),
            },
        )
        self.cp_prio0 = self._priority_coverpoint(self.prio0)
        self.cp_prio1 = self._priority_coverpoint(self.prio1)
        self.cp_prio2 = self._priority_coverpoint(self.prio2)
        self.cross_enable_mode = vsc.cross([self.cp_enable, self.cp_mode])

    def _priority_coverpoint(self, priority):
        return vsc.coverpoint(
            priority,
            iff=lambda: self.enable == 1 and self.mode == MarbMode.DYNAMIC,
            bins={
                "zero": vsc.bin(0),
                "low": vsc.bin([1, 84]),
                "medium": vsc.bin([85, 169]),
                "high": vsc.bin([170, 254]),
                "maximum": vsc.bin(DPRIO_FIELD_MASK),
            },
        )
