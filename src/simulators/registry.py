
from src.simulators.base import BaseSimulator
from src.simulators.icarus import IcarusSimulator
from src.simulators.verilator import VerilatorSimulator
from src.simulators.ghdl import GHDLSimulator


class SimulatorRegistry:
    """Register and retrieve available simulation engines."""

    def __init__(self):
        self._simulators: dict[str, BaseSimulator] = {}

    def register(self, simulator: BaseSimulator) -> None:
        name = simulator.name.lower()

        if name in self._simulators:
            raise ValueError(f"Simulator already registered: {name}")

        self._simulators[name] = simulator

    def get(self, name: str) -> BaseSimulator:
        key = name.lower()

        if key not in self._simulators:
            raise KeyError(f"Unknown simulator: {name}")

        return self._simulators[key]

    def names(self) -> list[str]:
        return list(self._simulators.keys())

    def available(self) -> list[str]:
        return [
            name
            for name, simulator in self._simulators.items()
            if simulator.is_available()
        ]


def create_default_registry() -> SimulatorRegistry:
    registry = SimulatorRegistry()

    registry.register(IcarusSimulator())
    registry.register(VerilatorSimulator())
    registry.register(GHDLSimulator())

    return registry
