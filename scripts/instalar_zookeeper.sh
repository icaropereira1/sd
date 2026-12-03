#!/usr/bin/env bash
# Baixa o Apache ZooKeeper, confere o SHA-512 e instala em ./zookeeper com a configuração de conf/zoo.cfg.
set -euo pipefail

VERSAO="${ZK_VERSAO:-3.9.7}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
ARQUIVO="apache-zookeeper-${VERSAO}-bin.tar.gz"
URL="https://dlcdn.apache.org/zookeeper/zookeeper-${VERSAO}/${ARQUIVO}"

command -v java >/dev/null || { echo "Java não encontrado. Instale com: sudo apt install openjdk-21-jre-headless"; exit 1; }

cd "$RAIZ"
if [ ! -f "$ARQUIVO" ]; then
  echo ">> Baixando $URL"
  curl -fL# -o "$ARQUIVO" "$URL"
  curl -fL# -o "$ARQUIVO.sha512" "$URL.sha512"
fi

echo ">> Conferindo SHA-512"
sha512sum -c "$ARQUIVO.sha512"

rm -rf zookeeper
mkdir zookeeper
tar -xzf "$ARQUIVO" -C zookeeper --strip-components=1
mkdir -p dados/zookeeper
sed "s|^dataDir=.*|dataDir=$RAIZ/dados/zookeeper|" conf/zoo.cfg > zookeeper/conf/zoo.cfg

echo ">> ZooKeeper ${VERSAO} instalado em $RAIZ/zookeeper"
