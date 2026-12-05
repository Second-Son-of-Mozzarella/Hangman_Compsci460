import unittest

from Server.Log import Logger
from Server.Test import test_server_scenarios

Logger.LOG_FLAG_FILE_WRITE = False

print("LOG_FLAG_FILE_WRITE: {}".format(Logger.LOG_FLAG_FILE_WRITE))

suite = unittest.defaultTestLoader.loadTestsFromModule(test_server_scenarios)
result = unittest.TextTestRunner(verbosity=2).run(suite)

total = result.testsRun
failed = [test.id() for test, _ in result.failures + result.errors]
passed = total - len(failed)

print("test_passed/test_total: {}/{}".format(passed, total))
print("Failed tests: {}".format(", ".join(failed) if failed else "None"))

raise SystemExit(not result.wasSuccessful())
