create_project -in_memory -part xc7z020clg400-2
create_bd_design test_ps7
set DDR [create_bd_intf_port -mode Master -vlnv xilinx.com:interface:ddrx_rtl:1.0 DDR]
set FIXED_IO [create_bd_intf_port -mode Master -vlnv xilinx.com:display_processing_system7:fixedio_rtl:1.0 FIXED_IO]
set processing_system7_0 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0]

source "C:/HCMUT/HK261/Do an 2/Posit_MAC/fpga/zynq_mini/tcl/ps7_zynq_mini_cfg.tcl"

connect_bd_intf_net [get_bd_intf_ports DDR] [get_bd_intf_pins processing_system7_0/DDR]
connect_bd_intf_net [get_bd_intf_ports FIXED_IO] [get_bd_intf_pins processing_system7_0/FIXED_IO]
connect_bd_net [get_bd_pins processing_system7_0/FCLK_CLK0] [get_bd_pins processing_system7_0/M_AXI_GP0_ACLK]

validate_bd_design

foreach p {
    CONFIG.PCW_UIPARAM_DDR_MEMORY_TYPE
    CONFIG.PCW_UIPARAM_DDR_PARTNO
    CONFIG.PCW_UIPARAM_DDR_BUS_WIDTH
    CONFIG.PCW_UART1_PERIPHERAL_ENABLE
    CONFIG.PCW_UART1_UART1_IO
    CONFIG.PCW_UART1_BAUD_RATE
    CONFIG.PCW_PRESET_BANK0_VOLTAGE
    CONFIG.PCW_PRESET_BANK1_VOLTAGE
    CONFIG.PCW_USE_M_AXI_GP0
    CONFIG.PCW_EN_CLK0_PORT
    CONFIG.PCW_EN_RST0_PORT
    CONFIG.PCW_FPGA_FCLK0_ENABLE
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ
    CONFIG.PCW_ACT_FPGA0_PERIPHERAL_FREQMHZ
    CONFIG.PCW_ENET0_PERIPHERAL_ENABLE
    CONFIG.PCW_SD0_PERIPHERAL_ENABLE
    CONFIG.PCW_QSPI_PERIPHERAL_ENABLE
} {
    puts "CHECK $p = [get_property $p $processing_system7_0]"
}
puts "PIN_FCLK_CLK0 = [get_bd_pins processing_system7_0/FCLK_CLK0]"
puts "PIN_FCLK_RESET0_N = [get_bd_pins processing_system7_0/FCLK_RESET0_N]"
puts "INTF_M_AXI_GP0 = [get_bd_intf_pins processing_system7_0/M_AXI_GP0]"
puts "PS7_VALIDATE_OK"
