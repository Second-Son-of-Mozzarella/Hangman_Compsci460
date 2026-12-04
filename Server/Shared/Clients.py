import threading

_clients = set()
_clients_lock = threading.Lock()

def register_client(client):
    with _clients_lock:
        _clients.add(client)


def unregister_client(client):
    with _clients_lock:
        _clients.discard(client)

def client_exists(client):
    with _clients_lock:
        return client in _clients

def disconnect_all_clients():
    with _clients_lock:
        clients = tuple(_clients)

    for client in clients:
        client.disconnect()

    return len(clients)
