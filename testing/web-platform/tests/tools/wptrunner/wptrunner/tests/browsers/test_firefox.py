# mypy: allow-untyped-defs

import sys
from os.path import dirname, join
from unittest import mock

import pytest

sys.path.insert(0, join(dirname(__file__), "..", "..", ".."))

from wptrunner.browsers.firefox import _VIRTUAL_GPU_VENDORS, _detect_gpu_type


def make_open(class_data, vendor_data=None):
    """Return a mock open() that serves class_data for 'class' files and vendor_data for 'vendor' files."""
    def _open(path, *args, **kwargs):
        if path.endswith("/class"):
            return mock.mock_open(read_data=class_data)()
        if path.endswith("/vendor") and vendor_data is not None:
            return mock.mock_open(read_data=vendor_data)()
        raise OSError(f"unexpected open: {path}")
    return _open


@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_non_linux(mock_sys):
    mock_sys.platform = "darwin"
    assert _detect_gpu_type() is None


@mock.patch("wptrunner.browsers.firefox.glob.glob", return_value=[])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_no_pci_devices(mock_sys, mock_glob):
    mock_sys.platform = "linux"
    assert _detect_gpu_type() == "none"


@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=["/sys/bus/pci/devices/0000:00:1f.0/class"])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_no_display_class(mock_sys, mock_glob):
    mock_sys.platform = "linux"
    with mock.patch("builtins.open", make_open("0x060100\n")):
        assert _detect_gpu_type() == "none"


@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=["/sys/bus/pci/devices/0000:00:02.0/class"])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_hardware(mock_sys, mock_glob):
    mock_sys.platform = "linux"
    with mock.patch("builtins.open", make_open("0x030000\n", "0x8086\n")):
        assert _detect_gpu_type() == "hardware"


@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=["/sys/bus/pci/devices/0000:00:02.0/class"])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_virtual(mock_sys, mock_glob):
    mock_sys.platform = "linux"
    with mock.patch("builtins.open", make_open("0x030000\n", "0x1af4\n")):
        assert _detect_gpu_type() == "virtual"


@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=[
                "/sys/bus/pci/devices/0000:00:02.0/class",
                "/sys/bus/pci/devices/0000:00:03.0/class",
            ])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_hardware_wins_over_virtual(mock_sys, mock_glob):
    """Hardware GPU takes priority even if a virtual GPU is also present."""
    mock_sys.platform = "linux"
    call_count = [0]

    def _open(path, *args, **kwargs):
        if path.endswith("/class"):
            return mock.mock_open(read_data="0x030000\n")()
        if path.endswith("/vendor"):
            call_count[0] += 1
            vendor = "0x1af4\n" if call_count[0] == 1 else "0x8086\n"
            return mock.mock_open(read_data=vendor)()
        raise OSError(f"unexpected open: {path}")

    with mock.patch("builtins.open", _open):
        assert _detect_gpu_type() == "hardware"


@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=["/sys/bus/pci/devices/0000:00:02.0/class"])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_permission_error(mock_sys, mock_glob):
    mock_sys.platform = "linux"
    with mock.patch("builtins.open", side_effect=PermissionError):
        assert _detect_gpu_type() == "none"


@pytest.mark.parametrize("vendor", sorted(_VIRTUAL_GPU_VENDORS))
@mock.patch("wptrunner.browsers.firefox.glob.glob",
            return_value=["/sys/bus/pci/devices/0000:00:02.0/class"])
@mock.patch("wptrunner.browsers.firefox.sys")
def test_detect_gpu_type_all_virtual_vendors(mock_sys, mock_glob, vendor):
    mock_sys.platform = "linux"
    with mock.patch("builtins.open", make_open("0x030000\n", vendor + "\n")):
        assert _detect_gpu_type() == "virtual"
