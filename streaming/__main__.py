"""Offline replay or transactional Kafka routing."""
import argparse
import json
import os
from collections import Counter
from pathlib import Path
from .contract import messages, route


def replay(args):
    output = Path(args.out)
    output.mkdir(parents=True,exist_ok=False)
    totals = Counter()
    with (output/"bars.jsonl").open("w") as bars, (output/"rejects.jsonl").open("w") as bad:
        for line, raw in enumerate(messages(args.csv,args.symbol),2):
            kind, _, payload = route(raw)
            totals[kind]+=1
            if kind=="rejects":
                payload["line"]=line
            print(json.dumps(payload,allow_nan=False), file=bars if kind=="bars" else bad)
    print(json.dumps(totals))


def live(args):
    from confluent_kafka import Consumer, Producer, KafkaException, TopicPartition
    config = {"bootstrap.servers":os.getenv("BROKERS","localhost:9092")}
    source = os.getenv("SOURCE_TOPIC","bars.raw.v1")
    targets = dict(bars=os.getenv("BARS_TOPIC","stock-data"),rejects=os.getenv("DLQ_TOPIC","bars.rejected.v1"))
    if len({source,*targets.values()}) != 3:
        raise ValueError("Use three distinct topics")
    if args.command=="send":
        producer = Producer({**config,"enable.idempotence":True,"acks":"all"})
        errors = []
        def delivery(err, msg):
            if err:
                errors.append(str(err))
        for raw in messages(args.csv,args.symbol):
            producer.produce(source,key=args.symbol,value=raw,on_delivery=delivery)
            producer.poll(0)
        if producer.flush(60) or errors:
            raise RuntimeError("Unacknowledged records. Inspect broker before replay.")
        return
    producer = Producer({**config,"transactional.id":os.environ["TRANSACTIONAL_ID"]})
    producer.init_transactions(30)
    consumer = Consumer({**config, "group.id":os.getenv("GROUP","bars-router-v1"),
                         "enable.auto.commit":False, "enable.auto.offset.store":False,
                         "auto.offset.reset":"earliest", "isolation.level":"read_committed"})
    consumer.subscribe([source])
    try:
        while True:
            batch = consumer.consume(250,timeout=1)
            if not batch:
                continue
            offsets = {}
            producer.begin_transaction()
            try:
                for msg in batch:
                    if msg.error():
                        raise KafkaException(msg.error())
                    kind,key,event = route(msg.value())
                    if kind=="rejects":
                        event.update(topic=msg.topic(),partition=msg.partition(),offset=msg.offset())
                    producer.produce(targets[kind],key=key,value=json.dumps(event,allow_nan=False))
                    offsets[msg.partition()] = msg.offset()+1
                producer.send_offsets_to_transaction(
                    [TopicPartition(source,p,n) for p,n in offsets.items()],
                    consumer.consumer_group_metadata(),15)
                producer.commit_transaction(30)
            except BaseException:
                producer.abort_transaction(15)
                raise
    finally:
        consumer.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["replay","send","route"])
    parser.add_argument("--csv",default="Dataset Stocks.csv")
    parser.add_argument("--symbol",default="HIST")
    parser.add_argument("--out",default="replay-output")
    args=parser.parse_args()
    (replay if args.command=="replay" else live)(args)
