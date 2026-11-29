"""SDT transaction extended with the CRC checksum for A6 comparisons."""

from uvc.sdt import cl_sdt_seq_item


class cl_marb_seq_item(cl_sdt_seq_item):
    def __init__(self, name="marb_item", addr_width=8, data_width=8):
        super().__init__(name, addr_width=addr_width, data_width=data_width)
        self.checksum = 0
        self.checksum_time_ns = None

    @classmethod
    def from_sdt(cls, item, checksum, addr_width, data_width, *, checksum_time_ns=None):
        result = cls(item.get_name(), addr_width, data_width)
        result.access = item.access
        result.addr = item.addr
        result.data = item.data
        result.checksum = int(checksum)
        result.checksum_time_ns = checksum_time_ns
        return result

    def do_copy(self, other):
        super().do_copy(other)
        self.checksum = other.checksum
        self.checksum_time_ns = other.checksum_time_ns

    def __eq__(self, other):
        return (
            isinstance(other, cl_marb_seq_item)
            and super().__eq__(other)
            and self.checksum == other.checksum
        )

    def __str__(self):
        return f"{super().__str__()}, checksum={self.checksum:#04x}"
