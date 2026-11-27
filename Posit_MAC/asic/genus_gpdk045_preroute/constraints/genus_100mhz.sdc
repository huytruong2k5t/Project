# A35T-C2 timing budget expressed in ns, matching the Vivado XDCs.
set_time_unit -nanoseconds 1.0
create_clock -name clk -period 10.000 [get_ports clk]
set_clock_uncertainty -setup 0.100 [get_clocks clk]
set_clock_uncertainty -hold 0.100 [get_clocks clk]

set inputs [remove_from_collection [all_inputs] [get_ports clk]]
set outputs [all_outputs]
set_input_delay -clock [get_clocks clk] -max 2.500 $inputs
set_input_delay -clock [get_clocks clk] -min 2.500 $inputs
set_output_delay -clock [get_clocks clk] -max 0.500 $outputs
set_output_delay -clock [get_clocks clk] -min 0.000 $outputs
