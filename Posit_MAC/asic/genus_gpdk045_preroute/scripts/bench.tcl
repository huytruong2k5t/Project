# Shared RTL snapshot and top selection for both tools.
set bundle_root [file normalize [file join [file dirname [info script]] ..]]

proc benchmark_design {variant} {
    global bundle_root
    switch -- $variant {
        nf    { set top posit_mac_nf;     set manifest mac_active.f }
        f     { set top posit_mac_f;      set manifest mac_active.f }
        quire { set top posit_mac_quire;  set manifest quire_active.f }
        default { error "Expected one of: nf, f, quire" }
    }

    set handle [open [file join $bundle_root rtl $manifest] r]
    set entries [split [read $handle] \n]
    close $handle
    set sources {}
    foreach entry $entries {
        set entry [string trim $entry]
        if {$entry eq ""} { continue }
        set path [file join $bundle_root $entry]
        if {![file readable $path]} { error "Missing RTL source: $path" }
        lappend sources $path
    }
    return [list $top $sources]
}
