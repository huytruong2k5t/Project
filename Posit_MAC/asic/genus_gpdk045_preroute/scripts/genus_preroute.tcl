# Shared synthesis flow for genus_nf.tcl, genus_f.tcl, and genus_quire.tcl.
source [file join [file dirname [info script]] bench.tcl]

proc run_genus_preroute {variant} {
    global bundle_root
    lassign [benchmark_design $variant] top sources
    set lib_dir /tools/eda/pdks/cadence/gpdk045/gsclib045_all_v4.7/all_lib_corners
    if {[info exists ::env(GPDK045_LIB_DIR)] && $::env(GPDK045_LIB_DIR) ne ""} {
        set lib_dir $::env(GPDK045_LIB_DIR)
    }
    set liberty [file normalize [file join $lib_dir fast_vdd1v0_basicCells_hvt.lib]]
    if {![file isfile $liberty] || ![file readable $liberty]} {
        error "Fast HVT Liberty file is not readable: $liberty"
    }

    set run_id [clock microseconds]
    set out [file join $bundle_root results genus $variant.$run_id.[pid]]
    file mkdir $out
    puts "Genus $variant outputs: $out"
    puts "Top: $top"
    puts "Liberty: $liberty"
    flush stdout

    set lib_handle [open $liberty r]
    set metadata [open [file join $out liberty_metadata.txt] w]
    while {[gets $lib_handle line] >= 0} {
        if {[regexp {^\s*((library|operating_conditions)\s*\(|(time_unit|nom_(process|temperature|voltage)|default_operating_conditions|process|temperature|voltage)\s*:)} $line]} {
            puts $metadata $line
        }
    }
    close $metadata
    close $lib_handle
    if {[auto_execok sha256sum] ne "" && ![catch {exec sha256sum -- $liberty} checksum]} {
        set hash_file [open [file join $out liberty.sha256] w]
        puts $hash_file $checksum
        close $hash_file
    }

    set_db init_hdl_search_path [list [file join $bundle_root rtl]]
    set_db hdl_error_on_blackbox true
    puts "Loading Fast HVT Liberty"
    flush stdout
    read_libs [list $liberty]
    puts "Reading and elaborating $top"
    flush stdout
    read_hdl -language sv $sources
    elaborate $top
    check_design -unresolved
    read_sdc -stop_on_errors [file join $bundle_root constraints genus_100mhz.sdc]
    if {[info exists ::dc::sdc_failed_commands] && [llength $::dc::sdc_failed_commands]} {
        error "Constraints failed: $::dc::sdc_failed_commands"
    }
    report_clocks > [file join $out clocks.rpt]

    syn_generic
    syn_map
    syn_opt

    report_qor > [file join $out qor.rpt]
    report_area > [file join $out area.rpt]
    report_gates > [file join $out gates.rpt]
    check_timing_intent > [file join $out timing_intent.rpt]
    report_timing -max_paths 10 > [file join $out setup.rpt]
    set registers [all_registers -clock clk]
    if {![sizeof_collection $registers]} { error "No registers on clk" }
    report_timing -from $registers -to $registers -max_paths 10 > [file join $out reg2reg_setup.rpt]
    write_hdl > [file join $out mapped.v]
    write_sdc > [file join $out effective_constraints.sdc]

    # Some releases restrict hold analysis in synthesis.
    foreach {filename endpoints} [list hold.rpt {} reg2reg_hold.rpt \
            [list -from $registers -to $registers]] {
        set report_path [file join $out $filename]
        if {[catch {report_timing -check_type hold -max_paths 10 {*}$endpoints > $report_path} diagnostic]} {
            set report [open $report_path w]
            puts $report "Genus hold report unavailable: $diagnostic"
            close $report
            puts "Genus hold report unavailable ($filename): $diagnostic"
        }
    }

    foreach filename {mapped.v effective_constraints.sdc setup.rpt reg2reg_setup.rpt} {
        set report_path [file join $out $filename]
        if {![file isfile $report_path] || [file size $report_path] == 0} {
            error "Missing or empty synthesis output: $report_path"
        }
    }
    set status [open [file join $out status.txt] w]
    puts $status "SYNTHESIS_COMPLETE tool=Genus top=$top liberty=$liberty"
    close $status
    puts "SYNTHESIS_COMPLETE: $out"
}
