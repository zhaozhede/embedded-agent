from abc import ABC, abstractmethod
from pathlib import Path


class VisionModelProvider(ABC):
    @abstractmethod
    def parse_figure(self, image_path: str, context: dict) -> dict:
        """Parse a figure image and return structured JSON."""
        ...
