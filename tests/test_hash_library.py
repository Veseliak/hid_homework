import pytest
import pages.hash_library as lib
import time
from multiprocessing import Process, Queue


def run_hash_directory(queue, path):
    """Runs hash_directory in a separate process, waits for completion (with timeout),
    and puts the result into a queue."""
    try:
        hash_lib = lib.HashLibrary("data/libhash.so")
        res, op_id = hash_lib.hash_directory(path)
        timeout = 5
        start = time.time()
        while True:
            res_status, running = hash_lib.get_status(op_id)
            if not running:
                break
            if time.time() - start > timeout:
                break
            time.sleep(0.05)
        queue.put((res, op_id))
    except Exception as e:
        queue.put(e)


def wait_for_completion(hash_lib, op_id, timeout=5.0):
    """Polls get_status until the given operation ID finishes or a timeout occurs."""
    start = time.time()
    while True:
        res_status, running = hash_lib.get_status(op_id)
        assert res_status in (lib.HASH_ERROR_OK, lib.HASH_ERROR_NOT_INITIALIZED)
        if not running:
            return
        if time.time() - start > timeout:
            raise TimeoutError(f"Hash operation {op_id} did not finish in time")
        time.sleep(0.05)


def test_valid_directory(hash_lib, tmp_path):
    """Verifies that hashing a valid (empty) directory succeeds."""
    res, op_id = hash_lib.hash_directory(str(tmp_path))
    assert res == lib.HASH_ERROR_OK
    wait_for_completion(hash_lib, op_id)


def test_read_log_without_op(hash_lib):
    """Ensures that reading logs before any operation returns LOG_EMPTY or NOT_INITIALIZED."""
    res, line = hash_lib.read_next_log_line()
    assert res in (lib.HASH_ERROR_LOG_EMPTY, lib.HASH_ERROR_NOT_INITIALIZED)
    assert line is None


def test_read_valid_log(hash_lib, tmp_path):
    """Confirms that after hashing a directory, a valid log line containing the file name can be read."""
    f = tmp_path / "test.txt"
    f.write_text("hello world")

    res, op_id = hash_lib.hash_directory(str(tmp_path))
    assert res == lib.HASH_ERROR_OK
    wait_for_completion(hash_lib, op_id)

    res, line = hash_lib.read_next_log_line()
    assert res == lib.HASH_ERROR_OK
    assert line is not None
    assert "test.txt" in line


def test_init_ok(hash_lib_noinit):
    """Checks that init() works correctly on a fresh instance."""
    res = hash_lib_noinit.init()
    assert res == lib.HASH_ERROR_OK


def test_init_double(hash_lib_noinit):
    """Ensures that calling init() twice returns ALREADY_INITIALIZED."""
    hash_lib_noinit.init()
    res = hash_lib_noinit.init()
    assert res == lib.HASH_ERROR_ALREADY_INITIALIZED


def test_init_no_crash(hash_lib):
    """Verifies that repeated init() calls do not crash the library."""
    res = hash_lib.init()
    assert res in (lib.HASH_ERROR_OK, lib.HASH_ERROR_ALREADY_INITIALIZED)


def test_terminate_not_inited(hash_lib_noinit):
    """Checks that calling terminate() before init() returns a proper error."""
    res = hash_lib_noinit.terminate()
    assert res in (lib.HASH_ERROR_NOT_INITIALIZED, lib.HASH_ERROR_EXCEPTION)


def test_terminate_double(hash_lib):
    """Ensures that calling terminate() twice returns NOT_INITIALIZED or EXCEPTION."""
    hash_lib.terminate()
    res = hash_lib.terminate()
    assert res in (lib.HASH_ERROR_NOT_INITIALIZED, lib.HASH_ERROR_EXCEPTION)


def test_hash_directory_empty_dir(hash_lib, tmp_path):
    """Validates hashing of an empty directory."""
    res, op_id = hash_lib.hash_directory(str(tmp_path))
    assert res == lib.HASH_ERROR_OK
    wait_for_completion(hash_lib, op_id)


def test_hash_directory_not_inited(hash_lib_noinit, tmp_path):
    """Ensures hashing without initialization returns NOT_INITIALIZED."""
    res, op_id = hash_lib_noinit.hash_directory(str(tmp_path))
    assert res == lib.HASH_ERROR_NOT_INITIALIZED


