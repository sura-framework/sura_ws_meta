#!/bin/bash
# Four computers on one switch. The ports go at 400 Mbit/s and not at 1000 so that the processor of
# this PC is never the limit; the queues are scaled to hold the same milliseconds as 512 kB at 1 Gbit/s.
# usage: topo.sh up|down [snooping]
N="jetson pi4 pi5 gcs"
for n in $N; do ip link del sw-$n 2>/dev/null; ip netns del $n 2>/dev/null; done; ip link del br0 2>/dev/null
[ "$1" = down ] && exit 0
set -e
ip link add br0 type bridge mcast_snooping ${2:-0}; ip link set br0 up
if [ "${2:-0}" = 1 ]; then ip link set br0 type bridge mcast_querier 1 mcast_startup_query_interval 100 mcast_query_response_interval 100; ip addr add 10.0.0.254/24 dev br0; fi
i=1
for n in $N; do
  ip netns add $n; ip link add sw-$n type veth peer name eth0 netns $n
  ip link set sw-$n master br0 up
  ip -n $n addr add 10.0.0.$i/24 dev eth0; ip -n $n link set lo up; ip -n $n link set lo multicast on; ip -n $n link set eth0 up
  ip -n $n route add 224.0.0.0/4 dev eth0
  tc qdisc add dev sw-$n root tbf rate 400mbit burst 16k limit 208k
  ip netns exec $n tc qdisc add dev eth0 root tbf rate 400mbit burst 16k limit 1500k
  i=$((i+1))
done
