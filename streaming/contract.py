"""Deterministic routing shared by the local and Kafka executors."""
import csv
import json
import re
import math
from datetime import datetime, timezone


def messages(path, symbol):
    with open(path, encoding="utf-8-sig",newline="") as f:
        rows = csv.reader(f)
        header = next(rows)
        if header[:7] != ["Date","Open","High","Low","Close","Adj Close","Volume"]:
            raise ValueError("Unexpected source columns")
        for line, fields in enumerate(rows,2):
            yield json.dumps(dict(version=1, symbol=symbol, line=line, fields=fields)).encode()


def route(raw):
    try:
        if not isinstance(raw,bytes) or len(raw)>65536:
            raise ValueError("size")
        record = json.loads(raw)
        if not isinstance(record,dict) or record.get("version")!=1:
            raise ValueError("version")
        symbol = record["symbol"]
        if not re.fullmatch(r"[A-Z0-9.^_-]{1,20}",symbol):
            raise ValueError("symbol")
        fields = record["fields"]
        if not isinstance(fields,list) or len(fields)<7:
            raise ValueError("columns")
        day = datetime.strptime(fields[0],"%d-%m-%Y").replace(tzinfo=timezone.utc)
        if len(fields)>7 and fields[7]!=fields[0]:
            raise ValueError("date_conflict")
        o,h,l,c = map(float,fields[1:5])
        if not all(math.isfinite(p) and 0 < round(p,6) < 1e14 for p in (o,h,l,c)):
            raise ValueError("price")
        if not l<=min(o,c)<=max(o,c)<=h:
            raise ValueError("range")
        v = int(fields[6])
        if not 0<=v<2**63 or str(v)!=str(fields[6]).strip():
            raise ValueError("volume")
        return "bars", symbol, dict(symbol=symbol,timestamp=day.isoformat(),
                                     open=o,high=h,low=l,close=c,volume=v)
    except (KeyError,ValueError,TypeError,OverflowError,RecursionError) as error:
        reason = str(error)
        if reason not in {"size","version","symbol","columns","date_conflict","price","range","volume"}:
            reason = "invalid_record"
        return "rejects", "invalid", dict(reason=reason)
