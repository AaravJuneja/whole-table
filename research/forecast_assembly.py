# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE
"""Assemble the lower precision into a checked CSC pattern."""

import ctypes
from functools import cache
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy import sparse


@cache
def library():
    source = Path(__file__).with_suffix('.c')
    compiler = 'gcc'
    flags = ('-O3', '-ffp-contract=off', '-shared', '-fPIC', '-Wall', '-Werror')
    version = subprocess.check_output([compiler, '--version'])
    key = sha256(source.read_bytes() + version + repr(flags).encode()).hexdigest()[:16]
    directory = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'football-league-rankings'
    target = directory / f'forecast-assembly-{key}.so'
    if not target.exists():
        directory.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory) as temporary:
            built = Path(temporary) / target.name
            subprocess.run([compiler, *flags, str(source), '-o', str(built)], check=True)
            built.replace(target)
    loaded = ctypes.CDLL(str(target))
    size = ctypes.c_size_t
    integers = np.ctypeslib.ndpointer(np.int32, ndim=1, flags='C_CONTIGUOUS')
    reals = np.ctypeslib.ndpointer(np.float64, ndim=1, flags='C_CONTIGUOUS')
    positions = np.ctypeslib.ndpointer(np.int32, ndim=1, flags=('C_CONTIGUOUS', 'WRITEABLE'))
    out = np.ctypeslib.ndpointer(np.float64, ndim=1, flags=('C_CONTIGUOUS', 'WRITEABLE'))
    loaded.forecast_positions.argtypes = [size, integers, integers, integers, integers, size, positions]
    loaded.forecast_add.argtypes = [size, integers, reals, reals, size, integers, size, out]
    loaded.forecast_positions.restype = loaded.forecast_add.restype = ctypes.c_int
    return loaded


def signature(matrix):
    return matrix.shape, matrix.indptr.copy(), matrix.indices.copy()


def same_pattern(pattern, matrix):
    shape, starts, indices = pattern
    return shape == matrix.shape and np.array_equal(starts, matrix.indptr) and np.array_equal(indices, matrix.indices)


class Assembly:
    """Precompute contribution positions for a fixed set of canonical CSR designs."""

    def __init__(self, designs):
        self.kernel = library()
        n = designs[0].shape[1]
        pattern = sparse.csr_matrix((n, n))
        limit = np.iinfo(np.int32).max
        for design in designs:
            design.check_format(full_check=True)
            if not design.has_canonical_format or design.shape[1] != n or max(n, design.nnz) > limit:
                raise ValueError('Expected canonical designs on a shared state space with 32-bit indices')
            support = sparse.csr_matrix((np.ones(design.nnz), design.indices, design.indptr), shape=design.shape)
            pattern += support.T @ support
        lower = sparse.tril(pattern, format='csc')
        lower.sort_indices()
        if lower.nnz > limit:
            raise ValueError('Precision pattern exceeds 32-bit indices')
        self.shape, self.size = lower.shape, lower.nnz
        self.indices = lower.indices.astype(np.int32, copy=False)
        self.indptr = lower.indptr.astype(np.int32, copy=False)
        self.patterns = [signature(design) for design in designs]
        self.maps = []
        for design in designs:
            starts = design.indptr.astype(np.int32)
            widths = np.diff(starts).astype(np.int64)
            positions = np.empty(np.sum(widths * (widths + 1) // 2), dtype=np.int32)
            indices = design.indices.astype(np.int32, copy=False)
            if not self.kernel.forecast_positions(design.shape[0], starts, indices, self.indptr, self.indices, positions.size, positions):
                raise ArithmeticError('Incomplete precision pattern')
            self.maps.append((starts, positions))

    def matches(self, designs):
        return len(designs) == len(self.patterns) and all(
            same_pattern(pattern, design) for pattern, design in zip(self.patterns, designs, strict=True)
        )

    def add(self, i, values, weights, out):
        starts, positions = self.maps[i]
        weights = np.ascontiguousarray(weights, dtype=float)
        values = np.ascontiguousarray(values, dtype=float)
        if values.size != starts[-1] or weights.size != starts.size - 1 or out.size != self.size:
            raise ValueError('Precision values do not match their assembly pattern')
        if not self.kernel.forecast_add(weights.size, starts, values, weights, positions.size, positions, out.size, out):
            raise ArithmeticError('Invalid precision assembly position')

    def matrix(self, values):
        lower = sparse.csc_matrix((values, self.indices, self.indptr), shape=self.shape)
        lower.has_canonical_format = True
        return lower
