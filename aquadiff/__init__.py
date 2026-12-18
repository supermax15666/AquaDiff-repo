"""AquaDiff-Bench: Auditable property-query workflow for aqueous electrolyte diffusion."""

from .core import (
    FINAL_SYSTEM,
    INTENT_SYSTEM,
    SYSTEMS,
    TAU,
    LLMClient,
    Tools,
    build_source_metadata,
    build_tool_block,
    canonical_ml_value,
    check_faithfulness,
    compute_sweep,
    evaluate_batch,
    evaluate_structured,
    get_system_catalog,
    host_direct_final,
    host_validate,
    process_question,
    route_condition,
)

__version__ = "1.1.0"

__all__ = [
    "__version__",
    "FINAL_SYSTEM",
    "INTENT_SYSTEM",
    "SYSTEMS",
    "TAU",
    "LLMClient",
    "Tools",
    "build_source_metadata",
    "build_tool_block",
    "canonical_ml_value",
    "check_faithfulness",
    "compute_sweep",
    "evaluate_batch",
    "evaluate_structured",
    "get_system_catalog",
    "host_direct_final",
    "host_validate",
    "process_question",
    "route_condition",
]
