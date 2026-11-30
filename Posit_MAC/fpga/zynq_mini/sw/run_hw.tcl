if {$argc < 3} {
    puts stderr "Usage: xsdb run_hw.tcl <bit_file> <ps7_init.tcl> <elf_file>"
    exit 2
}

set bit_file  [lindex $argv 0]
set ps7_file  [lindex $argv 1]
set elf_file  [lindex $argv 2]

connect
after 500

targets -set -nocase -filter {name =~ "*xc7z020*"}
fpga -file $bit_file

targets -set -nocase -filter {name =~ "*A9*#0"}
rst -processor
source $ps7_file
ps7_init
ps7_post_config
dow $elf_file
con

after 3000
puts "RUN_HW_LAUNCHED"
disconnect
