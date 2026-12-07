from abc import ABC, abstractmethod

from src.models.design_spec import DesignSpec


class BaseRTLExtractor(ABC):
    """
    Base interface for RTL extractors.

    An extractor converts HDL source code into a normalized
    DesignSpec representation.

    It does not perform functional verification.
    """

    name: str = "base"
    supported_languages: tuple[str, ...] = ()

    @abstractmethod
    def supports(self, rtl_code: str) -> bool:
        """Return whether this extractor can process the source."""
        raise NotImplementedError

    @abstractmethod
    def extract(self, rtl_code: str) -> DesignSpec:
        """Extract a normalized design specification."""
        raise NotImplementedError