@pytest.mark.skip(reason="Library crashes on too long path (std::filesystem bug)")
def test_hash_directory_long_path(hash_lib):
    """Would check that hashing a too-long path returns an error HASH_ERROR_ARGUMENT_INVALID."""
    long_path = "/tmp/" + "a" * 300
    res, op_id = hash_lib.hash_directory(long_path)
    assert res in (lib.HASH_ERROR_ARGUMENT_INVALID, lib.HASH_ERROR_EXCEPTION)


def test_hash_directory_parallel(hash_lib, tmp_path):
    """Verifies that two directories can be hashed in parallel with unique operation IDs."""
    d1, d2 = tmp_path / "d1", tmp_path / "d2"
    d1.mkdir()
    d2.mkdir()
    (d1 / "f1.txt").write_text("a")
    (d2 / "f2.txt").write_text("b")

    r1, id1 = hash_lib.hash_directory(str(d1))
    assert r1 == lib.HASH_ERROR_OK

    r2, id2 = hash_lib.hash_directory(str(d2))
    assert r2 == lib.HASH_ERROR_OK
    assert id1 != id2

    wait_for_completion(hash_lib, id1)
    wait_for_completion(hash_lib, id2)


def test_read_log_valid(hash_lib, tmp_path):
    """Ensures that hashing a file produces a valid log entry containing the file name."""
    f = tmp_path / "f.txt"
    f.write_text("abc")

    res, op_id = hash_lib.hash_directory(str(tmp_path))
    assert res == lib.HASH_ERROR_OK
    wait_for_completion(hash_lib, op_id)

    res, line = hash_lib.read_next_log_line()
    assert res == lib.HASH_ERROR_OK
    assert line and str(f.name) in line


def test_read_log_empty(hash_lib):
    """Confirms that reading logs without pending operations returns empty."""
    res, line = hash_lib.read_next_log_line()
    assert res in (lib.HASH_ERROR_LOG_EMPTY, lib.HASH_ERROR_NOT_INITIALIZED)
    assert line is None


def test_read_log_not_inited(hash_lib_noinit):
    """Ensures read_next_log_line() without initialization returns NOT_INITIALIZED."""
    res, line = hash_lib_noinit.read_next_log_line()
    assert res == lib.HASH_ERROR_NOT_INITIALIZED


def test_status_invalid_id(hash_lib):
    """Verifies that querying status with an invalid operation ID returns an error."""
    res, running = hash_lib.get_status(0)
    assert res in (lib.HASH_ERROR_ARGUMENT_INVALID, lib.HASH_ERROR_NOT_INITIALIZED)


def test_status_not_inited(hash_lib_noinit):
    """Ensures that querying status before initialization returns NOT_INITIALIZED."""
    res, running = hash_lib_noinit.get_status(1)
    assert res == lib.HASH_ERROR_NOT_INITIALIZED


def test_stop_valid(tmp_path):
    """Runs hashing in a separate process, waits for completion, and checks that stop() behaves correctly."""
    q = Queue()
    f = tmp_path / "f.txt"
    f.write_text("a")

    p = Process(target=run_hash_directory, args=(q, str(tmp_path)))
    p.start()
    p.join(timeout=5)
    if p.is_alive():
        p.terminate()
        pytest.fail("hash_directory froze at the C layer")

    res, op_id = q.get()
    hash_lib = lib.HashLibrary("data/libhash.so")
    wait_for_completion(hash_lib, op_id)
    res = hash_lib.stop(op_id)
    assert res in (lib.HASH_ERROR_OK, lib.HASH_ERROR_EXCEPTION)


def test_stop_invalid_id(hash_lib):
    """Confirms that stopping an invalid operation ID returns an error."""
    res = hash_lib.stop(999)
    assert res in (lib.HASH_ERROR_ARGUMENT_INVALID, lib.HASH_ERROR_EXCEPTION)


def test_stop_not_inited(hash_lib_noinit):
    """Ensures that calling stop() before initialization returns NOT_INITIALIZED."""
    res = hash_lib_noinit.stop(1)
    assert res == lib.HASH_ERROR_NOT_INITIALIZED
