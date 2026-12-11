if ($ARGS[0] -eq $null) { return("Params .ini not supplied, please supply a params .ini parameter.") }

.\hobl.cmd -p $ARGS[0] -s charge_off global:run_type=Misc global:post_run_delay=60
.\hobl.cmd -p $ARGS[0] -s enterprise_collab global:iterations=1 global:run_type=Power global:tools="display auto_recharge power_light powercfg perf_utc" enterprise_collab:perf_run=1
.\hobl.cmd -p $ARGS[0] -s charge_on global:run_type=Misc
