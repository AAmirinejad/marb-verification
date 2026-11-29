"""Constrained-random register settings and SDT stimulus for MARB."""

import vsc

from cl_marb_common import DPRIO_FIELD_WIDTH, MarbMode
from uvc.sdt import cl_sdt_seq_item, cl_sdt_single_seq


@vsc.randobj
class cl_marb_random_config:
    """Legal arbitration modes and the three dynamic priority fields."""

    def __init__(self):
        self.mode = vsc.rand_enum_t(MarbMode)
        self.prio0 = vsc.rand_bit_t(DPRIO_FIELD_WIDTH)
        self.prio1 = vsc.rand_bit_t(DPRIO_FIELD_WIDTH)
        self.prio2 = vsc.rand_bit_t(DPRIO_FIELD_WIDTH)


def create_random_client_request(name):
    """Generate an SDT request and its start delay."""
    sequence = cl_sdt_single_seq.create(name)
    with sequence.randomize_with() as request:
        request.s_item.no_producer_consumer_delays == 1
    return sequence


def create_random_mif_response(name):
    """Generate MIF read data and an ACK delay within the SDT limit."""
    item = cl_sdt_seq_item.create(name)
    # The SDT item's soft default would otherwise keep the extra delay at zero.
    item.c_default_consumer_delay_cycles.constraint_mode(False)
    with item.randomize_with() as response:
        response.no_producer_consumer_delays == 0
    return item
