"""L2 integrations capability registry."""

from caliper.integrations.detection_probes import register_detection_capabilities
from caliper.integrations.registry import CapabilityRegistry, ProbeFn

__all__ = ["CapabilityRegistry", "ProbeFn", "register_detection_capabilities"]
