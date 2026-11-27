# Parameterized OOC synthesis + placement + optional phys_opt_design + routing for multi-strategy PnR sweep.
# Arguments: variant period_ns io_mode place_dir route_dir physopt
# Example:   -tclargs f 6.500 A Explore Explore 1

# Variant mapping table (extended by Plan 3 for mo1/mo2/mo4 without changing flow below)
set VARIANT_TABLE [dict create \
    f   [dict create filelist "rtl/mac_active.f"      top "week13_fused_ppa_top" top_file "tb/week13_fused_ppa_top.sv" generics {}] \
    nf  [dict create filelist "rtl/mac_active.f"      top "prepack_nf_ppa_top"   top_file "tb/prepack_nf_ppa_top.sv"   generics {}] \
    mo1 [dict create filelist "rtl/mac_f_mo_active.f" top "mac_f_mo_ppa_top"     top_file "tb/mac_f_mo_ppa_top.sv"     generics {LANES=1}] \
    mo2 [dict create filelist "rtl/mac_f_mo_active.f" top "mac_f_mo_ppa_top"     top_file "tb/mac_f_mo_ppa_top.sv"     generics {LANES=2}] \
    mo4 [dict create filelist "rtl/mac_f_mo_active.f" top "mac_f_mo_ppa_top"     top_file "tb/mac_f_mo_ppa_top.sv"     generics {LANES=4}] \
]

if {[llength $argv] != 6} {
    error "Expected 6 arguments: variant period_ns io_mode place_dir route_dir physopt"
}

set variant   [string trim [lindex $argv 0]]
set period_in [string trim [lindex $argv 1]]
set io_mode   [string trim [lindex $argv 2]]
set place_dir [string trim [lindex $argv 3]]
set route_dir [string trim [lindex $argv 4]]
set physopt   [string trim [lindex $argv 5]]

if {![dict exists $VARIANT_TABLE $variant]} {
    error "Invalid variant '$variant': expected one of {[dict keys $VARIANT_TABLE]}"
}
if {[catch {expr {double($period_in)}} period_val] || $period_val <= 0.0} {
    error "Invalid period_ns '$period_in': expected positive number"
}
set period_ns [format "%.3f" $period_val]
if {$io_mode ni {A B}} {
    error "Invalid io_mode '$io_mode': expected A or B"
}
if {$place_dir eq ""} {
    error "Invalid place_dir: must be non-empty"
}
if {$route_dir eq ""} {
    error "Invalid route_dir: must be non-empty"
}
if {$physopt ni {0 1}} {
    error "Invalid physopt '$physopt': expected 0 or 1"
}

proc dump_metrics_current {out_txt} {
    set p_all_max     [get_timing_paths -delay_type max -nworst 1 -max_paths 1]
    set p_all_min     [get_timing_paths -delay_type min -nworst 1 -max_paths 1]
    set p_r2r_clk_max [get_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -group clk -delay_type max -nworst 1 -max_paths 1]
    set p_r2r_any_max [get_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -delay_type max -nworst 1 -max_paths 1]
    set p_r2r_clk_min [get_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -group clk -delay_type min -nworst 1 -max_paths 1]

    set fp [open $out_txt w]
    foreach {lbl p} [list \
        "ALL_SETUP"         $p_all_max \
        "ALL_HOLD"          $p_all_min \
        "REG2REG_CLK_SETUP" $p_r2r_clk_max \
        "REG2REG_ANY_SETUP" $p_r2r_any_max \
        "REG2REG_CLK_HOLD"  $p_r2r_clk_min \
    ] {
        if {[llength $p] > 0} {
            set sl  [get_property SLACK $p]
            set req [get_property REQUIREMENT $p]
            set dp  [get_property DATAPATH_DELAY $p]
            set lv  [get_property LOGIC_LEVELS $p]
            set grp [get_property GROUP $p]
            set sp  [get_property STARTPOINT_PIN $p]
            set ep  [get_property ENDPOINT_PIN $p]
            puts $fp "$lbl|slack=$sl|req=$req|datapath=$dp|levels=$lv|group=$grp|start=$sp|end=$ep"
        } else {
            puts $fp "$lbl|EMPTY"
        }
    }
    close $fp
}

proc get_r2r_wns {} {
    set p [get_timing_paths -from [all_registers -clock_pins] -to [all_registers -data_pins] -group clk -delay_type max -nworst 1 -max_paths 1]
    if {[llength $p] > 0} {
        return [get_property SLACK $p]
    }
    return "EMPTY"
}

