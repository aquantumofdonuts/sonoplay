import asyncio
import logging
import socket

from settings import settings

logger = logging.getLogger(__name__)

GDM_MULTICAST_ADDR = "239.0.0.250"
GDM_MULTICAST_PORT = 32413
GDM_PORT = 32412


def get_protocol(gdm):

    class ClientProtocol(object):

        def __init__(self):
            self.transport = None
            gdm.protocol = self
            self.is_connected = False

        def connection_made(self, transport):
            self.transport = transport
            self.is_connected = True
            # print(f"gdm connected {gdm.device.name}")
            self.transport.sendto(f"HELLO * HTTP/1.0\n{gdm.client_data}".encode('utf8'),
                                  (GDM_MULTICAST_ADDR, GDM_MULTICAST_PORT))

        def datagram_received(self, data, addr):
            if data.decode("utf8").startswith("M-SEARCH * HTTP/1."):
                if addr[0] == "127.0.0.1":
                    return
                try:
                    msg = f"HTTP/1.0 200 OK\n{gdm.client_data}"
                    # print(f"Reply {addr}, {gdm.device.name}")
                    self.transport.sendto(msg.encode('utf8'), addr)
                except Exception as e:
                    logger.warning("unable to send client message: %s", e)

        def error_received(self, exc):
            logger.error("Error received: %s", exc)

        def connection_lost(self, exc):
            logger.warning("Socket closed, stop the event loop")
            self.is_connected = False
            self.transport = None

    return ClientProtocol


class PlexGDM(object):

    def __init__(self, device):
        self._endpoint_task = None
        self.server_port = settings.http_port
        self.socket = None
        self.protocol = None
        self.device = device

    # def notify_new_device(self, device):
    #     if self.protocol is not None and self.protocol.is_connected:
    #         for client_data in self.client_data(device=device):
    #             print(f"send gdm device {device.name}")
    #             self.protocol.transport.sendto(f"HELLO * HTTP/1.0\n{client_data}".encode('utf8'),
    #                                           (GDM_MULTICAST_ADDR, GDM_MULTICAST_PORT))

    @property
    def client_data(self):
        data = {
            "Name": self.device.name,
            "Port": str(self.server_port),
            "Content-Type": "plex/media-player",
            "Product": self.device.model,
            "Protocol": "plex",
            "Protocol-Version": "1",
            "Protocol-Capabilities": "timeline,playback,playqueues",
            "Version": settings.platform_version,
            "Resource-Identifier": self.device.uuid,
            "Device-Class": "stb"
        }
        client_data = ""
        for key, value in data.items():
            client_data += "%s: %s\n" % (key, value)
        return client_data

    def init_socket(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except Exception as e:
                logger.warning("socket reuse failed: %s", e)

            self.socket.bind(("", GDM_PORT))
            self.socket.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            self.socket.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(GDM_MULTICAST_ADDR) +
                                   socket.inet_aton('0.0.0.0'))
            self.socket.setblocking(False)
        except Exception:
            # Clean up socket on any failure
            if self.socket:
                try:
                    self.socket.close()
                except Exception as e:
                    logger.debug("Expected cleanup error closing socket: %s", e)
                self.socket = None
            raise

    def run(self, loop=None):
        self.init_socket()
        if loop is None:
            loop = asyncio.get_running_loop()
        self._endpoint_task = loop.create_task(loop.create_datagram_endpoint(get_protocol(self), sock=self.socket))

    def stop(self):
        if self._endpoint_task is not None and not self._endpoint_task.done():
            self._endpoint_task.cancel()
        if self.protocol and getattr(self.protocol, "transport", None):
            try:
                self.protocol.transport.close()
            except Exception as e:
                logger.debug("Expected cleanup error closing transport: %s", e)
        elif self.socket:
            try:
                self.socket.close()
            except Exception as e:
                logger.debug("Expected cleanup error closing socket: %s", e)
        self.socket = None
        self.protocol = None


if __name__ == "__main__":
    gdm = PlexGDM()
    loop = asyncio.get_event_loop()
    gdm.run(loop)
    loop.run_forever()
