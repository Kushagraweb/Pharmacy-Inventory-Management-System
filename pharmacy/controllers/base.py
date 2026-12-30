from functools import wraps

class Controller:
    def __init__(self, db, auth):
        self.db, self.auth = db, auth

def requires(feature):
    def decorate(fn):
        @wraps(fn)
        def guarded(self, *args, **kwargs):
            denied = self.auth.check_access(feature)
            if denied is not None:  # a failed Result is falsy, so never use "if denied"
                return denied
            return fn(self, *args, **kwargs)
        return guarded
    return decorate
