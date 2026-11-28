from pyuvm import uvm_active_passive_enum, uvm_object

from uvc import apb, sdt, ssdt


class cl_marb_tb_config(uvm_object):
    def __init__(self, name="cl_marb_tb_config"):
        super().__init__(name)

        # Existing APB configuration
        self.apb_cfg = apb.cl_apb_config.create("apb_cfg")

        # Client configurations follow specification CIF1/CIF2/CIF3 naming.
        self.client1_cfg = sdt.cl_sdt_config.create("client1_cfg")
        self.client2_cfg = sdt.cl_sdt_config.create("client2_cfg")
        self.client3_cfg = sdt.cl_sdt_config.create("client3_cfg")

        for cfg in (
            self.client1_cfg,
            self.client2_cfg,
            self.client3_cfg,
        ):
            cfg.driver = sdt.DriverType.PRODUCER

        # Memory interface (MIF) responder configuration
        self.mif_cfg = sdt.cl_sdt_config.create("mif_cfg")
        self.mif_cfg.driver = sdt.DriverType.CONSUMER

        # CRC observation requires a monitor and coverage, without a driver.
        self.crc_cfg = ssdt.cl_ssdt_config.create("crc_cfg")
        self.crc_cfg.driver_type = ssdt.DriverType.CONSUMER
        self.crc_cfg.is_active = (
            uvm_active_passive_enum.UVM_PASSIVE
        )

        # Delay to avoid a hazard when updating the dynamic priority
        self.dprio_reg_write_delay = 6
