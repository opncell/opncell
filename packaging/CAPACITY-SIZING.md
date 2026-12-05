# Capacity sizing (Open5GS 2.8.0)

Hosted Devices maps to `global.max.ue`; Node B Radios maps to `global.max.peer`.
Open5GS defaults are 1024 and 64 respectively. Its integer parser and pool
allocator do not impose a power-of-two constraint. OPNcell validates positive
whole numbers in both the form model and topology renderer. Counts such as 1500
and 75 are valid inputs; validity is not a guarantee of sufficient memory.

`peer` also sizes internal network-function pools. It is not exclusively a radio
count. Per-daemon YAML overrides can change capacities independently. The general
form currently renders these settings only into the deployment's managed files;
it does not automatically resize every daemon's pools.

## Memory estimate and limits

A read-only sample on the 4G test appliance, at nominal 1024 devices/64 peers,
showed approximately 398 MiB summed RSS for nine Open5GS daemons, plus 127 MiB
for MongoDB. This is current resident usage at its current workload, not a
reservation for full occupancy. Summing RSS can double-count shared pages.
The nine daemons' summed virtual sizes were about 2.45 GiB; virtual address
space is not equivalent to physical RAM consumed. Host RAM was about 31.9 GiB.

The source computes sessions = devices × sessions-per-device, bearers = sessions
× bearers-per-session, and tunnels = bearers × 3. Timer, message, event, socket,
transaction and stream pools each scale with devices × 16. Network-function
pools scale with peers; some related pools use peers × 16. Allocated pools
contain an object array and two pointer arrays. AMF additionally reserves two
radio slots per configured peer. Pool memory therefore scales approximately
linearly with its corresponding capacity, but object sizes differ by daemon.

Doubling devices doubles device-related pool allocations; it does not double all
process RSS. Doubling peers separately doubles peer-related allocations.
Packet buffers, traffic, active sessions, allocator behavior, libraries, MongoDB
and operating-system memory require separate allowance. A single low-load sample
cannot supply a defensible total-RAM estimate for 2048/4096/8192 devices or a
maximum-supported count. Do not present a linear extrapolation as a RAM guarantee.
A controlled benchmark at target capacity and representative traffic is needed.

Sources (version pinned):
- https://github.com/open5gs/open5gs/blob/v2.8.0/lib/app/ogs-config.c
- https://github.com/open5gs/open5gs/blob/v2.8.0/lib/core/ogs-pool.h
- https://github.com/open5gs/open5gs/blob/v2.8.0/src/amf/context.c
