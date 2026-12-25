#!/bin/sh
set -eu
for topic in "${SOURCE_TOPIC:-bars.raw.v1}" "${BARS_TOPIC:-stock-data}" "${DLQ_TOPIC:-bars.rejected.v1}"; do
  docker compose exec -T broker /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic "$topic" --partitions 3 --replication-factor 1
done
