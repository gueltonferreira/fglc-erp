"""Compatibility shim — Vila Cumbula GIS sync now lives in the FGLC client pack."""

from app.clients.fglc.vila_cumbula.sync import *  # noqa: F403

if __name__ == '__main__':
    from app.clients.fglc.vila_cumbula.sync import main

    main()
