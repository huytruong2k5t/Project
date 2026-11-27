# Measure post-route functional netlist SAIF power @ 100 MHz (and vectorless baseline on the same DCP).
# Usage: vivado -mode batch -nojournal -source syn/power_saif_mac.tcl -tclargs <out_dir> <variant> <dcp> <W1.hex> <W2.hex> [N]

if {[llength $argv] < 5 || [llength $argv] > 6} {
    error "Expected 5 or 6 args: out_dir variant dcp W1.hex W2.hex \[N\]"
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

proc normalize_xsim_saif {in_path out_path} {
    set fin [open $in_path r]
    set fout [open $out_path w]
    set changed 0
    while {[gets $fin line] >= 0} {
        set orig $line
        # 1) Escaped Verilog INSTANCE identifier: (INSTANCE  \\<body>\  -> (INSTANCE  <body>
        regsub {^(\s*\(INSTANCE\s+)\\\\(.+?)\\ \s*$} $line {\1\2} line
        # 2) Escaped Verilog bus-bit NET identifier: (\\<body>\ \[idx\] (T0 ... -> (<body>\[idx\] (T0 ...
        regsub {^(\s*\()\\\\(.+?)\\ ((?:\\\[[0-9]+\\\])+)\s*(\(T0\y)} $line {\1\2\3 \4} line
        # 3) Escaped Verilog scalar NET identifier: (\\<body>\  (T0 ... -> (<body> (T0 ...
        regsub {^(\s*\()\\\\(.+?)\\ \s*(\(T0\y)} $line {\1\2 \3} line
        if {$line ne $orig} {
            incr changed
        }
        puts $fout $line
    }
    close $fin
    close $fout
    return $changed
}

set out_dir  [resolve_repo_path $repo_root [lindex $argv 0]]
set variant  [string trim [lindex $argv 1]]
set dcp      [resolve_repo_path $repo_root [lindex $argv 2]]
set vec_w1   [resolve_repo_path $repo_root [lindex $argv 3]]
set vec_w2   [resolve_repo_path $repo_root [lindex $argv 4]]
set n_tx     20000
if {[llength $argv] == 6} {
    set n_tx [string trim [lindex $argv 5]]
}

if {$variant ni {f mo1 mo2 mo4}} {
    error "Invalid variant '$variant': expected f, mo1, mo2, or mo4"
}
if {![file isfile $dcp]} {
    error "Missing routed checkpoint: $dcp"
}
if {![file isfile $vec_w1] || ![file isfile $vec_w2]} {
    error "Missing vector hex files: $vec_w1 or $vec_w2"
}

set work_dir [file join $out_dir $variant]
file mkdir $work_dir
set orig_pwd [pwd]
cd $work_dir

set vivado_root $::env(XILINX_VIVADO)
set vivado_bin  [file join $vivado_root "bin"]
set xvlog_cmd   [file join $vivado_bin "xvlog.bat"]
set xelab_cmd   [file join $vivado_bin "xelab.bat"]
set xsim_cmd    [file join $vivado_bin "xsim.bat"]
set glbl_src    [file normalize [file join $vivado_root "data" "verilog" "src" "glbl.v"]]
set tb_src      [file join $repo_root "tb" "power_saif_tb.sv"]

# 1) Export functional netlist, vectorless baseline power (mW XML + RPT + RPX), and mul_iter_core* counts
puts "=== \[STEP 1/3\] NETLIST & VECTORLESS POWER: $variant ==="
open_checkpoint $dcp
set_units -power mW
write_verilog -mode funcsim -force netlist_funcsim.v
report_utilization -hierarchical -hierarchical_depth 6 -file util_hier.rpt

if {$variant ne "f"} {
    set mul_cells [lsort [get_cells -hier -quiet -filter {REF_NAME =~ "*mul_iter_core*" || ORIG_REF_NAME =~ "*mul_iter_core*"}]]
    set inst_fp [open "mul_core_instances.txt" w]
    foreach c $mul_cells {
        set ref_name [get_property REF_NAME $c]
        set orig_name ""
        catch {set orig_name [get_property ORIG_REF_NAME $c]}
        puts $inst_fp "$c|REF_NAME=$ref_name|ORIG_REF_NAME=$orig_name"
    }
    close $inst_fp
}

report_power -file power_vectorless.rpt -rpx power_vectorless.rpx
report_power -format xml -file power_vectorless.xml
close_project

# 2) Compile & elaborate xsim snapshot locally (relative paths avoid whitespace issues in tool args)
puts "=== \[STEP 2/3\] XVLOG & XELAB: $variant ==="
file copy -force $tb_src "power_saif_tb.sv"
file copy -force $glbl_src "glbl.v"
file copy -force $vec_w1 "vec_W1.hex"
file copy -force $vec_w2 "vec_W2.hex"

set xvlog_tb_args [list $xvlog_cmd -sv]
if {$variant eq "f"} {
    lappend xvlog_tb_args -d POWER_TOP_F
}
lappend xvlog_tb_args power_saif_tb.sv
puts "EXEC: $xvlog_tb_args"
exec {*}$xvlog_tb_args > xvlog_tb.log 2>@stdout

puts "EXEC: $xvlog_cmd netlist_funcsim.v glbl.v"
exec $xvlog_cmd netlist_funcsim.v glbl.v > xvlog_netlist.log 2>@stdout

puts "EXEC: $xelab_cmd -debug typical -L unisims_ver -L secureip -L simprims_ver power_saif_tb glbl -s sim_snap"
exec $xelab_cmd -debug typical -L unisims_ver -L secureip -L simprims_ver power_saif_tb glbl -s sim_snap > xelab.log 2>@stdout

# 3) Run W1 & W2 xsim -> SAIF -> Vivado report_power (mW XML + RPT + RPX)
foreach wl {W1 W2} {
    puts "=== \[STEP 3/3\] XSIM + SAIF POWER ($wl): $variant ==="
    set tcl_name "xsim_${wl}.tcl"
    set fp [open $tcl_name w]
    puts $fp "run 300ns"
    puts $fp "open_saif ${wl}_raw.saif"
    puts $fp "log_saif \[get_objects -r /power_saif_tb/u_top/*\]"
    puts $fp "run all"
    puts $fp "close_saif"
    puts $fp "quit"
    close $fp

    set args_name "xsim_${wl}.args"
    set afp [open $args_name w]
    puts $afp "sim_snap"
    puts $afp "-tclbatch"
    puts $afp $tcl_name
    puts $afp "-testplusarg"
    puts $afp "VEC=vec_${wl}.hex"
    puts $afp "-testplusarg"
    puts $afp "N=${n_tx}"
    puts $afp "-testplusarg"
    puts $afp "OUT=out_${wl}.txt"
    puts $afp "-testplusarg"
    puts $afp "VARIANT=${variant}"
    puts $afp "-testplusarg"
    puts $afp "WL=${wl}"
    puts $afp "-log"
    puts $afp "xsim_${wl}.log"
    close $afp

    exec $xsim_cmd -f $args_name > "xsim_${wl}_stdout.log" 2>@stdout
    set norm_cnt [normalize_xsim_saif "${wl}_raw.saif" "${wl}.saif"]
    puts "INFO: Normalized $norm_cnt xsim escaped-identifier lines (${wl}_raw.saif -> ${wl}.saif)"

    open_checkpoint $dcp
    set_units -power mW
    read_saif -strip_path power_saif_tb/u_top -out_file "saif_unmatched_${wl}.txt" "${wl}.saif"
    report_power -file "power_saif_${wl}.rpt" -rpx "power_saif_${wl}.rpx"
    report_power -format xml -file "power_saif_${wl}.xml"
    close_project
}

# Remove large transient xsim build snapshot directory to save disk; keep all logs/reports/SAIFs/outputs
catch {file delete -force xsim.dir}
cd $orig_pwd
puts "POWER_SAIF_DONE variant=$variant"
exit
