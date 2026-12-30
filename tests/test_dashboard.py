import unittest
from unittest.mock import MagicMock
from collections import defaultdict
from app import App


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.ui = MagicMock()
        self.ui.fields = defaultdict(MagicMock, mining=MagicMock())
        self.ui.child = None

    def show(self, peers, synced, mining=None):
        App._display(self.ui, {"height": 50, "target_height": 100 if not synced else 0,
                               "outgoing_connections_count": peers, "synchronized": synced}, mining)

    def test_isolation(self):
        self.show(0, True)
        self.ui.fields["sync"].set.assert_called_with("Isoliert")
        self.ui.progress.set.assert_called_with(0)

    def test_progress(self):
        self.ui.progress.get.return_value = 50
        self.show(1, False)
        self.ui.progress.set.assert_called_with(50)
        self.ui.fields["sync"].set.assert_called_with("50.0 %")

    def test_ready_then_disconnected(self):
        self.show(1, True, {"active": True, "speed": 17})
        self.ui.fields["speed"].set.assert_called_with("17 H/s")
        self.ui.progress.set.assert_called_with(100)
        self.ui.next_button.configure.call_args.kwargs["command"]()
        self.ui.tabs.select.assert_called_with(2)
        App._display(self.ui)
        self.ui.fields["speed"].set.assert_called_with("—")
        self.ui.progress.set.assert_called_with(0)

    def test_missing_status(self):
        self.show(1, True, {})
        self.ui.fields["mining"].set.assert_called_with("—")
