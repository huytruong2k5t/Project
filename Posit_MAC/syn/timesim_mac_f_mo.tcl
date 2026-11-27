# Plan 10 M3: Export raw post-route Verilog timesim netlist + SDF (slow corner, max) and clock insertion bounds.
# Usage: vivado -mode batch -nojournal -source syn/timesim_mac_f_mo.tcl -tclargs <out_dir> <ckpt_label> <dcp> [...]

if {[llength $argv] < 3 || [llength $argv] > 7} {
    error "Expected 3..7 args: out_dir ckpt_label dcp ..."
}

set script_dir [file dirname [file normalize [info script]]]
set repo_root  [file normalize [file join $script_dir ..]]

proc resolve_repo_path {root p} {
    set s [string trim $p]
    if {[file pathtype $s] eq "absolute"} {
        return [file normalize $s]
    }
    return [file normalize [file join $root $s]]
}

# Measure min/median/max clock insertion delay (clk -> FF/C) from routed SDF so TB samples strictly before
# the earliest FF clock arrival and drives inputs strictly after the latest FF clock arrival + max $hold.
proc extract_sdf_clk_delay_ps {sdf_path} {
    set fp [open $sdf_path r]
    set txt [read $fp]
    close $fp

    set clk_buf_in_ps 0.0
    if {[regexp {\(INTERCONNECT\s+clk\s+u_clk/I\s+\(([0-9.]+):([0-9.]+):([0-9.]+)\)} $txt -> r0 r1 r2]} {
        set clk_buf_in_ps $r2
    } elseif {[regexp {\(INTERCONNECT\s+clk\s+[^/]+/I\s+\(([0-9.]+):([0-9.]+):([0-9.]+)\)} $txt -> r0 r1 r2]} {
        set clk_buf_in_ps $r2
    }

    set bufg_ps 96.0
    if {[regexp {\(CELLTYPE\s+"BUFG"\).*?\(IOPATH\s+I\s+O\s+\(([0-9.]+):([0-9.]+):([0-9.]+)\)} $txt -> b0 b1 b2]} {
        set bufg_ps $b2
    }

    set leaf_delays {}
    foreach {full d0 d1 d2} [regexp -all -inline {\(INTERCONNECT\s+clk_core\s+\S+/C\s+\(([0-9.]+):([0-9.]+):([0-9.]+)\)} $txt] {
        lappend leaf_delays $d2
    }
    if {[llength $leaf_delays] == 0} {
        foreach {full d0 d1 d2} [regexp -all -inline {\(INTERCONNECT\s+\S*u_clk/O\s+\S+/C\s+\(([0-9.]+):([0-9.]+):([0-9.]+)\)} $txt] {
            lappend leaf_delays $d2
        }
    }
    if {[llength $leaf_delays] > 0} {
        set sorted [lsort -real $leaf_delays]
        set mid [expr {[llength $sorted] / 2}]
        set min_leaf_ps [lindex $sorted 0]
        set med_leaf_ps [lindex $sorted $mid]
        set max_leaf_ps [lindex $sorted end]
        set sample_shift_ps [expr {int(floor($clk_buf_in_ps + $bufg_ps + $min_leaf_ps - 200.0))}]
        if {$sample_shift_ps < 0} {
            set sample_shift_ps 0
        }
        set drive_shift_ps [expr {int(ceil($clk_buf_in_ps + $bufg_ps + $max_leaf_ps + 320.0))}]
        return [list $sample_shift_ps $drive_shift_ps [llength $leaf_delays] $clk_buf_in_ps $bufg_ps $min_leaf_ps $med_leaf_ps $max_leaf_ps]
    }
    return [list 1500 2300 0 $clk_buf_in_ps $bufg_ps 0.0 0.0 0.0]
}

set out_dir    [resolve_repo_path $repo_root [lindex $argv 0]]
set ckpt_label [string trim [lindex $argv 1]]
set dcp        [resolve_repo_path $repo_root [lindex $argv 2]]

if {![file isfile $dcp]} {
    error "Missing routed checkpoint: $dcp"
}

set work_dir [file join $out_dir $ckpt_label]
file mkdir $work_dir
set orig_pwd [pwd]
cd $work_dir

puts "=== \[M3 EXPORT\] TIMESIM NETLIST + SDF (SLOW/MAX): $ckpt_label ==="
open_checkpoint $dcp
report_utilization -file util.rpt
report_timing_summary -delay_type min_max -file timing_check.rpt
write_verilog -mode timesim -nolib -sdf_anno true -sdf_file "netlist_timesim.sdf" -force "netlist_timesim.v"
write_sdf -mode timesim -process_corner slow -force "netlist_timesim.sdf"
close_project

set clk_info [extract_sdf_clk_delay_ps "netlist_timesim.sdf"]
set sample_shift_ps [lindex $clk_info 0]
set drive_shift_ps  [lindex $clk_info 1]
set cfp [open "sdf_clock_delay_ps.txt" w]
puts $cfp "sample_shift_ps=$sample_shift_ps"
puts $cfp "drive_shift_ps=$drive_shift_ps"
puts $cfp "leaf_count=[lindex $clk_info 2]"
puts $cfp "clk_buf_in_ps=[lindex $clk_info 3]"
puts $cfp "bufg_ps=[lindex $clk_info 4]"
puts $cfp "min_leaf_ps=[lindex $clk_info 5]"
puts $cfp "median_leaf_ps=[lindex $clk_info 6]"
puts $cfp "max_leaf_ps=[lindex $clk_info 7]"
close $cfp
puts "INFO: Extracted SDF clock tree shifts: sample=${sample_shift_ps} ps, drive=${drive_shift_ps} ps ($clk_info)"

cd $orig_pwd
puts "TIMESIM_EXPORT_DONE ckpt=$ckpt_label"
exit
