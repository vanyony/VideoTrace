"""Executed only by the isolated worker."""
import base64
import io
import json
import sys

import numpy as np
from PIL import Image

if __name__ == "__main__":
    data = json.load(sys.stdin)
    frames = [Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB") for x in data["frames"]]
    exec(data["script"], {"frames": frames, "np": np, "source": data["source"],
                          "times": data["times"], "Image": Image})
