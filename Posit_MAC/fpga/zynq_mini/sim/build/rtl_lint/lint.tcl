set repo "C:/HCMUT/HK261/Do an 2/Posit_MAC"
create_project -in_memory -part xc7z020clg400-2

set fp [open "$repo/fpga/zynq_mini/rtl/posit_mac_axi.f" r]
set lines [split [read $fp] "\n"]
close $fp

set sv_files {}
set v_files {}
foreach line $lines {
    set t [string trim $line]
    if {$t eq ""} continue
    set full "$repo/$t"
    if {[string match "*.sv" $t]} {
        lappend sv_files $full
    } else {
        lappend v_files $full
    }
}

read_verilog -sv $sv_files
read_verilog $v_files
set_property include_dirs [list "$repo/rtl/mac_f_mo"] [current_fileset]

synth_design -rtl -top posit_mac_axi_top -part xc7z020clg400-2
puts "RTL_LINT_DONE"
