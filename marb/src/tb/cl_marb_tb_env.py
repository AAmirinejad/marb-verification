import cocotb
from pyuvm import ConfigDB, uvm_env

from cl_marb_mif_crc_connector import cl_marb_mif_crc_connector
from cl_marb_ref_model import cl_marb_ref_model
from cl_marb_scb import cl_marb_scb
from cl_marb_tb_reg_model import cl_marb_tb_reg_model
from cl_marb_tb_virtual_sequencer import cl_marb_tb_virtual_sequencer
from cl_marb_timing_checker import cl_marb_timing_checker
from uvc.apb import cl_apb_agent, if_apb_assert_check
from uvc.sdt import cl_sdt_agent, if_sdt_assert_check
from uvc.ssdt import cl_ssdt_agent, if_ssdt_assert_check


class cl_marb_tb_env(uvm_env):
    def __init__(self, name, parent):
        super().__init__(name, parent)

        # Configuration object handle
        self.cfg = None

        # Virtual sequencer
        self.virtual_sequencer = None

        self.reg_model = None
        self.ref_model = None
        self.mif_crc_connector = None
        self.scoreboard = None


        self.apb_agent = None
        self.client1_agent = None
        self.client2_agent = None
        self.client3_agent = None
        self.mif_agent = None
        self.crc_agent = None

    def build_phase(self):
        self.logger.info("Start build_phase() -> MARB env")
        super().build_phase()

        # Get the configuration object
        self.cfg = ConfigDB().get(
            context    = self,
            inst_name  = "",
            field_name = "cfg",
        )

        # Create virtual_sequencer and pass handler to cfg
        ConfigDB().set(
            context    = self,
            inst_name  = "virtual_sequencer",
            field_name = "cfg",
            value      = self.cfg,
        )
        self.virtual_sequencer = cl_marb_tb_virtual_sequencer.create(
            name   = "virtual_sequencer",
            parent = self,
        )
        self.reg_model = cl_marb_tb_reg_model.create("reg_model", self)
        self.reg_model.vif = self.cfg.apb_cfg.vif
        self.ref_model = cl_marb_ref_model.create("ref_model", self)
        self.ref_model.sdt_cfg = self.cfg.client1_cfg
        self.mif_crc_connector = cl_marb_mif_crc_connector.create("mif_crc_connector", self)
        self.mif_crc_connector.sdt_cfg = self.cfg.mif_cfg
        # Extract the final connector pairs before the scoreboard writes its log.
        self.scoreboard = cl_marb_scb.create("scoreboard", self)


        # Instantiate the APB UVC and pass handler to cfg
        ConfigDB().set(
            context    = self,
            inst_name  = "apb_agent",
            field_name = "cfg",
            value      = self.cfg.apb_cfg,
        )
        self.apb_agent = cl_apb_agent.create(
            parent = self,
            name = "apb_agent",
        )

        # Publish a separate configuration at each agent's hierarchy path.
        for agent_name, agent_cfg in (
            ("client1_agent", self.cfg.client1_cfg),
            ("client2_agent", self.cfg.client2_cfg),
            ("client3_agent", self.cfg.client3_cfg),
            ("mif_agent", self.cfg.mif_cfg),
            ("crc_agent", self.cfg.crc_cfg),
        ):
            ConfigDB().set(
                context=self,
                inst_name=agent_name,
                field_name="cfg",
                value=agent_cfg,
            )

        # Each agent retrieves its configuration in its own build_phase().
        self.client1_agent = cl_sdt_agent.create("client1_agent", self)
        self.client2_agent = cl_sdt_agent.create("client2_agent", self)
        self.client3_agent = cl_sdt_agent.create("client3_agent", self)
        self.mif_agent = cl_sdt_agent.create("mif_agent", self)
        self.crc_agent = cl_ssdt_agent.create("crc_agent", self)

        # Assertions checkers

        self.assert_check_apb = if_apb_assert_check(
            vif = self.cfg.apb_cfg.vif,
        )
        self.assert_check_apb.cfg = self.cfg.apb_cfg
        self.sdt_assertions = [
            if_sdt_assert_check(cfg.vif)
            for cfg in (self.cfg.client1_cfg, self.cfg.client2_cfg, self.cfg.client3_cfg, self.cfg.mif_cfg)
        ]
        crc_vif = self.cfg.crc_cfg.vif
        self.assert_check_ssdt = if_ssdt_assert_check(vif=crc_vif, name=crc_vif.name)

        client_vifs = (self.cfg.client1_cfg.vif, self.cfg.client2_cfg.vif, self.cfg.client3_cfg.vif)
        self.timing_checker = cl_marb_timing_checker(client_vifs, self.cfg.mif_cfg.vif)

        self.logger.info("End build_phase() -> MARB env")

    def connect_phase(self):
        self.logger.info("Start connect_phase() -> MARB env")
        super().connect_phase()

        self.virtual_sequencer.apb_agent_sequencer = self.apb_agent.sequencer
        self.virtual_sequencer.reg_model = self.reg_model

        # Let virtual sequences coordinate the client and memory agents.
        self.virtual_sequencer.client1_sequencer = self.client1_agent.sequencer
        self.virtual_sequencer.client2_sequencer = self.client2_agent.sequencer
        self.virtual_sequencer.client3_sequencer = self.client3_agent.sequencer
        self.virtual_sequencer.mif_sequencer = self.mif_agent.sequencer
        # CRC is passive: its monitor observes output without a sequencer.

        clients = (self.client1_agent, self.client2_agent, self.client3_agent)
        for agent in clients:
            agent.ap.connect(self.ref_model.analysis_export)
        self.apb_agent.ap.connect(self.reg_model.analysis_export)

        self.mif_agent.ap.connect(self.mif_crc_connector.mif_fifo.analysis_export)
        self.crc_agent.ap.connect(self.mif_crc_connector.crc_fifo.analysis_export)
        self.ref_model.ap.connect(self.scoreboard.ref_fifo.analysis_export)
        self.mif_crc_connector.ap.connect(self.scoreboard.consumer_fifo.analysis_export)

        self.timing_checker.reg_model = self.reg_model

        self.logger.info("End connect_phase() -> MARB env")

    async def run_phase(self):

        cocotb.start_soon(self.assert_check_apb.check_assertions())
        cocotb.start_soon(self.assert_check_ssdt.check_assertions())
        cocotb.start_soon(self.timing_checker.check_assertions())
        for checker in self.sdt_assertions:
            cocotb.start_soon(checker.check_assertions())

    def check_phase(self):
        assert self.assert_check_apb.passed, "APB IF assertions failed"
        assert self.assert_check_ssdt.passed, "sSDT IF assertions failed on CRC"
        failed = [checker.name for checker in self.sdt_assertions if not checker.passed]
        assert not failed, f"SDT IF assertions failed on {', '.join(failed)}"
        self.timing_checker.check_results()
