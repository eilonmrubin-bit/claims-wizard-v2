"""The hub (שער הכלים): the wizard's office settings, local library and search.

All on this computer only:

- shared settings (office details, document style, wording rules): shared_settings.py
- a local library of clients and documents with a full-text search index: library.py
- היכל המשפט folder names, read only: lawpalace.py
- defendant details from earlier cases: defendants.py

Everything sits in one fixed folder (paths.hub_dir()). Only the wizard's own screens reach it,
through the /hub API (api.py). Nothing is ever sent off this computer. Contract:
docs/skills/hub/SKILL.md. No other program reads the wizard's clients (user, 21.12.2026).
"""
