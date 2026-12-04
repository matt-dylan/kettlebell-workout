#!/usr/bin/env python3
"""Detach a static file server from the shell that launched it.

The sandbox reaps a plain `cmd &` when the invoking call exits, so this
double-forks: the intermediate child exits immediately, the grandchild is
re-parented to init and keeps serving.
"""
import os, sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
ROOT = os.path.dirname(os.path.abspath(__file__))

if os.fork() > 0:
    sys.exit(0)                 # first parent returns right away

os.setsid()                     # new session: no controlling terminal

if os.fork() > 0:
    os._exit(0)                 # intermediate child exits

os.chdir(ROOT)
log = os.open(os.path.join(ROOT, 'server.log'), os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
os.dup2(log, 0); os.dup2(log, 1); os.dup2(log, 2)
if hasattr(os, 'setsid'):
    pass

import http.server, socketserver, functools

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *a):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % a))

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

Handler_ = functools.partial(Handler, directory=ROOT)
with Server(("0.0.0.0", PORT), Handler_) as httpd:
    sys.stderr.write("serving %s on 0.0.0.0:%d (pid %d)\n" % (ROOT, PORT, os.getpid()))
    sys.stderr.flush()
    httpd.serve_forever()
