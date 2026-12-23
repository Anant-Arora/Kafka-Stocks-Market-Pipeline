<div align="center">

# Market data replay · Kafka to Cloud Storage

A notebook lab for tracing a historical price record from CSV to a Kafka consumer.

![Apache Kafka](https://img.shields.io/badge/Apache%20Kafka-103350?style=flat-square) ![Python](https://img.shields.io/badge/Python-007F83?style=flat-square) ![pandas](https://img.shields.io/badge/pandas-4656A0?style=flat-square) ![Google Cloud Storage](https://img.shields.io/badge/Google%20Cloud%20Storage-30566A?style=flat-square)

</div>

[Architecture](#architecture) · [Run the lab](#run-the-lab) · [Evidence](#evidence) · [Spark extension](https://github.com/Anant-Arora/Stock-Spark-pipeline)

## Architecture

![Original system architecture](System%20Architecture.png)

```mermaid
flowchart LR
  A[Historical CSV] --> B[Producer notebook]
  B -->|JSON bytes| C[Kafka · demo_testing2]
  C --> D[Consumer notebook]
  D --> E[Object name]
  E -. optional upload cell below .-> F[Cloud Storage]
```

**What runs today** — The producer sends a test dictionary. Its sampling loop is commented out. The consumer decodes JSON and constructs an object name. The checked-in final cell stops before upload. The example below completes the path without changing either notebook.

## Repository map

| File | Purpose |
|---|---|
| [Dataset Stocks.csv](Dataset%20Stocks.csv) | Historical OHLC, adjusted close, volume and calendar fields |
| [KafkaProducer.ipynb](KafkaProducer.ipynb) | CSV inspection, JSON serialization and test send |
| [KafkaConsumer.ipynb](KafkaConsumer.ipynb) | Subscription, deserialization and bucket selection |
| [System Architecture.png](System%20Architecture.png) | Original deployment diagram |

## Run the lab

Use a broker you control. Replace the example addresses in both notebooks before running any connection cells. Create the topic `demo_testing2` and configure Google Application Default Credentials for a test bucket you own. Skip the misspelled installation cells.

```bash
python -m pip install jupyterlab pandas kafka-python google-cloud-storage
jupyter lab
```

1. Open the consumer first. Set your broker and bucket, then replace the final loop with the optional cell below. For a Kafka-only check, print each message and skip the storage cells.
2. Open the producer and run the imports, client and CSV cells. Skip the test dictionary when testing the price schema.
3. Replay five rows in file order. The CSV contains two Date columns. Selecting the first explicitly avoids sending the duplicate.

```python
columns = ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]
for record in df[columns].head(5).to_dict("records"):
    producer.send("demo_testing2", value=record).get(timeout=15)
producer.flush()
```

### Optional upload cell

```python
from google.api_core.exceptions import PreconditionFailed

for msg in consumer:
    key = f"replay/{msg.topic}/{msg.partition}/{msg.offset}.json"
    try:
        bucket.blob(key).upload_from_string(
            json.dumps(msg.value, allow_nan=False),
            content_type="application/json", if_generation_match=0
        )
    except PreconditionFailed:
        print("Existing offset", key)
    else:
        print("Stored", key)
```

Stop the cell after observing the replay. Offset keys distinguish partitions and prevent overwriting an existing object during a retry. Recreating a topic can reuse offsets, so use a new prefix for a new experiment. This example does not coordinate Kafka commits with object storage.

## Evidence

| Producer | Consumer |
|---|---|
| ![Producer Image](https://github.com/user-attachments/assets/3785f999-3b18-47a2-8db8-0e3d5f0dc771) | ![Consumer Image](https://github.com/user-attachments/assets/1465f31d-f433-44c2-bb13-82518b63c18e) |

<details>
<summary>Original VM and storage captures</summary>

![VM Instance](https://github.com/user-attachments/assets/a21ade01-8698-472a-af37-6265635e5f59)

![File Image](https://github.com/user-attachments/assets/4bcdc68f-3a6e-4f12-bcee-2bcb71391cca)

</details>

## Verify the handoff

Compare five consumed messages with the first five CSV rows. Inspect the topic, partition and offset in the object path. If nothing arrives, confirm broker reachability, the shared topic and consumer startup order. If uploads fail, check bucket access separately.

**Phase two** — The [Spark pipeline](https://github.com/Anant-Arora/Stock-Spark-pipeline) uses a separate topic and a timestamped, lowercase schema. This replay needs a symbol, a time-zone convention and field mapping before it can feed that job.
