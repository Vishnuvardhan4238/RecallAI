from pathlib import Path
from uuid import uuid4


class LocalFileStore:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)

    def save(self, content: bytes, extension: str) -> str:
        name = f"{uuid4().hex}{extension}"
        temporary = self.directory / f".{name}.tmp"
        final = self.directory / name
        with temporary.open("xb") as output:
            output.write(content)
        temporary.replace(final)
        return name

    def path(self, reference: str) -> Path:
        if Path(reference).name != reference or not reference:
            raise ValueError("Invalid storage reference")
        candidate = (self.directory / reference).resolve()
        if candidate.parent != self.directory:
            raise ValueError("Invalid storage reference")
        return candidate

    def read(self, reference: str) -> bytes:
        return self.path(reference).read_bytes()

    def delete(self, reference: str) -> None:
        self.path(reference).unlink(missing_ok=True)
