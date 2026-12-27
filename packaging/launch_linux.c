/* SPDX-License-Identifier: GPL-3.0-only */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <limits.h>
int main(int c, char **v) {
    char d[PATH_MAX], py[PATH_MAX+64], app[PATH_MAX+64];
    ssize_t n = readlink("/proc/self/exe", d, sizeof d - 1);
    if (n < 0) return 1;
    d[n] = 0; *strrchr(d, '/') = 0;
    snprintf(py, sizeof py, "%s/program/python/bin/python3", d);
    snprintf(app, sizeof app, "%s/program/app/main.py", d);
    char **a = calloc(c + 5, sizeof *a); int k = 0;
    a[k++] = py; a[k++] = "-I"; a[k++] = "-B"; a[k++] = app;
    for (int i = 1; i < c; i++) a[k++] = v[i];
    execv(py, a); perror("FrameNotes: could not start program/python"); return 1;
}
