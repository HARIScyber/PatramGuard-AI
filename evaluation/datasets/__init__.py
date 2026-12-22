"""Normalized dataset adapter package for PatramGuard AI benchmarks."""

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample
from evaluation.datasets.cord_adapter import CORDAdapter
from evaluation.datasets.docvqa_adapter import DocVQAAdapter
from evaluation.datasets.funsd_adapter import FUNSDAdapter
from evaluation.datasets.indicdlp_adapter import IndicDLPAdapter
from evaluation.datasets.patram_bench_adapter import PatramBenchAdapter
from evaluation.datasets.sroie_adapter import SROIEAdapter
from evaluation.datasets.xfund_adapter import XFUNDAdapter

ALL_ADAPTERS = {
    "funsd": FUNSDAdapter,
    "sroie": SROIEAdapter,
    "cord": CORDAdapter,
    "docvqa": DocVQAAdapter,
    "xfund": XFUNDAdapter,
    "indicdlp": IndicDLPAdapter,
    "patram_bench": PatramBenchAdapter,
}

__all__ = [
    "ALL_ADAPTERS",
    "BaseDatasetAdapter",
    "NormalizedSample",
    "FUNSDAdapter",
    "SROIEAdapter",
    "CORDAdapter",
    "DocVQAAdapter",
    "XFUNDAdapter",
    "IndicDLPAdapter",
    "PatramBenchAdapter",
]
