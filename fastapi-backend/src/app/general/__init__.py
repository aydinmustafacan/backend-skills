"""The only module that imports both todos and shopping. It binds each module's port to an adapter that
calls the other module's service, so the feature modules themselves never import each other."""