proc count_replicas {} {
    return [llength [get_cells -hier -quiet -filter {NAME =~ "*_replica*"}]]
}

proc count_lut_prims {} {
    return [llength [get_cells -hier -quiet -filter {IS_PRIMITIVE == 1 && PRIMITIVE_GROUP == LUT}]]
}

proc count_ff_prims {} {
    return [llength [get_cells -hier -quiet -filter {IS_PRIMITIVE == 1 && PRIMITIVE_GROUP == FLOP_LATCH}]]
}

set vcfg     [dict get $VARIANT_TABLE $variant]
set filelist [dict get $vcfg filelist]
set top      [dict get $vcfg top]
set top_file [dict get $vcfg top_file]
set generics [dict get $vcfg generics]

set root [file normalize [file join [file dirname [info script]] ..]]
set part xc7a35tcpg236-1
set_param general.maxThreads 4

create_project -in_memory -part $part
set_property include_dirs [list [file join $root rtl]] [current_fileset]

set list_file [open [file join $root $filelist] r]
set rtl [split [read $list_file] \n]
close $list_file
foreach path $rtl {
    set path [string trim $path]
    if {$path ne {} && [string index $path 0] ne "#"} {
        read_verilog -sv [list [file join $root $path]]
    }
}
read_verilog -sv [list [file join $root $top_file]]

set xdc_fp [open "constraints_used.xdc" w]
puts $xdc_fp "# Generated by syn/route_mac_pnr_sweep.tcl (A35T-C2 contract, period=$period_ns, io_mode=$io_mode)"
puts $xdc_fp "create_clock -name clk -period $period_ns \[get_ports clk\]"
puts $xdc_fp "set_clock_uncertainty -setup 0.100 \[get_clocks clk\]"
puts $xdc_fp "set_clock_uncertainty -hold 0.100 \[get_clocks clk\]"
if {$io_mode eq "A"} {
    puts $xdc_fp "set inputs \[get_ports -filter {DIRECTION == IN && NAME != clk}\]"
    puts $xdc_fp "set outputs \[get_ports -filter {DIRECTION == OUT}\]"
    puts $xdc_fp "set_input_delay -clock clk -max 2.500 \$inputs"
    puts $xdc_fp "set_input_delay -clock clk -min 2.500 \$inputs"
    puts $xdc_fp "set_output_delay -clock clk -max 0.500 \$outputs"
    puts $xdc_fp "set_output_delay -clock clk -min 0.000 \$outputs"
}
close $xdc_fp

read_xdc [list [file normalize "constraints_used.xdc"]]

set synth_cmd [list synth_design -top $top -part $part -mode out_of_context -flatten_hierarchy rebuilt -max_dsp 0 -max_bram 0]
foreach gen $generics {
    lappend synth_cmd -generic $gen
}
{*}$synth_cmd

set clocks [get_clocks]
if {[llength $clocks] != 1 || [get_property NAME $clocks] ne "clk" ||
    abs([get_property PERIOD $clocks] - double($period_ns)) > 0.000001} {
    error "Clock contract did not load (clocks=$clocks)"
}

report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file synthesis_timing.rpt
report_utilization -file synthesis_utilization.rpt
write_checkpoint -force synthesis.dcp

opt_design
place_design -directive $place_dir

if {$physopt == 1} {
    set pp_wns_before [get_r2r_wns]
    set pp_rep_before [count_replicas]
    set pp_lut_before [count_lut_prims]
    set pp_ff_before  [count_ff_prims]

    phys_opt_design -directive AggressiveExplore

    set pp_wns_after [get_r2r_wns]
    set pp_rep_after [count_replicas]
    set pp_lut_after [count_lut_prims]
    set pp_ff_after  [count_ff_prims]
}

route_design -directive $route_dir

