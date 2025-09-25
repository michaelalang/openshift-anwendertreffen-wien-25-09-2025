from kafka import KafkaConsumer
import sys

try:
    sys.argv[1]
    count = True
    timeout = 1000
except:
    count = False
    timeout = -1
topic = "otlp_traces"
consumer = KafkaConsumer(
    topic,
    bootstrap_servers="127.0.0.1:9092",
    auto_offset_reset="earliest",
    consumer_timeout_ms=timeout,
)
c = 0
try:
    for msg in consumer:
        if count:
            c += 1
        else:
            print(msg)
    if count:
        print(f"found {c} records in topic")
except KeyboardInterrupt:
    if count:
        print(f"found {c} records in topic")
    print(f"shutting down")
