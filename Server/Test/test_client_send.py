import unittest
from unittest.mock import Mock

from Server.Const.ResponseCodes import RESP_OK_GENERIC
from Server.Main.Class.Client import Client
from Server.Util.Helper.ClientHelper import send


class ClientSendErrorTests(unittest.TestCase):
    def test_send_failure_disconnects_client(self):
        client = Mock()
        client.send_response.side_effect = OSError(
            10038,
            "An operation was attempted on something that is not a socket",
        )

        result = send(client, RESP_OK_GENERIC)

        client.disconnect.assert_called_once_with()
        self.assertIs(result, client)

    def test_closed_socket_wait_raises_for_think_cleanup(self):
        client_socket = Mock()
        client = Client(client_socket, ("127.0.0.1", 0))
        client_socket.settimeout.side_effect = OSError(10038, "not a socket")

        with self.assertRaises(OSError):
            client.wait_for_request()