if {$physopt == 1} {
    set pr_wns_before [get_r2r_wns]
    set pr_rep_before [count_replicas]
    set pr_lut_before [count_lut_prims]
    set pr_ff_before  [count_ff_prims]

    set post_route_physopt 0
    set pr_wns_after "NA"
    set pr_wns_delta "NA"
    set pr_degraded 0
    set pr_rep_after $pr_rep_before
    set pr_lut_after $pr_lut_before
    set pr_ff_after  $pr_ff_before

    # Per plan §5.2: trigger post-route phys_opt_design strictly on WNS R2R < 0 (not all-design WNS)
    if {$pr_wns_before ne "EMPTY" && [expr {double($pr_wns_before) < 0.0}]} {
        set post_route_physopt 1
        phys_opt_design -directive AggressiveExplore
        set pr_wns_after [get_r2r_wns]
        set pr_rep_after [count_replicas]
        set pr_lut_after [count_lut_prims]
        set pr_ff_after  [count_ff_prims]
        if {$pr_wns_after ne "EMPTY"} {
            set pr_wns_delta [format "%.3f" [expr {double($pr_wns_after) - double($pr_wns_before)}]]
            if {[expr {double($pr_wns_after) < double($pr_wns_before)}]} {
                set pr_degraded 1
            }
        }
    }

    set pp_wns_delta "NA"
    set pp_degraded 0
    if {$pp_wns_before ne "EMPTY" && $pp_wns_after ne "EMPTY"} {
        set pp_wns_delta [format "%.3f" [expr {double($pp_wns_after) - double($pp_wns_before)}]]
        if {[expr {double($pp_wns_after) < double($pp_wns_before)}]} {
            set pp_degraded 1
        }
    }

    set pfp [open "physopt_log.txt" w]
    puts $pfp "variant=$variant"
    puts $pfp "period_ns=$period_ns"
    puts $pfp "io_mode=$io_mode"
    puts $pfp "place_dir=$place_dir"
    puts $pfp "route_dir=$route_dir"
    puts $pfp "physopt=$physopt"
    puts $pfp "post_place_physopt=1"
    puts $pfp "post_place_wns_r2r_before=$pp_wns_before"
    puts $pfp "post_place_wns_r2r_after=$pp_wns_after"
    puts $pfp "post_place_wns_r2r_delta=$pp_wns_delta"
    puts $pfp "post_place_degraded=$pp_degraded"
    puts $pfp "post_place_replica_cells_before=$pp_rep_before"
    puts $pfp "post_place_replica_cells_after=$pp_rep_after"
    puts $pfp "post_place_replica_cells_added=[expr {$pp_rep_after - $pp_rep_before}]"
    puts $pfp "post_place_lut_prims_before=$pp_lut_before"
    puts $pfp "post_place_lut_prims_after=$pp_lut_after"
    puts $pfp "post_place_ff_prims_before=$pp_ff_before"
    puts $pfp "post_place_ff_prims_after=$pp_ff_after"
    puts $pfp "post_route_wns_r2r_before=$pr_wns_before"
    puts $pfp "post_route_physopt=$post_route_physopt"
    puts $pfp "post_route_wns_r2r_after=$pr_wns_after"
    puts $pfp "post_route_wns_r2r_delta=$pr_wns_delta"
    puts $pfp "post_route_degraded=$pr_degraded"
    puts $pfp "post_route_replica_cells_before=$pr_rep_before"
    puts $pfp "post_route_replica_cells_after=$pr_rep_after"
    puts $pfp "post_route_replica_cells_added=[expr {$pr_rep_after - $pr_rep_before}]"
    puts $pfp "post_route_lut_prims_before=$pr_lut_before"
    puts $pfp "post_route_lut_prims_after=$pr_lut_after"
    puts $pfp "post_route_ff_prims_before=$pr_ff_before"
    puts $pfp "post_route_ff_prims_after=$pr_ff_after"
    puts $pfp "# --- TCL PHYSOPT LOG END ---"
    close $pfp
}

write_checkpoint -force routed.dcp
write_xdc -force effective_constraints_routed.xdc
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -file route_timing.rpt
report_timing -delay_type min_max -max_paths 10 -file route_paths.rpt
report_timing -from [all_registers -clock_pins] -to [all_registers -data_pins] -group clk -delay_type max -nworst 1 -max_paths 15 -file route_reg2reg_setup_clk.rpt
report_timing -from [all_registers -clock_pins] -to [all_registers -data_pins] -group clk -delay_type min -nworst 1 -max_paths 15 -file route_reg2reg_hold_clk.rpt
report_route_status -file route_status.rpt
report_utilization -file route_utilization.rpt
report_drc -file route_drc.rpt

dump_metrics_current "route_metrics.txt"
close_project

open_checkpoint synthesis.dcp
dump_metrics_current "synth_metrics.txt"
close_design

puts "MAC_PNR_SWEEP_COMPLETE variant=$variant period_ns=$period_ns io=$io_mode place=$place_dir route=$route_dir physopt=$physopt"
exit
