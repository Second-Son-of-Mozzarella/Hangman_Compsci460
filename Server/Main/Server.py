import threading, socket, json, secrets, os
import Server.Shared.shared as shared
import Server.Util.Logger as Logger

from Server.Const.Server import *
from Server.Util.Logger  import log
from Server.Main.Handle.Think import handle_client
from Server.Main.Class.Client import Client
from Server.Shared import Clients

def _handle_client(client):
    try:
        handle_client(client)
    finally:
        Clients.unregister_client(client)
        client.disconnect()


def _handle_control_requests(control_socket, control_token):
    while True:
        payload, address = control_socket.recvfrom(4096)
        try:
            request = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue

        if not isinstance(request, dict):
            continue
        supplied_token = request.get("token")
        if (
            not isinstance(supplied_token, str)
            or not secrets.compare_digest(supplied_token, control_token)
            or request.get("command") != "disconnect_all"
        ):
            continue

        response = json.dumps({
            "token": control_token,
            "disconnected": Clients.disconnect_all_clients(),
        }).encode("utf-8")
        control_socket.sendto(response, address)


def server_main(host=HOST, port=PORT):
    """
    server init function

    initalizes server settings and starts listening 
    for request while handling incoming connections
    """
    log(f"server starting")

    # create new server socket
    serverSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # bind to address and start listening
    serverSocket.bind((host,port))
    serverSocket.listen(1)
    log(f"listening on {host}:{port}")

    # call to enable a control socket that allows users on local network
    # to send control commands to server
    # control_token = os.environ.get("SERVER_CONTROL_TOKEN")
    # if control_token:
    #     control_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    #     try:
    #         control_socket.bind(("127.0.0.1", port))
    #     except OSError:
    #         control_socket.close()
    #         raise
    #     threading.Thread(
    #         target=_handle_control_requests,
    #         args=(control_socket, control_token),
    #         daemon=True,
    #     ).start()

    # call to run thread that checks all games at set interval, 
    # deleting any games that are active but have no players
    # from Server.Main import Cleaner
    # threading.Thread(
    #     target=Cleaner.init,
    #     args=(),
    #     daemon=True,
    # ).start()

    # start to listen for new clients on main server socket
    while True:
        # wait for new connections
        connectionSocket,addr=serverSocket.accept()

        # create new client object to hold client info
        client = Client(connectionSocket, addr, "")
        Clients.register_client(client)

        # thread handle client function for new connection
        thread = threading.Thread(target=_handle_client, args=(client, ))
        thread.start()

# init server
if __name__ == "__main__":
    shared.__init_shared__()
    Logger.__init__()
    server_main(
        os.environ.get("SERVER_HOST", HOST),
        int(os.environ.get("SERVER_PORT", PORT)),
    )

