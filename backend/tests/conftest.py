# The suites are standalone scripts that configure the app at import time, so pytest must not
# import them into one process. tests/test_suites.py runs each one in a subprocess instead.
collect_ignore = ["test_api.py", "test_ai.py", "test_storage_security.py", "test_frontend_static.py", "_testdb.py"]
