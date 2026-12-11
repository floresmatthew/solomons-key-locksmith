"""Solomon's Key randomizer.

Layers (see README and tests/test_architecture.py for the enforced rules):

    core      pure logic, no I/O and no data access
    data      storage; only services and the composition root may use it
    services  business logic; the only layer that talks to data
    web       the UI; talks to services and never to data

bootstrap.py is the composition root: the one place that wires data into
services and services into the web app.
"""
