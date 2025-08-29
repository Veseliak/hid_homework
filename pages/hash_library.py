import ctypes
import os
from ctypes import c_uint32, c_char_p, c_size_t, c_bool, POINTER


HASH_ERROR_OK = 0                  # Success
HASH_ERROR_GENERAL = 1             # Unknown error
HASH_ERROR_EXCEPTION = 2           # Standard exception encountered
HASH_ERROR_MEMORY = 3              # Memory allocation failed
HASH_ERROR_LOG_EMPTY = 4           # Reading an empty log
HASH_ERROR_ARGUMENT_INVALID = 5    # Invalid argument
HASH_ERROR_ARGUMENT_NULL = 6       # Empty argument
HASH_ERROR_NOT_INITIALIZED = 7     # Library not initialized
HASH_ERROR_ALREADY_INITIALIZED = 8 # Library already initialized


class HashLibrary:
    """Python wrapper for the hash library"""

    def __init__(self, lib_path: str):
        if not os.path.exists(lib_path):
            raise FileNotFoundError(f"Library not found: {lib_path}")

        self.lib = ctypes.CDLL(lib_path)

        # --- Function signatures ---
        self.lib.HashInit.restype = c_uint32
        self.lib.HashTerminate.restype = c_uint32

        self.lib.HashDirectory.argtypes = [c_char_p, POINTER(c_size_t)]
        self.lib.HashDirectory.restype = c_uint32

        self.lib.HashReadNextLogLine.argtypes = [POINTER(c_char_p)]
        self.lib.HashReadNextLogLine.restype = c_uint32

        self.lib.HashStatus.argtypes = [c_size_t, POINTER(c_bool)]
        self.lib.HashStatus.restype = c_uint32

        self.lib.HashStop.argtypes = [c_size_t]
        self.lib.HashStop.restype = c_uint32

        self.lib.HashFree.argtypes = [ctypes.c_void_p]
        self.lib.HashFree.restype = None

        # --- Init ---
        res = self.lib.HashInit()
        if res not in (HASH_ERROR_OK, HASH_ERROR_ALREADY_INITIALIZED):
            raise RuntimeError(f"HashInit failed with code {res}")

    def init(self):
        """Calls HashInit() explicitly. Returns one of the error codes."""
        return self.lib.HashInit()

    def terminate(self):
        """Calls HashTerminate() to shut down the library."""
        return self.lib.HashTerminate()

    def hash_directory(self, path: str):
        """Start hashing all files in directory"""
        op_id = c_size_t()
        res = self.lib.HashDirectory(path.encode("utf-8"), ctypes.byref(op_id))
        return res, op_id.value

    def read_next_log_line(self):
        """Get next log line (or None if log empty)"""
        line_ptr = c_char_p()
        res = self.lib.HashReadNextLogLine(ctypes.byref(line_ptr))
        print("DEBUG: res =", res)
        if res == HASH_ERROR_OK and line_ptr:
            line = ctypes.string_at(line_ptr).decode("utf-8")
            self.lib.HashFree(line_ptr)
            return res, line
        return res, None

    def get_status(self, op_id: int):
        """Check if operation is still running"""
        running = ctypes.c_bool()
        res = self.lib.HashStatus(op_id, ctypes.byref(running))
        return res, running.value

    def stop(self, op_id: int):
        """Stop running operation"""
        return self.lib.HashStop(op_id)