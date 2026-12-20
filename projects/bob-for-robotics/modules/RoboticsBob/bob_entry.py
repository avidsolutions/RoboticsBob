"""Explicit, read-only stdio bridge for IBM Bob, independent of current directory."""
from rb.bob import EngineeringSession
import server
if __name__=="__main__":
    server.serve(EngineeringSession())
