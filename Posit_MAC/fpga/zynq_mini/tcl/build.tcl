set script_dir [file dirname [file normalize [info script]]]
set repo_root  [file normalize [file join $script_dir ../../..]]

if {$argc >= 1} {
    set out_dir [file normalize [lindex $argv 0]]
} else {
    set out_dir "C:/zynq/mo4_build"
}
file mkdir $out_dir
set proj_dir "$out_dir/proj"

create_project zynq_mini_mo4 $proj_dir -part xc7z020clg400-2 -force

# Read RTL filelist relative to Posit_MAC root
set fl_fp [open "$repo_root/fpga/zynq_mini/rtl/posit_mac_axi.f" r]
set fl_lines [split [read $fl_fp] "\n"]
close $fl_fp

set rtl_files {}
foreach line $fl_lines {
    set t [string trim $line]
    if {$t eq ""} continue
    lappend rtl_files "$repo_root/$t"
}
lappend rtl_files "$repo_root/rtl/mac_f_mo/posit_mac.vh"

add_files -norecurse -fileset sources_1 $rtl_files
set_property file_type {Verilog Header} [get_files -of_objects [get_filesets sources_1] *posit_mac.vh]
set_property include_dirs [list "$repo_root/rtl/mac_f_mo"] [get_filesets sources_1]

add_files -norecurse -fileset constrs_1 [list "$repo_root/fpga/zynq_mini/xdc/zynq_mini_led.xdc"]
update_compile_order -fileset sources_1

# Build Block Design
create_bd_design "design_1"

set ps7 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0]
source "$repo_root/fpga/zynq_mini/tcl/ps7_zynq_mini_cfg.tcl"

apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 -config { \
    make_external "FIXED_IO, DDR" \
    Master "Disable" \
    Slave "Disable" \
} $ps7

set ip_cell [create_bd_cell -type module -reference posit_mac_axi_top posit_mac_axi_top_0]
set rst_cell [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 rst_ps7_0_100M]
set smc_cell [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 axi_smc]
set_property -dict [list CONFIG.NUM_SI {1}] $smc_cell

connect_bd_net \
    [get_bd_pins processing_system7_0/FCLK_CLK0] \
    [get_bd_pins processing_system7_0/M_AXI_GP0_ACLK] \
    [get_bd_pins rst_ps7_0_100M/slowest_sync_clk] \
    [get_bd_pins axi_smc/aclk] \
    [get_bd_pins posit_mac_axi_top_0/aclk]

connect_bd_net \
    [get_bd_pins processing_system7_0/FCLK_RESET0_N] \
    [get_bd_pins rst_ps7_0_100M/ext_reset_in]

connect_bd_net \
    [get_bd_pins rst_ps7_0_100M/peripheral_aresetn] \
    [get_bd_pins axi_smc/aresetn] \
    [get_bd_pins posit_mac_axi_top_0/aresetn]

connect_bd_intf_net [get_bd_intf_pins processing_system7_0/M_AXI_GP0] [get_bd_intf_pins axi_smc/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_smc/M00_AXI] [get_bd_intf_pins posit_mac_axi_top_0/s_axi]

create_bd_port -dir O -from 3 -to 0 led
connect_bd_net [get_bd_pins posit_mac_axi_top_0/led] [get_bd_ports led]

set seg [get_bd_addr_segs -of_objects [get_bd_intf_pins posit_mac_axi_top_0/s_axi]]
assign_bd_address -offset 0x43C00000 -range 0x00010000 -target_address_space [get_bd_addr_spaces processing_system7_0/Data] $seg -force

validate_bd_design
save_bd_design

set bd_file [get_files design_1.bd]
set_property synth_checkpoint_mode None $bd_file
generate_target all $bd_file
make_wrapper -files $bd_file -top -import
set_property top design_1_wrapper [current_fileset]
update_compile_order -fileset sources_1

# Synthesis & Implementation + Bitstream
launch_runs synth_1 -jobs 6
wait_on_run synth_1
set synth_status [get_property STATUS [get_runs synth_1]]
puts "SYNTH_STATUS=$synth_status"
if {![string match "*Complete*" $synth_status]} {
    error "Synthesis failed: $synth_status"
}

launch_runs impl_1 -to_step write_bitstream -jobs 6
wait_on_run impl_1
set impl_status [get_property STATUS [get_runs impl_1]]
puts "IMPL_STATUS=$impl_status"
if {![string match "*Complete*" $impl_status]} {
    error "Implementation/Bitstream failed: $impl_status"
}

open_run impl_1
report_timing_summary -file "$out_dir/timing_summary.rpt"
report_utilization -hierarchical -file "$out_dir/utilization.rpt"
report_drc -file "$out_dir/drc.rpt"

set wns [get_property SLACK [get_timing_paths -max_paths 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -hold]]
puts "H0_WNS=$wns"
puts "H0_WHS=$whs"

set bit_src "$proj_dir/zynq_mini_mo4.runs/impl_1/design_1_wrapper.bit"
file copy -force $bit_src "$out_dir/zynq_mini_mo4.bit"
write_hw_platform -fixed -include_bit -force -file "$out_dir/zynq_mini_mo4.xsa"
puts "H0_BUILD_DONE"
