run 300ns
open_saif W1_raw.saif
log_saif [get_objects -r /power_saif_tb/u_top/*]
run all
close_saif
quit
