#!/usr/bin/env bash
# Etapa 1: versão do servidor e operações básicas com znodes pelo zkCli.sh.
set -euo pipefail
ZK="$(cd "$(dirname "$0")/.." && pwd)/zookeeper"

passo() { echo; echo -e "\e[1m\$ $*\e[0m"; }
zkcli() { "$ZK/bin/zkCli.sh" -server 127.0.0.1:2181 "$@" 2>&1 | grep -v -E '^([0-9]{4}-[0-9]{2}-[0-9]{2} |Connecting to|WATCHER::|WatchedEvent|$)' || true; }

passo "zkServer.sh version"
"$ZK/bin/zkServer.sh" version 2>/dev/null | tail -1
passo "zkServer.sh status"
"$ZK/bin/zkServer.sh" status 2>&1 | tail -2
passo "create /demo \"ola zookeeper\""
zkcli create /demo "ola zookeeper"
passo "ls /"
zkcli ls /
passo "get -s /demo"
zkcli get -s /demo
passo "delete /demo"
zkcli delete /demo
passo "ls /"
zkcli ls /
