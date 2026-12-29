# Experimental forecast accelerator

The accelerator uses scikit-sparse 0.5.1 with SuiteSparse CHOLMOD. Production entry points still use the reference SciPy routines.

## Limits

- The invented-world peak rose from 321 to 719 MiB. A rerun without the extra projection probe peaked at 731 MiB during the existing SuperLU factorization for covariance. Reusing the final Newton factor in a private follow-up cut that to 288 MiB. Run worlds in separate processes; the accelerator and its warning handling are single-threaded within each process.
- Agreement degrades as the precision becomes ill-conditioned. On one small synthetic network the mode differed by `2.71e-9` at a settings vector norm of `13.5`. At some near-singular settings CHOLMOD raises `ArithmeticError` while SciPy returns a number that may be inaccurate. One such trial aborts the fit. Live use would need to retry the fit with SciPy.

## Licence

[scikit-sparse](https://github.com/scikit-sparse/scikit-sparse/blob/v0.5.1/LICENSE.txt) is BSD 2-Clause. [CHOLMOD's Supernodal module](https://github.com/DrTimothyAldenDavis/SuiteSparse/blob/v7.11.0/CHOLMOD/Doc/License.txt) is GPL 2.0 or later; the GPL 3.0 option is compatible with our AGPL 3.0 code. This repository bundles neither dependency. If you distribute a build that contains them, include the applicable licences and notices and provide the corresponding source or a valid offer for it.

## Run the tests

On Ubuntu 26.04, install `libsuitesparse-dev` and a C/C++ toolchain. The GitHub Actions job builds the pinned scikit-sparse release against Ubuntu's SuiteSparse. Use Python 3.13 and the CPU form of the existing fit requirements:

```sh
export TMPDIR=${TMPDIR:-/var/tmp/opencode}
mkdir -p "$TMPDIR"
sed 's/\[cuda12\]//' requirements-nuts.txt > "$TMPDIR/forecast-requirements.txt"
uv run --python 3.13 --with-requirements "$TMPDIR/forecast-requirements.txt" \
  python -m unittest model/test_*.py
uv run --python 3.13 --with-requirements "$TMPDIR/forecast-requirements.txt" \
  --with-requirements requirements-fast-forecasts.txt \
  python -m unittest research/test_*.py
```

Keep the test environments separate. SciPy can import the optional wrapper during import, which loads the system BLAS alongside the bundled BLAS libraries checked by the model's production tests.

Each process needs `gcc` on the first accelerator call to check its version, even if the kernel is already cached. Builds are cached under `${XDG_CACHE_HOME:-$HOME/.cache}/football-league-rankings`.

## Rebuild the wheel without root on Fedora

Run these commands from the primary checkout. Keep the SDK and wheel under its Git-ignored `.pilot-local/cholmod`, so both survive a reboot. The wheel uses the installed SuiteSparse runtime, so rebuild it after updating that runtime or changing the Python ABI. The steps below were tested with Fedora SuiteSparse 7.11.0 and Python 3.13. They require the matching `suitesparse-devel` RPM, `rpm2cpio`, `cpio`, `uv`, and a C/C++ toolchain.

```sh
export TMPDIR=/var/tmp/opencode
sdk="$PWD/.pilot-local/cholmod/sdk"
wheels="$PWD/.pilot-local/cholmod/wheels"
build="$PWD/.pilot-local/cholmod/build"
mkdir -p "$TMPDIR" "$sdk" "$wheels" "$build"
dnf download --destdir "$sdk" "suitesparse-devel-$(rpm -q --qf '%{VERSION}-%{RELEASE}.%{ARCH}' suitesparse)"
rpm="$sdk/$(rpm -q --qf 'suitesparse-devel-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' suitesparse)"
(cd "$sdk" && rpm2cpio "$rpm" | cpio -id './usr/include/suitesparse/*' './usr/lib64/*.so')

curl -fL -o "$build/scikit_sparse-0.5.1.tar.gz" \
  'https://files.pythonhosted.org/packages/57/d1/8456849062eb0fa5bcede0d3ca867abd03bde960c47563677ebf32b134bd/scikit_sparse-0.5.1.tar.gz'
SUITESPARSE_INCLUDE_DIR="$sdk/usr/include/suitesparse" \
SUITESPARSE_LIBRARY_DIR="$sdk/usr/lib64" \
  uv build --python 3.13 --wheel --out-dir "$wheels" "$build/scikit_sparse-0.5.1.tar.gz"
```

If the RPM's unversioned linker symlinks point to files outside the extracted SDK, point them to the corresponding versioned libraries from the installed SuiteSparse RPM. The source release's SHA-256 is `4adece3f378ac9185d17ba93482ea19ba87e55b1088d385f0c24bca8984afc08`. To use a wheel from a linked worktree, pass its absolute path with `uv run --with /path/to/scikit_sparse-0.5.1-cp313-cp313-linux_x86_64.whl` alongside the usual Python requirements.

## Measure on development data

On Fedora, building from `requirements-fast-forecasts.txt` requires the matching SuiteSparse development headers. With a saved wheel, replace that `--with-requirements` argument with `--with /absolute/path/to/the.whl`; the installed SuiteSparse runtime is still required.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 FLEXIBLAS_NUM_THREADS=1 \
  uv run --python 3.13 --with-requirements "$TMPDIR/forecast-requirements.txt" \
  --with-requirements requirements-fast-forecasts.txt \
  python -m research.bench_fast_forecasts /path/to/development.json 2008 --repeats 2
```

The benchmark checks and prints the three one-thread settings, warms up each solver with an untimed settings conditional fit, then alternates the reference and accelerator in one process. It prints timings and maximum absolute differences. The reported full-season run was about four times faster and used a private wrapper for timestamps, peak RSS and settings tracking, before the explicit warm-up was added. The solver and assembly comparisons, prior ablation, fixed-settings and stress probes, and invented-world timing, memory and covariance probes also used private one-off scripts.
