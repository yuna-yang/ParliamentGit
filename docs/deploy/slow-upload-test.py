"""Does the site still answer while many senders each hold an unfinished form? For a trial stack of your own only:

    python3 docs/deploy/slow-upload-test.py localhost 8443

Opens more connections than the application has threads (2 x 4), sends the headers and one byte of a form on each, and
asks for a page. Accepts the certificate the trial stack made for itself. Ends with 1 when no page came in time.
"""
import http.client
import socket
import ssl
import sys
import time

SENDERS = 24
WAIT = 10  # seconds


def main(host: str, port: int) -> int:
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    form = (f"POST /report/ HTTP/1.1\r\nHost: {host}:{port}\r\nContent-Type: application/x-www-form-urlencoded\r\n"
            "Content-Length: 60000\r\n\r\na").encode()
    open_senders = []
    try:
        for _ in range(SENDERS):
            sender = context.wrap_socket(socket.create_connection((host, port), timeout=WAIT), server_hostname=host)
            sender.sendall(form)
            open_senders.append(sender)
        time.sleep(2)
        reader = http.client.HTTPSConnection(host, port, timeout=WAIT, context=context)
        started = time.monotonic()
        try:
            reader.request("GET", "/about/")
            status = reader.getresponse().status
        except OSError as error:
            print(f"no page while {SENDERS} forms were being sent: {error}")
            return 1
        print(f"/about/ answered {status} in {time.monotonic() - started:.1f} s while {SENDERS} forms were being sent")
        return 0 if status == 200 else 1
    finally:
        for sender in open_senders:
            sender.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
