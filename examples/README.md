## Examples and Imports

The *actual* scripts you run in your world are intended to live at the top level of the repository (next to `controller.py`). These scripts can import the base class directly from `lib` in the usual way:

```python
from lib.base_controller import BaseController
```

For the example scripts under `examples/`, the MineScript runtime loads files in a specific way that doesn’t currently treat the repository structure as a standard Python package. As a result, imports work reliably only for modules in the same directory or in subdirectories.

To keep a single shared implementation of `BaseController` in `lib/base_controller.py` and still allow example scripts to access it, each example includes a small `sys.path` adjustment at the top of the file. This simply ensures the project root is discoverable by Python:

```python
import os
import sys

CURRENT_DIR = os.path.dirname(__file__)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from lib.base_controller import BaseController
```
