/* SPDX-License-Identifier: AGPL-3.0-only
 * Additional term: see NOTICE
 */
#include <stddef.h>
#include <stdint.h>

/* CSR rows and the lower CSC precision both have sorted, unique indices. */
int forecast_positions(size_t rows, const int32_t *ptr, const int32_t *columns,
                       const int32_t *lower_ptr, const int32_t *lower_rows,
                       size_t count, int32_t *positions) {
    size_t position = 0;
    for (size_t r = 0; r < rows; ++r) {
        for (int32_t i = ptr[r]; i < ptr[r + 1]; ++i) {
            for (int32_t j = ptr[r]; j <= i; ++j) {
                int32_t col = columns[j], row = columns[i];
                int32_t lo = lower_ptr[col], end = lower_ptr[col + 1], hi = end;
                while (lo < hi) {
                    int32_t mid = lo + (hi - lo) / 2;
                    if (lower_rows[mid] < row)
                        lo = mid + 1;
                    else
                        hi = mid;
                }
                if (lo == end || lower_rows[lo] != row || position >= count)
                    return 0;
                positions[position++] = lo;
            }
        }
    }
    return position == count;
}

int forecast_add(size_t rows, const int32_t *ptr, const double *values,
                 const double *weights, size_t count, const int32_t *positions,
                 size_t size, double *out) {
    size_t position = 0;
    for (size_t r = 0; r < rows; ++r) {
        for (int32_t i = ptr[r]; i < ptr[r + 1]; ++i) {
            double x = weights[r] * values[i];
            for (int32_t j = ptr[r]; j <= i; ++j) {
                if (position >= count)
                    return 0;
                size_t target = positions[position++];
                if (target >= size)
                    return 0;
                out[target] += x * values[j];
            }
        }
    }
    return position == count;
}
