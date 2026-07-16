"""Compatibility shim — Vila Cumbula purge now lives in the FGLC client pack."""

from app.clients.fglc.vila_cumbula.purge import *  # noqa: F403

if __name__ == '__main__':
    from app.clients.fglc.vila_cumbula.purge import main

    main()
