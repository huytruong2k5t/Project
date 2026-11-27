# Example: vivado -mode batch -source scripts/vivado_preroute.tcl -tclargs nf
source [file join [file dirname [info script]] bench.tcl]
if {[llength $argv] != 1} { error "Expected one variant: nf, f, quire" }
set variant [lindex $argv 0]
lassign [benchmark_design $variant] top sources
set part xc7a35tcpg236-1
set out [file join $bundle_root results vivado $variant]
file mkdir $out
file delete [file join $out status.txt]

set_param general.maxThreads 4
create_project -in_memory -part $part
set_property include_dirs [list [file join $bundle_root rtl]] [current_fileset]
foreach path $sources { read_verilog -sv [list $path] }
foreach xdc {a35t_clock.xdc a35t_benchmark_100mhz.xdc vivado_ooc.xdc} {
    read_xdc [list [file join $bundle_root constraints $xdc]]
}
synth_design -top $top -part $part -mode out_of_context -flatten_hierarchy rebuilt \
    -max_dsp 0 -max_bram 0

set clocks [get_clocks]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "clk" ||
    abs([get_property PERIOD $clocks] - 10.0) > 0.000001} {
    error "Expected a single clock named clk with period 10 ns"
}
set unexpected [get_cells -quiet -hier -filter {
    IS_BLACKBOX || REF_NAME =~ BUFG* || REF_NAME =~ IBUF* || REF_NAME =~ OBUF* ||
    REF_NAME =~ DSP48* || REF_NAME =~ RAMB*
}]
if {[llength $unexpected]} { error "Unexpected primitives or black boxes: $unexpected" }

report_clocks -file [file join $out clocks.rpt]
report_utilization -file [file join $out utilization.rpt]
source [file join $bundle_root scripts vivado_timing_reports.tcl]
config_timing_corners -corner Slow -delay_type min_max
write_xdc -force [file join $out effective_constraints.xdc]
write_checkpoint -force [file join $out synthesis.dcp]
set status [open [file join $out status.txt] w]
puts $status "SYNTHESIS_COMPLETE tool=Vivado version=[version -short] part=$part top=$top"
close $status
close_project
