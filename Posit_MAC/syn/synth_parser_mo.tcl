# Standalone MAC-F-MO parser netlist with hierarchy preserved for schematic viewing.
set root [file dirname [file dirname [file normalize [info script]]]]
set output_dir [file normalize [pwd]]
set top posit_parser_mul_mo
set part xc7a35tcpg236-1

set_param general.maxThreads 4
create_project -in_memory -part $part
set_property include_dirs [list [file join $root rtl]] [current_fileset]

foreach source {
    rtl/mac_f_mo/dyn_left_shifter.sv
    rtl/mac_f_mo/posit_parser_f_regime_lod.sv
    rtl/mac_f_mo/posit_parser_mul_mo.sv
} {
    read_verilog -sv [list [file join $root $source]]
}

synth_design -top $top -part $part -mode out_of_context -flatten_hierarchy none
write_checkpoint -force [file join $output_dir ${top}_synth.dcp]
write_verilog -force -mode funcsim [file join $output_dir ${top}_netlist.v]
report_utilization -file [file join $output_dir ${top}_utilization.rpt]
report_utilization -hierarchical -file [file join $output_dir ${top}_hierarchy.rpt]
