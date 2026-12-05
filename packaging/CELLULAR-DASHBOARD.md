# Cellular dashboard widget

Add **Cellular** using the OPNsense Lobby dashboard widget picker. The preview
is deployed on the test appliance; it does not change the user's dashboard layout.

The widget polls an authenticated read-only API every 15 seconds. Configd shares
a ten-second cached snapshot among clients. One `ps` snapshot collects RSS and
virtual memory for running Open5GS daemons and MongoDB. Only currently running
MME, AMF, SMF and UPF metrics endpoints are read, concurrently. Endpoint addresses are
read from their YAML, restricted to numeric loopback addresses; proxy use and
HTTP redirects are disabled. Timeouts and response sizes are bounded. No MongoDB
queries or log scans are used.

Counts have different meanings:
- 4G/NSA: radio-connected devices, MME sessions and eNodeBs. Exact registered
  device counts are not exposed by the Open5GS 2.8 MME metrics.
- 5G SA: AMF registered subscribers by PLMN/slice, radio connections, sessions
  and gNodeBs. Slice registration counts are kept separate to avoid double-counting.
- SMF: UE contexts where valid gauges are available.
- UPF: current UPF sessions from `fivegs_upffunction_upf_sessionnbr`.
  This replaces the faulty SMF PFCP session gauge pending an upstream fix.
- Daemon memory: RSS in MiB per daemon and process state. The sum includes
  MongoDB and may count shared pages repeatedly. It is not unique physical RAM.

Zero is a valid measurement. Stopped/missing endpoints and invalid gauges show
as unavailable, never fabricated zero. A failed API refresh clears the previous
values. The snapshot timestamp is displayed in UTC. A negative gauge (observed
for SMF PFCP sessions on the test appliance) is flagged unavailable while other
valid gauges remain visible. Counters can reset when a daemon restarts.

Access uses the existing Cellular API privilege. No metrics listener is exposed
externally and no cellular daemon restart is needed to install the widget.

## Sampled CPU usage

CPU uses one batched `procstat --libxo json -r` call for the monitored PIDs,
with microsecond-resolution cumulative user and system CPU times. One `ps`
snapshot supplies memory, process state and start timestamps. CPU percentage is
`100 × change in CPU seconds / change in monotonic elapsed seconds`. One fully
used core is 100%; multithreaded processes and sums can exceed 100%.

Baselines are shared under `/var/run/opncell`, with a private file and lock.
There is no extra daemon, sleep, database query or persistent-disk history.
Ordinary dashboard refreshes sample about every 15 seconds; concurrent clients,
cache expiry and delays can change the interval. The tooltip shows the actual
measured interval. CPU is not a wall-clock or lifetime average.

First samples, new/reused PIDs, changed process start times, decreased counters
and gaps over 120 seconds require a new baseline and display Sampling. Missing
CPU counters display unavailable; memory and daemon health still work. Total
CPU is only shown when every monitored running daemon has a valid interval.
Queries arriving within ten seconds reuse the last CPU result without shortening
the baseline. Percentages use two decimal places.
