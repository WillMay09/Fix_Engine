class FixSession:

    def __init__(self, store, transport, application):
        self.store = store
        self.transport = transport
        self.application = application