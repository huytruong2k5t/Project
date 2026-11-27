proc write_timing_reports {out} {
    file mkdir $out
    report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose \
        -file [file join $out timing_summary.rpt]
    report_timing -delay_type max -max_paths 10 -file [file join $out setup.rpt]
    report_timing -delay_type min -max_paths 10 -file [file join $out hold.rpt]
    set registers [all_registers -clock [get_clocks clk]]
    if {![llength $registers]} { error "No registers on clk" }
    report_timing -delay_type max -from $registers -to $registers -max_paths 10 \
        -file [file join $out reg2reg_setup.rpt]
    report_timing -delay_type min -from $registers -to $registers -max_paths 10 \
        -file [file join $out reg2reg_hold.rpt]
}

write_timing_reports $out
config_timing_corners -corner Fast -delay_type min_max
config_timing_corners -corner Slow -delay_type none
write_timing_reports [file join $out fast]
