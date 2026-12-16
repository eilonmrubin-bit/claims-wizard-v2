"""The hub (שער הכלים): what every office tool shares with the Claims Wizard.

The wizard is the gateway to the office's other tools (affidavit generator, case
analyzer, future tools). They share three things, all on this computer only:

- shared settings (office details, document style, wording rules): shared_settings.py
- a local library of clients and documents with a full-text search index: library.py
- a registry of tools the home screen can launch: tools.py

Everything sits in one fixed folder (paths.hub_dir()). Other tools read the files there
directly, or ask the running wizard through the /hub API (api.py). Nothing is ever sent
off this computer. The contract for other tools: docs/skills/hub/SKILL.md.
"""

HUB_API_VERSION = 1
