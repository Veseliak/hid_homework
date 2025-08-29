import pytest
from pages.hash_library import HashLibrary


@pytest.fixture(scope="function")
def hash_lib():
    """Fixture that provides an initialized HashLibrary instance.
Ensures init() is called before the test and terminate() after."""
    lib = HashLibrary("data/libhash.so")  # or hash.dll / dylib
    assert lib.init() == 0  # HASH_ERROR_OK
    yield lib
    lib.terminate()


@pytest.fixture(scope="function")
def hash_lib_noinit():
    """Fixture that provides a HashLibrary instance without initialization.
Used to test behavior when the library is not yet initialized."""
    lib = HashLibrary("data/libhash.so")
    yield lib
    lib.terminate()
