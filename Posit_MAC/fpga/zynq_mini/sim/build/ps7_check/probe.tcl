create_project -in_memory -part xc7z020clg400-2
create_bd_design test_ps7
set ps7 [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 processing_system7_0]

set fp [open "C:/HCMUT/HK261/Do an 2/Posit_MAC/fpga/zynq_mini/tcl/ps7_zynq_mini_cfg.tcl" r]
set content [read $fp]
close $fp

set drop_fp [open "C:/HCMUT/HK261/Do an 2/Posit_MAC/fpga/zynq_mini/sim/build/ps7_check/dropped_keys.txt" w]
set ok_cnt 0
set drop_cnt 0
foreach line [split $content "\n"] {
    set t [string trim $line]
    if {[string match "CONFIG.PCW_*" $t]} {
        set sp [string first " " $t]
        set key [string range $t 0 [expr {$sp - 1}]]
        set lb [string first "\{" $t]
        set rb [string last "\}" $t]
        set val [string range $t [expr {$lb + 1}] [expr {$rb - 1}]]
        if {[catch {set_property $key $val $ps7} err]} {
            puts "REJECTED $key = $val : $err"
            puts $drop_fp $key
            incr drop_cnt
        } else {
            incr ok_cnt
        }
    }
}
close $drop_fp
puts "PROBE_SUMMARY ok=$ok_cnt dropped=$drop_cnt"
