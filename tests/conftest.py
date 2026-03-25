import pytest

@pytest.fixture
def mock_logger():
    class MockLogger:
        def info(self, msg): pass
        def warning(self, msg): pass
        def error(self, msg): pass
        def debug(self, msg): pass
    return MockLogger()

@pytest.fixture
def mock_config():
    class MockConfig:
        def __init__(self):
            import configparser
            self.parser = configparser.ConfigParser()
            self.parser.add_section("BACKTEST")
            self.parser["BACKTEST"]["CASH"] = "100000"
            self.parser["BACKTEST"]["COMISSION"] = "0.002"
            self.parser["BACKTEST"]["EXCLUSIVE_ORDERS"] = "True"
    return MockConfig()
