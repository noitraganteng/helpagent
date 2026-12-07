"""Bundle only the CPU runtime from onnxruntime.

The upstream PyInstaller hook collects every dynamic library in the package,
including the ~750 MB CUDA and TensorRT provider DLLs. HelpAgent runs the CPU
provider, so those cannot be loaded and should never enter the analysis.
"""

from pathlib import Path

from PyInstaller.utils.hooks import get_module_file_attribute

binaries = []
capi = Path(get_module_file_attribute("onnxruntime")).parent / "capi"
for name in (
    "onnxruntime.dll",
    "onnxruntime_pybind11_state.pyd",
    "onnxruntime_providers_shared.dll",
):
    path = capi / name
    if path.exists():
        binaries.append((str(path), "onnxruntime/capi"))
