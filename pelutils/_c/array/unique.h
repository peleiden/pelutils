#ifndef UNIQUE_H
#define UNIQUE_H

#define PY_SSIZE_T_CLEAN

#include <Python.h>

#include <inttypes.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "../hash/hash.h"
#include "../types.h"


PyObject *unique(PyObject *self, PyObject *args);
PyObject *unique_groups(PyObject *self, PyObject *args);

#endif
