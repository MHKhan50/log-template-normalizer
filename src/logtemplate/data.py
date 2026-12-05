"""LogHub-2k: 16 systems, 2,000 labelled log messages each (Zhu et al., ICSE-SEIP 2019; He et al., ISSRE 2023).

The files are read from a local clone of https://github.com/logpai/loghub or downloaded from it on first use and
cached; they are not redistributed here. Licence: free for research and academic work, citing the loghub repository.
"""
from __future__ import annotations

import csv
import io
import os
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

SYSTEMS = ["Android", "Apache", "BGL", "HDFS", "HPC", "Hadoop", "HealthApp", "Linux", "Mac", "OpenSSH",
           "OpenStack", "Proxifier", "Spark", "Thunderbird", "Windows", "Zookeeper"]
RAW = "https://raw.githubusercontent.com/logpai/loghub/master/{s}/{s}_2k.log_structured.csv"
CACHE = Path(os.environ.get("LOGTEMPLATE_CACHE", Path.home() / ".cache" / "logtemplate"))


def load(system: str, folder: Optional[str] = None) -> List[Dict[str, str]]:
    """Rows with Content, EventId and EventTemplate for one system."""
    name = f"{system}_2k.log_structured.csv"
    if folder:
        path = Path(folder) / system / name
    else:
        path = CACHE / name
        if not path.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            path.write_bytes(urllib.request.urlopen(RAW.format(s=system), timeout=120).read())
    text = path.read_text(encoding="utf-8", errors="replace")
    return [{"content": r["Content"], "event": r["EventId"], "template": r["EventTemplate"]}
            for r in csv.DictReader(io.StringIO(text))]
