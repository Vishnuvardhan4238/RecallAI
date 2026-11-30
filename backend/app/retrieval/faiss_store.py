from hashlib import sha256
from tempfile import NamedTemporaryFile
from pathlib import Path
import faiss
import numpy as np


def build(path, vectors, dimension):
    path.parent.mkdir(parents=True, exist_ok=True)
    index = faiss.IndexFlatIP(dimension)
    matrix = np.stack([np.frombuffer(v, dtype="<f4") for v in vectors])
    index.add(matrix)
    data = faiss.serialize_index(index).tobytes()
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as output:
        temporary = Path(output.name)
        output.write(data)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return index, sha256(data).hexdigest()


def load(path, digest):
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    if sha256(data).hexdigest() != digest:
        return None
    return faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8))
