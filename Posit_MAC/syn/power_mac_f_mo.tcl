# Open routed 10 ns checkpoints of mo1/mo2/mo4 and measure 100 MHz vectorless dynamic power + hierarchical utilization.
# Usage: vivado -mode batch -nojournal -source syn/power_mac_f_mo.tcl -tclargs <out_dir>

if {[llength $argv] != 1} {
    error "Expected 1 argument: out_dir (e.g. results/mac_f_mo_ppa_20261120)"
}

set repo_root [file normalize [file join [file dirname [info script]] ..]]
set raw_out   [string trim [lindex $argv 0]]
if {[file pathtype $raw_out] eq "absolute"} {
    set out_dir [file normalize $raw_out]
} else {
    set out_dir [file normalize [file join $repo_root $raw_out]]
}

set run_ids {
    mo1_10p000_A_Default_Default_po0
    mo2_10p000_A_Default_Default_po0
    mo4_10p000_A_Default_Default_po0
}

foreach rid $run_ids {
    set run_dir [file join $out_dir $rid]
    set dcp     [file join $run_dir "routed.dcp"]
    if {![file isfile $dcp]} {
        error "Missing routed checkpoint: $dcp"
    }

    puts "=== POWER & HIER UTIL: $rid ==="
    open_checkpoint $dcp
    report_power -file [file join $run_dir "power_100mhz.rpt"]
    report_utilization -hierarchical -hierarchical_depth 6 -file [file join $run_dir "util_hier.rpt"]

    set mul_cells [lsort [get_cells -hier -quiet -filter {REF_NAME =~ "*mul_iter_core*" || ORIG_REF_NAME =~ "*mul_iter_core*"}]]
    set inst_fp [open [file join $run_dir "mul_core_instances.txt"] w]
    foreach c $mul_cells {
        set ref_name [get_property REF_NAME $c]
        set orig_name ""
        catch {set orig_name [get_property ORIG_REF_NAME $c]}
        puts $inst_fp "$c|REF_NAME=$ref_name|ORIG_REF_NAME=$orig_name"
    }
    close $inst_fp

    close_project
}

puts "POWER_MAC_F_MO_DONE out_dir=$out_dir"
exit
